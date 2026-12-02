"""
Graph Intelligence — Graph Construction and Louvain Community Detection.

Builds bipartite case-entity graph, discovers shared entities across cases,
and identifies fraud rings via Louvain community clustering (architecture.md Section 5.4, FR-011, FR-012).
"""

import logging
import uuid
from typing import Any

import community as community_louvain
import networkx as nx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.graph_intelligence.entity_extractor import (
    ALLOWED_ENTITY_TYPES,
    ROLE_PRIORITY,
    extract_entities_from_case,
)
from sentinel.agents.graph_intelligence.geo_enricher import enrich_entity_geography
from sentinel.models.case import Case
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.models.cluster import Cluster
from sentinel.models.entity import Entity

logger = logging.getLogger("sentinel.graph.builder")


async def link_case_entities(
    case: Case,
    db: AsyncSession,
    ocr_text: str | None = None,
    entities_hint: list[dict[str, Any]] | None = None,
) -> list[Entity]:
    """
    Extract entities from case evidence, upsert them on (type, value), and
    idempotently link them to the Case via case_entity_links with role propagation.
    Returns list of linked Entity models.
    """
    extracted_items = extract_entities_from_case(
        complaint_text=case.complaint_text,
        transcript=case.transcript,
        transaction_data=case.transaction_data,
        entities_hint=entities_hint,
        ocr_text=ocr_text,
    )

    if not extracted_items:
        return []

    bind = db.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "sqlite"
    insert_fn = pg_insert if dialect_name == "postgresql" else sqlite_insert

    linked_entities: list[Entity] = []

    for item in extracted_items:
        etype = item["type"]
        eval_ = item["value"]
        erole = item.get("role", "unknown")
        if etype not in ALLOWED_ENTITY_TYPES:
            continue
        if erole not in ROLE_PRIORITY:
            erole = "unknown"

        ent_upsert = (
            insert_fn(Entity)
            .values(
                id=uuid.uuid4(),
                type=etype,
                value=eval_,
                first_seen_case_id=case.id,
                on_watchlist=False,
            )
            .on_conflict_do_nothing(index_elements=["type", "value"])
        )
        await db.execute(ent_upsert)

        stmt = select(Entity).where(Entity.type == etype, Entity.value == eval_)
        entity = (await db.execute(stmt)).scalar_one()

        link_upsert = (
            insert_fn(CaseEntityLink)
            .values(case_id=case.id, entity_id=entity.id, role=erole)
            .on_conflict_do_nothing(index_elements=["case_id", "entity_id"])
        )
        await db.execute(link_upsert)

        link_stmt = select(CaseEntityLink).where(
            CaseEntityLink.case_id == case.id,
            CaseEntityLink.entity_id == entity.id,
        )
        link_obj = (await db.execute(link_stmt)).scalar_one()
        if ROLE_PRIORITY.get(erole, 0) > ROLE_PRIORITY.get(link_obj.role, 0):
            link_obj.role = erole

        linked_entities.append(entity)

    await db.flush()
    return linked_entities


