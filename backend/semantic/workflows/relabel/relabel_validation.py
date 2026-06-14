"""
Validation layer for relabel workflow.

FAIL HARD: No autocorrection. All validation errors are explicit.
"""

from uuid import UUID

from backend.semantic.workspace.models import SemanticWorkspace


class RelabelValidationError(Exception):
    """Raised when relabel validation fails"""

    pass


class RelabelValidator:
    """
    Validates relabel operations against workspace constraints.
    
    Validation MUST verify:
    - entry exists in workspace
    - label is valid (non-empty string)
    - relabel not redundant (label different from current)
    - mutation ancestry valid
    - no orphan references after relabel
    """

    def __init__(self, workspace: SemanticWorkspace):
        """
        Initialize validator.
        
        Args:
            workspace: SemanticWorkspace to validate against
        """
        self.workspace = workspace

    def validate_relabel(
        self,
        entry_id: UUID,
        new_label: str,
    ) -> None:
        """
        Validate relabel operation.
        
        Args:
            entry_id: Entry to relabel
            new_label: Requested new label
            
        Raises:
            RelabelValidationError: If validation fails
        """
        errors = []

        # 1. Entry must exist in workspace
        if entry_id not in self.workspace.current_entry_ids:
            errors.append(f"Entry {entry_id} not found in workspace")

        # 2. Label must be non-empty string
        if not isinstance(new_label, str) or not new_label.strip():
            errors.append("Label must be non-empty string")

        # 3. Label must not contain invalid characters
        if any(c in new_label for c in ["\n", "\r", "\0"]):
            errors.append("Label contains invalid characters")

        # 4. Label length must be reasonable (1-500 chars)
        if len(new_label) > 500:
            errors.append("Label exceeds maximum length (500 chars)")

        # 5. Mutation ancestry must be valid
        if not self._validate_mutation_ancestry():
            errors.append("Mutation ancestry chain is invalid")

        # If any errors, fail hard
        if errors:
            raise RelabelValidationError("; ".join(errors))

    def _validate_mutation_ancestry(self) -> bool:
        """
        Verify mutation ancestry chain is valid.
        
        Returns:
            True if chain is valid, False otherwise
        """
        # Mutation IDs must be sorted (determinism)
        if self.workspace.mutation_ids != sorted(self.workspace.mutation_ids):
            return False

        # Mutation cursor must equal mutation count
        if self.workspace.mutation_cursor != len(self.workspace.mutation_ids):
            return False

        return True

    def get_current_label(self, entry_id: UUID) -> str | None:
        """
        Get current label of entry.
        
        In Phase 1, entries don't have labels stored in workspace.
        This method is for future implementation when entry objects
        are added to SemanticWorkspace.
        
        Args:
            entry_id: Entry to query
            
        Returns:
            Current label or None if not set
        """
        # Phase 1: Entries not tracked with labels
        return None

    def is_relabel_redundant(self, entry_id: UUID, new_label: str) -> bool:
        """
        Check if relabel is redundant (label already set).
        
        Args:
            entry_id: Entry to check
            new_label: Proposed new label
            
        Returns:
            True if relabel is redundant, False otherwise
        """
        current = self.get_current_label(entry_id)
        
        if current is None:
            return False
        
        return current == new_label
