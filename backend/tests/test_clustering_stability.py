"""
Tests for Item 2.5 — Seeded deterministic Louvain clustering,
majority-overlap cluster_id reuse, orphan cluster deletion, and case-count cluster_size.
"""

import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.graph_intelligence import compute_clusters_and_cross_links, link_case_entities
from sentinel.config import Settings
from sentinel.models.case import Case
from sentinel.models.cluster import Cluster


def test_graph_louvain_seed_default():
    """Settings defines deterministic graph_louvain_seed=42."""
    s = Settings(environment="dev")
    assert s.graph_louvain_seed == 42


@pytest.mark.asyncio
async def test_three_case_ring_two_disjoint_rings_and_isolated_case(db_session: AsyncSession):
    """Verify 3-case ring, 2 disjoint rings, isolated case, and case-based cluster_size."""
    # Ring 1: 3 cases sharing 4 distinct entities -> cluster_size must be 3 (cases), NOT 4 (entities)
    r1_c1 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Call from 9811100001 and 9811100002 to pay ring1a@okaxis or ring1b@oksbi",
    )
    r1_c2 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Call from 9811100001 to pay ring1a@okaxis and account 1111222233334",
    )
    r1_c3 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Transfer to ring1b@oksbi and account 1111222233334 after call from 9811100002",
    )

    # Ring 2: 3 cases sharing different identifiers
    r2_c1 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Call from 9822200001 demanding transfer to ring2@okhdfcbank",
    )
    r2_c2 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Call from 9822200001 to transfer via ring2b@ybl",
    )
    r2_c3 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Sent money to ring2@okhdfcbank and ring2b@ybl",
    )

    # Isolated case sharing zero entities
    isolated = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Standalone phishing SMS from 9833300001.",
    )

    all_cases = [r1_c1, r1_c2, r1_c3, r2_c1, r2_c2, r2_c3, isolated]
    db_session.add_all(all_cases)
    await db_session.commit()

    for c in all_cases:
        await link_case_entities(c, db_session)

    r1_cluster_id, r1_signals, r1_topo = await compute_clusters_and_cross_links(r1_c3, db_session)
    r2_cluster_id, _, r2_topo = await compute_clusters_and_cross_links(r2_c3, db_session)
    iso_cluster_id, iso_signals, _ = await compute_clusters_and_cross_links(isolated, db_session)
    await db_session.commit()

    assert r1_cluster_id is not None
    assert r2_cluster_id is not None
    assert r1_cluster_id != r2_cluster_id
    assert iso_cluster_id is None
    assert iso_signals[0]["confidence"] == 0.0

    # cluster_size counts cases (3), not shared entities (4+)
    assert r1_topo["cluster_size"] == 3
    assert r2_topo["cluster_size"] == 3
    for sig in r1_signals:
        assert sig["metadata"]["cluster_size"] == 3

    for c in (r1_c1, r1_c2, r1_c3):
        await db_session.refresh(c)
        assert c.cluster_id == r1_cluster_id
    for c in (r2_c1, r2_c2, r2_c3):
        await db_session.refresh(c)
        assert c.cluster_id == r2_cluster_id
    await db_session.refresh(isolated)
    assert isolated.cluster_id is None

    total_clusters = (await db_session.execute(select(func.count()).select_from(Cluster))).scalar_one()
    assert total_clusters == 2


@pytest.mark.asyncio
async def test_louvain_determinism_20_runs_and_fourth_case_preserves_cluster_id(
    db_session: AsyncSession,
):
    """20 consecutive runs yield identical cluster_id; adding 4th case reuses cluster_id and cleans orphans."""
    c1 = Case(id=uuid.uuid4(), status="submitted", complaint_text="Call 9844400001 pay det.ring@okaxis")
    c2 = Case(id=uuid.uuid4(), status="submitted", complaint_text="Call 9844400001")
    c3 = Case(id=uuid.uuid4(), status="submitted", complaint_text="Pay det.ring@okaxis")
    db_session.add_all([c1, c2, c3])
    await db_session.commit()

    for c in (c1, c2, c3):
        await link_case_entities(c, db_session)

    seen_ids = set()
    for _ in range(20):
        cid, _, topo = await compute_clusters_and_cross_links(c3, db_session)
        assert cid is not None
        assert topo["cluster_size"] == 3
        seen_ids.add(cid)

    assert len(seen_ids) == 1
    original_cluster_id = next(iter(seen_ids))

    # Add 4th case to the existing 3-case ring -> majority (3/4 = 75%) already has original_cluster_id
    c4 = Case(id=uuid.uuid4(), status="submitted", complaint_text="Also coerced by 9844400001 to pay det.ring@okaxis")
    db_session.add(c4)
    await db_session.commit()
    await link_case_entities(c4, db_session)

    cid4, _, topo4 = await compute_clusters_and_cross_links(c4, db_session)
    await db_session.commit()

    assert cid4 == original_cluster_id
    assert topo4["cluster_size"] == 4
    await db_session.refresh(c4)
    assert c4.cluster_id == original_cluster_id

    # Verify zero orphan Cluster rows exist
    cluster_rows = (await db_session.execute(select(Cluster))).scalars().all()
    assert [cl.id for cl in cluster_rows] == [original_cluster_id]


@pytest.mark.asyncio
async def test_orphan_clusters_deleted_when_clusters_merge(db_session: AsyncSession):
    """When two clusters merge into one dense ring, majority cluster is reused and orphans are deleted."""
    a1 = Case(id=uuid.uuid4(), status="submitted", complaint_text="Pay 9855500001")
    a2 = Case(id=uuid.uuid4(), status="submitted", complaint_text="Pay 9855500001")
    a3 = Case(id=uuid.uuid4(), status="submitted", complaint_text="Pay 9855500001")
    b1 = Case(id=uuid.uuid4(), status="submitted", complaint_text="Pay 9855500002")
    b2 = Case(id=uuid.uuid4(), status="submitted", complaint_text="Pay 9855500002")
    db_session.add_all([a1, a2, a3, b1, b2])
    await db_session.commit()

    for c in (a1, a2, a3, b1, b2):
        await link_case_entities(c, db_session)

    ca, _, _ = await compute_clusters_and_cross_links(a3, db_session)
    cb, _, _ = await compute_clusters_and_cross_links(b2, db_session)
    await db_session.commit()
    assert ca is not None and cb is not None and ca != cb

    # Connect all 5 cases directly via a shared mastermind UPI -> single 5-clique community
    for c in (a1, a2, a3, b1, b2):
        c.transaction_data = {"upi_id": "mastermind.ring@okaxis"}
        await link_case_entities(c, db_session)

    merged_id, _, merged_topo = await compute_clusters_and_cross_links(b2, db_session)
    await db_session.commit()

    # Majority (3/5 = 60%) came from ca -> reuses ca and deletes orphan cb
    assert merged_id == ca
    assert merged_topo["cluster_size"] == 5

    all_clusters = (await db_session.execute(select(Cluster.id))).scalars().all()
    all_case_cids = {
        c.cluster_id for c in (await db_session.execute(select(Case))).scalars().all() if c.cluster_id
    }
    assert set(all_clusters) == all_case_cids == {ca}
    assert len(all_clusters) == 1
