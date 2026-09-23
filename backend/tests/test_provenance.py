"""
Tests for Evidence Provenance Timeline and Score Buildup Service & API.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.models.case import Case
from sentinel.services.provenance_service import generate_provenance_timeline


def test_provenance_timeline_event_generation():
    case = Case(
        complaint_text="Victim reported illegal video arrest by fake police. Paid Rs 2,50,000 via RTGS.",
        risk_score=85,
        priority_tier="HIGH",
        signals=[
            {"type": "authority_impersonation", "confidence": 0.92, "excerpt": "This is CBI headquarters"},
            {"type": "urgency_fear", "confidence": 0.88, "excerpt": "Transfer within 30 minutes"},
            {"type": "typology", "confidence": 0.95, "metadata": {"typology_label": "digital_arrest"}},
            {"type": "watchlist_match", "confidence": 1.0, "metadata": {"entity_type": "phone", "entity_value": "+919988776655"}},
        ],
    )
    timeline = generate_provenance_timeline(case)
    assert timeline["final_risk_score"] == 85
    assert timeline["total_events"] >= 5
    assert len(timeline["score_waterfall"]) >= 5

    phases = [ev["phase"] for ev in timeline["events"]]
    assert "Evidence Ingestion" in phases
    assert "Acoustic & Linguistic Intelligence" in phases
    assert "Fraud & Watchlist Intelligence" in phases
    assert "Threat Fusion & Mathematical Scoring" in phases


@pytest.mark.asyncio
async def test_provenance_api_endpoint(client: AsyncClient, auth_headers: dict):
    # Submit case
    submit_resp = await client.post(
        "/cases",
        data={"complaint_text": "Extortion call threatening to leak deepfake video."},
        headers=auth_headers,
    )
    case_id = submit_resp.json()["id"]

    prov_resp = await client.get(f"/cases/{case_id}/provenance", headers=auth_headers)
    assert prov_resp.status_code == 200
    data = prov_resp.json()

    assert "events" in data
    assert "score_waterfall" in data
    assert len(data["events"]) >= 4
