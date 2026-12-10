"""Advanced Passage-Level Evidence Verification Engine (Feature 3).

Upgrades Phase 1 verification with:
1. Automated factual claim extraction (financial, numerical, company announcement, date/event, performance, market).
2. Passage-level chunking and TF-IDF cosine similarity + lexical/numeric consistency matching.
3. Explicit 5-class verification classification:
   - VERIFIED
   - PARTIALLY VERIFIED
   - CONTRADICTED
   - INSUFFICIENT EVIDENCE
   - NEEDS HUMAN REVIEW
4. Transparent Evidence Quality rubric (0–100 across documented criteria).
5. Passage-level evidence persistence so users inspect exact supporting or contradicting passages.

Honesty guarantee:
Explicitly labels the text matcher as 'TF-IDF Cosine Similarity + Lexical/Numeric Matching (Non-Neural)'
and NEVER claims neural semantic NLI occurred.
"""

from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
import json
import math
import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.firewall import VerificationSession
from app.services.evidence_verifier import (
    CONTRADICTION_CUES,
    STOPWORDS,
    _detect_related_symbol,
    _extract_numeric_tokens,
    _extract_tokens,
    _fetch_external_source,
    _text_mentions_target_entity,
    clear_last_fetch_final_url,
    get_last_fetch_final_url,
)
from app.services.manipulation_detector import evaluate_manipulation_rules
from app.utils.security import inspect_source_url, sanitize_untrusted_text
from app.utils.datetime_utils import utc_iso as _utc_iso

ADV_STATUS_VERIFIED = "VERIFIED"
ADV_STATUS_PARTIALLY_VERIFIED = "PARTIALLY VERIFIED"
ADV_STATUS_CONTRADICTED = "CONTRADICTED"
ADV_STATUS_INSUFFICIENT = "INSUFFICIENT EVIDENCE"
ADV_STATUS_HUMAN_REVIEW = "NEEDS HUMAN REVIEW"

MATCHING_METHOD_LABEL = (
    "TF-IDF Word + Character 3-Gram Cosine + Lexical/Numeric Matching "
    "(Non-Neural Deterministic Fallback; similarity alone is not factual proof)"
)

POSITIVE_DIRECTION_TERMS = {"rose", "risen", "grew", "growth", "jumped", "surged", "increased", "higher", "profit", "beat", "approved", "announced"}
NEGATIVE_DIRECTION_TERMS = {"fell", "fallen", "declined", "dropped", "slumped", "decreased", "lower", "loss", "missed", "denied", "rejected", "halted", "frozen", "cancelled"}

CLAIM_TYPE_RULES: List[Tuple[str, re.Pattern]] = [
    ("FINANCIAL_CLAIM", re.compile(r"\b(revenue|profit|ebitda|margin|earnings|dividend|bonus|eps|quarter|q[1-4]|crore|billion|million|rupee|inr|rs\.?)\b", re.IGNORECASE)),
    ("COMPANY_ANNOUNCEMENT", re.compile(r"\b(announced|disclosed|filing|board|approved|merger|acquisition|deal|partnership|guidance|dividend|split)\b", re.IGNORECASE)),
    ("NUMERICAL_CLAIM", re.compile(r"\b\d+(?:\.\d+)?%?\b")),
    ("DATE_EVENT", re.compile(r"\b(january|february|march|april|may|june|july|august|september|october|november|december|fy\d{2,4}|q[1-4]|20\d{2}|today|tomorrow|week|month)\b", re.IGNORECASE)),
    ("PERFORMANCE_CLAIM", re.compile(r"\b(outperform|underperform|rally|surge|drop|fall|gain|return|target|double|triple|high|low)\b", re.IGNORECASE)),
    ("MARKET_CLAIM", re.compile(r"\b(nifty|nse|bse|sebi|rbi|repo rate|index|sector|banking|energy|it services|market)\b", re.IGNORECASE)),
]

DATE_EXTRACT_REGEX = re.compile(
    r"\b(\d{4}-\d{2}-\d{2}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+20\d{2})\b",
    re.IGNORECASE,
)


