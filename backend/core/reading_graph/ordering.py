from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from statistics import median
from typing import Any

from backend.core.extraction.geometry import bbox_union
from backend.core.reading_graph.artifacts import save_ordered_artifact
from backend.models import Block, Document, Page, ParseTrace, ReadingOrderNode, Span
from backend.storage.artifacts import ArtifactStore

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class OrderedBlockRecord:
    block: Block
    band_index: int
    score_from_previous: float = 0.0
    reasons_from_previous: list[str] = field(default_factory=list)


@dataclass(slots=True)
class PageOrderingDebug:
    page_index: int
    y_tolerance: float
    x_tolerance: float
    bands: list[dict[str, Any]] = field(default_factory=list)
    ordered_block_ids: list[str] = field(default_factory=list)
    edges: list[dict[str, Any]] = field(default_factory=list)


def build_reading_graph(document: Document, *, store: ArtifactStore | None = None) -> Document:
    ordered = document.model_copy(deep=True)
    ordered_nodes: list[ReadingOrderNode] = []
    page_debug: list[dict[str, Any]] = []
    trace = ParseTrace(
        document_id=ordered.document_id,
        stage="reading_graph",
        event="reading_order_reconstructed",
        created_at=datetime.now(timezone.utc),
        details={"page_count": ordered.page_count},
    )

    previous_node: ReadingOrderNode | None = None
    global_order = 0
    for page in ordered.pages:
        debug, records = _order_page_blocks(page)
        page.metadata = dict(page.metadata)
        debug_payload = asdict(debug)
        page.metadata["reading_order"] = debug_payload
        page_debug.append(debug_payload)
        for record in records:
            block = record.block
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
        "pages": page_debug,
        "trace_id": trace.trace_id,
    }
    LOGGER.debug("reading graph built document=%s nodes=%s", ordered.document_id, len(ordered_nodes))
    if store is not None:
        save_ordered_artifact(store, ordered)
    return ordered


def _order_page_blocks(page: Page) -> tuple[PageOrderingDebug, list[OrderedBlockRecord]]:
    blocks = [block for block in page.blocks]
    if not blocks:
        debug = PageOrderingDebug(page_index=page.page_index, y_tolerance=0.0, x_tolerance=0.0)
        return debug, []

    y_tolerance, x_tolerance = _estimate_tolerances(page, blocks)
    bands = _group_blocks_into_bands(blocks, y_tolerance=y_tolerance)
    ordered_records: list[OrderedBlockRecord] = []
    band_debug: list[dict[str, Any]] = []

    for band_index, band in enumerate(bands):
        band.sort(key=lambda block: (block.bbox.x0, block.bbox.y0, block.block_index))
        band_records: list[OrderedBlockRecord] = []
        for block in band:
            band_records.append(OrderedBlockRecord(block=block, band_index=band_index))
        for previous, current in zip(band_records, band_records[1:]):
            score, reasons = _adjacency_score(previous.block, current.block, page, y_tolerance=y_tolerance, x_tolerance=x_tolerance)
            current.score_from_previous = score
            current.reasons_from_previous = reasons
        ordered_records.extend(band_records)
        band_debug.append(
            {
                "band_index": band_index,
                "block_ids": [block.block_id for block in band],
                "bbox": bbox_union(block.bbox for block in band).model_dump(mode="json") if band else None,
            }
        )

    ordered_records.sort(key=lambda record: (record.band_index, record.block.bbox.x0, record.block.bbox.y0, record.block.block_index))
    edges = []
    for previous, current in zip(ordered_records, ordered_records[1:]):
        score, reasons = _adjacency_score(previous.block, current.block, page, y_tolerance=y_tolerance, x_tolerance=x_tolerance)
        edges.append(
            {
                "from_block_id": previous.block.block_id,
                "to_block_id": current.block.block_id,
                "score": round(score, 4),
                "inferred": score >= 0.65,
                "reasons": reasons,
            }
        )
    debug = PageOrderingDebug(
        page_index=page.page_index,
        y_tolerance=y_tolerance,
        x_tolerance=x_tolerance,
        bands=band_debug,
        ordered_block_ids=[record.block.block_id for record in ordered_records],
        edges=edges,
    )
    return debug, ordered_records


