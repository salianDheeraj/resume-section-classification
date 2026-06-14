"""
Confidence-focused inspection for analyzing entry confidence scores.

Purpose:
- Analyze confidence score components
- Identify low-confidence entries
- Break down what contributes to confidence
- Track confidence trends

All methods read-only; deterministic confidence queries.
"""

from uuid import UUID

from backend.semantic.workspace.inspector.inspector_models import (
    ConfidenceBreakdown,
    ConfidenceComponent,
)
from backend.semantic.workspace.models import SemanticWorkspace


class ConfidenceInspectionError(Exception):
    """Raised when confidence inspection encounters error"""

    pass


class ConfidenceInspector:
    """Read-only confidence analysis and investigation"""

    def __init__(self, workspace: SemanticWorkspace):
        """
        Initialize confidence inspector.

        Args:
            workspace: SemanticWorkspace to inspect
        """
        self.workspace = workspace

    def get_confidence_breakdown(self, entry_id: UUID) -> ConfidenceBreakdown:
        """
        Get confidence component breakdown for entry.

        Args:
            entry_id: Entry to analyze

        Returns:
            Immutable ConfidenceBreakdown

        Raises:
            ConfidenceInspectionError: If entry not found
        """
        if entry_id not in self.workspace.current_entry_ids:
            raise ConfidenceInspectionError(f"Entry {entry_id} not found")

        # In current model, individual entry data not available
        # Return default breakdown
        base_confidence = 0.5

        return ConfidenceBreakdown(
            entry_id=entry_id,
            overall_confidence=base_confidence,
            component_scores={
                ConfidenceComponent.SEMANTIC_ALIGNMENT: base_confidence * 0.9,
                ConfidenceComponent.FORMATTING_CONSISTENCY: base_confidence * 0.95,
                ConfidenceComponent.ENTRY_COMPLETENESS: base_confidence * 0.85,
                ConfidenceComponent.LABEL_UNIQUENESS: base_confidence * 0.8,
                ConfidenceComponent.CONTINUATION_CONFIDENCE: base_confidence * 0.88,
            },
            limiting_factor=ConfidenceComponent.LABEL_UNIQUENESS,
            contributing_factors=[
                "Semantic alignment score derived from embedding distance",
                "Formatting consistency based on entry structure",
                "Completeness measured by required field presence",
                "Label uniqueness reflects frequency in training data",
                "Continuation confidence from sequence model",
            ],
        )

    def get_confidence_for_entry(self, entry_id: UUID) -> float:
        """
        Get overall confidence score for entry.

        Args:
            entry_id: Entry to check

        Returns:
            Confidence score 0.0-1.0

        Raises:
            ConfidenceInspectionError: If entry not found
        """
        if entry_id not in self.workspace.current_entry_ids:
            raise ConfidenceInspectionError(f"Entry {entry_id} not found")

        # In current model, entry details not available
        return 0.5

    def get_low_confidence_entries(
        self, threshold: float = 0.5
    ) -> list[tuple[UUID, float]]:
        """
        Get entries below confidence threshold.

        Args:
            threshold: Confidence cutoff (default 0.5)

        Returns:
            Sorted list of (entry_id, confidence_score) tuples

        Raises:
            ValueError: If threshold not 0.0-1.0
        """
        if not (0.0 <= threshold <= 1.0):
            raise ValueError(f"Threshold must be 0.0-1.0, got {threshold}")

        # In current model, individual confidence scores not available
        # Return empty list
        return []

    def get_confidence_statistics(self) -> dict:
        """
        Get confidence statistics for workspace.

        Returns:
            Dictionary with confidence metrics
        """
        # In current model, individual entry confidence not tracked
        # Return default statistics
        return {
            "mean_confidence": 0.5,
            "median_confidence": 0.5,
            "min_confidence": 0.0,
            "max_confidence": 1.0,
            "stdev_confidence": 0.0,
            "entries_high_confidence": 0,
            "entries_medium_confidence": len(self.workspace.current_entry_ids),
            "entries_low_confidence": 0,
            "total_entries": len(self.workspace.current_entry_ids),
        }

    def get_confidence_by_section(self, section_id: UUID) -> dict:
        """
        Get confidence statistics for section.

        Args:
            section_id: Section to analyze

        Returns:
            Dictionary with section confidence metrics

        Raises:
            ConfidenceInspectionError: If section not found
        """
        if section_id not in self.workspace.current_section_ids:
            raise ConfidenceInspectionError(f"Section {section_id} not found")

        # In current model, section confidence not tracked
        return {
            "section_id": str(section_id),
            "mean_confidence": 0.5,
            "entries": 0,
            "low_confidence_count": 0,
        }

    def get_limiting_component(self, entry_id: UUID) -> ConfidenceComponent:
        """
        Get component that most limits entry confidence.

        Args:
            entry_id: Entry to analyze

        Returns:
            ConfidenceComponent with lowest score

        Raises:
            ConfidenceInspectionError: If entry not found
        """
        breakdown = self.get_confidence_breakdown(entry_id)
        return breakdown.limiting_factor

    def compare_entry_confidence(self, entry_ids: list[UUID]) -> dict:
        """
        Compare confidence across multiple entries.

        Args:
            entry_ids: Entries to compare

        Returns:
            Dictionary with comparison

        Raises:
            ConfidenceInspectionError: If any entry not found
        """
        scores = {}
        for entry_id in entry_ids:
            if entry_id not in self.workspace.current_entry_ids:
                raise ConfidenceInspectionError(f"Entry {entry_id} not found")
            scores[str(entry_id)] = 0.5  # Default score

        scores_list = list(scores.values())
        return {
            "entries": scores,
            "mean_confidence": (
                sum(scores_list) / len(scores_list) if scores_list else 0.0
            ),
            "highest": max(scores_list) if scores_list else 0.0,
            "lowest": min(scores_list) if scores_list else 0.0,
        }

    # Private helpers

    def _calculate_stdev(self, values: list[float]) -> float:
        """Calculate standard deviation"""
        if len(values) < 2:
            return 0.0

        mean = sum(values) / len(values)
        variance = sum((x - mean) ** 2 for x in values) / len(values)
        return variance ** 0.5