async def compute_clusters_and_cross_links(
    case: Case,
    db: AsyncSession,
) -> tuple[uuid.UUID | None, list[dict[str, Any]], dict[str, Any]]:
    """
    Build NetworkX graph across all cases and entities, detect fraud ring communities using Louvain clustering,
    assign cluster IDs, and return structured signals describing cross-case connections.

    Returns:
        tuple of (assigned_cluster_id, graph_signals, graph_topology)
    """
    # 1. Fetch non-victim case-entity links (victim identifiers never participate in cross-case clustering)
    stmt = select(CaseEntityLink).where(CaseEntityLink.role != "victim")
    links_res = await db.execute(stmt)
    all_links = list(links_res.scalars().all())

    if not all_links:
        return None, [], {"nodes": [], "edges": []}

    # 2. Build Bipartite NetworkX Graph
    B = nx.Graph()

    for link in all_links:
        case_node = f"case_{link.case_id}"
        entity_node = f"entity_{link.entity_id}"
        B.add_node(case_node, bipartite=0, node_type="case", case_id=str(link.case_id))
        B.add_node(entity_node, bipartite=1, node_type="entity", entity_id=str(link.entity_id))
        B.add_edge(case_node, entity_node)

    current_case_node = f"case_{case.id}"
    if current_case_node not in B:
        return None, [], {"nodes": [], "edges": []}

    # 3. Find immediate linked entities and neighbor cases
    linked_entity_nodes = list(B.neighbors(current_case_node))
    connected_cases_set: set[str] = set()
    shared_entity_details = []

    for ent_node in linked_entity_nodes:
        ent_id_str = B.nodes[ent_node]["entity_id"]
        # Find other cases connected to this entity
        neighbor_cases = [c for c in B.neighbors(ent_node) if c != current_case_node]
        if neighbor_cases:
            # Query entity value
            ent_stmt = select(Entity).where(Entity.id == uuid.UUID(ent_id_str))
            ent_obj = (await db.execute(ent_stmt)).scalar_one_or_none()
            if ent_obj:
                shared_entity_details.append({
                    "entity": ent_obj,
                    "other_cases": [c.replace("case_", "") for c in neighbor_cases],
                })
            for nc in neighbor_cases:
                connected_cases_set.add(nc.replace("case_", ""))

    # 4. Louvain Community Detection on Case-Projection Graph
    assigned_cluster_id: uuid.UUID | None = None
    cluster_cases_list: list[str] = []

    if connected_cases_set:
        # Build projected case-to-case graph
        case_nodes = [n for n, d in B.nodes(data=True) if d.get("bipartite") == 0]
        P = nx.bipartite.projected_graph(B, case_nodes)

        # Detect communities using python-louvain
        if len(P.nodes) > 1 and len(P.edges) > 0:
            partition = community_louvain.best_partition(P)
            current_community_id = partition.get(current_case_node)

            # Find all cases in current community
            community_cases = [
                n.replace("case_", "")
                for n, comm in partition.items()
                if comm == current_community_id
            ]
            if len(community_cases) >= 2:
                cluster_cases_list = community_cases

                # Check if any case in the cluster already has a cluster_id
                stmt_cases = select(Case).where(Case.id.in_([uuid.UUID(cid) for cid in community_cases]))
                db_cases = list((await db.execute(stmt_cases)).scalars().all())

                existing_cluster_id = next((c.cluster_id for c in db_cases if c.cluster_id is not None), None)

                if existing_cluster_id:
                    assigned_cluster_id = existing_cluster_id
                else:
                    # Create new Cluster record
                    new_cluster = Cluster(id=uuid.uuid4())
                    db.add(new_cluster)
                    await db.flush()
                    assigned_cluster_id = new_cluster.id

                # Assign cluster_id to all member cases
                for c in db_cases:
                    c.cluster_id = assigned_cluster_id
                await db.flush()
                logger.info(f"Assigned Cluster #{str(assigned_cluster_id)[:8]} with {len(community_cases)} linked cases.")

    # 5. Build Structured Graph Signals
    graph_signals: list[dict[str, Any]] = []

    if shared_entity_details:
        for detail in shared_entity_details:
            ent = detail["entity"]
            other_cases = detail["other_cases"]
            geo = enrich_entity_geography(ent.type, ent.value)

            graph_signals.append({
                "type": "entity_link",
                "confidence": 1.0,
                "excerpt": (
                    f"Shared {ent.type.upper()} '{ent.value}' connects this case with "
                    f"{len(other_cases)} prior case(s) ({', '.join(f'#{cid[:8]}' for cid in other_cases[:3])})"
                    f"{f' [Cluster #{str(assigned_cluster_id)[:8]}]' if assigned_cluster_id else ''}"
                ),
                "source": "deterministic",
                "model": None,
                "metadata": {
                    "entity_id": str(ent.id),
                    "entity_type": ent.type,
                    "entity_value": ent.value,
                    "linked_case_ids": other_cases,
                    "cluster_id": str(assigned_cluster_id) if assigned_cluster_id else None,
                    "cluster_size": len(cluster_cases_list),
                    "geography": geo,
                },
            })
    else:
        graph_signals.append({
            "type": "entity_link",
            "confidence": 0.0,
            "excerpt": "No prior case connections found for extracted identifiers.",
            "source": "deterministic",
            "model": None,
            "metadata": {"cluster_id": None, "linked_case_ids": []},
        })

    # 6. Format Graph Topology Payload for API / Frontend
    nodes = []
    edges = []

    # Case nodes
    nodes.append({
        "id": str(case.id),
        "type": "case",
        "label": f"Case #{str(case.id)[:8]}",
        "is_current": True,
        "status": case.status,
    })

    for cid in connected_cases_set:
        nodes.append({
            "id": cid,
            "type": "case",
            "label": f"Case #{cid[:8]}",
            "is_current": False,
        })

    # Entity nodes
    for ent_node in linked_entity_nodes:
        ent_id_str = B.nodes[ent_node]["entity_id"]
        ent_stmt = select(Entity).where(Entity.id == uuid.UUID(ent_id_str))
        ent_obj = (await db.execute(ent_stmt)).scalar_one_or_none()
        if ent_obj:
            geo = enrich_entity_geography(ent_obj.type, ent_obj.value)
            nodes.append({
                "id": f"entity_{ent_id_str}",
                "type": "entity",
                "entity_type": ent_obj.type,
                "label": f"{ent_obj.type.upper()}: {ent_obj.value}",
                "on_watchlist": ent_obj.on_watchlist,
                "geography": geo,
            })
            # Edges
            for c_neighbor in B.neighbors(ent_node):
                edges.append({
                    "source": c_neighbor.replace("case_", ""),
                    "target": f"entity_{ent_id_str}",
                    "relation": "references",
                })

    graph_topology = {
        "case_id": str(case.id),
        "cluster_id": str(assigned_cluster_id) if assigned_cluster_id else None,
        "cluster_size": len(cluster_cases_list),
        "nodes": nodes,
        "edges": edges,
    }

    return assigned_cluster_id, graph_signals, graph_topology
