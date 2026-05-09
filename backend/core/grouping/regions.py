from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from statistics import median
from typing import Any

from backend.core.extraction.geometry import bbox_union, normalize_bbox
from backend.core.grouping.adaptive import AdaptiveMetrics, compute_adaptive_metrics
from backend.core.grouping.artifacts import save_regions_artifact
from backend.core.reading_graph.ordering import build_reading_graph
from backend.models import Block, Document, Page, ParseTrace, Region, UnknownRegion
from backend.storage.artifacts import ArtifactStore

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class RegionCluster:
    page_index: int
    blocks: list[Block] = field(default_factory=list)
    pair_scores: list[float] = field(default_factory=list)
    pair_reasons: list[list[str]] = field(default_factory=list)

    @property
    def confidence(self) -> float:
        if not self.blocks:
            return 0.0
        if self.pair_scores:
            cohesion = sum(self.pair_scores) / len(self.pair_scores)
        else:
            cohesion = _singleton_confidence(self.blocks[0])
        size_bonus = min(0.15 * max(len(self.blocks) - 1, 0), 0.3)
        return max(0.0, min(cohesion + size_bonus, 1.0))


@dataclass(slots=True)
class RegionBuildResult:
    regions: list[Region]
    unknown_regions: list[UnknownRegion]
    debug_pages: list[dict[str, Any]]


def form_regions(document: Document, *, store: ArtifactStore | None = None) -> Document:
    prepared = document if document.reading_order_nodes else build_reading_graph(document)
    grouped = prepared.model_copy(deep=True)
    grouped.regions = []
    grouped.unknown_regions = []

    metrics = compute_adaptive_metrics(grouped)
    block_lookup = _block_lookup(grouped)
    pages_debug: list[dict[str, Any]] = []
    regions: list[Region] = []
    unknown_regions: list[UnknownRegion] = []
    region_trace = ParseTrace(
        document_id=grouped.document_id,
        stage="grouping",
        event="regions_formed",
        created_at=datetime.now(timezone.utc),
        details={"page_count": grouped.page_count, "adaptive_metrics": metrics.to_dict()},
    )

    clusters = _cluster_blocks(grouped, block_lookup, metrics)
    page_lookup = {page.page_index: page for page in grouped.pages}
    for cluster_index, cluster in enumerate(clusters):
        page_debug = _finalize_cluster(
            cluster,
            cluster_index=cluster_index,
            regions=regions,
            unknown_regions=unknown_regions,
            trace_id=region_trace.trace_id,
            page_lookup=page_lookup,
        )
        pages_debug.append(page_debug)

    grouped.regions = regions
    grouped.unknown_regions = unknown_regions
    grouped.traces.append(region_trace)
    grouped.metadata = dict(grouped.metadata)
    grouped.metadata["regions"] = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "region_count": len(regions),
        "unknown_region_count": len(unknown_regions),
        "adaptive_metrics": metrics.to_dict(),
        "pages": pages_debug,
        "trace_id": region_trace.trace_id,
    }
    LOGGER.debug(
        "regions formed document=%s regions=%s unknown=%s",
        grouped.document_id,
        len(regions),
        len(unknown_regions),
    )
    if store is not None:
        save_regions_artifact(store, grouped)
    return grouped


def _block_lookup(document: Document) -> dict[str, Block]:
    lookup: dict[str, Block] = {}
    for page in document.pages:
        for block in page.blocks:
            lookup[block.block_id] = block
    return lookup


def _cluster_blocks(document: Document, block_lookup: dict[str, Block], metrics: AdaptiveMetrics) -> list[RegionCluster]:
    clusters: list[RegionCluster] = []
    nodes_by_page: dict[int, list[str]] = defaultdict(list)
    for node in sorted(document.reading_order_nodes, key=lambda item: item.order_index):
        nodes_by_page[node.page_index].append(node.block_id)

    for page in document.pages:
        ordered_block_ids = nodes_by_page.get(page.page_index, [])
        ordered_blocks = [block_lookup[block_id] for block_id in ordered_block_ids if block_id in block_lookup]
        if not ordered_blocks:
            continue
        current = RegionCluster(page_index=page.page_index, blocks=[ordered_blocks[0]])
        for previous, current_block in zip(ordered_blocks, ordered_blocks[1:]):
            score, reasons = _continuity_score(previous, current_block, page)
            vertical_gap = max(0.0, current_block.bbox.y0 - previous.bbox.y1)
            adaptive_break_gap = max(metrics.median_vertical_gap * 4.0, (page.height or metrics.page_height) * 0.08)
            if vertical_gap > adaptive_break_gap:
                score = 0.0
                reasons.append(f"adaptive_break_gap={round(vertical_gap, 2)}")
            if score >= 0.56:
                current.blocks.append(current_block)
                current.pair_scores.append(score)
                current.pair_reasons.append(reasons)
            else:
                clusters.append(current)
                current = RegionCluster(page_index=page.page_index, blocks=[current_block])
        clusters.append(current)
    return clusters


