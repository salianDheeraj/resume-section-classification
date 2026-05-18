from __future__ import annotations

import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from statistics import median
from typing import Any

from backend.core.reading_graph.artifacts import save_ordered_artifact
from backend.models import Block, Document, Page, ParseTrace, ReadingOrderNode, FlowRegime, TraversalState, TraversalDecisionTrace
from backend.storage.artifacts import ArtifactStore

LOGGER = logging.getLogger(__name__)


def build_reading_graph(document: Document, *, store: ArtifactStore | None = None) -> Document:
    """
    Reconstruct reading traversal graph.

    When layout_topology is present, performs zoned traversal (intra-zone then
    inter-zone via explicit TopologyEdges). Otherwise falls back to deterministic
    geometric band ordering so the function remains useful for tests and upstream
    code that hasn't run topology reconstruction yet.
    """
    if document.layout_topology and document.layout_topology.zones:
        return _build_zoned_reading_graph(document, store=store)
    return _build_geometric_reading_graph(document, store=store)


def _build_zoned_reading_graph(document: Document, *, store: ArtifactStore | None = None) -> Document:
    ordered = document.model_copy(deep=True)
    ordered_nodes: list[ReadingOrderNode] = []
    traversal_traces: list[TraversalDecisionTrace] = []
    
    trace = ParseTrace(
        document_id=ordered.document_id,
        stage="reading_graph",
        event="zoned_reading_order_reconstructed",
        created_at=datetime.now(timezone.utc),
        details={"page_count": ordered.page_count},
    )

    # Build lookup structures
    zone_lookup = {z.zone_id: z for z in ordered.layout_topology.zones}
    edge_lookup = {e.source_zone_id: e for e in ordered.layout_topology.edges}
    region_lookup = {r.region_id: r for r in ordered.regions}
    
    # Initialize Traversal
    current_zone = ordered.layout_topology.zones[0]
    state = TraversalState(
        current_zone_id=current_zone.zone_id,
        current_regime=current_zone.regime,
        traversal_history=[],
        active_column_context=None
    )
    
    global_order = 0
    previous_node: ReadingOrderNode | None = None
    
    visited_zones = set()

    while current_zone and current_zone.zone_id not in visited_zones:
        visited_zones.add(current_zone.zone_id)
        state.traversal_history.append(current_zone.zone_id)
        
        # 1. Intra-zone traversal
        zone_regions = []
        for rid in current_zone.region_ids:
            if rid in region_lookup:
                zone_regions.append(region_lookup[rid])
                
        # Determine intra-zone sorting based on FlowRegime
        if current_zone.regime == FlowRegime.COLUMNAR_FLOW_ZONE:
            # Columns read top-to-bottom strictly
            zone_regions.sort(key=lambda r: r.bbox.y0)
            state.active_column_context = current_zone.zone_id
        elif current_zone.regime == FlowRegime.FLOATING_ISLAND_ZONE:
            # Floating zones are self-contained
            zone_regions.sort(key=lambda r: (r.bbox.y0, r.bbox.x0))
            state.active_column_context = None
        else:
            # Linear flow
            zone_regions.sort(key=lambda r: (r.bbox.y0, r.bbox.x0))
            state.active_column_context = None

        # Build nodes for this zone
        for region in zone_regions:
            for block_id in region.block_ids:
                node = ReadingOrderNode(
                    block_id=block_id,
                    page_index=region.page_index,
                    order_index=global_order,
                    bbox=region.bbox, # We could use block bbox but using region bbox for node simplicity
                    raw_bbox=region.raw_bbox or region.bbox,
                    normalized_bbox=region.normalized_bbox,
                    child_node_ids=[],
                    trace_ids=[trace.trace_id],
                )
                if previous_node is not None:
                    previous_node.child_node_ids.append(node.node_id)
                ordered_nodes.append(node)
                previous_node = node
                global_order += 1

        # 2. Inter-zone Traversal
        edge = edge_lookup.get(current_zone.zone_id)
        if edge and edge.target_zone_id in zone_lookup:
            next_zone = zone_lookup[edge.target_zone_id]
            
            # Record Traversal Decision
            state_before = state.model_dump(mode="json")
            state.current_zone_id = next_zone.zone_id
            state.current_regime = next_zone.regime
            state_after = state.model_dump(mode="json")
            
            traversal_traces.append(
                TraversalDecisionTrace(
                    current_zone=current_zone.zone_id,
                    candidate_edges=[edge.target_zone_id],
                    selected_edge=edge.target_zone_id,
                    selection_reason=edge.traversal_reason,
                    state_before=state_before,
                    state_after=state_after
                )
            )
            current_zone = next_zone
        else:
            current_zone = None

    ordered.reading_order_nodes = ordered_nodes
    ordered.traversal_traces = traversal_traces
    ordered.traces.append(trace)
    
    ordered.metadata = dict(ordered.metadata)
    ordered.metadata["reading_graph"] = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "page_count": ordered.page_count,
        "node_count": len(ordered_nodes),
        "trace_id": trace.trace_id,
    }
    
    LOGGER.debug("zoned reading graph built document=%s nodes=%s", ordered.document_id, len(ordered_nodes))
    if store is not None:
        save_ordered_artifact(store, ordered)
    return ordered


