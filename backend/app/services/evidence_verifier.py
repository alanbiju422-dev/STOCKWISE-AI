"""Financial Evidence Verification Service (Module 4).

Design guarantees:
- Preserves original submitted claim text and source URL verbatim in the database.
- Never marks an unverified claim as VERIFIED.
- Treats all fetched external webpage content strictly as untrusted text (no code execution).
- Protects against SSRF by blocking local/private network targets and validating every redirect hop before following.
- Returns SOURCE UNAVAILABLE or NEEDS VERIFICATION if an external source cannot be accessed.
"""

from dataclasses import replace
from datetime import datetime, timezone
import json
import logging
import re
import threading
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin

from bs4 import BeautifulSoup
import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.evidence import EvidenceClaim, VerificationHistory
from app.services.manipulation_detector import evaluate_manipulation_rules
from app.utils.constants import (
    STATUS_NEEDS_VERIFICATION,
    STATUS_SOURCE_UNAVAILABLE,
    STATUS_UNSUPPORTED,
    STATUS_VERIFIED,
    SUPPORTED_STOCKS,
)
from app.utils.security import (
    URLInspectionResult,
    build_ssrf_safe_httpx_client,
    inspect_source_url,
    sanitize_untrusted_text,
)

logger = logging.getLogger("stockwise.evidence")
settings = get_settings()

MAX_FETCH_BYTES = 512 * 1024  # 512 KB cap to prevent memory exhaustion on external fetches

_FETCH_CTX = threading.local()

SOFT_ERROR_TITLE_PATTERNS = re.compile(
    r"\b(404|403\s+forbidden|401\s+unauthorized|500\s+internal|502\s+bad\s+gateway|"
    r"503\s+service\s+unavailable|page\s+not\s+found|not\s+found|access\s+denied|"
    r"error\s+404|attention\s+required|just\s+a\s+moment)\b",
    re.IGNORECASE,
)
SOFT_ERROR_BODY_PATTERNS = re.compile(
    r"\b(page\s+(?:you\s+requested\s+)?(?:could\s+not\s+be|was\s+not|cannot\s+be)\s+found|"
    r"requested\s+url\s+was\s+not\s+found|the\s+page\s+does\s+not\s+exist|"
    r"404\s+not\s+found|enable\s+javascript\s+and\s+cookies\s+to\s+continue|"
    r"sorry,\s+you\s+have\s+been\s+blocked)\b",
    re.IGNORECASE,
)


def clear_last_fetch_final_url() -> None:
    _FETCH_CTX.final_url = None


def get_last_fetch_final_url() -> Optional[str]:
    return getattr(_FETCH_CTX, "final_url", None)


def _text_mentions_target_entity(claim_text: str, source_text: str, resolved_symbol: Optional[str]) -> bool:
    """If the claim explicitly names a supported company, verify the source text also mentions that company."""
    if not resolved_symbol or resolved_symbol not in SUPPORTED_STOCKS:
        return True
    aliases = [str(a).lower() for a in SUPPORTED_STOCKS[resolved_symbol].get("aliases", [])]
    claim_lower = (claim_text or "").lower()
    mentioned_in_claim = [a for a in aliases if re.search(rf"\b{re.escape(a)}\b", claim_lower)]
    if not mentioned_in_claim:
        return True
    source_lower = (source_text or "").lower()
    return any(re.search(rf"\b{re.escape(a)}\b", source_lower) for a in aliases)

STOPWORDS = {
    "about", "after", "again", "against", "also", "been", "before", "being", "between",
    "could", "during", "from", "have", "into", "just", "more", "most", "over", "said",
    "same", "should", "since", "some", "such", "than", "that", "their", "them", "then",
    "there", "these", "they", "this", "through", "under", "very", "what", "when", "where",
    "which", "while", "will", "with", "would", "today", "tomorrow", "market", "stock",
    "shares", "share", "company", "india", "indian", "report", "reported", "news",
}

CONTRADICTION_CUES = (
    "fake news",
    "false rumour",
    "false rumor",
    "hoax",
    "misleading claim",
    "categorically denies",
    "clarifies that",
    "fact check: false",
    "baseless rumour",
    "baseless rumor",
    "untrue",
    "debunked",
)