def _group_blocks_into_bands(blocks: list[Block], *, y_tolerance: float) -> list[list[Block]]:
    bands: list[list[Block]] = []
    band_tops: list[float] = []
    for block in sorted(blocks, key=lambda item: (item.bbox.y0, item.bbox.x0, item.block_index)):
        placed = False
        for band_index, top in enumerate(band_tops):
            if abs(block.bbox.y0 - top) <= y_tolerance or _vertical_overlap_ratio(block, bands[band_index][0]) >= 0.2:
                bands[band_index].append(block)
                band_tops[band_index] = min(band_tops[band_index], block.bbox.y0)
                placed = True
                break
        if not placed:
            bands.append([block])
            band_tops.append(block.bbox.y0)
    bands.sort(key=lambda band: min(block.bbox.y0 for block in band))
    return bands


def _estimate_tolerances(page: Page, blocks: list[Block]) -> tuple[float, float]:
    page_width = page.width or 1.0
    page_height = page.height or 1.0
    heights = [max(block.bbox.height, 1.0) for block in blocks]
    widths = [max(block.bbox.width, 1.0) for block in blocks]
    y_tolerance = max(page_height * 0.02, median(heights) * 0.55, 4.0)
    x_tolerance = max(page_width * 0.02, median(widths) * 0.25, 4.0)
    return y_tolerance, x_tolerance


def _adjacency_score(previous: Block, current: Block, page: Page, *, y_tolerance: float, x_tolerance: float) -> tuple[float, list[str]]:
    page_width = page.width or 1.0
    page_height = page.height or 1.0
    gap = max(0.0, current.bbox.y0 - previous.bbox.y1)
    vertical_score = max(0.0, 1.0 - min(gap / max(y_tolerance * 1.5, 1.0), 1.0))
    x_shift = abs(current.bbox.x0 - previous.bbox.x0)
    alignment_score = max(0.0, 1.0 - min(x_shift / max(x_tolerance * 1.5, 1.0), 1.0))
    overlap_ratio = _vertical_overlap_ratio(previous, current)
    typography_score = _typography_continuity(previous, current)
    score = (0.35 * vertical_score) + (0.25 * alignment_score) + (0.25 * typography_score) + (0.15 * overlap_ratio)
    reasons = [
        f"gap={round(gap, 2)}",
        f"vertical={round(vertical_score, 3)}",
        f"alignment={round(alignment_score, 3)}",
        f"typography={round(typography_score, 3)}",
        f"overlap={round(overlap_ratio, 3)}",
        f"page_width={round(page_width, 2)}",
        f"page_height={round(page_height, 2)}",
    ]
    return max(0.0, min(score, 1.0)), reasons


def _vertical_overlap_ratio(left: Block, right: Block) -> float:
    overlap = min(left.bbox.y1, right.bbox.y1) - max(left.bbox.y0, right.bbox.y0)
    if overlap <= 0:
        return 0.0
    smallest_height = max(min(left.bbox.height, right.bbox.height), 1.0)
    return max(0.0, min(overlap / smallest_height, 1.0))


def _typography_continuity(left: Block, right: Block) -> float:
    left_signature = _block_typography_signature(left)
    right_signature = _block_typography_signature(right)
    if not left_signature and not right_signature:
        return 0.5
    if left_signature == right_signature:
        return 1.0
    size_delta = abs(left_signature[1] - right_signature[1])
    family_score = 1.0 if left_signature[0] and left_signature[0] == right_signature[0] else 0.6
    size_score = max(0.0, 1.0 - min(size_delta / 4.0, 1.0))
    return max(0.0, min((family_score * 0.6) + (size_score * 0.4), 1.0))


def _block_typography_signature(block: Block) -> tuple[str, float]:
    spans = [span for line in block.lines for span in line.spans]
    if not spans:
        return "", 0.0
    font_names = [span.font_name for span in spans if span.font_name]
    font_sizes = [span.font_size for span in spans if span.font_size is not None]
    font_name = font_names[0] if font_names else ""
    font_size = float(median(font_sizes)) if font_sizes else 0.0
    return font_name, font_size