def _build_geometric_reading_graph(document: Document, *, store: ArtifactStore | None = None) -> Document:
    """
    Geometric fallback: orders blocks by y-band then left-to-right.
    Used when layout_topology has not been reconstructed (tests, early pipeline stages).
    """
    ordered = document.model_copy(deep=True)
    ordered_nodes: list[ReadingOrderNode] = []

    trace = ParseTrace(
        document_id=ordered.document_id,
        stage="reading_graph",
        event="geometric_reading_order_reconstructed",
        created_at=datetime.now(timezone.utc),
        details={"page_count": ordered.page_count, "mode": "geometric_fallback"},
    )

    previous_node: ReadingOrderNode | None = None
    global_order = 0

    for page in ordered.pages:
        blocks = list(page.blocks)
        if not blocks:
            continue

        # Band ordering: group blocks by y-proximity, then left-to-right within band
        y_tolerance, _ = _estimate_tolerances_geo(page, blocks)
        bands = _group_into_bands(blocks, y_tolerance=y_tolerance)

        for band in bands:
            band.sort(key=lambda b: (b.bbox.x0, b.bbox.y0, b.block_index))
            for block in band:
                node = ReadingOrderNode(
                    node_id=f"ron_p{page.page_index:04d}_b{block.block_index:04d}",
                    block_id=block.block_id,
                    page_index=page.page_index,
                    order_index=global_order,
                    bbox=block.bbox,
                    raw_bbox=block.raw_bbox or block.bbox,
                    normalized_bbox=block.normalized_bbox,
                    child_node_ids=[],
                    trace_ids=[trace.trace_id],
                )
                if previous_node is not None:
                    previous_node.child_node_ids.append(node.node_id)
                ordered_nodes.append(node)
                previous_node = node
                global_order += 1

    ordered.reading_order_nodes = ordered_nodes
    ordered.traces.append(trace)
    ordered.metadata = dict(ordered.metadata)
    ordered.metadata["reading_graph"] = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "page_count": ordered.page_count,
        "node_count": len(ordered_nodes),
        "trace_id": trace.trace_id,
    }

    LOGGER.debug("geometric reading graph built document=%s nodes=%s", ordered.document_id, len(ordered_nodes))
    if store is not None:
        save_ordered_artifact(store, ordered)
    return ordered


def _estimate_tolerances_geo(page: Page, blocks: list[Block]) -> tuple[float, float]:
    page_height = page.height or 1.0
    page_width = page.width or 1.0
    heights = [max(block.bbox.height, 1.0) for block in blocks]
    widths = [max(block.bbox.width, 1.0) for block in blocks]
    y_tolerance = max(page_height * 0.02, median(heights) * 0.55, 4.0)
    x_tolerance = max(page_width * 0.02, median(widths) * 0.25, 4.0)
    return y_tolerance, x_tolerance


def _group_into_bands(blocks: list[Block], *, y_tolerance: float) -> list[list[Block]]:
    bands: list[list[Block]] = []
    band_tops: list[float] = []
    for block in sorted(blocks, key=lambda b: (b.bbox.y0, b.bbox.x0, b.block_index)):
        placed = False
        for band_index, top in enumerate(band_tops):
            if abs(block.bbox.y0 - top) <= y_tolerance:
                bands[band_index].append(block)
                band_tops[band_index] = min(band_tops[band_index], block.bbox.y0)
                placed = True
                break
        if not placed:
            bands.append([block])
            band_tops.append(block.bbox.y0)
    bands.sort(key=lambda band: min(b.bbox.y0 for b in band))
    return bands
