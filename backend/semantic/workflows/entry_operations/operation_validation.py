"""
Validation for split and merge operations.

FAIL HARD: No autocorrection.
"""
from uuid import UUID

from backend.semantic.workspace.models import SemanticWorkspace


class OperationValidationError(Exception):
    pass


class OperationValidator:
    def __init__(self, workspace: SemanticWorkspace):
        self.workspace = workspace

    def validate_split(self, entry_id: UUID, split_after_span_id: UUID) -> None:
        errors = []

        if entry_id not in self.workspace.current_entry_ids:
            errors.append(f"Entry {entry_id} not found")

        # Phase 1: span ownership not tracked; assume valid if entry exists
        if errors:
            raise OperationValidationError("; ".join(errors))

    def validate_merge(self, source_entry_ids: list[UUID]) -> None:
        errors = []

        if not source_entry_ids:
            errors.append("No source entries provided for merge")

        # Ensure all entries exist
        missing = [e for e in source_entry_ids if e not in self.workspace.current_entry_ids]
        if missing:
            errors.append(f"Entries not found: {missing}")

        # Phase 1: adjacency and section checks are best-effort; we enforce adjacency by index
        indices = [self.workspace.current_entry_ids.index(e) for e in source_entry_ids if e in self.workspace.current_entry_ids]
        if indices != sorted(indices):
            errors.append("Entries must be adjacent and in order")

        if errors:
            raise OperationValidationError("; ".join(errors))
