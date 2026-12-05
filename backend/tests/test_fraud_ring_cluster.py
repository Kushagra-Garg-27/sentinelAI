"""
End-to-End Multi-Case Fraud Ring Detection and Watchlist Feedback Loop Tests.

Tests:
1. Ingesting multiple related cases sharing phone numbers and UPI IDs.
2. Cross-case entity linking and Louvain community cluster formation.
3. Graph topology retrieval via GET /cases/{id}/graph.
4. Analyst alert confirmation triggering atomic watchlist entry creation.
5. Ingesting a subsequent case that matches the watchlist with boosted risk score.
"""

import json

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_multi_case_fraud_ring_cluster_and_feedback_loop(
    client: AsyncClient, auth_headers: dict[str, str]
):
    shared_phone = "9810011223"
    shared_upi = "syndicate.mule@ybl"

    # ─────────────────────────────────────────────────────────────
    # Step 1: Submit and analyze Case A
    # ─────────────────────────────────────────────────────────────
    complaint_a = f"Received video call threat from {shared_phone} demanding ₹1,00,000 sent to {shared_upi}"
    res_a = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": complaint_a, "transaction_data": json.dumps({"upi_id": shared_upi, "amount": 100000})},
    )
    assert res_a.status_code == 201
    case_a_id = res_a.json()["id"]

    analyze_a = await client.post(f"/cases/{case_a_id}/analyze", headers=auth_headers)
    assert analyze_a.status_code == 200

    # ─────────────────────────────────────────────────────────────
    # Step 2: Submit and analyze Case B (shares phone number)
    # ─────────────────────────────────────────────────────────────
    complaint_b = f"Delhi Police impersonator called from {shared_phone} threatening digital arrest."
    res_b = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": complaint_b},
    )
    assert res_b.status_code == 201
    case_b_id = res_b.json()["id"]

    analyze_b = await client.post(f"/cases/{case_b_id}/analyze", headers=auth_headers)
    assert analyze_b.status_code == 200
    case_b_data = analyze_b.json()

    # ─────────────────────────────────────────────────────────────
    # Step 3: Submit and analyze Case C (shares UPI ID)
    # ─────────────────────────────────────────────────────────────
    complaint_c = f"Victim transferred ₹2,00,000 to {shared_upi} for fictitious customs clearance."
    res_c = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": complaint_c, "transaction_data": json.dumps({"upi_id": shared_upi, "amount": 200000})},
    )
    assert res_c.status_code == 201
    case_c_id = res_c.json()["id"]

    analyze_c = await client.post(f"/cases/{case_c_id}/analyze", headers=auth_headers)
    assert analyze_c.status_code == 200
    case_c_data = analyze_c.json()

    # Verify cluster formation: Case B and Case C must share the same non-null cluster_id
    assert case_b_data["cluster_id"] is not None
    assert case_c_data["cluster_id"] is not None
    assert case_b_data["cluster_id"] == case_c_data["cluster_id"]

    # ─────────────────────────────────────────────────────────────
    # Step 4: Verify Graph Topology via GET /cases/{id}/graph
    # ─────────────────────────────────────────────────────────────
    graph_res = await client.get(f"/cases/{case_b_id}/graph", headers=auth_headers)
    assert graph_res.status_code == 200
    graph_data = graph_res.json()
    assert graph_data["cluster_id"] == case_b_data["cluster_id"]
    assert graph_data["cluster_size"] >= 2
    assert len(graph_data["nodes"]) >= 3
    assert len(graph_data["edges"]) >= 2

    # ─────────────────────────────────────────────────────────────
    # Step 5: Analyst Confirmation (Feedback Loop)
    # ─────────────────────────────────────────────────────────────
    decision_res = await client.post(
        f"/cases/{case_a_id}/decision",
        headers=auth_headers,
        json={"action": "confirm", "notes": "Confirmed syndicate mule accounts and phone."},
    )
    assert decision_res.status_code == 200
    assert decision_res.json()["status"] == "confirmed"

    # ─────────────────────────────────────────────────────────────
    # Step 6: Submit Case D referencing confirmed identifier
    # ─────────────────────────────────────────────────────────────
    complaint_d = f"New complainant was coerced into sending money to {shared_upi}"
    res_d = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": complaint_d, "transaction_data": json.dumps({"upi_id": shared_upi, "amount": 50000})},
    )
    assert res_d.status_code == 201
    case_d_id = res_d.json()["id"]

    # Analyze Case D
    analyze_d = await client.post(f"/cases/{case_d_id}/analyze", headers=auth_headers)
    assert analyze_d.status_code == 200
    case_d_data = analyze_d.json()

    # Must contain watchlist match signal with boosted score!
    d_signals = case_d_data["signals"]
    watchlist_matches = [s for s in d_signals if s["type"] == "watchlist_match"]
    assert len(watchlist_matches) >= 1
    assert case_d_data["risk_score"] >= 60
    assert case_d_data["priority_tier"] in ["MEDIUM", "HIGH"]
