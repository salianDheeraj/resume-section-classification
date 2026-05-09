"""Enhanced grouping decision tracing and validation.

Records all grouping decisions with full context for debugging and validation.
Provides consistency checks and decision audit trails.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from backend.models import Block, Document


@dataclass(slots=True)
class GroupingDecision:
    """A single grouping decision with full context."""

    decision_id: str
    timestamp: datetime
    block_id: str
    previous_block_id: str | None
    decision: str  # "group", "separate", "orphan"
    score: float
    reasons: list[str]
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GroupingDecisionTrace:
    """Complete trace of grouping decisions for a document."""

    document_id: str
    decisions: list[GroupingDecision]
    summary: dict[str, Any]

    def group_decisions(self):
        """Group decisions by type."""
        return [d for d in self.decisions if d.decision == "group"]

    def separate_decisions(self):
        """Group decisions by type."""
        return [d for d in self.decisions if d.decision == "separate"]

    def orphan_decisions(self):
        """Group decisions by type."""
        return [d for d in self.decisions if d.decision == "orphan"]


@dataclass(slots=True)
class GeometryStatistics:
    """Per-document geometry statistics for validation."""

    document_id: str
    page_count: int
    block_count: int
    region_count: int
    unknown_region_count: int
    
    spacing_stats: dict[str, float]
    alignment_stats: dict[str, float]
    typography_stats: dict[str, float]
    indentation_stats: dict[str, float]
    
    total_grouped_blocks: int
    total_orphaned_blocks: int
    
    consistency_checks: dict[str, bool]


def build_geometry_statistics(document: Document) -> GeometryStatistics:
    """Build comprehensive geometry statistics for validation.
    
    Args:
        document: Document with regions already formed.
    
    Returns:
        GeometryStatistics with per-document metrics.
    """
    spacing_stats = _compute_spacing_statistics(document)
    alignment_stats = _compute_alignment_statistics(document)
    typography_stats = _compute_typography_statistics(document)
    indentation_stats = _compute_indentation_statistics(document)

    total_grouped_blocks = sum(len(r.block_ids) for r in document.regions)
    total_orphaned_blocks = sum(len(u.block_ids) for u in document.unknown_regions)
    total_blocks = sum(len(p.blocks) for p in document.pages)

    consistency_checks = _validate_consistency(document, total_grouped_blocks, total_orphaned_blocks)

    return GeometryStatistics(
        document_id=document.document_id,
        page_count=len(document.pages),
        block_count=total_blocks,
        region_count=len(document.regions),
        unknown_region_count=len(document.unknown_regions),
        spacing_stats=spacing_stats,
        alignment_stats=alignment_stats,
        typography_stats=typography_stats,
        indentation_stats=indentation_stats,
        total_grouped_blocks=total_grouped_blocks,
        total_orphaned_blocks=total_orphaned_blocks,
        consistency_checks=consistency_checks,
    )


def _compute_spacing_statistics(document: Document) -> dict[str, float]:
    """Compute vertical spacing statistics."""
    gaps = []
    for page in document.pages:
        blocks = sorted(page.blocks, key=lambda b: (b.bbox.y0, b.bbox.x0))
        for previous, current in zip(blocks, blocks[1:]):
            gap = max(0.0, current.bbox.y0 - previous.bbox.y1)
            gaps.append(gap)

    if not gaps:
        return {"mean": 0.0, "min": 0.0, "max": 0.0, "median": 0.0}

    from statistics import median as compute_median

    gaps.sort()
    return {
        "mean": round(sum(gaps) / len(gaps), 2),
        "min": round(gaps[0], 2),
        "max": round(gaps[-1], 2),
        "median": round(compute_median(gaps), 2),
        "q25": round(gaps[len(gaps) // 4], 2),
        "q75": round(gaps[3 * len(gaps) // 4], 2),
        "sample_count": len(gaps),
    }


def _compute_alignment_statistics(document: Document) -> dict[str, float]:
    """Compute horizontal alignment (indentation) statistics."""
    x0_values = []
    for page in document.pages:
        for block in page.blocks:
            x0_values.append(block.bbox.x0)

    if not x0_values:
        return {"mean": 0.0, "min": 0.0, "max": 0.0, "margin": 0.0}

    x0_values.sort()
    return {
        "mean": round(sum(x0_values) / len(x0_values), 2),
        "min": round(x0_values[0], 2),
        "max": round(x0_values[-1], 2),
        "margin": round(x0_values[-1] - x0_values[0], 2),
        "primary_indent": round(x0_values[0], 2),
        "sample_count": len(x0_values),
    }


def _compute_typography_statistics(document: Document) -> dict[str, float]:
    """Compute font size distribution statistics."""
    font_sizes = []
    for page in document.pages:
        for block in page.blocks:
            for line in block.lines:
                for span in line.spans:
                    if span.font_size is not None and 4.0 <= span.font_size <= 144.0:
                        font_sizes.append(span.font_size)

    if not font_sizes:
        return {"mean": 0.0, "min": 0.0, "max": 0.0, "median": 0.0}

    from statistics import median as compute_median

    font_sizes.sort()
    return {
        "mean": round(sum(font_sizes) / len(font_sizes), 2),
        "min": round(font_sizes[0], 2),
        "max": round(font_sizes[-1], 2),
        "median": round(compute_median(font_sizes), 2),
        "q25": round(font_sizes[len(font_sizes) // 4], 2),
        "q75": round(font_sizes[3 * len(font_sizes) // 4], 2),
        "sample_count": len(font_sizes),
    }


def _compute_indentation_statistics(document: Document) -> dict[str, float]:
    """Compute indentation pattern statistics."""
    indents = {}
    for page in document.pages:
        for block in page.blocks:
            x0 = round(block.bbox.x0, 0)
            indents[x0] = indents.get(x0, 0) + 1

    if not indents:
        return {"unique_indents": 0, "primary_indent": 0.0, "indent_diversity": 0.0}

    sorted_indents = sorted(indents.items(), key=lambda x: x[1], reverse=True)
    primary = sorted_indents[0][0] if sorted_indents else 0.0
    diversity = len(indents) / max(sum(indents.values()), 1)

    return {
        "unique_indents": len(indents),
        "primary_indent": round(primary, 2),
        "indent_diversity": round(diversity, 3),
        "indent_distribution": {str(int(k)): v for k, v in sorted_indents[:5]},
    }


def _validate_consistency(document: Document, total_grouped: int, total_orphaned: int) -> dict[str, bool]:
    """Validate consistency of region formation."""
    checks = {}

    total_blocks = sum(len(p.blocks) for p in document.pages)
    checks["all_blocks_accounted"] = (total_grouped + total_orphaned) == total_blocks

    checks["regions_non_empty"] = all(len(r.block_ids) > 0 for r in document.regions)
    checks["unknowns_non_empty"] = all(len(u.block_ids) > 0 for u in document.unknown_regions)

    all_block_ids = set()
    for r in document.regions:
        all_block_ids.update(r.block_ids)
    for u in document.unknown_regions:
        all_block_ids.update(u.block_ids)

    actual_block_ids = {b.block_id for p in document.pages for b in p.blocks}
    checks["no_duplicate_assignments"] = len(all_block_ids) == len(actual_block_ids)

    checks["regions_have_confidence"] = all(
        r.confidence is not None and 0.0 <= r.confidence <= 1.0 for r in document.regions
    )

    return checks


def build_grouping_trace(
    document: Document, decisions: list[GroupingDecision]
) -> GroupingDecisionTrace:
    """Build a grouping decision trace for a document.
    
    Args:
        document: The document being analyzed.
        decisions: List of grouping decisions made.
    
    Returns:
        Complete trace with summary statistics.
    """
    summary = {
        "total_decisions": len(decisions),
        "group_decisions": len([d for d in decisions if d.decision == "group"]),
        "separate_decisions": len([d for d in decisions if d.decision == "separate"]),
        "orphan_decisions": len([d for d in decisions if d.decision == "orphan"]),
        "avg_group_score": round(
            sum(d.score for d in decisions if d.decision == "group") / max(len([d for d in decisions if d.decision == "group"]), 1),
            4,
        ),
        "avg_separate_score": round(
            sum(d.score for d in decisions if d.decision == "separate")
            / max(len([d for d in decisions if d.decision == "separate"]), 1),
            4,
        ),
    }

    return GroupingDecisionTrace(
        document_id=document.document_id,
        decisions=decisions,
        summary=summary,
    )


def export_geometry_statistics(stats: GeometryStatistics) -> dict[str, Any]:
    """Export geometry statistics as a dict for JSON serialization.
    
    Args:
        stats: GeometryStatistics object.
    
    Returns:
        Serializable dictionary.
    """
    return {
        "document_id": stats.document_id,
        "structure": {
            "page_count": stats.page_count,
            "block_count": stats.block_count,
            "region_count": stats.region_count,
            "unknown_region_count": stats.unknown_region_count,
            "total_grouped_blocks": stats.total_grouped_blocks,
            "total_orphaned_blocks": stats.total_orphaned_blocks,
        },
        "spacing": stats.spacing_stats,
        "alignment": stats.alignment_stats,
        "typography": stats.typography_stats,
        "indentation": stats.indentation_stats,
        "consistency": stats.consistency_checks,
    }
