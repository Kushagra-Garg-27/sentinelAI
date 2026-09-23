"""
Tests for Investigation Playbooks catalog, service, and API endpoints.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.models.case import Case
from sentinel.playbooks.catalog import PLAYBOOK_CATALOG, get_playbook_definition
from sentinel.playbooks.service import get_playbook_for_case, toggle_playbook_step


def test_playbook_catalog_all_eight_typologies_exist():
    expected = [
        "digital_arrest",
        "customs_courier_scam",
        "investment_sebi_fraud",
        "sextortion",
        "lottery_scam",
        "job_fraud",
        "legitimate",
        "other_fraud",
    ]
    for typ in expected:
        assert typ in PLAYBOOK_CATALOG
        defn = PLAYBOOK_CATALOG[typ]
        assert defn["title"]
        assert len(defn["immediate_actions"]) >= 2
        assert len(defn["evidence_checklist"]) >= 1
        assert "statutory_provisions" in defn


def test_playbook_default_fallback():
    unknown = get_playbook_definition("crypto_pig_butchering_nonexistent")
    assert unknown["typology"] == "other_fraud"


@pytest.mark.asyncio
async def test_get_case_playbook_and_toggle_step(db_session: AsyncSession):
    # Create test case with digital arrest signal
    case = Case(
        complaint_text="Victim was held on Skype video call by fake CBI officer threatening arrest warrant.",
        signals=[
            {
                "type": "typology",
                "confidence": 0.95,
                "metadata": {"typology_label": "digital_arrest"},
            }
        ],
    )
    db_session.add(case)
    await db_session.commit()
    await db_session.refresh(case)

    # 1. Resolve playbook
    playbook = get_playbook_for_case(case)
    assert playbook["typology"] == "digital_arrest"
    assert playbook["progress"]["completed_count"] == 0
    assert len(playbook["immediate_actions"]) > 0

    first_act_id = playbook["immediate_actions"][0]["id"]

    # 2. Toggle step completion
    updated = await toggle_playbook_step(case, first_act_id, db_session)
    assert updated["progress"]["completed_count"] == 1
    assert first_act_id in updated["progress"]["completed_steps"]

    # 3. Untoggle
    updated_again = await toggle_playbook_step(case, first_act_id, db_session)
    assert updated_again["progress"]["completed_count"] == 0
    assert first_act_id not in updated_again["progress"]["completed_steps"]


@pytest.mark.asyncio
async def test_playbook_api_endpoints(client: AsyncClient, auth_headers: dict):
    # Create case
    submit_resp = await client.post(
        "/cases",
        data={"complaint_text": "Fake police officer demanded Rs 50,000 for customs courier clearance."},
        headers=auth_headers,
    )
    assert submit_resp.status_code == 201
    case_id = submit_resp.json()["id"]

    # 1. Get playbook
    pb_resp = await client.get(f"/cases/{case_id}/playbook", headers=auth_headers)
    assert pb_resp.status_code == 200
    pb_data = pb_resp.json()
    assert "immediate_actions" in pb_data
    assert "statutory_notice_templates" in pb_data

    # 2. Toggle step
    step_id = pb_data["immediate_actions"][0]["id"]
    toggle_resp = await client.post(
        f"/cases/{case_id}/playbook/toggle-step",
        json={"step_id": step_id},
        headers=auth_headers,
    )
    assert toggle_resp.status_code == 200
    assert toggle_resp.json()["progress"]["completed_count"] == 1

    # 3. List all playbooks
    list_resp = await client.get("/playbooks", headers=auth_headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 8
