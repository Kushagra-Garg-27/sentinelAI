"""
Graph Intelligence module — architecture.md Section 5.4.

Includes geospatial enrichment (internal capability, NOT a standalone agent).
Responsibilities:
- Extract entities (phone, upi, bank_account) via regex.
- Normalize entity representations.
- Link entities across cases.
- Build bipartite case-entity graph.
- Detect multi-case fraud clusters (Louvain community detection).
- Annotate entities with geographic attributes (telecom circle, bank state).
"""

from typing import Any
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.graph_intelligence.entity_extractor import (
    extract_entities_from_case,
    extract_ifsc_codes,
)
from sentinel.agents.graph_intelligence.geo_enricher import enrich_entity_geography
from sentinel.agents.graph_intelligence.graph_builder import (
    compute_clusters_and_cross_links,
    link_case_entities,
)
from sentinel.models.case import Case


async def analyze_graph(
    case: Case,
    db: AsyncSession,
    skip_extraction: bool = False,
) -> tuple[uuid.UUID | None, list[dict[str, Any]], dict[str, Any]]:
    """
    Execute Graph Intelligence on a Case:
    1. Optionally extracts and persists entities (when called standalone outside the LangGraph node).
    2. Builds network graph, detects cross-case links, runs Louvain community detection, and enriches geo metadata.
    3. Emits structured graph signals with cross-case linkage provenance.
    """
    if not skip_extraction:
        await link_case_entities(case, db)

    # Compute cross-case clusters and graph signals
    cluster_id, graph_signals, graph_topology = await compute_clusters_and_cross_links(case, db)

    return cluster_id, graph_signals, graph_topology


__all__ = [
    "analyze_graph",
    "compute_clusters_and_cross_links",
    "enrich_entity_geography",
    "extract_entities_from_case",
    "extract_ifsc_codes",
    "link_case_entities",
]
