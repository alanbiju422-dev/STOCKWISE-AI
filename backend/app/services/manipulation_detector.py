"""Basic Manipulation Detection Engine and Curated Demonstration Cases (Module 5).

Implements transparent, deterministic rule-based screening checks:
- Missing source URL
- Suspicious or untrusted source domain
- Lookalike / spoofed official domain
- Unsupported official authority attribution (SEBI, RBI, NSE, BSE, etc.)
- Strong or guaranteed financial claims without primary evidence
- Claim-vs-fetched-evidence mismatch (applied when content is retrieved)

Important scope note:
This is an initial Phase 1 rule-based demonstration, not a complete deepfake detector,
disinformation classifier, or enterprise cybersecurity gateway.
"""

import re
from typing import Any, Dict, List, Optional

from app.utils.constants import (
    AUTHORITY_KEYWORDS,
    STATUS_NEEDS_VERIFICATION,
    STATUS_UNSUPPORTED,
)
from app.utils.security import URLInspectionResult, inspect_source_url

EXTREME_FINANCIAL_PATTERNS = [
    (
        re.compile(r"\b(100%\s*guaranteed|guaranteed\s+(profit|return|returns|multibagger|doubl\w*)|risk[- ]?free)\b", re.IGNORECASE),
        "Guaranteed or risk-free equity return claim",
    ),
    (
        re.compile(r"\b(insider\s+(tip|leak|accumulation|confirmation)|secretly\s+posted|leaked\s+earnings|sure[- ]?shot)\b", re.IGNORECASE),
        "Alleged insider leak or confidential tip framing",
    ),
    (
        re.compile(r"\b(double\s+in\s+\d+\s*(day|days|week|weeks)|triple\s+in|multibagger\s+tomorrow|upper\s+circuit\s+guaranteed)\b", re.IGNORECASE),
        "Extreme short-term price multiplication promise",
    ),
    (
        re.compile(r"\b([2-9]\d{2,}|1\d{3,})%\s*(profit|net\s+profit|jump|surge|return|rally|upside)\b", re.IGNORECASE),
        "Extraordinary triple-digit percentage gain claim requiring primary filing verification",
    ),
    (
        re.compile(r"\b(emergency\s+circular|trading\s+frozen|immediately\s+halted|secret\s+penalty|act\s+now\s+before\s+market\s+opens)\b", re.IGNORECASE),
        "High-urgency alarmist or panic-inducing market phrasing",
    ),
]


def _host_matches_any(domain: Optional[str], allowed_domains: List[str]) -> bool:
    if not domain:
        return False
    host = domain.lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in allowed_domains)


