"""Visualization tools for region grouping decisions.

Generates debug payloads and visual representations of:
- Region boundaries
- Grouping decisions and confidence
- Orphan block detection
- Indentation patterns
"""

from __future__ import annotations

from typing import Any

from backend.core.grouping.adaptive import AdaptiveMetrics
from backend.models import Block, Document, Region, UnknownRegion


def build_grouping_visualization(
    document: Document,
    metrics: AdaptiveMetrics,
    regions: list[Region],
    unknown_regions: list[UnknownRegion],
) -> dict[str, Any]:
    """Build comprehensive visualization of grouping decisions.
    
    Args:
        document: The document being processed.
        metrics: Adaptive metrics used for grouping.
        regions: Formed regions.
        unknown_regions: Orphan/unknown regions.
    
    Returns:
        Visualization payload for debugging overlay.
    """
    pages_viz = []
    for page in document.pages:
        page_viz = _build_page_visualization(page, metrics, regions, unknown_regions)
        pages_viz.append(page_viz)

    return {
        "metadata": {
            "document_id": document.document_id,
            "total_regions": len(regions),
            "total_unknowns": len(unknown_regions),
            "adaptive_metrics": metrics.to_dict(),
        },
        "pages": pages_viz,
    }


def _build_page_visualization(
    page: Any, metrics: AdaptiveMetrics, regions: list[Region], unknown_regions: list[UnknownRegion]
) -> dict[str, Any]:
    """Visualize a single page's grouping."""
    page_regions = [r for r in regions if r.page_index == page.page_index]
    page_unknowns = [u for u in unknown_regions if u.page_index == page.page_index]

    region_overlays = []
    for region in page_regions:
        region_overlays.append(
            {
                "type": "region",
                "region_id": region.region_id,
                "bbox": _bbox_to_dict(region.bbox),
                "confidence": region.confidence or 0.0,
                "block_count": len(region.block_ids),
                "color": _confidence_color(region.confidence or 0.5),
                "label": f"Region {region.region_id[-4:]} ({region.confidence or 0.5:.2f})",
            }
        )

    unknown_overlays = []
    for unknown in page_unknowns:
        unknown_overlays.append(
            {
                "type": "unknown",
                "region_id": unknown.unknown_region_id,
                "bbox": _bbox_to_dict(unknown.bbox),
                "block_count": len(unknown.block_ids),
                "reason": unknown.reason or "unknown",
                "color": "#FF6B6B",
                "label": f"Orphan {unknown.unknown_region_id[-4:]}",
            }
        )

    block_overlays = []
    for block in page.blocks:
        is_orphan = any(block.block_id in u.block_ids for u in page_unknowns)
        is_grouped = any(block.block_id in r.block_ids for r in page_regions)
        if is_orphan:
            status = "orphan"
            color = "#FF6B6B"
        elif is_grouped:
            status = "grouped"
            color = "#51CF66"
        else:
            status = "unassigned"
            color = "#FFD93D"
        block_overlays.append(
            {
                "block_id": block.block_id,
                "bbox": _bbox_to_dict(block.bbox),
                "status": status,
                "color": color,
                "text_preview": (block.text[:30] + "...") if block.text else "",
            }
        )

    indentation_patterns = _analyze_indentation_patterns(page, metrics)

    return {
        "page_index": page.page_index,
        "width": page.width or 612.0,
        "height": page.height or 792.0,
        "region_count": len(page_regions),
        "unknown_count": len(page_unknowns),
        "regions": region_overlays,
        "unknowns": unknown_overlays,
        "blocks": block_overlays,
        "indentation_patterns": indentation_patterns,
        "gaps_analysis": _analyze_vertical_gaps(page, metrics),
    }


def _analyze_indentation_patterns(page: Any, metrics: AdaptiveMetrics) -> dict[str, Any]:
    """Analyze indentation continuity patterns on a page."""
    if not page.blocks:
        return {"pattern_count": 0, "patterns": []}

    x_positions = [block.bbox.x0 for block in page.blocks]
    blocks_by_indent = {}
    for block, x0 in zip(page.blocks, x_positions):
        indent_bucket = round(x0 / max(metrics.mean_x_indent * 0.5, 10.0)) * max(metrics.mean_x_indent * 0.5, 10.0)
        if indent_bucket not in blocks_by_indent:
            blocks_by_indent[indent_bucket] = []
        blocks_by_indent[indent_bucket].append(block.block_id)

    patterns = [
        {"indent_x0": x0, "count": len(block_ids), "block_ids": block_ids} for x0, block_ids in sorted(blocks_by_indent.items())
    ]
    return {"pattern_count": len(patterns), "patterns": patterns}