def extract_factual_claims(text: str, max_claims: int = 8) -> List[Dict[str, Any]]:
    """Split submitted text into unique discrete factual claims and tag claim categories & figures."""
    cleaned = sanitize_untrusted_text(text, max_length=6000)
    raw_sentences = re.split(r"(?<=[.!?])\s+|\n+", cleaned)
    claims: List[Dict[str, Any]] = []
    seen_norm = set()

    for sent in raw_sentences:
        s = sent.strip()
        if len(s) < 15:
            continue
        norm_s = re.sub(r"\s+", " ", s.lower())
        if norm_s in seen_norm:
            continue
        seen_norm.add(norm_s)

        matched_types = [label for label, pat in CLAIM_TYPE_RULES if pat.search(s)]
        if not matched_types and len(raw_sentences) > 1:
            continue
        if not matched_types:
            matched_types = ["GENERAL_STATEMENT"]
        claims.append(
            {
                "claim_index": len(claims) + 1,
                "claim_text": s,
                "claim_types": matched_types,
                "numbers": _extract_numeric_tokens(s),
            }
        )
        if len(claims) >= max_claims:
            break

    if not claims and cleaned:
        claims.append(
            {
                "claim_index": 1,
                "claim_text": cleaned[:500],
                "claim_types": ["GENERAL_STATEMENT"],
                "numbers": _extract_numeric_tokens(cleaned[:500]),
            }
        )
    return claims


def chunk_into_passages(source_text: str, target_chars: int = 340, max_passages: int = 45) -> List[str]:
    """Segment retrieved source text into readable sentence-aligned passages for citation matching."""
    cleaned = sanitize_untrusted_text(source_text, max_length=15000)
    if not cleaned:
        return []
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if len(s.strip()) >= 15]
    if not sentences:
        return [cleaned[:400]]

    passages: List[str] = []
    buf: List[str] = []
    buf_len = 0

    for sent in sentences:
        if buf and (buf_len + len(sent) > target_chars):
            passages.append(" ".join(buf))
            buf = [sent]
            buf_len = len(sent)
            if len(passages) >= max_passages:
                break
        else:
            buf.append(sent)
            buf_len += len(sent) + 1

    if buf and len(passages) < max_passages:
        passages.append(" ".join(buf))

    return passages


def _tokenize_for_tfidf(text: str) -> List[str]:
    words = re.findall(r"[a-zA-Z0-9%]{2,}", (text or "").lower())
    filtered = [w for w in words if w not in STOPWORDS]
    # Add character 3-grams for morphological/inflection robustness (non-neural)
    ngrams: List[str] = []
    for w in filtered:
        if len(w) >= 5 and w.isalpha():
            for i in range(len(w) - 2):
                ngrams.append(f"~{w[i:i+3]}")
    return filtered + ngrams


def _normalize_numeric_str(text: str) -> str:
    """Normalize comma-formatted numbers (e.g. '10,000' -> '10000') for numeric matching."""
    return re.sub(r"(?<=\d),(?=\d)", "", (text or "").lower())


def compute_tfidf_cosine(query_text: str, candidate_passages: List[str]) -> List[float]:
    """Compute pure-Python TF-IDF cosine similarity between a claim and source passages."""
    if not candidate_passages:
        return []

    docs_tokens = [_tokenize_for_tfidf(p) for p in candidate_passages]
    q_tokens = _tokenize_for_tfidf(query_text)
    if not q_tokens:
        return [0.0 for _ in candidate_passages]

    all_docs = docs_tokens + [q_tokens]
    n_docs = len(all_docs)
    df: Counter = Counter()
    for tokens in all_docs:
        for tok in set(tokens):
            df[tok] += 1

    idf = {tok: math.log((1.0 + n_docs) / (1.0 + count)) + 1.0 for tok, count in df.items()}

    def _vec(tokens: List[str]) -> Dict[str, float]:
        tf = Counter(tokens)
        total = float(len(tokens)) or 1.0
        return {tok: (cnt / total) * idf.get(tok, 1.0) for tok, cnt in tf.items()}

    q_vec = _vec(q_tokens)
    q_norm = math.sqrt(sum(v * v for v in q_vec.values()))
    if q_norm == 0.0:
        return [0.0 for _ in candidate_passages]

    scores: List[float] = []
    for tokens in docs_tokens:
        d_vec = _vec(tokens)
        d_norm = math.sqrt(sum(v * v for v in d_vec.values()))
        if d_norm == 0.0:
            scores.append(0.0)
            continue
        dot = sum(q_val * d_vec.get(tok, 0.0) for tok, q_val in q_vec.items())
        scores.append(round(dot / (q_norm * d_norm), 4))
    return scores