def evaluate_manipulation_rules(
    claim_text: str,
    url_inspection: URLInspectionResult,
    mismatch_detail: Optional[str] = None,
) -> List[Dict[str, str]]:
    """Run deterministic Phase 1 rule checks against a submitted claim and its source inspection."""
    flags: List[Dict[str, str]] = []
    text = claim_text or ""

    # Rule 1: Missing or invalid source
    if url_inspection.trust_tier == "MISSING":
        flags.append(
            {
                "code": "MISSING_SOURCE",
                "severity": "high",
                "title": "Missing Source URL",
                "detail": "No supporting source link was supplied. Financial claims without verifiable primary or reputable citations cannot be marked verified.",
            }
        )
    elif url_inspection.trust_tier == "INVALID":
        flags.append(
            {
                "code": "INVALID_SOURCE",
                "severity": "high",
                "title": "Invalid or Blocked Source URL",
                "detail": url_inspection.rejection_reason or "The submitted source URL is malformed or unsafe to access.",
            }
        )

    # Rule 2: Lookalike official domain spoofing
    if url_inspection.is_lookalike_spoof:
        flags.append(
            {
                "code": "LOOKALIKE_OFFICIAL_DOMAIN",
                "severity": "high",
                "title": "Official-Looking Non-Official Domain",
                "detail": (
                    f"The domain '{url_inspection.domain}' includes an official regulator or brand token "
                    "but does not belong to the genuine official domain. Never trust a URL solely because its name looks official."
                ),
            }
        )

    # Rule 3: Suspicious / untrusted domain
    if url_inspection.trust_tier == "SUSPICIOUS":
        flags.append(
            {
                "code": "SUSPICIOUS_DOMAIN",
                "severity": "high",
                "title": "Suspicious or Untrusted Source Domain",
                "detail": (
                    f"The domain '{url_inspection.domain}' matches untrusted TLD or speculative stock-tip/blog patterns "
                    "not recognized as an established regulatory or financial publisher."
                ),
            }
        )

    # Rule 4: Unsupported official authority attribution
    detected_authorities: List[str] = []
    for authority, official_domains in AUTHORITY_KEYWORDS.items():
        if re.search(rf"\b{re.escape(authority)}\b", text, re.IGNORECASE):
            if not _host_matches_any(url_inspection.domain, official_domains):
                detected_authorities.append(f"{authority} (expected {', '.join(official_domains)})")

    if detected_authorities:
        flags.append(
            {
                "code": "UNSUPPORTED_AUTHORITY_ATTRIBUTION",
                "severity": "high",
                "title": "Unsupported Official Authority Attribution",
                "detail": (
                    "The claim attributes an announcement, directive, or action to an official authority "
                    f"[{'; '.join(detected_authorities)}] without linking to that authority's official primary domain."
                ),
            }
        )

    # Rule 5: Strong / guaranteed / sensational financial claims without primary evidence
    matched_sensational: List[str] = []
    for pattern, reason in EXTREME_FINANCIAL_PATTERNS:
        if pattern.search(text):
            matched_sensational.append(reason)

    if matched_sensational and url_inspection.trust_tier != "PRIMARY_OFFICIAL":
        flags.append(
            {
                "code": "STRONG_CLAIM_WITHOUT_EVIDENCE",
                "severity": "medium" if len(matched_sensational) == 1 else "high",
                "title": "Extraordinary Financial Claim Without Primary Filing",
                "detail": "Detected high-risk claim phrasing: " + "; ".join(matched_sensational) + ".",
            }
        )

    # Rule 6: Mismatch between claim and retrieved source evidence
    if mismatch_detail:
        flags.append(
            {
                "code": "CLAIM_EVIDENCE_MISMATCH",
                "severity": "high",
                "title": "Claim vs. Retrieved Evidence Mismatch",
                "detail": mismatch_detail,
            }
        )

    return flags


