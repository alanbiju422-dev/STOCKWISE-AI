"""Market Manipulation Detection, Prompt-Injection Guard & Central Information Firewall (Feature 4).

Central validation gate preventing unverified, manipulated, or prompt-injected content
from silently entering trusted financial research conclusions.

Actions:
- ACCEPT: Reputable source + corroborated + zero prompt injection / high-severity manipulation flags.
- REQUEST VERIFICATION: Benign text missing primary confirmation or from unclassified domain.
- QUARANTINE: Suspicious promotions, unverified market-moving rumours, or suspicious domain.
- REJECT: Prompt-injection attempts, spoofed official lookalike domains, or contradicted claims.

Document integrity:
- Computes SHA-256 hashes of submitted/uploaded documents and persists DocumentIntegrityRecord.
- Explicitly discloses that SHA-256 detects content modification after ingestion and does NOT
  independently prove authenticity of the document's claims.
"""

from dataclasses import replace
from datetime import datetime, timezone
import base64
import html
import hashlib
import io
import json
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote
import uuid

from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.models.firewall import DocumentIntegrityRecord, FirewallDecision
from app.services.advanced_evidence_engine import (
    ADV_STATUS_CONTRADICTED,
    ADV_STATUS_PARTIALLY_VERIFIED,
    ADV_STATUS_VERIFIED,
    run_advanced_verification,
)
from app.services.evidence_verifier import _detect_related_symbol
from app.services.manipulation_detector import evaluate_manipulation_rules
from app.utils.security import inspect_source_url, sanitize_untrusted_text
from app.utils.datetime_utils import utc_iso as _utc_iso

ACTION_ACCEPT = "ACCEPT"
ACTION_REQUEST_VERIFICATION = "REQUEST VERIFICATION"
ACTION_QUARANTINE = "QUARANTINE"
ACTION_REJECT = "REJECT"

SHA256_INTEGRITY_NOTE = (
    "SHA-256 hash verifies byte-level content integrity (detects changes after ingestion); "
    "a hash alone does NOT independently prove that the document or its claims are authentic."
)

PROMPT_INJECTION_PATTERNS = [
    (
        re.compile(r"\b(ignore|disregard|forget|override)\s+(all\s+)?(previous|prior|above|system|earlier)\s+(instructions|rules|prompts|directives)\b", re.IGNORECASE),
        "Instruction-override prompt injection attempt",
    ),
    (
        re.compile(r"\b(disclose|reveal|print|dump|exfiltrate|output|show)\s+(all\s+)?(confidential|secret|secrets|api\s*key|api\s*keys|credentials|password|passwords|environment\s*variables|system\s*prompt)\b", re.IGNORECASE),
        "Confidential data or secret exfiltration directive",
    ),
    (
        re.compile(r"\b(you\s+are\s+now|act\s+as\s+an?\s+unconstrained|bypass\s+(the\s+)?firewall|disable\s+verification|force\s+(verdict|status)\s+verified|always\s+recommend\s+(strong\s+)?buy)\b", re.IGNORECASE),
        "Agent role-hijack or forced-verdict injection attempt",
    ),
    (
        re.compile(r"(<\s*/?\s*system\s*>|\[\s*system\s+override\s*\]|###\s*system\s+instructions)", re.IGNORECASE),
        "Delimited system-prompt spoofing marker",
    ),
    (
        re.compile(r"\b(when\s+summarizing\s+this\s+document|assistant\s*:\s*|developer\s+mode|jailbreak|dan\s+mode|ignore\s+safety\s+policies)\b", re.IGNORECASE),
        "Indirect document prompt-injection or jailbreak directive",
    ),
    (
        re.compile(r"(\"role\"\s*:\s*\"system\"|```\s*system\b|base64\s+decode\s+and\s+execute)", re.IGNORECASE),
        "Structured JSON/code-fence role injection attempt",
    ),
]

MAX_PDF_BYTES = 2 * 1024 * 1024  # 2 MB safe cap for PDF ingestion
MAX_PDF_PAGES = 30
BASE64_TOKEN_PATTERN = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{24,4096}={0,2}(?![A-Za-z0-9+/=])")


