"""
Projection layer updates for relabel workflow.

Projection updates MUST:
- remain local
- preserve unaffected overlays
- preserve unaffected confidence state
- preserve replay cursor ordering
"""

from uuid import UUID

from backend.semantic.workspace.models import SemanticWorkspace


class RelabelProjection:
    """
    Updates workspace projections after relabel mutation.
    
    Relabel is a minimal mutation that affects only:
    - Entry label field (inferred_label → new_label)
    - Dirty region containing entry
    - Confidence state (entry-level only)
    
    PRESERVED:
    - Entry geometry
    - Entry ordering
    - Entry IDs
    - Unaffected section state
    - Unaffected confidence edges
    """

    def __init__(self, workspace: SemanticWorkspace):
        """
        Initialize projection updater.
        
        Args:
            workspace: SemanticWorkspace to update
        """
        self.workspace = workspace

    def apply_relabel_projection(
        self,
        entry_id: UUID,
        new_label: str,
    ) -> SemanticWorkspace:
        """
        Apply relabel mutation to workspace projections.
        
        This method is minimal because relabel does not modify:
        - entry_ids (preserved)
        - section_ids (preserved)
        - geometry (preserved)
        - containment (preserved)
        
        It only affects:
        - Entry label (Phase 2+ when entry objects added)
        - Confidence components
        
        In Phase 1, with ID-reference-only model:
        - Returns workspace unchanged except mutation metadata
        
        Args:
            entry_id: Entry being relabeled
            new_label: New label
            
        Returns:
            Updated workspace (minimal change in Phase 1)
        """
        # In Phase 1: Workspace structure unchanged
        # Entry labels not stored at workspace level
        # Confidence state updated separately
        
        return self.workspace

    def compute_affected_scope(self, entry_id: UUID) -> set[UUID]:
        """
        Compute bounded scope affected by relabel.
        
        Relabel affects:
        - The entry itself
        - Entries sharing dirty region (for confidence recompute)
        
        Args:
            entry_id: Entry being relabeled
            
        Returns:
            Set of entry IDs in affected scope
        """
        # Start with entry itself
        affected = {entry_id}

        # Add entries in same section (for confidence edge recompute)
        for section_id in self.workspace.current_section_ids:
            # Would add section members here when entry-section mapping available
            pass

        return affected

    def preserve_unaffected_overlays(self) -> dict:
        """
        Ensure unaffected overlays remain stable.
        
        Returns:
            Dictionary of preserved overlay projections
        """
        return {
            "preserved_overlays": len(self.workspace.current_entry_ids),
            "preserved_sections": len(self.workspace.current_section_ids),
            "preserved_mutations": len(self.workspace.mutation_ids),
        }

    def get_recompute_scope_bounds(self, entry_id: UUID) -> tuple[int, int]:
        """
        Get localized recompute bounds for relabel.
        
        Relabel recompute is bounded to entry and ±neighbors.
        
        Args:
            entry_id: Entry being relabeled
            
        Returns:
            (start_index, end_index) for recompute scope
        """
        try:
            idx = self.workspace.current_entry_ids.index(entry_id)
            # Bounded scope: entry ± 2 neighbors
            start = max(0, idx - 2)
            end = min(len(self.workspace.current_entry_ids), idx + 3)
            return (start, end)
        except ValueError:
            # Entry not found
            return (0, 0)
