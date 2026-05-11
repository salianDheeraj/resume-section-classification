"""Failure taxonomy and classification system.

Defines types of failures that can occur during resume parsing and provides
mechanisms to classify and visualize failures for debugging.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from backend.models import Region, UnknownRegion


class FailureKind(str, Enum):
    """Classification of failure modes in resume parsing."""

    COLUMN_INVERSION = "column_inversion"
    """Reading order skips columns (y-gap < tolerance but x-gap > threshold)."""

    ORPHAN_HEADING = "orphan_heading"
    """Candidate heading not linked to any region (score > threshold but region_id is None)."""

    OVERLAP_CORRUPTION = "overlap_corruption"
    """Multiple regions incorrectly share block_ids (data model corruption)."""

    FRAGMENTED_PARAGRAPH = "fragmented_paragraph"
    """Region split across multiple unrelated blocks (low continuity_score between blocks)."""

    SIDEBAR_CONTAMINATION = "sidebar_contamination"
    """Sidebar text merged into main content (alignment_score high but x-shift large)."""

    UNKNOWN = "unknown"
    """Unclassified failure or ambiguous structure."""


@dataclass(slots=True)
class FailureRecord:
    """Immutable record of a detected failure."""

    kind: FailureKind
    page_index: int
    region_id: str | None
    bbox_x0: float
    bbox_y0: float
    bbox_x1: float
    bbox_y1: float
    evidence: dict[str, Any]
    """Evidence dictionary with metric thresholds, scores, measurements."""
    remediation: str
    """Suggested action to resolve the failure."""


class FailureTaxonomy:
    """Classify failures and generate debugging information."""

    @staticmethod
    def classify_unknown_region(unknown_region: UnknownRegion) -> FailureKind:
        """Classify an unknown region based on its reason string.

        Args:
            unknown_region: UnknownRegion with reason field populated.

        Returns:
            FailureKind enum value matching the reason.
        """
        reason = unknown_region.reason.lower()

        if "column" in reason or "inversion" in reason:
            return FailureKind.COLUMN_INVERSION
        elif "orphan" in reason or "heading" in reason:
            return FailureKind.ORPHAN_HEADING
        elif "overlap" in reason or "corruption" in reason:
            return FailureKind.OVERLAP_CORRUPTION
        elif "fragment" in reason or "split" in reason or "paragraph" in reason or "isolated" in reason or "single block" in reason:
            return FailureKind.FRAGMENTED_PARAGRAPH
        elif "sidebar" in reason or "contamination" in reason:
            return FailureKind.SIDEBAR_CONTAMINATION

        return FailureKind.UNKNOWN

    @staticmethod
    def create_failure_record(
        kind: FailureKind,
        page_index: int,
        bbox_x0: float,
        bbox_y0: float,
        bbox_x1: float,
        bbox_y1: float,
        evidence: dict[str, Any],
        region_id: str | None = None,
    ) -> FailureRecord:
        """Create a failure record with evidence and remediation guidance.

        Args:
            kind: Type of failure.
            page_index: Page where failure occurred.
            bbox_x0, bbox_y0, bbox_x1, bbox_y1: Bounding box of failed region.
            evidence: Dictionary with metrics/thresholds (e.g., {"y_gap": 5, "x_gap": 150}).
            region_id: Optional region_id if applicable.

        Returns:
            FailureRecord with suggested remediation.
        """
        remediation = FailureTaxonomy._suggest_remediation(kind, evidence)

        return FailureRecord(
            kind=kind,
            page_index=page_index,
            region_id=region_id,
            bbox_x0=bbox_x0,
            bbox_y0=bbox_y0,
            bbox_x1=bbox_x1,
            bbox_y1=bbox_y1,
            evidence=evidence,
            remediation=remediation,
        )

    @staticmethod
    def _suggest_remediation(kind: FailureKind, evidence: dict[str, Any]) -> str:
        """Generate remediation suggestion based on failure kind and evidence."""
        suggestions = {
            FailureKind.COLUMN_INVERSION: (
                "Increase vertical overlap tolerance or reduce horizontal adjacency threshold. "
                f"Evidence: {evidence}"
            ),
            FailureKind.ORPHAN_HEADING: (
                "Lower heading detection score threshold or expand region search radius. "
                f"Evidence: {evidence}"
            ),
            FailureKind.OVERLAP_CORRUPTION: (
                "Verify block-to-region mapping logic. Multiple regions assigned same block_ids. "
                f"Evidence: {evidence}"
            ),
            FailureKind.FRAGMENTED_PARAGRAPH: (
                "Increase continuity score threshold for block clustering. "
                f"Evidence: {evidence}"
            ),
            FailureKind.SIDEBAR_CONTAMINATION: (
                "Reduce alignment score weight or add x-shift penalty. "
                f"Evidence: {evidence}"
            ),
            FailureKind.UNKNOWN: (
                "Manual inspection required. Add structured logging to determine failure mode. "
                f"Evidence: {evidence}"
            ),
        }
        return suggestions.get(kind, f"Unknown failure kind: {kind}")

    @staticmethod
    def analyze_document_failures(document: Any) -> list[FailureRecord]:
        """Scan a document and create FailureRecords for all unknown regions.

        Args:
            document: Document model with unknown_regions list.

        Returns:
            List of FailureRecord objects, one per unknown_region.
        """
        failures = []

        for unknown_region in document.unknown_regions:
            kind = FailureTaxonomy.classify_unknown_region(unknown_region)

            failure = FailureTaxonomy.create_failure_record(
                kind=kind,
                page_index=unknown_region.page_index,
                bbox_x0=unknown_region.bbox.x0,
                bbox_y0=unknown_region.bbox.y0,
                bbox_x1=unknown_region.bbox.x1,
                bbox_y1=unknown_region.bbox.y1,
                evidence={"reason": unknown_region.reason, "block_count": len(unknown_region.block_ids)},
                region_id=unknown_region.unknown_region_id,
            )

            failures.append(failure)

        return failures


# Predefined thresholds for failure detection
FAILURE_THRESHOLDS = {
    "column_inversion": {
        "y_gap_tolerance": 10,  # pixels (normalized coords)
        "x_gap_threshold": 100,  # pixels (normalized coords)
    },
    "orphan_heading": {
        "score_threshold": 0.7,
        "region_search_radius": 200,  # pixels
    },
    "fragmented_paragraph": {
        "continuity_threshold": 0.56,
        "max_blocks_per_region": 20,
    },
    "sidebar_contamination": {
        "alignment_weight": 0.25,
        "x_shift_penalty": 0.15,
        "x_shift_max": 150,  # pixels
    },
}
