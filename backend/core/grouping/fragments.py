"""Fragmented paragraph detection and recovery.

Identifies and repairs paragraphs that were split across multiple clusters
due to layout anomalies, spacing variations, or typographic changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.models import Block, Document, Region, UnknownRegion


@dataclass(slots=True)
class FragmentCandidate:
    """A potential paragraph fragment to be merged."""

    region_or_unknown_id: str
    block_ids: list[str]
    is_unknown: bool
    confidence: float
    reason: str


@dataclass(slots=True)
class FragmentRecoveryResult:
    """Result of fragmented paragraph recovery analysis."""

    detected_fragments: list[FragmentCandidate]
    merge_recommendations: list[dict[str, Any]]
    recovery_stats: dict[str, Any]


def detect_fragmented_paragraphs(document: Document) -> FragmentRecoveryResult:
    """Detect paragraphs fragmented across multiple regions.
    
    Uses geometric and typographic cues to identify content that logically
    belongs together but was split due to layout anomalies.
    
    Args:
        document: Document with regions already formed.
    
    Returns:
        FragmentRecoveryResult with detected fragments and recommendations.
    """
    if not document.regions and not document.unknown_regions:
        return FragmentRecoveryResult(
            detected_fragments=[],
            merge_recommendations=[],
            recovery_stats={"total_regions": 0, "total_unknowns": 0, "fragments_detected": 0},
        )

    block_lookup = _build_block_lookup(document)
    detected_fragments: list[FragmentCandidate] = []
    merge_recommendations: list[dict[str, Any]] = []

    all_regions = [
        (r.region_id, r.block_ids, False, r.confidence or 0.5)
        for r in document.regions
    ]
    all_regions.extend(
        (u.unknown_region_id, u.block_ids, True, 0.3)
        for u in document.unknown_regions
    )

    for idx, (region_id, block_ids, is_unknown, confidence) in enumerate(all_regions):
        if len(block_ids) <= 1:
            continue

        for block_id in block_ids:
            if block_id not in block_lookup:
                continue
            block = block_lookup[block_id]
            suspicious_reasons = _check_for_fragmentation_signals(block, document, block_id)
            if suspicious_reasons:
                candidate = FragmentCandidate(
                    region_or_unknown_id=region_id,
                    block_ids=block_ids,
                    is_unknown=is_unknown,
                    confidence=confidence,
                    reason=" + ".join(suspicious_reasons),
                )
                detected_fragments.append(candidate)
                break

    for fragment in detected_fragments:
        recommendations = _generate_merge_recommendations(fragment, document, block_lookup)
        merge_recommendations.extend(recommendations)

    recovery_stats = {
        "total_regions": len(document.regions),
        "total_unknowns": len(document.unknown_regions),
        "fragments_detected": len(detected_fragments),
        "merge_recommendations": len(merge_recommendations),
    }

    return FragmentRecoveryResult(
        detected_fragments=detected_fragments,
        merge_recommendations=merge_recommendations,
        recovery_stats=recovery_stats,
    )


def _check_for_fragmentation_signals(block: Block, document: Document, block_id: str) -> list[str]:
    """Check if a block shows signs of being a paragraph fragment.
    
    Signals:
    - Very short block (< 2 lines, < 50 chars)
    - Unusual typography (different from neighbors)
    - Orphaned/isolated positioning
    - Low confidence neighborhood
    """
    signals = []

    if len(block.lines) == 1 and len((block.text or "").strip()) < 50:
        signals.append("short_isolated_line")

    if len(block.lines) <= 2 and not _is_heading_block(block):
        block_height = block.bbox.height
        median_line_height = _get_page_median_line_height(document, block.bbox.y0)
        if block_height < median_line_height * 1.5:
            signals.append("undersized_fragment")

    has_orphan_neighbor = any(
        any(block_id in u.block_ids for u in document.unknown_regions)
        for block_id in [block_id]
    )
    if has_orphan_neighbor:
        signals.append("orphan_neighborhood")

    return signals


def _is_heading_block(block: Block) -> bool:
    """Determine if a block is likely a heading."""
    if len(block.lines) > 2:
        return False
    
    text = (block.text or "").strip().upper()
    text_len = len(text.split())
    if text_len > 6:
        return False
    
    font_sizes = [
        span.font_size
        for line in block.lines
        for span in line.spans
        if span.font_size is not None
    ]
    if font_sizes:
        avg_size = sum(font_sizes) / len(font_sizes)
        return avg_size > 12.5
    
    return False


def _get_page_median_line_height(document: Document, y_position: float) -> float:
    """Get median line height for the page containing y_position."""
    heights = []
    for page in document.pages:
        if page.height and 0 <= y_position <= page.height:
            for block in page.blocks:
                for line in block.lines:
                    height = line.bbox.height
                    if 2.0 <= height <= 100.0:
                        heights.append(height)
    
    if not heights:
        return 12.0
    
    heights.sort()
    return heights[len(heights) // 2]


def _generate_merge_recommendations(
    fragment: FragmentCandidate, document: Document, block_lookup: dict[str, Block]
) -> list[dict[str, Any]]:
    """Generate recommendations for merging fragmented paragraphs.
    
    Args:
        fragment: Detected fragment candidate.
        document: The document.
        block_lookup: Lookup table of blocks by ID.
    
    Returns:
        List of merge recommendations with confidence scores.
    """
    recommendations = []

    fragment_blocks = [block_lookup[bid] for bid in fragment.block_ids if bid in block_lookup]
    if not fragment_blocks:
        return recommendations

    fragment_y_range = (min(b.bbox.y0 for b in fragment_blocks), max(b.bbox.y1 for b in fragment_blocks))

    candidate_regions = []
    for region in document.regions:
        if region.region_id == fragment.region_or_unknown_id:
            continue
        region_blocks = [block_lookup[bid] for bid in region.block_ids if bid in block_lookup]
        if not region_blocks:
            continue
        region_y_range = (min(b.bbox.y0 for b in region_blocks), max(b.bbox.y1 for b in region_blocks))

        proximity_score = _compute_merge_proximity(fragment_y_range, region_y_range)
        typography_score = _compute_merge_typography_match(fragment_blocks, region_blocks)
        alignment_score = _compute_merge_alignment(fragment_blocks, region_blocks)

        if proximity_score > 0.3 or (typography_score > 0.7 and alignment_score > 0.6):
            confidence = (proximity_score * 0.4) + (typography_score * 0.35) + (alignment_score * 0.25)
            candidate_regions.append(
                {
                    "target_region_id": region.region_id,
                    "confidence": min(confidence, 1.0),
                    "reason": "typography_and_alignment_match"
                    if typography_score > 0.7
                    else "proximity_and_layout",
                    "proximity_score": proximity_score,
                    "typography_score": typography_score,
                    "alignment_score": alignment_score,
                }
            )

    recommendations = sorted(candidate_regions, key=lambda x: x["confidence"], reverse=True)[:3]
    return [
        {
            "fragment_region_id": fragment.region_or_unknown_id,
            "recommendation": r["target_region_id"],
            "confidence": round(r["confidence"], 4),
            "reason": r["reason"],
            "details": {
                "proximity_score": round(r["proximity_score"], 3),
                "typography_score": round(r["typography_score"], 3),
                "alignment_score": round(r["alignment_score"], 3),
            },
        }
        for r in recommendations
    ]


def _compute_merge_proximity(range1: tuple[float, float], range2: tuple[float, float]) -> float:
    """Compute proximity score between two vertical ranges.
    
    Close ranges in reading order are more likely to belong together.
    """
    y1_start, y1_end = range1
    y2_start, y2_end = range2

    gap = max(0.0, y2_start - y1_end)
    max_gap = 50.0

    if gap > max_gap:
        return 0.0
    return max(0.0, 1.0 - (gap / max_gap))


def _compute_merge_typography_match(blocks1: list[Block], blocks2: list[Block]) -> float:
    """Compute typography matching score between two block groups."""
    sig1 = _average_block_signature(blocks1)
    sig2 = _average_block_signature(blocks2)

    if not sig1 or not sig2:
        return 0.5

    font_match = 1.0 if sig1[0] == sig2[0] else 0.6
    size_delta = abs(sig1[1] - sig2[1])
    size_match = max(0.0, 1.0 - (size_delta / 5.0))

    return (font_match * 0.6) + (size_match * 0.4)


def _compute_merge_alignment(blocks1: list[Block], blocks2: list[Block]) -> float:
    """Compute alignment score between two block groups."""
    x0_1 = [b.bbox.x0 for b in blocks1]
    x0_2 = [b.bbox.x0 for b in blocks2]

    if not x0_1 or not x0_2:
        return 0.5

    avg_x0_1 = sum(x0_1) / len(x0_1)
    avg_x0_2 = sum(x0_2) / len(x0_2)

    x_shift = abs(avg_x0_1 - avg_x0_2)
    max_shift = 40.0

    if x_shift > max_shift:
        return 0.0
    return max(0.0, 1.0 - (x_shift / max_shift))


def _average_block_signature(blocks: list[Block]) -> tuple[str, float] | None:
    """Compute average typography signature for a group of blocks."""
    if not blocks:
        return None

    all_fonts = [span.font_name for b in blocks for line in b.lines for span in line.spans if span.font_name]
    all_sizes = [
        span.font_size for b in blocks for line in b.lines for span in line.spans if span.font_size is not None
    ]

    if not all_fonts or not all_sizes:
        return None

    from statistics import median

    font = all_fonts[0]
    size = float(median(all_sizes))
    return font, size


def _build_block_lookup(document: Document) -> dict[str, Block]:
    """Build a lookup table of blocks by ID."""
    lookup = {}
    for page in document.pages:
        for block in page.blocks:
            lookup[block.block_id] = block
    return lookup
