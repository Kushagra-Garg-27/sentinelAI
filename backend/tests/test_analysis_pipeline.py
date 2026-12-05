"""
End-to-end Case Analysis Pipeline automated tests.
"""

import json

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_analyze_digital_arrest_case_pipeline(
    client: AsyncClient, auth_headers: dict[str, str]
):
    """Test full analysis endpoint on a digital arrest scam complaint."""
    # 1. Ingest a case
    complaint = (
        "Victim was targeted in a digital arrest scam. Received a video call from individuals in police uniforms "
        "identifying as Crime Branch Mumbai Police officers. They stated an arrest warrant was issued for drugs seized "
        "and ordered the victim immediately not to disconnect the call. Demanded immediate transfer to clear the charges."
    )
    tx = {"amount": 250000, "upi_id": "suspect.verify@okhdfcbank"}

    res = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": complaint, "transaction_data": json.dumps(tx)},
    )
    assert res.status_code == 201
    case_id = res.json()["id"]

    # 2. Trigger AI Analysis
    analyze_res = await client.post(
        f"/cases/{case_id}/analyze",
        headers=auth_headers,
    )
    assert analyze_res.status_code == 200
    analyzed_case = analyze_res.json()

    # 3. Verify emitted signals
    signals = analyzed_case["signals"]
    assert len(signals) >= 2

    signal_types = [s["type"] for s in signals]
    # Check for authority impersonation
    assert "authority_impersonation" in signal_types
    # Check for urgency/fear
    assert "urgency_fear" in signal_types
    # Check for typology
    assert "typology" in signal_types

    # Verify explainability: each signal has an excerpt and valid confidence
    for s in signals:
        assert len(s.get("excerpt", "")) > 0
        assert s.get("confidence", 0) >= 0

    # 4. Verify Threat Fusion outputs
    assert analyzed_case["risk_score"] >= 75
    assert analyzed_case["priority_tier"] == "HIGH"
    assert len(analyzed_case["explanation"]) > 0

    # 5. Verify case detail fetch preserves the signals, Threat Fusion metrics, and LangGraph pipeline metadata
    detail_res = await client.get(f"/cases/{case_id}", headers=auth_headers)
    assert detail_res.status_code == 200
    assert len(detail_res.json()["signals"]) == len(signals)
    assert detail_res.json()["risk_score"] == analyzed_case["risk_score"]
    assert detail_res.json().get("pipeline_metadata") is not None
    assert detail_res.json()["pipeline_metadata"]["orchestrator"] == "LangGraph StateGraph v1.2"
    assert detail_res.json()["pipeline_metadata"]["completed_stages"] == [
        "voice_intelligence",
        "entity_extraction",
        "fraud_intelligence",
        "graph_intelligence",
        "threat_fusion",
    ]