def _extract_tokens(text: str) -> List[str]:
    words = re.findall(r"[a-zA-Z]{3,}", text.lower())
    seen = set()
    tokens: List[str] = []
    for w in words:
        if w not in STOPWORDS and w not in seen:
            seen.add(w)
            tokens.append(w)
    return tokens


def _extract_numeric_tokens(text: str) -> List[str]:
    return re.findall(r"\b\d+(?:\.\d+)?%?\b", text)


def _fetch_external_source(url: str) -> Tuple[bool, Optional[str], Optional[str], Optional[str]]:
    """Safely fetch text from an external HTTP(S) URL with pre-hop redirect SSRF validation.

    Returns: (success, page_title, extracted_text, error_reason)
    """
    headers = {
        "User-Agent": "StockwiseAI-Phase1-Verifier/0.1 (+educational-research; non-commercial)",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.1",
    }
    _FETCH_CTX.final_url = None
    max_redirects = 4
    redirect_statuses = {301, 302, 303, 307, 308}
    initial_inspection = inspect_source_url(url)

    try:
        current_url = url
        raw_bytes: Optional[bytes] = None

        with build_ssrf_safe_httpx_client(
            timeout=settings.http_timeout_seconds,
            follow_redirects=False,
            headers=headers,
        ) as client:
            for hop in range(max_redirects + 1):
                with client.stream("GET", current_url) as response:
                    if response.status_code in redirect_statuses:
                        location = response.headers.get("location")
                        if not location:
                            return False, None, None, f"Source returned redirect HTTP {response.status_code} without a target location."
                        if hop >= max_redirects:
                            return False, None, None, f"Source exceeded maximum allowed redirects ({max_redirects})."

                        next_url = urljoin(str(response.url), location)
                        hop_inspection = inspect_source_url(next_url)
                        if not hop_inspection.is_safe_to_fetch:
                            return (
                                False,
                                None,
                                None,
                                f"Redirected destination was blocked by security policy: {hop_inspection.rejection_reason}",
                            )
                        current_url = hop_inspection.normalized_url or next_url
                        continue

                    if response.status_code >= 400:
                        return (
                            False,
                            None,
                            None,
                            f"Source server returned HTTP {response.status_code}.",
                        )

                    content_type = (response.headers.get("content-type") or "").lower()
                    if content_type and not any(
                        allowed in content_type
                        for allowed in ("text/html", "text/plain", "application/xhtml", "application/xml", "text/xml")
                    ):
                        return (
                            False,
                            None,
                            None,
                            f"Unsupported non-text content type '{content_type.split(';')[0]}' for HTML/text verification.",
                        )

                    chunks: List[bytes] = []
                    total_bytes = 0
                    for chunk in response.iter_bytes():
                        chunks.append(chunk)
                        total_bytes += len(chunk)
                        if total_bytes >= MAX_FETCH_BYTES:
                            break
                    raw_bytes = b"".join(chunks)
                    break

        if raw_bytes is None:
            return False, None, None, "Could not retrieve readable content from the source URL."

        if current_url != url:
            final_inspection = inspect_source_url(current_url)
            if (
                final_inspection.trust_tier in {"SUSPICIOUS", "INVALID"}
                or final_inspection.is_lookalike_spoof
                or (
                    initial_inspection.trust_tier in {"PRIMARY_OFFICIAL", "ESTABLISHED_MEDIA"}
                    and final_inspection.trust_tier not in {"PRIMARY_OFFICIAL", "ESTABLISHED_MEDIA"}
                )
            ):
                return (
                    False,
                    None,
                    None,
                    f"Source URL redirected away from verified host to untrusted or unverified domain '{final_inspection.domain}'.",
                )

        decoded = raw_bytes.decode("utf-8", errors="ignore")
        soup = BeautifulSoup(decoded, "html.parser")
        for tag in soup(["script", "style", "noscript", "svg", "iframe", "header", "footer", "nav"]):
            tag.decompose()

        title = sanitize_untrusted_text(soup.title.string if soup.title and soup.title.string else "", max_length=220)
        body_text = sanitize_untrusted_text(soup.get_text(separator=" "), max_length=15000)

        if len(body_text) < 40:
            return (
                False,
                title or None,
                None,
                "Source page returned minimal readable text (possibly JavaScript-rendered, paywalled, or bot-protected).",
            )

        if (title and SOFT_ERROR_TITLE_PATTERNS.search(title) and len(body_text) < 2000) or (
            SOFT_ERROR_BODY_PATTERNS.search(body_text[:1200]) and len(body_text) < 1600
        ):
            return (
                False,
                title or None,
                None,
                "Source page appears to be an error, challenge, or 'Not Found' page rather than substantive content.",
            )

        _FETCH_CTX.final_url = current_url
        return True, title or None, body_text, None
    except httpx.TimeoutException:
        return False, None, None, f"Timed out after {settings.http_timeout_seconds}s while attempting to access the source URL."
    except httpx.RequestError as exc:
        logger.warning("External source request failed (%s)", exc.__class__.__name__)
        return False, None, None, f"Could not reach source URL ({exc.__class__.__name__})."
    except Exception as exc:
        logger.warning("Unexpected error retrieving external source (%s)", exc.__class__.__name__)
        return False, None, None, "Unexpected error retrieving external source."


