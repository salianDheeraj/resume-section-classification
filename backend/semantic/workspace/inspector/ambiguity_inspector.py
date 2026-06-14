"""
Ambiguity-focused inspection for analyzing uncertain entries.

Purpose:
- Identify and analyze ambiguous entries
- Investigate reasons for ambiguity
- Provide resolution suggestions
- Track ambiguity across workspace

All methods read-only; deterministic ambiguity queries.
"""

from uuid import UUID

from backend.semantic.workspace.inspector.inspector_models import (
    AmbiguityAnalysis,
    AmbiguityReason,
)
from backend.semantic.workspace.models import SemanticWorkspace


class AmbiguityInspectionError(Exception):
    """Raised when ambiguity inspection encounters error"""

    pass


class AmbiguityInspector:
    """Read-only ambiguity analysis and investigation"""

    def __init__(self, workspace: SemanticWorkspace):
        """
        Initialize ambiguity inspector.

        Args:
            workspace: SemanticWorkspace to inspect
        """
        self.workspace = workspace

    def get_ambiguous_entries(self) -> list[UUID]:
        """
        Get all entries marked as ambiguous.

        Returns:
            Sorted list of ambiguous entry IDs
        """
        # In current model, ambiguous entries not tracked separately
        # Return empty list
        return []

    def get_ambiguity_count(self) -> int:
        """Get total count of ambiguous entries"""
        # In current model, ambiguous entries not tracked separately
        return 0

    def get_ambiguous_entries_in_section(self, section_id: UUID) -> list[UUID]:
        """
        Get ambiguous entries in specific section.

        Args:
            section_id: Section to search

        Returns:
            Sorted list of ambiguous entry IDs in section

        Raises:
            AmbiguityInspectionError: If section not found
        """
        if section_id not in self.workspace.current_section_ids:
            raise AmbiguityInspectionError(f"Section {section_id} not found")

        # In current model, ambiguous entries not tracked
        return []

    def analyze_entry_ambiguity(self, entry_id: UUID) -> AmbiguityAnalysis:
        """
        Analyze ambiguity for specific entry.

        Args:
            entry_id: Entry to analyze

        Returns:
            Immutable AmbiguityAnalysis

        Raises:
            AmbiguityInspectionError: If entry not found
        """
        if entry_id not in self.workspace.current_entry_ids:
            raise AmbiguityInspectionError(f"Entry {entry_id} not found in workspace")

        # In current model, ambiguity not tracked
        return AmbiguityAnalysis(
            entry_id=entry_id,
            is_ambiguous=False,
            reasons=[],
        )

    def get_ambiguity_summary(self) -> dict:
        """
        Get overview of ambiguity in workspace.

        Returns:
            Dictionary with ambiguity statistics
        """
        # In current model, ambiguous entries not tracked separately
        ambiguous_count = 0
        total_entries = len(self.workspace.current_entry_ids)

        return {
            "total_ambiguous": ambiguous_count,
            "total_entries": total_entries,
            "ambiguity_percentage": 0.0,
            "ambiguous_by_section": {},
        }

    def get_entries_by_ambiguity_reason(
        self, reason: AmbiguityReason
    ) -> list[UUID]:
        """
        Get entries ambiguous due to specific reason.

        Args:
            reason: AmbiguityReason to filter by

        Returns:
            Sorted list of entry IDs with that reason
        """
        # In current model, ambiguous entries not tracked separately
        # Return empty list as no entries are marked with reasons
        return []

    def suggest_ambiguity_resolution(self, entry_id: UUID) -> dict:
        """
        Suggest how to resolve ambiguity for entry.

        Args:
            entry_id: Entry to suggest resolution for

        Returns:
            Dictionary with resolution suggestions

        Raises:
            AmbiguityInspectionError: If entry not found or not ambiguous
        """
        analysis = self.analyze_entry_ambiguity(entry_id)

        if not analysis.is_ambiguous:
            raise AmbiguityInspectionError(f"Entry {entry_id} is not ambiguous")

        suggestions = []

        for reason in analysis.reasons:
            if reason == AmbiguityReason.PARSER_UNCERTAIN:
                suggestions.append(
                    "Review entry text carefully; parser confidence was low"
                )
            elif reason == AmbiguityReason.UNCLEAR_BOUNDARY:
                suggestions.append(
                    "Check entry boundaries; text may overlap or be fragmented"
                )
            elif reason == AmbiguityReason.CONFLICTING_SIGNALS:
                suggestions.append(
                    "Resolve conflicting formatting or semantic signals"
                )
            elif reason == AmbiguityReason.MULTIPLE_POSSIBLE_LABELS:
                suggestions.append(
                    "Choose most appropriate label from candidates; document choice reason"
                )
            else:
                suggestions.append("Review entry manually; human judgment needed")

        return {
            "entry_id": str(entry_id),
            "is_ambiguous": True,
            "reasons": [r.value for r in analysis.reasons],
            "suggestions": suggestions,
        }