def get_manipulation_demo_cases() -> List[Dict[str, Any]]:
    """Return curated Phase 1 educational manipulation-detection demonstration cases."""
    raw_cases = [
        {
            "id": "demo-fake-earnings",
            "category": "Fabricated Corporate Earnings",
            "title": "Fake Reliance Industries Quarterly Earnings Leak",
            "related_symbol": "RELIANCE.NS",
            "claim_text": (
                "Reliance Industries secretly posted a 340% quarterly net profit jump in leaked Q3 "
                "results and will announce a 5:1 bonus issue tomorrow morning."
            ),
            "source_url": "http://instant-multibagger-tips.xyz/ril-q3-leak",
            "source_label": "Unverified tip site (instant-multibagger-tips.xyz)",
            "evidence_status": STATUS_UNSUPPORTED,
            "mismatch_detail": (
                "Quarterly results and bonus issue approvals for NSE-listed companies must be disclosed via "
                "official exchange filings (NSE/BSE) and issuer investor relations; no matching exchange filing exists for this leak."
            ),
            "why_suspicious": (
                "Combines an untrusted '.xyz' stock-tip domain, alleged leaked earnings framing, and an "
                "extraordinary 340% net profit surge claim that bypasses mandatory SEBI LODR exchange disclosures."
            ),
            "recommended_action": (
                "Cross-check official corporate announcements on nseindia.com, bseindia.com, or ril.com/investors "
                "before reacting to any earnings or bonus-issue rumour."
            ),
        },
        {
            "id": "demo-price-prediction",
            "category": "Misleading Price Target Promise",
            "title": "Guaranteed Short-Term Price Doubling on HDFC Bank",
            "related_symbol": "HDFCBANK.NS",
            "claim_text": (
                "HDFC Bank is 100% guaranteed to double in 14 days to Rs 3,800 — insider accumulation "
                "confirmed, completely risk-free multibagger opportunity."
            ),
            "source_url": None,
            "source_label": "Missing source URL (unsourced social/messaging forward)",
            "evidence_status": STATUS_UNSUPPORTED,
            "mismatch_detail": None,
            "why_suspicious": (
                "No source URL is provided, and the claim promises risk-free, 100% guaranteed equity returns "
                "within 14 days while citing alleged insider accumulation — classic hallmarks of retail stock-tip manipulation."
            ),
            "recommended_action": (
                "Disregard guaranteed equity return claims. Verify any registered research analyst credentials on "
                "SEBI's intermediary portal and review primary financial disclosures independently."
            ),
        },
        {
            "id": "demo-authority-attribution",
            "category": "Unsupported Regulatory Attribution",
            "title": "Unverified SEBI & RBI Emergency Freeze Rumour on Infosys",
            "related_symbol": "INFY.NS",
            "claim_text": (
                "SEBI and RBI have issued an emergency circular freezing Infosys institutional trading "
                "and imposing a Rs 10,000 crore secret penalty effective immediately."
            ),
            "source_url": "https://market-rumour-alert.blogspot.com/sebi-infy-freeze",
            "source_label": "Unverified blog post (market-rumour-alert.blogspot.com)",
            "evidence_status": STATUS_UNSUPPORTED,
            "mismatch_detail": (
                "No official SEBI circular on sebi.gov.in or RBI press release on rbi.org.in corroborates "
                "any trading freeze or penalty order matching this claim."
            ),
            "why_suspicious": (
                "Attributes an emergency regulatory freeze to SEBI and RBI while linking only to a third-party "
                "Blogspot page rather than sebi.gov.in or rbi.org.in, using high-urgency panic wording."
            ),
            "recommended_action": (
                "Confirm regulatory directives directly on sebi.gov.in (Orders/Circulars), rbi.org.in (Press Releases), "
                "and NSE/BSE market surveillance bulletins."
            ),
        },
        {
            "id": "demo-lookalike-domain",
            "category": "Official-Looking Domain Spoofing",
            "title": "Spoofed Regulator Domain Imitating SEBI Circular",
            "related_symbol": "RELIANCE.NS",
            "claim_text": (
                "SEBI has mandated an immediate delisting review affecting major Nifty energy constituents "
                "according to a special market bulletin."
            ),
            "source_url": "https://sebi-market-circular.xyz/special-bulletin",
            "source_label": "Lookalike non-official domain (sebi-market-circular.xyz)",
            "evidence_status": STATUS_NEEDS_VERIFICATION,
            "mismatch_detail": None,
            "why_suspicious": (
                "Demonstrates a core STOCKWISE AI trust rule: never trust a source simply because its URL "
                "contains 'sebi'. The domain ends in '.xyz' and is unrelated to the genuine 'sebi.gov.in'."
            ),
            "recommended_action": (
                "Inspect the exact root domain carefully (must end in .gov.in for Indian statutory regulators) "
                "and verify directly via bookmarked official portals."
            ),
        },
    ]

    enriched: List[Dict[str, Any]] = []
    for item in raw_cases:
        inspection = inspect_source_url(item["source_url"])
        flags = evaluate_manipulation_rules(
            claim_text=item["claim_text"],
            url_inspection=inspection,
            mismatch_detail=item["mismatch_detail"],
        )
        enriched.append(
            {
                "id": item["id"],
                "category": item["category"],
                "title": item["title"],
                "related_symbol": item["related_symbol"],
                "claim_text": item["claim_text"],
                "source_url": item["source_url"],
                "source_label": item["source_label"],
                "source_domain": inspection.domain,
                "domain_trust_tier": inspection.trust_tier,
                "evidence_status": item["evidence_status"],
                "triggered_rules": flags,
                "why_suspicious": item["why_suspicious"],
                "recommended_action": item["recommended_action"],
                "is_demo_sample": True,
                "scope_disclaimer": (
                    "Initial Phase 1 rule-based manipulation demonstration. Does not represent a complete "
                    "deepfake detector, forensic system, or comprehensive misinformation filter."
                ),
            }
        )
    return enriched