def _analyze_vertical_gaps(page: Any, metrics: AdaptiveMetrics) -> dict[str, Any]:
    """Analyze vertical gap distribution on a page."""
    blocks = sorted(page.blocks, key=lambda b: (b.bbox.y0, b.bbox.x0))
    gaps = []
    for previous, current in zip(blocks, blocks[1:]):
        gap = max(0.0, current.bbox.y0 - previous.bbox.y1)
        size_category = _categorize_gap(gap, metrics)
        gaps.append(
            {
                "gap": round(gap, 2),
                "from_block": previous.block_id[-4:],
                "to_block": current.block_id[-4:],
                "category": size_category,
            }
        )

    gap_stats = {
        "total_gaps": len(gaps),
        "avg_gap": round(sum(g["gap"] for g in gaps) / len(gaps), 2) if gaps else 0.0,
        "gaps": gaps,
    }
    return gap_stats


def _categorize_gap(gap: float, metrics: AdaptiveMetrics) -> str:
    """Categorize a vertical gap relative to adaptive thresholds."""
    if gap <= metrics.q25_vertical_gap:
        return "tight"
    elif gap <= metrics.median_vertical_gap:
        return "normal"
    elif gap <= metrics.q75_vertical_gap:
        return "loose"
    else:
        return "large_break"


def _confidence_color(confidence: float) -> str:
    """Map confidence score (0.0-1.0) to a color.
    
    Args:
        confidence: Confidence score from 0.0 to 1.0.
    
    Returns:
        Hex color code.
    """
    if confidence >= 0.85:
        return "#51CF66"
    elif confidence >= 0.70:
        return "#94D82D"
    elif confidence >= 0.55:
        return "#FFD93D"
    else:
        return "#FF922B"


def _bbox_to_dict(bbox: Any) -> dict[str, float]:
    """Convert BoundingBox to dict for JSON serialization."""
    return {
        "x0": round(bbox.x0, 2),
        "y0": round(bbox.y0, 2),
        "x1": round(bbox.x1, 2),
        "y1": round(bbox.y1, 2),
        "width": round(bbox.width, 2),
        "height": round(bbox.height, 2),
    }


def build_orphan_analysis(unknown_regions: list[UnknownRegion], document: Document) -> dict[str, Any]:
    """Analyze characteristics of orphan/unknown regions.
    
    Args:
        unknown_regions: Orphan regions detected during grouping.
        document: The document.
    
    Returns:
        Comprehensive orphan analysis for debugging.
    """
    orphan_stats = {
        "total_orphans": len(unknown_regions),
        "by_reason": {},
        "by_page": {},
        "by_size": {"small": 0, "medium": 0, "large": 0},
        "details": [],
    }

    for orphan in unknown_regions:
        reason = orphan.reason or "unknown"
        orphan_stats["by_reason"][reason] = orphan_stats["by_reason"].get(reason, 0) + 1
        orphan_stats["by_page"][orphan.page_index] = orphan_stats["by_page"].get(orphan.page_index, 0) + 1

        size_category = "large" if orphan.bbox.height > 30.0 else "medium" if orphan.bbox.height > 12.0 else "small"
        orphan_stats["by_size"][size_category] += 1

        block_lookup = {}
        for page in document.pages:
            for block in page.blocks:
                block_lookup[block.block_id] = block

        orphan_details = {
            "orphan_id": orphan.unknown_region_id,
            "page_index": orphan.page_index,
            "bbox": _bbox_to_dict(orphan.bbox),
            "block_count": len(orphan.block_ids),
            "reason": reason,
            "size_category": size_category,
            "blocks": [
                {
                    "block_id": bid,
                    "text": (block_lookup.get(bid).text[:40] + "...") if bid in block_lookup and block_lookup[bid].text else "",
                    "height": round(block_lookup[bid].bbox.height, 2) if bid in block_lookup else 0.0,
                }
                for bid in orphan.block_ids[:3]
            ],
        }
        orphan_stats["details"].append(orphan_details)

    return orphan_stats
