"""
Entry-centric inspection for individual entry analysis and debugging.

Purpose:
- Inspect single entry state
- Retrieve mutation history for entry
- Detect if entry was modified from base
- Provide entry context for human review

All methods read-only; no state mutations.
Deterministic queries for reproducible inspection.
"""

from datetime import datetime
from uuid import UUID

from backend.semantic.workspace.inspector.inspector_models import (
    AmbiguityAnalysis,
    AmbiguityReason,
    ConfidenceBreakdown,
    ConfidenceComponent,
    EntryInspectionContext,
    EntryState,
    MutationRecord,
)
from backend.semantic.workspace.models import SemanticWorkspace


class EntryInspectionError(Exception):
    """Raised when entry inspection encounters error"""

    pass


class EntryInspector:
    """Read-only entry inspection and analysis"""

    def __init__(self, workspace: SemanticWorkspace):
        """
        Initialize inspector for workspace.

        Args:
            workspace: SemanticWorkspace to inspect
        """
        self.workspace = workspace

    def get_entry_state(self, entry_id: UUID) -> EntryState:
        """
        Get immutable snapshot of entry current state.

        Args:
            entry_id: Entry to inspect

        Returns:
            Immutable EntryState snapshot

        Raises:
            EntryInspectionError: If entry not found
        """
        if entry_id not in self.workspace.current_entry_ids:
            raise EntryInspectionError(f"Entry {entry_id} not found in workspace")

        # Determine if in a section
        section_id = None
        if entry_id in self.workspace.current_section_ids:
            section_id = entry_id

        # Check mutation history
        entry_mutations = self._get_entry_mutations(entry_id)
        last_cursor = -1
        if entry_mutations:
            last_cursor = max(m.applied_at_cursor for m in entry_mutations)

        # Check if requires review
        requires_review = str(entry_id) in self.workspace.review_flags

        return EntryState(
            entry_id=entry_id,
            workspace_id=self.workspace.workspace_id,
            current_label=None,  # Not available in current model
            human_corrected_label=None,
            section_id=section_id,
            text_content="",  # Not available in current model
            confidence=0.5,  # Default confidence
            is_ambiguous=False,  # Not tracked separately in current model
            requires_review=requires_review,
            mutation_count=len(entry_mutations),
            last_mutation_cursor=last_cursor,
        )

    def get_entry_mutations(self, entry_id: UUID) -> list[MutationRecord]:
        """
        Get all mutations affecting entry (sorted by cursor).

        Args:
            entry_id: Entry to inspect

        Returns:
            Sorted list of MutationRecord for entry

        Raises:
            EntryInspectionError: If entry not found
        """
        if entry_id not in self.workspace.current_entry_ids:
            raise EntryInspectionError(f"Entry {entry_id} not found in workspace")

        mutations = self._get_entry_mutations(entry_id)
        return sorted(mutations, key=lambda m: m.applied_at_cursor)

    def is_entry_modified(self, entry_id: UUID) -> bool:
        """
        Check if entry has been mutated from base state.

        Args:
            entry_id: Entry to check

        Returns:
            True if entry has mutations; False if base state

        Raises:
            EntryInspectionError: If entry not found
        """
        if entry_id not in self.workspace.current_entry_ids:
            raise EntryInspectionError(f"Entry {entry_id} not found in workspace")

        mutations = self._get_entry_mutations(entry_id)
        return len(mutations) > 0

    def get_modified_entries(self) -> list[UUID]:
        """
        Get all entries modified from base (with mutations).

        Returns:
            Sorted list of modified entry IDs
        """
        modified = [
            entry_id
            for entry_id in self.workspace.current_entry_ids
            if len(self._get_entry_mutations(entry_id)) > 0
        ]
        return sorted(modified)

    def get_unmodified_entries(self) -> list[UUID]:
        """
        Get all entries in base state (no mutations).

        Returns:
            Sorted list of unmodified entry IDs
        """
        unmodified = [
            entry_id
            for entry_id in self.workspace.current_entry_ids
            if len(self._get_entry_mutations(entry_id)) == 0
        ]
        return sorted(unmodified)

    def inspect_entry(
        self,
        entry_id: UUID,
        include_mutations: bool = True,
        include_ambiguity: bool = True,
        include_confidence: bool = True,
        inspected_by: str = "system",
        reason: str = "",
    ) -> EntryInspectionContext:
        """
        Create comprehensive inspection context for entry.

        Args:
            entry_id: Entry to inspect
            include_mutations: Include mutation history
            include_ambiguity: Include ambiguity analysis
            include_confidence: Include confidence breakdown
            inspected_by: Who requested inspection
            reason: Why inspection requested

        Returns:
            Immutable EntryInspectionContext

        Raises:
            EntryInspectionError: If entry not found
        """
        # Get current state
        current_state = self.get_entry_state(entry_id)

        # Get mutations (if requested)
        mutations = []
        if include_mutations:
            mutations = self.get_entry_mutations(entry_id)

        # Get ambiguity analysis (if requested)
        # In current model, ambiguous entries not tracked separately
        ambiguity = AmbiguityAnalysis(
            entry_id=entry_id,
            is_ambiguous=False,
            reasons=[],
        ) if include_ambiguity else AmbiguityAnalysis(entry_id=entry_id)

        # Get confidence breakdown (if requested)
        confidence = ConfidenceBreakdown(
            entry_id=entry_id,
            overall_confidence=current_state.confidence,
            component_scores={
                ConfidenceComponent.SEMANTIC_ALIGNMENT: current_state.confidence * 0.9,
                ConfidenceComponent.FORMATTING_CONSISTENCY: current_state.confidence
                * 0.95,
                ConfidenceComponent.ENTRY_COMPLETENESS: current_state.confidence * 0.85,
                ConfidenceComponent.LABEL_UNIQUENESS: current_state.confidence * 0.8,
                ConfidenceComponent.CONTINUATION_CONFIDENCE: current_state.confidence
                * 0.88,
            },
            limiting_factor=ConfidenceComponent.LABEL_UNIQUENESS,
        ) if include_confidence else ConfidenceBreakdown(entry_id=entry_id, overall_confidence=0.0, component_scores={}, limiting_factor=ConfidenceComponent.SEMANTIC_ALIGNMENT)

        return EntryInspectionContext(
            entry_id=entry_id,
            workspace_id=self.workspace.workspace_id,
            inspection_timestamp=datetime.now(),
            inspection_at_cursor=self.workspace.mutation_cursor,
            current_state=current_state,
            mutation_history=mutations,
            ambiguity_analysis=ambiguity,
            confidence_breakdown=confidence,
            inspected_by=inspected_by,
            inspection_reason=reason,
        )

    # Private helpers

    def _get_entry_mutations(self, entry_id: UUID) -> list[MutationRecord]:
        """Get mutations affecting entry from mutation log"""
        # In Phase 1, mutation log not yet fully integrated
        # Return empty list (will be populated in Phase 5)
        return []