def _evaluate_corroboration(claim_text: str, source_text: str) -> Dict[str, Any]:
    """Compare claim tokens and figures against fetched untrusted text deterministically."""
    claim_tokens = _extract_tokens(claim_text)
    source_lower = source_text.lower()

    matched_tokens = [tok for tok in claim_tokens if tok in source_lower]
    overlap_ratio = (len(matched_tokens) / len(claim_tokens)) if claim_tokens else 0.0

    claim_numbers = _extract_numeric_tokens(claim_text)
    matched_numbers = [num for num in claim_numbers if num in source_lower]
    numeric_ratio = (len(matched_numbers) / len(claim_numbers)) if claim_numbers else 1.0

    contradiction_hits = [cue for cue in CONTRADICTION_CUES if cue in source_lower]

    return {
        "claim_token_count": len(claim_tokens),
        "matched_tokens": matched_tokens[:12],
        "overlap_ratio": round(overlap_ratio, 3),
        "claim_numbers": claim_numbers,
        "matched_numbers": matched_numbers,
        "numeric_ratio": round(numeric_ratio, 3),
        "contradiction_hits": contradiction_hits,
    }


def _detect_related_symbol(claim_text: str, provided_symbol: Optional[str]) -> Optional[str]:
    if provided_symbol:
        normalized = provided_symbol.strip().upper()
        if normalized in SUPPORTED_STOCKS:
            return normalized
    lowered = claim_text.lower()
    for sym, meta in SUPPORTED_STOCKS.items():
        if sym.lower() in lowered or any(alias in lowered for alias in meta["aliases"]):
            return sym
    return None


def _recommended_action_for(status: str, trust_tier: str, symbol: Optional[str]) -> str:
    ir_hint = ""
    if symbol and symbol in SUPPORTED_STOCKS:
        ir_hint = f" or {SUPPORTED_STOCKS[symbol]['company_name']}'s official investor relations page ({SUPPORTED_STOCKS[symbol]['ir_url']})"

    if status == STATUS_VERIFIED:
        return (
            "Primary or established financial evidence corroborated key elements of this claim. "
            f"Still review the full original filing{ir_hint} before making research decisions."
        )
    if status == STATUS_UNSUPPORTED:
        return (
            "Treat this claim with high skepticism. Cross-verify directly against NSE/BSE corporate announcements, "
            f"SEBI/RBI official circulars{ir_hint} before accepting any part of it."
        )
    if status == STATUS_SOURCE_UNAVAILABLE:
        return (
            "The supplied source could not be accessed automatically. Open a primary source directly "
            f"(nseindia.com, bseindia.com, sebi.gov.in{ir_hint}) or provide an accessible public filing URL."
        )
    if trust_tier == "MISSING":
        return (
            "Attach a primary regulatory filing, exchange announcement, or established financial news URL "
            "and re-run verification."
        )
    return (
        "Insufficient corroborating evidence from a trusted primary source. Locate an official exchange filing "
        f"(NSE/BSE) or regulatory disclosure{ir_hint} to confirm or refute this claim."
    )