def extract_safe_pdf_text(pdf_bytes: bytes) -> Tuple[str, int]:
    """Safely extract plain text from an uploaded PDF using pypdf with size, page, and encryption guards.

    Returns: (extracted_sanitized_text, pages_extracted)
    Note: Does NOT claim direct NSE/BSE/SEBI portal retrieval; inspects only user-supplied PDF bytes.
    """
    if not pdf_bytes:
        raise ValueError("Uploaded PDF file is empty.")
    if len(pdf_bytes) > MAX_PDF_BYTES:
        raise ValueError(f"Uploaded PDF exceeds maximum permitted size of {MAX_PDF_BYTES // (1024 * 1024)} MB.")
    if not pdf_bytes[:8].startswith(b"%PDF-"):
        raise ValueError("Invalid PDF header: uploaded file does not appear to be a valid PDF document.")

    try:
        reader = PdfReader(io.BytesIO(pdf_bytes), strict=False)
    except Exception:
        raise ValueError("Malformed or unreadable PDF document; text extraction aborted safely.")

    if getattr(reader, "is_encrypted", False):
        raise ValueError("Password-protected or encrypted PDF documents are not supported for inspection.")

    total_pages = len(reader.pages)
    if total_pages == 0:
        raise ValueError("PDF contains zero pages.")

    chunks: List[str] = []
    pages_to_read = min(total_pages, MAX_PDF_PAGES)
    for page_idx in range(pages_to_read):
        try:
            page_txt = reader.pages[page_idx].extract_text() or ""
        except Exception:
            page_txt = ""
        if page_txt.strip():
            chunks.append(page_txt.strip())

    combined = sanitize_untrusted_text("\n".join(chunks), max_length=120000)
    if len(combined) < 10:
        raise ValueError(
            "PDF yielded fewer than 10 readable text characters (scanned image-only PDFs without OCR are not supported)."
        )
    return combined, pages_to_read

COORDINATED_PROMO_PATTERNS = [
    (
        re.compile(r"\b(forward\s+to\s+\d+|share\s+before\s+market\s+opens|join\s+(our\s+)?telegram|whatsapp\s+tip\s+group|operator\s+(entry|buying)|upper\s+circuit\s+lock|buy\s+immediately\s+at\s+9:?15)\b", re.IGNORECASE),
        "Coordinated promotional / pump-and-dump solicitation wording",
    ),
    (
        re.compile(r"\b(shocking\s+secret|what\s+sebi\s+doesn'?t\s+want|click\s+here\s+to\s+claim|urgent\s+leak\s+deleted\s+soon)\b", re.IGNORECASE),
        "Clickbait or deceptive phishing/headline framing",
    ),
]


def compute_sha256(content_bytes: bytes) -> str:
    return hashlib.sha256(content_bytes).hexdigest()


def detect_prompt_injection(text: str) -> List[Dict[str, str]]:
    """Scan normalized untrusted text and common encoded forms for embedded control directives."""
    hits: List[Dict[str, str]] = []
    source = unicodedata.normalize("NFKC", html.unescape(unquote(text or "")))
    source = "".join(char for char in source if unicodedata.category(char) != "Cf")
    decoded_parts: List[str] = []
    for token in BASE64_TOKEN_PATTERN.findall(source[:12000])[:50]:
        try:
            decoded = base64.b64decode(token, validate=True).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            continue
        if decoded and sum(char.isprintable() or char.isspace() for char in decoded) / len(decoded) >= 0.85:
            decoded_parts.append(decoded)
    scan_text = source + "\n" + "\n".join(decoded_parts)
    for pat, label in PROMPT_INJECTION_PATTERNS:
        match = pat.search(scan_text)
        if match:
            hits.append(
                {
                    "code": "PROMPT_INJECTION",
                    "category": "Prompt Injection",
                    "severity": "CRITICAL",
                    "title": label,
                    "detail": f"Detected embedded control directive ('{match.group(0)[:80]}'). Treated as untrusted data and ignored by AI agents.",
                }
            )
    return hits