def _detect_directional_contradiction(claim_text: str, passage_text: str) -> Optional[str]:
    """Check explicit denial cues or clear directional polarity clashes between claim and passage."""
    p_lower = passage_text.lower()
    for cue in CONTRADICTION_CUES:
        if cue in p_lower:
            return f"Matched passage contains explicit refutation cue ('{cue}')."

    c_words = set(re.findall(r"[a-zA-Z]{3,}", claim_text.lower()))
    p_words = set(re.findall(r"[a-zA-Z]{3,}", p_lower))
    c_pos = bool(c_words & POSITIVE_DIRECTION_TERMS)
    c_neg = bool(c_words & NEGATIVE_DIRECTION_TERMS)
    p_pos = bool(p_words & POSITIVE_DIRECTION_TERMS)
    p_neg = bool(p_words & NEGATIVE_DIRECTION_TERMS)

    if c_pos and not c_neg and p_neg and not p_pos:
        return "Claim asserts positive direction/event while matched source passage reports negative/opposite outcome."
    if c_neg and not c_pos and p_pos and not p_neg:
        return "Claim asserts negative direction/event while matched source passage reports positive/opposite outcome."

    # Negation phrase inside passage contradicting affirmative claim
    if re.search(r"\b(no such|never issued|did not announce|not true|incorrect to state|explicitly refuted)\b", p_lower):
        return "Matched source passage contains explicit negation contradicting the claim."
    return None


def _score_evidence_quality(
    trust_tier: str,
    best_similarity: float,
    corroborated_count: int,
    contradicted_count: int,
    pub_date: Optional[str],
    has_source_text: bool,
    independently_retrieved: bool = True,
    url_fetch_failed: bool = False,
) -> Dict[str, Any]:
    """Transparent 0–100 evidence quality rubric with explicit factor weights.

    Unretrieved external URLs and user-pasted reference passages must never be scored
    as independently verified official or established-media evidence.
    """
    if not independently_retrieved:
        source_reliability = 0.0
        source_type = 0.0
        passage_match = 0.0 if url_fetch_failed else (round(min(15.0, best_similarity * 25.0), 1) if has_source_text else 0.0)
        corroboration_pts = 0.0
        recency_pts = 0.0
        contradiction_pts = 0.0 if (contradicted_count > 0 or not has_source_text or url_fetch_failed) else 5.0
    else:
        # 1. Source Reliability (0–30)
        reliability_map = {
            "PRIMARY_OFFICIAL": 30.0,
            "ESTABLISHED_MEDIA": 23.0,
            "REFERENCE_PASSAGE": 5.0,
            "UNVERIFIED_GENERAL": 10.0,
            "SUSPICIOUS": 0.0,
            "MISSING": 0.0,
            "INVALID": 0.0,
            "UNREACHABLE_SOURCE": 0.0,
        }
        source_reliability = reliability_map.get(trust_tier, 5.0)

        # 2. Source Type (0–15)
        source_type = 15.0 if trust_tier == "PRIMARY_OFFICIAL" else (11.0 if trust_tier == "ESTABLISHED_MEDIA" else (6.0 if has_source_text else 0.0))

        # 3. Passage Matching / Relevance (0–25)
        passage_match = round(min(25.0, best_similarity * 45.0), 1) if has_source_text else 0.0

        # 4. Corroboration Breadth (0–15)
        corroboration_pts = round(min(15.0, corroborated_count * 7.5), 1)

        # 5. Recency / Date Availability (0–10)
        recency_pts = 10.0 if pub_date else (4.0 if has_source_text else 0.0)

        # 6. Absence of Contradiction (0–5)
        contradiction_pts = 0.0 if contradicted_count > 0 else (5.0 if has_source_text else 0.0)

    total = round(
        source_reliability + source_type + passage_match + corroboration_pts + recency_pts + contradiction_pts,
        1,
    )
    if total >= 75:
        grade = "High"
    elif total >= 50:
        grade = "Moderate"
    elif total >= 25:
        grade = "Low"
    else:
        grade = "Very Low"

    return {
        "total_score": total,
        "max_score": 100.0,
        "grade": grade,
        "rubric_factors": {
            "source_reliability_30": source_reliability,
            "source_type_15": source_type,
            "passage_matching_25": passage_match,
            "corroboration_breadth_15": corroboration_pts,
            "date_recency_10": recency_pts,
            "no_contradiction_5": contradiction_pts,
        },
        "methodology_note": (
            "Transparent additive rubric (max 100): Source Reliability (30) + Source Type (15) + "
            "TF-IDF Passage Match (25) + Corroboration Breadth (15) + Date Availability (10) + Non-Contradiction (5)."
        ),
    }