def verify_and_store_claim(
    db: Session,
    claim_text: str,
    source_url: Optional[str] = None,
    related_symbol: Optional[str] = None,
    visitor_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Run deterministic Phase 1 verification on a claim, persist result & history, and return full report."""
    original_claim = claim_text.strip()
    original_url = source_url.strip() if source_url and source_url.strip() else None
    resolved_symbol = _detect_related_symbol(original_claim, related_symbol)

    inspection: URLInspectionResult = inspect_source_url(original_url)
    effective_inspection = inspection
    flags = evaluate_manipulation_rules(original_claim, effective_inspection)

    fetched_excerpt: Optional[str] = None
    source_title: Optional[str] = None
    fetch_attempted = False
    fetch_succeeded = False
    corroboration: Optional[Dict[str, Any]] = None
    stored_trust_tier = effective_inspection.trust_tier

    high_severity_flags = [f for f in flags if f["severity"] == "high"]

    # Branch 1: No source URL provided
    if inspection.trust_tier == "MISSING":
        non_missing_high = [f for f in high_severity_flags if f["code"] != "MISSING_SOURCE"]
        if non_missing_high:
            status = STATUS_UNSUPPORTED
            explanation = (
                "No source URL was supplied, and the claim triggered high-risk manipulation signals "
                f"({', '.join(f['title'] for f in non_missing_high)}). Without verifiable primary evidence, "
                "this claim is marked UNSUPPORTED."
            )
        else:
            status = STATUS_NEEDS_VERIFICATION
            explanation = (
                "No source URL was provided. STOCKWISE AI never marks unsourced financial claims as verified; "
                "please supply an accessible official filing or reputable financial news source."
            )

    # Branch 2: Invalid or SSRF-blocked URL
    elif not inspection.is_valid or not inspection.is_safe_to_fetch:
        status = STATUS_SOURCE_UNAVAILABLE
        explanation = (
            f"The provided source URL could not be used: {inspection.rejection_reason or 'Invalid URL format.'} "
            "No external evidence was retrieved."
        )

    # Branch 3: Fetchable external HTTP(S) source
    else:
        fetch_attempted = True
        clear_last_fetch_final_url()
        fetch_succeeded, source_title, extracted_text, fetch_error = _fetch_external_source(inspection.normalized_url)
        final_url = get_last_fetch_final_url()
        if fetch_succeeded and final_url and final_url != inspection.normalized_url:
            effective_inspection = inspect_source_url(final_url)
            flags = evaluate_manipulation_rules(original_claim, effective_inspection)
            high_severity_flags = [f for f in flags if f["severity"] == "high"]

        if not fetch_succeeded or not extracted_text:
            # Never preserve PRIMARY_OFFICIAL / ESTABLISHED_MEDIA credit when source retrieval failed
            if effective_inspection.trust_tier == "SUSPICIOUS" or effective_inspection.is_lookalike_spoof:
                stored_trust_tier = effective_inspection.trust_tier
            else:
                stored_trust_tier = "UNREACHABLE_SOURCE"

            unretrieved_view = replace(effective_inspection, trust_tier=stored_trust_tier)
            flags = evaluate_manipulation_rules(original_claim, unretrieved_view)
            high_severity_flags = [f for f in flags if f["severity"] == "high"]

            # Never fabricate evidence when external fetch fails
            if effective_inspection.trust_tier == "SUSPICIOUS" or effective_inspection.is_lookalike_spoof or high_severity_flags:
                status = STATUS_UNSUPPORTED
                explanation = (
                    f"The source URL ({effective_inspection.domain}) could not be retrieved ({fetch_error}) and exhibits "
                    "unverified high-risk or suspicious characteristics. Treated as UNSUPPORTED."
                )
            else:
                status = STATUS_SOURCE_UNAVAILABLE
                explanation = (
                    f"Unable to access external source at '{effective_inspection.domain}': {fetch_error} "
                    "STOCKWISE AI does not invent evidence when a source is unreachable."
                )
        else:
            stored_trust_tier = effective_inspection.trust_tier
            fetched_excerpt = sanitize_untrusted_text(extracted_text, max_length=360)
            combined_source = f"{source_title or ''} {extracted_text}"
            corroboration = _evaluate_corroboration(original_claim, combined_source)
            entity_ok = _text_mentions_target_entity(original_claim, combined_source, resolved_symbol)

            overlap = corroboration["overlap_ratio"]
            numeric_ratio = corroboration["numeric_ratio"]
            contradictions = corroboration["contradiction_hits"]

            # Append mismatch rule if fetched source does not reflect the claim
            if contradictions:
                flags = evaluate_manipulation_rules(
                    original_claim,
                    effective_inspection,
                    mismatch_detail=f"Retrieved source contains denial/debunking cues ({', '.join(contradictions)}).",
                )
            elif not entity_ok:
                flags = evaluate_manipulation_rules(
                    original_claim,
                    effective_inspection,
                    mismatch_detail="Retrieved source page does not discuss the target company named in the claim.",
                )
            elif overlap < 0.20 or (corroboration["claim_numbers"] and numeric_ratio == 0.0):
                flags = evaluate_manipulation_rules(
                    original_claim,
                    effective_inspection,
                    mismatch_detail=(
                        f"Low textual corroboration ({int(overlap * 100)}% keyword overlap) or key numerical "
                        "figures from the claim were not found in the retrieved source text."
                    ),
                )

            high_severity_flags = [f for f in flags if f["severity"] == "high"]

            if contradictions:
                status = STATUS_UNSUPPORTED
                explanation = (
                    f"The accessible source at '{effective_inspection.domain}' contains explicit refutation or debunking "
                    f"indicators ({', '.join(contradictions)}). Available evidence does not support the claim."
                )
            elif effective_inspection.trust_tier == "SUSPICIOUS" or effective_inspection.is_lookalike_spoof:
                status = STATUS_UNSUPPORTED
                explanation = (
                    f"Although '{effective_inspection.domain}' was reachable, it failed domain-trust checks "
                    f"({', '.join(f['title'] for f in high_severity_flags) or 'untrusted source'}). "
                    "Claims backed solely by suspicious or lookalike domains are not accepted as verified evidence."
                )
            elif not entity_ok:
                status = STATUS_UNSUPPORTED
                explanation = (
                    f"Retrieved content from '{effective_inspection.domain}' does not reference the company named in the claim "
                    "(unrelated source document). Treated as UNSUPPORTED."
                )
            elif overlap < 0.20 or (corroboration["claim_numbers"] and numeric_ratio == 0.0):
                status = STATUS_UNSUPPORTED
                explanation = (
                    f"Fetched content from '{effective_inspection.domain}' showed insufficient corroboration "
                    f"({int(overlap * 100)}% key-term overlap; numeric match {int(numeric_ratio * 100)}%). "
                    "The retrieved page does not support the submitted financial claim."
                )
            elif (
                effective_inspection.trust_tier in {"PRIMARY_OFFICIAL", "ESTABLISHED_MEDIA"}
                and not high_severity_flags
                and overlap >= 0.45
                and numeric_ratio >= 0.5
            ):
                status = STATUS_VERIFIED
                explanation = (
                    f"Supporting evidence was retrieved from recognized {effective_inspection.trust_tier.replace('_', ' ').lower()} "
                    f"domain '{effective_inspection.domain}' with {int(overlap * 100)}% key-term corroboration and no high-severity "
                    "manipulation flags. (Automated verification check; review primary filing for complete context.)"
                )
            else:
                status = STATUS_NEEDS_VERIFICATION
                reasons: List[str] = []
                if effective_inspection.trust_tier == "UNVERIFIED_GENERAL":
                    reasons.append(f"domain '{effective_inspection.domain}' is not on the curated primary/established financial registry")
                if overlap < 0.45:
                    reasons.append(f"partial textual overlap ({int(overlap * 100)}%)")
                if corroboration["claim_numbers"] and numeric_ratio < 0.5:
                    reasons.append(f"partial numerical match ({int(numeric_ratio * 100)}%)")
                if high_severity_flags:
                    reasons.append(
                        "triggered rule checks: " + ", ".join(f["title"] for f in high_severity_flags)
                    )
                if not reasons:
                    reasons.append("insufficient independent primary-source corroboration")
                explanation = (
                    "Source content was retrieved, but evidence remains insufficient for VERIFIED status because "
                    + "; ".join(reasons)
                    + "."
                )

    recommended_action = _recommended_action_for(status, stored_trust_tier, resolved_symbol)
    now = datetime.now(timezone.utc)

    # Persist claim and audit history in SQLite
    claim_row = EvidenceClaim(
        visitor_session_id=visitor_session_id,
        claim_text=original_claim,
        source_url=original_url,
        related_symbol=resolved_symbol,
        submitted_at=now,
        verification_status=status,
        verification_explanation=explanation,
        source_domain=effective_inspection.domain,
        domain_trust_tier=stored_trust_tier,
        manipulation_flags_json=json.dumps(flags),
        recommended_action=recommended_action,
        fetched_excerpt=fetched_excerpt,
    )
    db.add(claim_row)
    db.flush()

    history_row = VerificationHistory(
        claim_id=claim_row.id,
        result=status,
        reason=explanation,
        timestamp=now,
    )
    db.add(history_row)
    db.commit()
    db.refresh(claim_row)

    return serialize_claim_record(
        claim_row,
        extra={
            "source_title": source_title,
            "fetch_attempted": fetch_attempted,
            "fetch_succeeded": fetch_succeeded,
            "corroboration": corroboration,
        },
    )


def serialize_claim_record(
    claim: EvidenceClaim,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Convert an EvidenceClaim ORM record into a clean JSON-ready dictionary."""
    try:
        flags = json.loads(claim.manipulation_flags_json or "[]")
    except Exception:
        flags = []

    submitted_iso = (
        claim.submitted_at.replace(tzinfo=timezone.utc).isoformat()
        if claim.submitted_at and claim.submitted_at.tzinfo is None
        else (claim.submitted_at.isoformat() if claim.submitted_at else datetime.now(timezone.utc).isoformat())
    )

    history = [
        {
            "id": h.id,
            "claim_id": h.claim_id,
            "result": h.result,
            "reason": h.reason,
            "timestamp": (
                h.timestamp.replace(tzinfo=timezone.utc).isoformat()
                if h.timestamp and h.timestamp.tzinfo is None
                else h.timestamp.isoformat()
            ),
        }
        for h in (claim.history_entries or [])
    ]

    result: Dict[str, Any] = {
        "id": claim.id,
        "claim_text": claim.claim_text,
        "source_url": claim.source_url,
        "related_symbol": claim.related_symbol,
        "submitted_at": submitted_iso,
        "verification_status": claim.verification_status,
        "verification_explanation": claim.verification_explanation,
        "source_domain": claim.source_domain,
        "domain_trust_tier": claim.domain_trust_tier,
        "manipulation_flags": flags,
        "recommended_action": claim.recommended_action,
        "fetched_excerpt": claim.fetched_excerpt,
        "history": history,
    }
    if extra:
        result.update(extra)
    return result


def list_evidence_claims(
    db: Session,
    status_filter: Optional[str] = None,
    limit: int = 50,
    visitor_session_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    query = db.query(EvidenceClaim)
    if visitor_session_id is not None:
        query = query.filter(EvidenceClaim.visitor_session_id == visitor_session_id)
    if status_filter:
        query = query.filter(EvidenceClaim.verification_status == status_filter)
    rows = query.order_by(EvidenceClaim.submitted_at.desc(), EvidenceClaim.id.desc()).limit(limit).all()
    return [serialize_claim_record(r) for r in rows]


def list_verification_history(
    db: Session,
    limit: int = 50,
    visitor_session_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    query = db.query(VerificationHistory).join(EvidenceClaim, VerificationHistory.claim_id == EvidenceClaim.id)
    if visitor_session_id is not None:
        query = query.filter(EvidenceClaim.visitor_session_id == visitor_session_id)
    rows = (
        query
        .order_by(VerificationHistory.timestamp.desc(), VerificationHistory.id.desc())
        .limit(limit)
        .all()
    )
    items: List[Dict[str, Any]] = []
    for row in rows:
        ts = (
            row.timestamp.replace(tzinfo=timezone.utc).isoformat()
            if row.timestamp and row.timestamp.tzinfo is None
            else row.timestamp.isoformat()
        )
        items.append(
            {
                "id": row.id,
                "claim_id": row.claim_id,
                "claim_text": row.claim.claim_text if row.claim else "",
                "source_url": row.claim.source_url if row.claim else None,
                "related_symbol": row.claim.related_symbol if row.claim else None,
                "result": row.result,
                "reason": row.reason,
                "timestamp": ts,
            }
        )
    return items


def get_verified_claims_for_symbol(
    db: Session,
    symbol: str,
    visitor_session_id: Optional[str] = None,
) -> List[EvidenceClaim]:
    """Return ONLY claims that achieved VERIFIED status for a specific stock symbol."""
    query = db.query(EvidenceClaim).filter(
        EvidenceClaim.related_symbol == symbol,
        EvidenceClaim.verification_status == STATUS_VERIFIED,
    )
    if visitor_session_id is not None:
        query = query.filter(EvidenceClaim.visitor_session_id == visitor_session_id)
    return query.order_by(EvidenceClaim.submitted_at.desc()).limit(20).all()
