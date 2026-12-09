"""Tests for Financial Evidence Verification, Persistence, SSRF Blocking, and Manipulation Demos."""

from app.services import evidence_verifier


def test_unsourced_claim_returns_needs_verification_and_persists(client):
    claim = "Infosys announced a new cloud modernization partnership in Europe this quarter."
    resp = client.post(
        "/api/evidence/verify",
        json={"claim_text": claim, "source_url": "", "related_symbol": "INFY.NS"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["claim_text"] == claim
    assert body["verification_status"] == "NEEDS VERIFICATION"
    assert body["related_symbol"] == "INFY.NS"
    assert any(flag["code"] == "MISSING_SOURCE" for flag in body["manipulation_flags"])

    # Verify SQLite persistence across claims and verification history endpoints
    claims_resp = client.get("/api/evidence/claims")
    assert claims_resp.status_code == 200
    assert len(claims_resp.json()) == 1

    history_resp = client.get("/api/evidence/history")
    assert history_resp.status_code == 200
    assert len(history_resp.json()) == 1
    assert history_resp.json()[0]["result"] == "NEEDS VERIFICATION"


def test_unsourced_guaranteed_return_claim_is_unsupported(client):
    resp = client.post(
        "/api/evidence/verify",
        json={
            "claim_text": "HDFC Bank is 100% guaranteed to double in 14 days with risk-free insider profit.",
            "source_url": None,
            "related_symbol": "HDFCBANK.NS",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["verification_status"] == "UNSUPPORTED"
    codes = {flag["code"] for flag in body["manipulation_flags"]}
    assert "MISSING_SOURCE" in codes
    assert "STRONG_CLAIM_WITHOUT_EVIDENCE" in codes


def test_ssrf_localhost_url_is_blocked(client):
    resp = client.post(
        "/api/evidence/verify",
        json={
            "claim_text": "Reliance Industries quarterly dividend announcement from internal server.",
            "source_url": "http://127.0.0.1:8000/api/health",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["verification_status"] == "SOURCE UNAVAILABLE"
    assert body["fetch_attempted"] is False


def test_unreachable_external_source_returns_source_unavailable(client, monkeypatch):
    monkeypatch.setattr(
        evidence_verifier,
        "_fetch_external_source",
        lambda url: (False, None, None, "Simulated connection timeout."),
    )
    resp = client.post(
        "/api/evidence/verify",
        json={
            "claim_text": "Reliance Industries reported steady quarterly revenue growth in energy retail.",
            "source_url": "https://www.reuters.com/markets/asia/reliance-update",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["verification_status"] == "SOURCE UNAVAILABLE"
    assert body["fetch_succeeded"] is False


def test_reputable_source_with_corroborating_content_returns_verified(client, monkeypatch):
    monkeypatch.setattr(
        evidence_verifier,
        "_fetch_external_source",
        lambda url: (
            True,
            "Infosys reports Q3 revenue growth and cloud deal momentum",
            (
                "Infosys reported quarterly revenue growth of 6.1% with steady enterprise cloud deal "
                "momentum and stable operating margins according to its latest exchange filing."
            ),
            None,
        ),
    )
    resp = client.post(
        "/api/evidence/verify",
        json={
            "claim_text": "Infosys reported quarterly revenue growth of 6.1% with steady cloud deal momentum.",
            "source_url": "https://www.reuters.com/world/india/infosys-q3-results",
            "related_symbol": "INFY.NS",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["verification_status"] == "VERIFIED"
    assert body["domain_trust_tier"] == "ESTABLISHED_MEDIA"
    assert body["corroboration"]["overlap_ratio"] >= 0.45


def test_lookalike_official_domain_flagged_and_never_verified(client, monkeypatch):
    monkeypatch.setattr(
        evidence_verifier,
        "_fetch_external_source",
        lambda url: (
            True,
            "SEBI Emergency Circular",
            "SEBI issued an emergency circular freezing Infosys trading immediately.",
            None,
        ),
    )
    resp = client.post(
        "/api/evidence/verify",
        json={
            "claim_text": "SEBI issued an emergency circular freezing Infosys institutional trading.",
            "source_url": "https://sebi-market-circular.xyz/freeze",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["verification_status"] == "UNSUPPORTED"
    codes = {flag["code"] for flag in body["manipulation_flags"]}
    assert "LOOKALIKE_OFFICIAL_DOMAIN" in codes
    assert "UNSUPPORTED_AUTHORITY_ATTRIBUTION" in codes


def test_manipulation_demos_endpoint(client):
    resp = client.get("/api/evidence/manipulation-demos")
    assert resp.status_code == 200
    cases = resp.json()
    assert len(cases) >= 3
    assert all(case["is_demo_sample"] is True for case in cases)
    assert all(len(case["triggered_rules"]) >= 1 for case in cases)
