"""
Demo Scenario End-to-End Acceptance Tests (Item 4.6; PRD §24, §25).

Executes full multi-agent pipeline in heuristic mode via the FastAPI HTTP API against
backend/sentinel/data/demo_scenario.json:
(a) ring cases share one cluster_id, cluster size >= 3
(b) isolated fraud case has no cluster_id
(c) legitimate control case has no cluster_id and priority_tier == LOW
(d) each ring case explanation contains the shared entity value
(e) confirming one ring case promotes entity to GET /watchlist and re-scores peer ring cases
    with risk_score >= prior value and a watchlist_match signal
(f) rejecting a case adds no watchlist entry
"""

import json
from pathlib import Path

import pytest
from httpx import AsyncClient

from sentinel.config import get_settings

SCENARIO_FILE = Path(__file__).resolve().parent.parent / "sentinel" / "data" / "demo_scenario.json"


@pytest.mark.asyncio
async def test_demo_scenario_acceptance_end_to_end_via_api(
    client: AsyncClient,
    auth_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
):
    """Verify ring clustering, isolation, control tier, explanation entity citation, and watchlist confirm/reject."""
    active_settings = get_settings()
    monkeypatch.setattr(active_settings, "llm_enabled", False)

    payload = json.loads(SCENARIO_FILE.read_text(encoding="utf-8"))
    entries = payload["cases"]
    assert payload.get("label") == "synthetic"

    ingested_by_key: dict[str, dict] = {}
    for entry in entries:
        res = await client.post(
            "/cases",
            headers=auth_headers,
            data={
                "complaint_text": entry["complaint_text"],
                "transaction_data": json.dumps(entry["transaction_data"]),
            },
        )
        assert res.status_code == 201
        ingested_by_key[entry["case_key"]] = res.json()

    analyzed_by_key: dict[str, dict] = {}
    for entry in entries:
        key = entry["case_key"]
        cid = ingested_by_key[key]["id"]
        res = await client.post(f"/cases/{cid}/analyze", headers=auth_headers)
        assert res.status_code == 200
        analyzed_by_key[key] = res.json()

    ring_keys = [e["case_key"] for e in entries if e["scenario_role"] == "ring"]
    assert len(ring_keys) >= 3

    # Re-fetch all ring cases after all 3 have been analyzed so cluster assignments reflect final graph state
    for key in ring_keys:
        cid = ingested_by_key[key]["id"]
        res = await client.get(f"/cases/{cid}", headers=auth_headers)
        assert res.status_code == 200
        analyzed_by_key[key] = res.json()

    # (a) Ring cases share one cluster_id, size >= 3
    ring_clusters = {analyzed_by_key[k]["cluster_id"] for k in ring_keys}
    assert len(ring_clusters) == 1
    shared_cluster_id = next(iter(ring_clusters))
    assert shared_cluster_id is not None

    graph_res = await client.get(
        f"/cases/{ingested_by_key[ring_keys[0]]['id']}/graph",
        headers=auth_headers,
    )
    assert graph_res.status_code == 200
    assert graph_res.json().get("cluster_size", 0) >= 3

    # (b) Isolated case has no cluster_id
    isolated = (
        await client.get(
            f"/cases/{ingested_by_key['isolated_1']['id']}",
            headers=auth_headers,
        )
    ).json()
    assert isolated["cluster_id"] is None

    # (c) Legitimate control has no cluster_id and tier LOW
    control = (
        await client.get(
            f"/cases/{ingested_by_key['control_1']['id']}",
            headers=auth_headers,
        )
    ).json()
    assert control["cluster_id"] is None
    assert control["priority_tier"] == "LOW"

    # (d) Each ring case explanation contains the shared entity value
    shared_entity_value = "demo.ring01@okaxis"
    prior_scores: dict[str, int] = {}
    for key in ring_keys:
        explanation = analyzed_by_key[key]["explanation"] or ""
        assert shared_entity_value in explanation
        prior_scores[key] = int(analyzed_by_key[key]["risk_score"])

    # (e) Confirm first ring case -> shared entity on GET /watchlist; peer ring cases re-scored >= prior + watchlist_match
    first_ring_id = ingested_by_key[ring_keys[0]]["id"]
    confirm_res = await client.post(
        f"/cases/{first_ring_id}/decision",
        headers=auth_headers,
        json={"action": "confirm"},
    )
    assert confirm_res.status_code == 200
    assert confirm_res.json()["status"] == "confirmed"

    wl_res = await client.get("/watchlist", headers=auth_headers)
    assert wl_res.status_code == 200
    wl_values = {item["value"] for item in wl_res.json()["entries"]}
    assert shared_entity_value in wl_values

    for peer_key in ring_keys[1:]:
        peer_id = ingested_by_key[peer_key]["id"]
        peer_data = (await client.get(f"/cases/{peer_id}", headers=auth_headers)).json()
        assert int(peer_data["risk_score"]) >= prior_scores[peer_key]
        sig_types = {s.get("type") for s in (peer_data.get("signals") or [])}
        assert "watchlist_match" in sig_types

    # (f) Rejecting isolated case adds no watchlist entry
    isolated_id = ingested_by_key["isolated_1"]["id"]
    reject_res = await client.post(
        f"/cases/{isolated_id}/decision",
        headers=auth_headers,
        json={"action": "reject"},
    )
    assert reject_res.status_code == 200
    assert reject_res.json()["status"] == "rejected"

    wl_after_res = await client.get("/watchlist", headers=auth_headers)
    assert wl_after_res.status_code == 200
    wl_values_after = {item["value"] for item in wl_after_res.json()["entries"]}
    assert "isolated.case99@oksbi" not in wl_values_after
