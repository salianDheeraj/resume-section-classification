"""
Recompute validation — bounded recomputation constraint enforcement

Purpose:
- Verify recomputation is bounded (not full document)
- Ensure unaffected regions remain stable
- Prevent global invalidation cascades
- Enforce determinism
"""

from uuid import UUID

from backend.semantic.workspace.models import SemanticWorkspace, WorkspaceProjection
from backend.semantic.workspace.recompute.recompute_scope import (
    RecomputeScopeNeighborhood,
)


class RecomputeValidationError(ValueError):
    """Raised when recompute violates invariants"""

    pass


def validate_recompute_scope_bounded(
    workspace: SemanticWorkspace,
    scope: RecomputeScopeNeighborhood,
) -> bool:
    """
    Validate recompute scope is truly bounded.
    
    Checks:
    - Scope entries ≤ 100
    - Scope sections ≤ 20
    - Not all workspace entries
    - Not all workspace sections
    
    Args:
        workspace: SemanticWorkspace
        scope: Recompute scope
    
    Returns:
        True if bounded
    
    Raises:
        RecomputeValidationError: If unbounded
    """
    scope_entries = len(scope.core_entry_ids) + len(scope.neighbor_entry_ids)
    scope_sections = len(scope.core_section_ids) + len(scope.neighbor_section_ids)

    if scope_entries > 100:
        raise RecomputeValidationError(
            f"Scope entries exceed limit: {scope_entries} > 100"
        )

    if scope_sections > 20:
        raise RecomputeValidationError(
            f"Scope sections exceed limit: {scope_sections} > 20"
        )

    # Should not include all workspace entries
    if scope_entries >= len(workspace.current_entry_ids) * 0.95:
        raise RecomputeValidationError(
            f"Scope covers {scope_entries}/{len(workspace.current_entry_ids)} entries "
            f"(>95%); this is effectively full-document recomputation"
        )

    if scope_sections >= len(workspace.current_section_ids) * 0.95:
        raise RecomputeValidationError(
            f"Scope covers {scope_sections}/{len(workspace.current_section_ids)} sections "
            f"(>95%); this is effectively full-document recomputation"
        )

    return True


def validate_unaffected_regions_stable(
    original_projection: WorkspaceProjection,
    new_projection: WorkspaceProjection,
    scope_entry_ids: list[UUID],
    scope_section_ids: list[UUID],
) -> bool:
    """
    Verify unaffected regions did not change unexpectedly.
    
    Purpose:
    - Ensure recomputation is truly local
    - Detect side effects on unaffected entries/sections
    
    Args:
        original_projection: Projection before recomputation
        new_projection: Projection after recomputation
        scope_entry_ids: Entries that should have changed
        scope_section_ids: Sections that should have changed
    
    Returns:
        True if unaffected regions stable
    
    Raises:
        RecomputeValidationError: If stability violated
    """
    scope_entries = set(scope_entry_ids)
    scope_sections = set(scope_section_ids)

    # Check original vs new entry states
    for entry_id in original_projection.visible_entry_ids:
        if entry_id in scope_entries:
            continue  # Expected to change

        # Entry outside scope should not have changed
        if entry_id not in new_projection.visible_entry_ids:
            raise RecomputeValidationError(
                f"Unaffected entry {entry_id} was removed from projection"
            )

    # Check original vs new section states
    for section_id in original_projection.visible_section_ids:
        if section_id in scope_sections:
            continue  # Expected to change

        # Section outside scope should not have changed
        if section_id not in new_projection.visible_section_ids:
            raise RecomputeValidationError(
                f"Unaffected section {section_id} was removed from projection"
            )

    return True


def validate_no_full_document_invalidation(
    scope_entry_ids: list[UUID],
    workspace_entry_count: int,
) -> bool:
    """
    Verify recomputation is not effectively full-document.
    
    Args:
        scope_entry_ids: Entries in recompute scope
        workspace_entry_count: Total entries in workspace
    
    Returns:
        True if not full-document
    
    Raises:
        RecomputeValidationError: If full-document
    """
    coverage = len(scope_entry_ids) / max(1, workspace_entry_count)

    if coverage > 0.95:
        raise RecomputeValidationError(
            f"Recompute scope covers {coverage*100:.1f}% of workspace; "
            f"this is effectively full-document recomputation"
        )

    return True


def validate_recompute_determinism(
    scope_entry_ids: list[UUID],
) -> bool:
    """
    Verify recompute scope is deterministic (sorted).
    
    Args:
        scope_entry_ids: Entry IDs to validate
    
    Returns:
        True if deterministic
    
    Raises:
        RecomputeValidationError: If not sorted
    """
    if scope_entry_ids != sorted(scope_entry_ids):
        raise RecomputeValidationError(
            "Recompute scope entry IDs must be sorted for determinism"
        )

    return True
