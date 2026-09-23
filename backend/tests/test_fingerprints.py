"""
Tests for Fraud Pattern Fingerprints and Cross-Case Similarity Engine.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.fraud_intelligence.fingerprint import (
    compute_vector_similarity,
    extract_behavioral_vector,
    extract_modus_operandi_tags,
    generate_case_fingerprint,
)
from sentinel.models.case import Case


def test_behavioral_vector_digital_arrest():
    case = Case(
        complaint_text="Victim kept on Skype video call by fake CBI officer threatening immediate arrest warrant.",
        signals=[
            {"type": "authority_impersonation", "confidence": 0.95},
            {"type": "urgency_fear", "confidence": 0.90},
            {"type": "typology", "metadata": {"typology_label": "digital_arrest"}},
        ],
    )
    vector = extract_behavioral_vector(case)
    assert vector["coercion_intensity"] >= 80
    assert vector["authority_spoofing"] >= 85
    assert vector["victim_isolation"] >= 80
    assert vector["financial_velocity"] >= 80

    mo = extract_modus_operandi_tags(case, vector)
    assert "CBI" in mo["impersonated_target"] or "Police" in mo["impersonated_target"]
    assert "Video" in mo["communication_channel"]
    assert mo["mo_pattern_hash"].startswith("MO-")


def test_vector_similarity_calculation():
    v1 = {
        "coercion_intensity": 90,
        "authority_spoofing": 90,
        "financial_velocity": 85,
        "technical_sophistication": 70,
        "network_dispersion": 60,
        "victim_isolation": 95,
    }
    # Identical vector -> 1.0 (100%)
    assert compute_vector_similarity(v1, v1) == 1.0

    # Opposite vector -> Low similarity
    v_opposite = {k: 10 for k in v1}
    assert compute_vector_similarity(v1, v_opposite) < 0.5


@pytest.mark.asyncio
async def test_fingerprint_api_endpoint(client: AsyncClient, auth_headers: dict):
    # Create two cases with similar MO
    c1_resp = await client.post(
        "/cases",
        data={"complaint_text": "Case A: Skype video call by fake Mumbai Police demanding 5 lakh under digital arrest."},
        headers=auth_headers,
    )
    case1_id = c1_resp.json()["id"]

    c2_resp = await client.post(
        "/cases",
        data={"complaint_text": "Case B: Skype video call by fake CBI officer demanding 10 lakh under digital arrest."},
        headers=auth_headers,
    )
    case2_id = c2_resp.json()["id"]

    # Fetch fingerprint for Case 1
    fp_resp = await client.get(f"/cases/{case1_id}/fingerprint", headers=auth_headers)
    assert fp_resp.status_code == 200
    data = fp_resp.json()

    assert "feature_vector" in data
    assert "radar_data" in data
    assert len(data["radar_data"]) == 6
    assert "modus_operandi" in data
    assert "behavioral_lookalikes" in data
    assert len(data["behavioral_lookalikes"]) >= 1

    # Case 2 should be discovered as a behavioral lookalike of Case 1
    lookalike_ids = [l["case_id"] for l in data["behavioral_lookalikes"]]
    assert case2_id in lookalike_ids