def _finalize_cluster(
    cluster: RegionCluster,
    *,
    cluster_index: int,
    regions: list[Region],
    unknown_regions: list[UnknownRegion],
    trace_id: str,
    page_lookup: dict[int, Page],
) -> dict[str, Any]:
    page_index = cluster.page_index
    block_ids = [block.block_id for block in cluster.blocks]
    cluster_bbox = bbox_union(block.bbox for block in cluster.blocks)
    if cluster_bbox is None:
        return {"page_index": page_index, "cluster_index": cluster_index, "skipped": True}
    page = page_lookup.get(page_index)
    if page is None:
        return {"page_index": page_index, "cluster_index": cluster_index, "skipped": True}
    normalized_bbox = normalize_bbox(cluster_bbox, page_width=page.width or 1.0, page_height=page.height or 1.0)
    debug = {
        "page_index": page_index,
        "cluster_index": cluster_index,
        "block_ids": block_ids,
        "pair_scores": [round(score, 4) for score in cluster.pair_scores],
        "pair_reasons": cluster.pair_reasons,
        "confidence": round(cluster.confidence, 4),
    }
    if cluster.confidence < 0.5 or len(cluster.blocks) == 1:
        unknown_regions.append(
            UnknownRegion(
                unknown_region_id=f"unknown_p{page_index:04d}_u{cluster_index:04d}",
                page_index=page_index,
                bbox=cluster_bbox,
                raw_bbox=cluster_bbox,
                normalized_bbox=normalized_bbox,
                reason=_unknown_reason(cluster),
                block_ids=block_ids,
                trace_ids=[trace_id],
            )
        )
        debug["kind"] = "unknown"
        debug["reason"] = _unknown_reason(cluster)
    else:
        regions.append(
            Region(
                region_id=f"region_p{page_index:04d}_r{cluster_index:04d}",
                page_index=page_index,
                bbox=cluster_bbox,
                raw_bbox=cluster_bbox,
                normalized_bbox=normalized_bbox,
                block_ids=block_ids,
                confidence=round(cluster.confidence, 4),
                trace_ids=[trace_id],
            )
        )
        debug["kind"] = "region"
    return debug


def _continuity_score(previous: Block, current: Block, page) -> tuple[float, list[str]]:
    page_width = page.width or 1.0
    page_height = page.height or 1.0
    vertical_gap = max(0.0, current.bbox.y0 - previous.bbox.y1)
    gap_limit = max(page_height * 0.05, 18.0)
    spacing_score = max(0.0, 1.0 - min(vertical_gap / gap_limit, 1.0))
    x_shift = abs(current.bbox.x0 - previous.bbox.x0)
    alignment_limit = max(page_width * 0.12, 18.0)
    alignment_score = max(0.0, 1.0 - min(x_shift / alignment_limit, 1.0))
    typography_score = _typography_continuity(previous, current)
    width_score = max(0.0, 1.0 - min(abs(current.bbox.width - previous.bbox.width) / max(page_width * 0.2, 24.0), 1.0))
    score = (0.4 * spacing_score) + (0.25 * alignment_score) + (0.25 * typography_score) + (0.1 * width_score)
    reasons = [
        f"spacing={round(spacing_score, 3)}",
        f"alignment={round(alignment_score, 3)}",
        f"typography={round(typography_score, 3)}",
        f"width={round(width_score, 3)}",
        f"gap={round(vertical_gap, 2)}",
    ]
    return max(0.0, min(score, 1.0)), reasons


def _typography_continuity(previous: Block, current: Block) -> float:
    prev_signature = _block_signature(previous)
    curr_signature = _block_signature(current)
    if not prev_signature and not curr_signature:
        return 0.5
    if prev_signature == curr_signature:
        return 1.0
    family_score = 1.0 if prev_signature[0] and prev_signature[0] == curr_signature[0] else 0.55
    size_delta = abs(prev_signature[1] - curr_signature[1])
    size_score = max(0.0, 1.0 - min(size_delta / 5.0, 1.0))
    return max(0.0, min((family_score * 0.6) + (size_score * 0.4), 1.0))


def _block_signature(block: Block) -> tuple[str, float]:
    spans = [span for line in block.lines for span in line.spans]
    if not spans:
        return "", 0.0
    font_names = [span.font_name for span in spans if span.font_name]
    font_sizes = [span.font_size for span in spans if span.font_size is not None]
    font_name = font_names[0] if font_names else ""
    font_size = float(median(font_sizes)) if font_sizes else 0.0
    return font_name, font_size


def _singleton_confidence(block: Block) -> float:
    line_count = len(block.lines)
    span_count = sum(len(line.spans) for line in block.lines)
    typography = _block_signature(block)
    typography_score = 0.75 if typography[0] else 0.45
    density_score = max(0.35, min((line_count * 0.15) + (span_count * 0.05), 0.8))
    return max(0.0, min((typography_score * 0.6) + (density_score * 0.4), 1.0))


def _unknown_reason(cluster: RegionCluster) -> str:
    if len(cluster.blocks) == 1:
        block = cluster.blocks[0]
        if len(block.lines) <= 1:
            return "isolated block with weak spatial continuity"
        return "single block cluster with limited grouping evidence"
    if cluster.pair_scores and sum(cluster.pair_scores) / len(cluster.pair_scores) < 0.5:
        return "cluster coherence below region threshold"
    return "insufficient continuity to justify region formation"