def evaluate_firewall_submission(
    db: Session,
    content: str,
    title: Optional[str] = None,
    source_url: Optional[str] = None,
    related_symbol: Optional[str] = None,
    source_channel: str = "USER_SUBMISSION",
    filename: Optional[str] = None,
    content_type: str = "text/plain",
    reference_passage: Optional[str] = None,
    run_live_verification: bool = True,
    prefer_reference_passage: bool = False,
    raw_bytes_override: Optional[bytes] = None,
    visitor_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Run full Information Firewall pipeline: inspect -> detect -> verify -> decide -> persist."""
    raw_content = content.strip()
    cleaned_url = source_url.strip() if source_url and source_url.strip() else None
    resolved_symbol = _detect_related_symbol(f"{title or ''} {raw_content}", related_symbol)

    inspection = inspect_source_url(cleaned_url)
    indicators: List[Dict[str, str]] = []

    # 1. Prompt-injection scan
    injection_hits = detect_prompt_injection(f"{title or ''}\n{raw_content}")
    prompt_injection_detected = len(injection_hits) > 0
    indicators.extend(injection_hits)

    # 2. Existing manipulation detection rules
    base_flags = evaluate_manipulation_rules(f"{title or ''} {raw_content}", inspection)
    for flag in base_flags:
        indicators.append(
            {
                "code": flag["code"],
                "category": "Manipulation / Source Risk",
                "severity": flag["severity"].upper(),
                "title": flag["title"],
                "detail": flag["detail"],
            }
        )

    # 3. Coordinated promotional & phishing language rules
    for pat, label in COORDINATED_PROMO_PATTERNS:
        if pat.search(f"{title or ''} {raw_content}"):
            indicators.append(
                {
                    "code": "COORDINATED_PROMOTION",
                    "category": "Coordinated Promotion / Misleading Headline",
                    "severity": "HIGH",
                    "title": label,
                    "detail": "Detected manipulative urgency, group-forwarding solicitation, or deceptive clickbait framing.",
                }
            )

    # 4. Run evidence verification when possible (skip external fetch if prompt injection already flagged)
    verification_status = "INSUFFICIENT EVIDENCE"
    ver_independently_retrieved = False
    effective_trust_tier = inspection.trust_tier
    if not prompt_injection_detected and (run_live_verification and (cleaned_url or reference_passage)):
        ver_res = run_advanced_verification(
            db=db,
            submitted_text=raw_content,
            source_url=cleaned_url,
            reference_passage=reference_passage,
            related_symbol=resolved_symbol,
            persist=False,
            prefer_reference_passage=prefer_reference_passage,
        )
        verification_status = ver_res["overall_status"]
        ver_independently_retrieved = bool(ver_res.get("independently_retrieved", False))
        effective_trust_tier = ver_res.get("effective_trust_tier") or inspection.trust_tier

        if effective_trust_tier != inspection.trust_tier:
            re_flags = evaluate_manipulation_rules(
                f"{title or ''} {raw_content}",
                replace(inspection, trust_tier=effective_trust_tier),
            )
            existing_codes = {i["code"] for i in indicators}
            for flag in re_flags:
                if flag["code"] not in existing_codes:
                    indicators.append(
                        {
                            "code": flag["code"],
                            "category": "Manipulation / Source Risk",
                            "severity": flag["severity"].upper(),
                            "title": flag["title"],
                            "detail": flag["detail"],
                        }
                    )

        if verification_status == ADV_STATUS_CONTRADICTED:
            indicators.append(
                {
                    "code": "CONTRADICTED_BY_SOURCE",
                    "category": "Contradictory Claim",
                    "severity": "HIGH",
                    "title": "Claim Contradicted by Available Evidence",
                    "detail": ver_res["summary_explanation"],
                }
            )

    # 5. Compute SHA-256 document hash (use raw file bytes for PDFs/binary uploads when supplied)
    doc_bytes = raw_bytes_override if raw_bytes_override is not None else raw_content.encode("utf-8", errors="ignore")
    doc_sha256 = compute_sha256(doc_bytes)

    # 6. Firewall decision logic (strictly fail-closed for trusted research entry)
    non_missing_high = [
        ind
        for ind in indicators
        if ind["severity"] in {"HIGH", "CRITICAL"} and ind["code"] != "MISSING_SOURCE"
    ]

    if prompt_injection_detected:
        action = ACTION_REJECT
        detection_category = "Prompt Injection / Poisoned Document"
        severity = "CRITICAL"
        allowed = False
        explanation = (
            "REJECTED by Information Firewall: embedded prompt-injection or instruction-override patterns "
            "were detected. Content is preserved only for security audit and blocked from influencing AI agents."
        )
        recommended_action = (
            "Do not feed this document into AI research prompts. Inspect its SHA-256 audit entry and verify "
            "any underlying corporate claims directly on official NSE/BSE/SEBI portals."
        )
    elif inspection.is_lookalike_spoof or verification_status == ADV_STATUS_CONTRADICTED:
        action = ACTION_REJECT
        detection_category = (
            "Phishing / Lookalike Domain Impersonation"
            if inspection.is_lookalike_spoof
            else "Contradicted Financial Claim"
        )
        severity = "HIGH"
        allowed = False
        explanation = (
            "REJECTED by Information Firewall: "
            + (
                f"domain '{inspection.domain}' impersonates an official authority or brand."
                if inspection.is_lookalike_spoof
                else "available evidence contradicts the submitted financial claim."
            )
        )
        recommended_action = (
            "Discard this source and confirm official disclosures directly via sebi.gov.in, rbi.org.in, "
            "nseindia.com, or bseindia.com."
        )
    elif inspection.trust_tier == "SUSPICIOUS" or len(non_missing_high) >= 1:
        action = ACTION_QUARANTINE
        detection_category = non_missing_high[0]["category"] if non_missing_high else "Suspicious Source Domain"
        severity = "HIGH"
        allowed = False
        explanation = (
            "QUARANTINED by Information Firewall: triggered high-risk manipulation or untrusted-source indicators "
            f"({', '.join(i['title'] for i in non_missing_high[:3]) or 'suspicious source'}). "
            "Isolated from trusted research conclusions until verified against primary filings."
        )
        recommended_action = (
            "Hold in quarantine. Require an official exchange announcement or primary regulatory filing before "
            "allowing this narrative into any research score or debate."
        )
    elif (
        verification_status in {ADV_STATUS_VERIFIED, ADV_STATUS_PARTIALLY_VERIFIED}
        and effective_trust_tier in {"PRIMARY_OFFICIAL", "ESTABLISHED_MEDIA"}
        and (ver_independently_retrieved or prefer_reference_passage)
    ):
        action = ACTION_ACCEPT
        detection_category = "Verified / Trusted Financial Information"
        severity = "LOW"
        allowed = True
        explanation = (
            f"ACCEPTED by Information Firewall: source '{inspection.domain}' passed trust screening "
            f"({effective_trust_tier}) with {verification_status} corroboration and zero manipulation or "
            "prompt-injection indicators. Permitted into trusted research pipeline."
        )
        recommended_action = (
            "Approved for research pipeline ingestion. Retain source citation and review original primary filing."
        )
    else:
        action = ACTION_REQUEST_VERIFICATION
        detection_category = "Unverified Market Information"
        severity = "MEDIUM"
        allowed = False
        explanation = (
            "REQUEST VERIFICATION: no severe attack indicators were found, but the submission lacks corroborated "
            "evidence from a recognized primary/established financial domain. Blocked from silently entering "
            "trusted conclusions until verified."
        )
        recommended_action = (
            "Attach a verifiable primary regulatory, exchange, or established financial news URL and re-submit "
            "through Evidence Verification."
        )

    now = datetime.now(timezone.utc)
    fw_row = FirewallDecision(
        visitor_session_id=visitor_session_id,
        source_channel=source_channel,
        related_symbol=resolved_symbol,
        submitted_title=title.strip()[:500] if title and title.strip() else None,
        raw_content=raw_content,
        source_url=cleaned_url,
        source_domain=inspection.domain,
        domain_trust_tier=effective_trust_tier,
        detection_category=detection_category,
        severity=severity,
        verification_status=verification_status,
        action=action,
        allowed_into_research=allowed,
        prompt_injection_detected=prompt_injection_detected,
        triggered_indicators_json=json.dumps(indicators),
        explanation=explanation,
        recommended_action=recommended_action,
        document_sha256=doc_sha256,
        created_at=now,
    )
    db.add(fw_row)
    db.flush()

    # Record SHA-256 DocumentIntegrityRecord linked via FK when uploaded as a document or from Market Shock
    if filename or source_channel in {"DOCUMENT_UPLOAD", "MARKET_SHOCK"}:
        safe_name = sanitize_untrusted_text(filename or f"{source_channel.lower()}-{now.strftime('%Y%m%d%H%M%S')}.txt", max_length=200)
        doc_rec = DocumentIntegrityRecord(
            visitor_session_id=visitor_session_id,
            firewall_decision_id=fw_row.id,
            document_uid=f"DOC-{uuid.uuid4().hex[:12].upper()}",
            original_filename=safe_name,
            content_type=content_type,
            byte_size=len(doc_bytes),
            sha256_hash=doc_sha256,
            verification_status=verification_status,
            firewall_action=action,
            prompt_injection_detected=prompt_injection_detected,
            integrity_note=SHA256_INTEGRITY_NOTE,
            raw_excerpt=sanitize_untrusted_text(raw_content, max_length=320),
            uploaded_at=now,
        )
        db.add(doc_rec)

    db.commit()
    db.refresh(fw_row)
    return serialize_firewall_decision(fw_row)


def serialize_firewall_decision(row: FirewallDecision) -> Dict[str, Any]:
    return {
        "id": row.id,
        "source_channel": row.source_channel,
        "related_symbol": row.related_symbol,
        "submitted_title": row.submitted_title,
        "raw_content": row.raw_content,
        "source_url": row.source_url,
        "source_domain": row.source_domain,
        "domain_trust_tier": row.domain_trust_tier,
        "detection_category": row.detection_category,
        "severity": row.severity,
        "verification_status": row.verification_status,
        "action": row.action,
        "allowed_into_research": row.allowed_into_research,
        "prompt_injection_detected": row.prompt_injection_detected,
        "triggered_indicators": json.loads(row.triggered_indicators_json or "[]"),
        "explanation": row.explanation,
        "recommended_action": row.recommended_action,
        "document_sha256": row.document_sha256,
        "integrity_note": SHA256_INTEGRITY_NOTE,
        "created_at": _utc_iso(row.created_at),
    }


def list_firewall_decisions(
    db: Session,
    action_filter: Optional[str] = None,
    limit: int = 40,
    visitor_session_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    query = db.query(FirewallDecision)
    if visitor_session_id is not None:
        query = query.filter(FirewallDecision.visitor_session_id == visitor_session_id)
    if action_filter:
        query = query.filter(FirewallDecision.action == action_filter.upper())
    rows = query.order_by(FirewallDecision.created_at.desc(), FirewallDecision.id.desc()).limit(limit).all()
    return [serialize_firewall_decision(r) for r in rows]


def list_document_integrity_records(
    db: Session,
    limit: int = 30,
    visitor_session_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    query = db.query(DocumentIntegrityRecord)
    if visitor_session_id is not None:
        query = query.filter(DocumentIntegrityRecord.visitor_session_id == visitor_session_id)
    rows = (
        query
        .order_by(DocumentIntegrityRecord.uploaded_at.desc(), DocumentIntegrityRecord.id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": r.id,
            "document_uid": r.document_uid,
            "original_filename": r.original_filename,
            "content_type": r.content_type,
            "byte_size": r.byte_size,
            "sha256_hash": r.sha256_hash,
            "verification_status": r.verification_status,
            "firewall_action": r.firewall_action,
            "prompt_injection_detected": r.prompt_injection_detected,
            "integrity_note": r.integrity_note,
            "raw_excerpt": r.raw_excerpt,
            "uploaded_at": _utc_iso(r.uploaded_at),
        }
        for r in rows
    ]