def run_advanced_verification(
    db: Session,
    submitted_text: str,
    source_url: Optional[str] = None,
    reference_passage: Optional[str] = None,
    related_symbol: Optional[str] = None,
    persist: bool = True,
    prefer_reference_passage: bool = False,
    visitor_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Run claim extraction, passage-level matching, 5-class classification, and quality scoring."""
    cleaned_text = submitted_text.strip()
    cleaned_url = source_url.strip() if source_url and source_url.strip() else None
    resolved_symbol = _detect_related_symbol(cleaned_text, related_symbol)

    inspection = inspect_source_url(cleaned_url)
    effective_inspection = inspection
    manip_flags = evaluate_manipulation_rules(cleaned_text, effective_inspection)
    high_manip = [f for f in manip_flags if f["severity"] == "high"]

    extracted = extract_factual_claims(cleaned_text)

    source_title: Optional[str] = None
    source_body: Optional[str] = None
    fetch_error: Optional[str] = None
    publisher = (effective_inspection.domain or "No source URL supplied")[:250]
    trust_tier = effective_inspection.trust_tier

    used_reference_passage = False
    independently_retrieved = False
    url_fetch_failed = False
    is_predefined_demo = False

    if prefer_reference_passage and reference_passage and reference_passage.strip():
        # Reserved strictly for internal curated offline demo presets (never exposed via API requests)
        source_body = sanitize_untrusted_text(reference_passage, max_length=8000)
        source_title = f"Predefined Demo Reference Excerpt ({publisher})"[:500]
        used_reference_passage = True
        is_predefined_demo = True
        independently_retrieved = True
    elif cleaned_url and inspection.is_valid and inspection.is_safe_to_fetch:
        clear_last_fetch_final_url()
        ok, title, body, err = _fetch_external_source(inspection.normalized_url)
        if ok and body:
            final_url = get_last_fetch_final_url()
            if final_url and final_url != inspection.normalized_url:
                effective_inspection = inspect_source_url(final_url)
                manip_flags = evaluate_manipulation_rules(cleaned_text, effective_inspection)
                high_manip = [f for f in manip_flags if f["severity"] == "high"]
            source_title = title[:500] if title else None
            source_body = body
            independently_retrieved = True
            publisher = (effective_inspection.domain or publisher)[:250]
            trust_tier = effective_inspection.trust_tier
        else:
            fetch_error = err or "Unable to retrieve readable content from source URL."
            url_fetch_failed = True
    elif cleaned_url and not inspection.is_safe_to_fetch:
        fetch_error = inspection.rejection_reason
        url_fetch_failed = True
    elif cleaned_url:
        fetch_error = inspection.rejection_reason or "Invalid URL format."
        url_fetch_failed = True

    # Optional user-supplied comparison passage (must NEVER inherit external URL official trust tier!)
    if not source_body and reference_passage and reference_passage.strip():
        source_body = sanitize_untrusted_text(reference_passage, max_length=8000)
        used_reference_passage = True
        independently_retrieved = False
        if effective_inspection.trust_tier not in {"SUSPICIOUS", "INVALID"} and not effective_inspection.is_lookalike_spoof:
            trust_tier = "REFERENCE_PASSAGE"
        if cleaned_url:
            publisher = f"User-Supplied Passage (Source '{effective_inspection.domain or 'URL'}' Unreachable)"[:250]
            source_title = f"User-Supplied Excerpt — External URL Not Retrieved ({fetch_error or 'Unreachable'})"[:500]
        else:
            publisher = "User-Supplied Reference Passage (Unverified Source)"
            source_title = "User-Supplied Reference Excerpt (No Primary URL)"
    elif not source_body and url_fetch_failed:
        independently_retrieved = False
        if effective_inspection.trust_tier not in {"SUSPICIOUS", "INVALID"} and not effective_inspection.is_lookalike_spoof:
            trust_tier = "UNREACHABLE_SOURCE"
        publisher = f"Unreachable Source ({effective_inspection.domain or 'Invalid URL'})"[:250]

    if not independently_retrieved:
        manip_flags = evaluate_manipulation_rules(cleaned_text, replace(effective_inspection, trust_tier=trust_tier))
        high_manip = [f for f in manip_flags if f["severity"] == "high"]

    pub_date: Optional[str] = None
    if source_body and independently_retrieved:
        date_match = DATE_EXTRACT_REGEX.search(source_body[:2500])
        if date_match:
            pub_date = date_match.group(1)

    passages = chunk_into_passages(source_body) if source_body else []
    now = datetime.now(timezone.utc)
    now_iso = _utc_iso(now)

    evaluated_claims: List[Dict[str, Any]] = []
    cited_passages: List[Dict[str, Any]] = []
    best_sim_overall = 0.0
    corroborated_count = 0
    contradicted_count = 0

    for claim in extracted:
        c_text = claim["claim_text"]
        c_nums = claim["numbers"]

        if not passages:
            reason = (
                f"Source could not be retrieved ({fetch_error})."
                if fetch_error
                else "No accessible source URL or comparison passage was supplied to evaluate this claim."
            )
            evaluated_claims.append(
                {
                    **claim,
                    "verification_status": ADV_STATUS_INSUFFICIENT,
                    "similarity_score": 0.0,
                    "matched_passage": None,
                    "explanation": reason,
                }
            )
            continue

        sims = compute_tfidf_cosine(c_text, passages)
        best_idx = max(range(len(sims)), key=lambda i: sims[i])
        best_sim = sims[best_idx]
        best_passage = passages[best_idx]
        best_sim_overall = max(best_sim_overall, best_sim)

        c_tokens = _extract_tokens(c_text)
        p_lower = best_passage.lower()
        p_norm_nums = _normalize_numeric_str(best_passage)
        overlap = (sum(1 for t in c_tokens if t in p_lower) / len(c_tokens)) if c_tokens else 0.0
        num_matched = [n for n in c_nums if _normalize_numeric_str(n) in p_norm_nums]
        num_ratio = (len(num_matched) / len(c_nums)) if c_nums else 1.0

        contradiction_reason = _detect_directional_contradiction(c_text, best_passage)
        entity_ok = _text_mentions_target_entity(c_text, f"{source_title or ''} {best_passage} {source_body or ''}", resolved_symbol)

        if contradiction_reason:
            c_status = ADV_STATUS_CONTRADICTED
            contradicted_count += 1
            c_expl = f"{contradiction_reason} (TF-IDF similarity {best_sim:.2f}, lexical overlap {int(overlap * 100)}%)."
        elif used_reference_passage and not is_predefined_demo:
            if c_nums and num_ratio == 0.0 and overlap >= 0.35:
                c_status = ADV_STATUS_CONTRADICTED
                contradicted_count += 1
                c_expl = (
                    f"Matched user-supplied passage discusses the topic (overlap {int(overlap * 100)}%) but none of the "
                    f"claim's specific figures ({', '.join(c_nums)}) appear in the passage."
                )
            elif trust_tier in {"SUSPICIOUS", "INVALID"} or effective_inspection.is_lookalike_spoof:
                c_status = ADV_STATUS_INSUFFICIENT
                c_expl = (
                    f"Source URL '{effective_inspection.domain or 'invalid'}' failed security/trust screening ({trust_tier}). "
                    "User-supplied reference text cannot verify claims attached to suspicious or invalid domains."
                )
            elif url_fetch_failed:
                c_status = ADV_STATUS_INSUFFICIENT
                c_expl = (
                    f"Source URL retrieval failed ({fetch_error or 'unreachable'}). User-supplied reference passages are never "
                    "treated as independently verified official evidence when the cited URL cannot be retrieved."
                )
            else:
                c_status = ADV_STATUS_HUMAN_REVIEW
                c_expl = (
                    f"Text aligns with user-supplied reference passage (TF-IDF {best_sim:.2f}), but no primary public URL "
                    "was independently retrieved — marked NEEDS HUMAN REVIEW."
                )
        elif trust_tier in {"SUSPICIOUS", "INVALID"} or effective_inspection.is_lookalike_spoof:
            c_status = ADV_STATUS_HUMAN_REVIEW if best_sim >= 0.25 else ADV_STATUS_INSUFFICIENT
            c_expl = (
                f"Source domain '{publisher}' failed trust screening ({trust_tier}). "
                "Claims backed only by suspicious/lookalike domains cannot be marked verified."
            )
        elif not entity_ok:
            c_status = ADV_STATUS_INSUFFICIENT
            c_expl = (
                f"Retrieved document from '{publisher}' does not mention the target company named in this claim "
                "(unrelated source content)."
            )
        elif (
            independently_retrieved
            and trust_tier in {"PRIMARY_OFFICIAL", "ESTABLISHED_MEDIA"}
            and not high_manip
            and best_sim >= 0.25
            and overlap >= 0.45
            and num_ratio >= 0.5
        ):
            c_status = ADV_STATUS_VERIFIED
            corroborated_count += 1
            c_expl = (
                f"Corroborated by matched passage from {trust_tier.replace('_', ' ').lower()} source '{publisher}' "
                f"(TF-IDF similarity {best_sim:.2f}, overlap {int(overlap * 100)}%, numeric match {int(num_ratio * 100)}%)."
            )
        elif independently_retrieved and (best_sim >= 0.18 and overlap >= 0.30) and trust_tier in {"PRIMARY_OFFICIAL", "ESTABLISHED_MEDIA"}:
            if c_nums and num_ratio == 0.0 and overlap >= 0.35:
                c_status = ADV_STATUS_CONTRADICTED
                contradicted_count += 1
                c_expl = (
                    f"Matched passage discusses the topic (overlap {int(overlap * 100)}%) but none of the claim's "
                    f"specific figures ({', '.join(c_nums)}) appear in the passage."
                )
            else:
                c_status = ADV_STATUS_PARTIALLY_VERIFIED
                corroborated_count += 1
                c_expl = (
                    f"Partial passage alignment from '{publisher}' (TF-IDF {best_sim:.2f}, overlap {int(overlap * 100)}%, "
                    f"numeric match {int(num_ratio * 100)}%). Review full document for complete confirmation."
                )
        elif best_sim >= 0.22 and overlap >= 0.35:
            c_status = ADV_STATUS_HUMAN_REVIEW
            c_expl = (
                f"Passage matched on unclassified domain '{publisher}' (TF-IDF {best_sim:.2f}); "
                "requires manual confirmation against NSE/BSE/SEBI primary filings."
            )
        else:
            c_status = ADV_STATUS_INSUFFICIENT
            c_expl = (
                f"Retrieved text from '{publisher}' showed insufficient lexical/topic alignment to this claim "
                f"(TF-IDF {best_sim:.2f}, overlap {int(overlap * 100)}%)."
            )

        evaluated_claims.append(
            {
                **claim,
                "verification_status": c_status,
                "similarity_score": best_sim,
                "matched_passage": best_passage,
                "explanation": c_expl,
            }
        )

        cited_passages.append(
            {
                "source_title": source_title or ("Supplied Reference Passage" if used_reference_passage else publisher),
                "source_url": cleaned_url,
                "publisher": publisher,
                "publication_date": pub_date,
                "relevant_passage": best_passage,
                "matched_claim": c_text,
                "similarity_score": best_sim,
                "verification_result": c_status,
                "verification_explanation": c_expl,
                "timestamp": now_iso,
            }
        )

    # Determine overall session classification
    statuses = [c["verification_status"] for c in evaluated_claims]
    if ADV_STATUS_CONTRADICTED in statuses:
        overall_status = ADV_STATUS_CONTRADICTED
    elif statuses and all(s == ADV_STATUS_VERIFIED for s in statuses):
        overall_status = ADV_STATUS_VERIFIED
    elif ADV_STATUS_VERIFIED in statuses or ADV_STATUS_PARTIALLY_VERIFIED in statuses:
        overall_status = ADV_STATUS_PARTIALLY_VERIFIED
    elif ADV_STATUS_HUMAN_REVIEW in statuses:
        overall_status = ADV_STATUS_HUMAN_REVIEW
    else:
        overall_status = ADV_STATUS_INSUFFICIENT

    quality = _score_evidence_quality(
        trust_tier=trust_tier,
        best_similarity=best_sim_overall,
        corroborated_count=corroborated_count,
        contradicted_count=contradicted_count,
        pub_date=pub_date,
        has_source_text=bool(passages),
        independently_retrieved=independently_retrieved,
        url_fetch_failed=url_fetch_failed,
    )

    summary_explanation = (
        f"Extracted {len(evaluated_claims)} factual claim(s) and evaluated against "
        f"{len(passages)} source passage(s) using {MATCHING_METHOD_LABEL}. "
        f"Overall classification: {overall_status} (Evidence Quality {quality['total_score']}/100 — {quality['grade']})."
    )
    if fetch_error:
        summary_explanation += f" Source retrieval note: {fetch_error}"

    if persist:
        row = VerificationSession(
            visitor_session_id=visitor_session_id,
            submitted_text=cleaned_text,
            source_url=cleaned_url,
            source_title=source_title,
            publisher=publisher,
            publication_date=pub_date,
            related_symbol=resolved_symbol,
            overall_status=overall_status,
            evidence_quality_score=quality["total_score"],
            evidence_quality_breakdown_json=json.dumps(quality),
            matching_method=MATCHING_METHOD_LABEL,
            extracted_claims_json=json.dumps(evaluated_claims),
            passages_json=json.dumps(cited_passages),
            summary_explanation=summary_explanation,
            created_at=now,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        serialized = serialize_verification_session(row)
        serialized["independently_retrieved"] = independently_retrieved
        serialized["url_fetch_failed"] = url_fetch_failed
        serialized["effective_trust_tier"] = trust_tier
        return serialized

    return {
        "id": 0,
        "submitted_text": cleaned_text,
        "source_url": cleaned_url,
        "source_title": source_title,
        "publisher": publisher,
        "publication_date": pub_date,
        "related_symbol": resolved_symbol,
        "overall_status": overall_status,
        "evidence_quality": quality,
        "matching_method": MATCHING_METHOD_LABEL,
        "extracted_claims": evaluated_claims,
        "passages": cited_passages,
        "summary_explanation": summary_explanation,
        "created_at": now_iso,
        "independently_retrieved": independently_retrieved,
        "url_fetch_failed": url_fetch_failed,
        "effective_trust_tier": trust_tier,
    }


def serialize_verification_session(row: VerificationSession) -> Dict[str, Any]:
    return {
        "id": row.id,
        "submitted_text": row.submitted_text,
        "source_url": row.source_url,
        "source_title": row.source_title,
        "publisher": row.publisher,
        "publication_date": row.publication_date,
        "related_symbol": row.related_symbol,
        "overall_status": row.overall_status,
        "evidence_quality": json.loads(row.evidence_quality_breakdown_json or "{}"),
        "matching_method": row.matching_method,
        "extracted_claims": json.loads(row.extracted_claims_json or "[]"),
        "passages": json.loads(row.passages_json or "[]"),
        "summary_explanation": row.summary_explanation,
        "created_at": _utc_iso(row.created_at),
    }


def list_verification_sessions(
    db: Session,
    limit: int = 30,
    visitor_session_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    query = db.query(VerificationSession)
    if visitor_session_id is not None:
        query = query.filter(VerificationSession.visitor_session_id == visitor_session_id)
    rows = (
        query
        .order_by(VerificationSession.created_at.desc(), VerificationSession.id.desc())
        .limit(limit)
        .all()
    )
    return [serialize_verification_session(r) for r in rows]
