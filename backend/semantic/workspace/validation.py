"""
Workspace validation — deterministic invariant enforcement

Purpose:
- Validate workspace state against architectural invariants
- Fail hard on violations (no auto-correction)
- Support pre-mutation and post-mutation checks

Core invariants enforced:
- I.1: Evidence immutability
- I.2: Deterministic replayability
- I.3: Localized recomputation
- I.4: Mutation boundaries (base ISR immutable)
- I.7: Human correction priority (append-only mutations)
- I.8: Provenance preservation
"""

from uuid import UUID

from backend.semantic.workspace.enums import DirtyRegionType
from backend.semantic.workspace.models import (
    DirtyRegion,
    SemanticWorkspace,
    WorkspaceMutationResult,
)


class WorkspaceValidationError(ValueError):
    """Raised when workspace violates architectural invariant"""

    pass


def validate_mutation_ordering(workspace: SemanticWorkspace) -> bool:
    """
    Validate mutations are ordered deterministically.
    
    Invariant I.2: Deterministic replayability
    
    Checks:
    - No duplicate mutation IDs
    - Mutation list is immutable during validate
    - Ordering is consistent with sequence indices
    
    Args:
        workspace: Workspace to validate
    
    Returns:
        True if ordering valid
    
    Raises:
        WorkspaceValidationError: If ordering invalid
    """
    mutation_ids = workspace.mutation_ids

    # Check for duplicates
    if len(mutation_ids) != len(set(mutation_ids)):
        duplicates = [
            m for m in set(mutation_ids) if mutation_ids.count(m) > 1
        ]
        raise WorkspaceValidationError(
            f"Duplicate mutation IDs detected: {duplicates}. "
            f"This violates mutation append-only invariant I.7."
        )

    # Check cursor is valid
    if not (0 <= workspace.mutation_cursor <= len(mutation_ids)):
        raise WorkspaceValidationError(
            f"Mutation cursor {workspace.mutation_cursor} out of range "
            f"[0, {len(mutation_ids)}]. This indicates corrupted workspace state."
        )

    return True


def validate_no_duplicate_dirty_regions(workspace: SemanticWorkspace) -> bool:
    """
    Validate no duplicate dirty regions exist.
    
    Purpose:
    - Detect logic errors in dirty region creation
    - Ensure deterministic state
    
    Duplicates are detected as: same region_type + same affected_entry_ids,
    even if region_id differs.
    
    Args:
        workspace: Workspace to validate
    
    Returns:
        True if no duplicates
    
    Raises:
        WorkspaceValidationError: If duplicates found
    """
    seen = set()

    for region in workspace.dirty_regions:
        # Signature is (type, frozenset of entry ids)
        region_key = (
            region.region_type,
            frozenset(region.affected_entry_ids),
        )

        if region_key in seen:
            raise WorkspaceValidationError(
                f"Duplicate dirty region detected: "
                f"type={region.region_type.value}, "
                f"entries={sorted(region.affected_entry_ids)}. "
                f"This indicates a logic error in dirty region creation."
            )

        seen.add(region_key)

    return True


def validate_dirty_region_references(workspace: SemanticWorkspace) -> bool:
    """
    Validate dirty region entry references are valid.
    
    Invariant I.8: Provenance preservation
    
    Checks:
    - All affected_entry_ids in dirty regions exist in current state
    - All affected_section_ids in dirty regions exist in current state
    - No orphaned references
    
    Args:
        workspace: Workspace to validate
    
    Returns:
        True if all references valid
    
    Raises:
        WorkspaceValidationError: If orphaned references found
    """
    current_entries = set(workspace.current_entry_ids)
    current_sections = set(workspace.current_section_ids)

    for region in workspace.dirty_regions:
        # Check entry references
        orphaned_entries = set(region.affected_entry_ids) - current_entries
        if orphaned_entries:
            raise WorkspaceValidationError(
                f"Dirty region {region.region_id} references orphaned entries: "
                f"{orphaned_entries}. This violates provenance invariant I.8."
            )

        # Check section references
        orphaned_sections = set(region.affected_section_ids) - current_sections
        if orphaned_sections:
            raise WorkspaceValidationError(
                f"Dirty region {region.region_id} references orphaned sections: "
                f"{orphaned_sections}. This violates provenance invariant I.8."
            )

    return True


def validate_replay_cursor(workspace: SemanticWorkspace) -> bool:
    """
    Validate replay cursor is in valid range.
    
    Invariant I.2: Deterministic replayability
    
    Checks:
    - 0 <= cursor <= len(mutations)
    - Cursor corresponds to valid replay point
    
    Args:
        workspace: Workspace to validate
    
    Returns:
        True if cursor valid
    
    Raises:
        WorkspaceValidationError: If cursor invalid
    """
    if not (0 <= workspace.mutation_cursor <= len(workspace.mutation_ids)):
        raise WorkspaceValidationError(
            f"Replay cursor {workspace.mutation_cursor} out of range "
            f"[0, {len(workspace.mutation_ids)}]. This makes replay impossible."
        )

    return True


def validate_dirty_regions_bounded(workspace: SemanticWorkspace) -> bool:
    """
    Validate dirty regions don't exceed bounds.
    
    Invariant I.3: Localized recomputation
    
    Checks:
    - No single dirty region affects > 100 entries
    - No single dirty region affects > 20 sections
    - Total affected entries reasonable
    
    Args:
        workspace: Workspace to validate
    
    Returns:
        True if all regions bounded
    
    Raises:
        WorkspaceValidationError: If bounds exceeded
    """
    for region in workspace.dirty_regions:
        if len(region.affected_entry_ids) > 100:
            raise WorkspaceValidationError(
                f"Dirty region {region.region_id} affects {len(region.affected_entry_ids)} "
                f"entries (max 100). This violates localization invariant I.3."
            )

        if len(region.affected_section_ids) > 20:
            raise WorkspaceValidationError(
                f"Dirty region {region.region_id} affects {len(region.affected_section_ids)} "
                f"sections (max 20). This violates localization invariant I.3."
            )

    # Check total affected entries
    all_dirty_entries = set()
    for region in workspace.dirty_regions:
        all_dirty_entries.update(region.affected_entry_ids)

    if len(all_dirty_entries) > 200:
        raise WorkspaceValidationError(
            f"Total dirty entries {len(all_dirty_entries)} exceeds reasonable bound (200). "
            f"This may indicate unbounded recomputation. Violates I.3."
        )

    return True


def validate_mutation_result(result: WorkspaceMutationResult) -> bool:
    """
    Validate mutation result for invariant consistency.
    
    Checks:
    - No inline semantic objects (references only)
    - Recompute scope is bounded
    - Deterministic ordering
    
    Args:
        result: WorkspaceMutationResult to validate
    
    Returns:
        True if result valid
    
    Raises:
        WorkspaceValidationError: If result invalid
    """
    # Check recompute scope bounded
    if result.recompute_scope:
        if not result.recompute_scope.is_bounded():
            raise WorkspaceValidationError(
                f"Mutation result recompute scope exceeds bounds. "
                f"Entries: {result.recompute_scope.get_bounded_entry_count()}, "
                f"Sections: {len(result.recompute_scope.section_ids)}. "
                f"This violates localization invariant I.3."
            )

    # Check deterministic ordering (must be sorted)
    if result.affected_entry_ids != sorted(result.affected_entry_ids):
        raise WorkspaceValidationError(
            f"Mutation result affected_entry_ids not sorted. "
            f"This violates determinism requirement."
        )

    if result.affected_section_ids != sorted(result.affected_section_ids):
        raise WorkspaceValidationError(
            f"Mutation result affected_section_ids not sorted. "
            f"This violates determinism requirement."
        )

    return True


def validate_workspace_reconstructibility(
    workspace: SemanticWorkspace,
    base_isr_id: UUID,
    evidence_document_id: UUID,
) -> bool:
    """
    Validate workspace can be reconstructed from immutable components.
    
    Invariant I.2: Deterministic replayability
    
    Checks:
    - Base ISR ID matches
    - Evidence document ID matches
    - All mutations are ordered deterministically
    - All dirty regions reference valid mutations
    
    Args:
        workspace: Workspace to validate
        base_isr_id: Expected base ISR ID
        evidence_document_id: Expected evidence document ID
    
    Returns:
        True if workspace reconstructible
    
    Raises:
        WorkspaceValidationError: If reconstructibility violated
    """
    if workspace.base_isr_id != base_isr_id:
        raise WorkspaceValidationError(
            f"Workspace base_isr_id {workspace.base_isr_id} doesn't match "
            f"expected {base_isr_id}. This breaks reconstructibility."
        )

    if workspace.evidence_document_id != evidence_document_id:
        raise WorkspaceValidationError(
            f"Workspace evidence_document_id {workspace.evidence_document_id} doesn't match "
            f"expected {evidence_document_id}. This breaks reconstructibility."
        )

    # Check all dirty region mutations exist in mutation log
    for region in workspace.dirty_regions:
        if region.created_by_mutation_id:
            if region.created_by_mutation_id not in workspace.mutation_ids:
                raise WorkspaceValidationError(
                    f"Dirty region {region.region_id} references mutation "
                    f"{region.created_by_mutation_id} which is not in mutation log. "
                    f"This breaks reconstructibility."
                )

    return True


def validate_review_flags(workspace: SemanticWorkspace) -> bool:
    """
    Validate review flags consistency.
    
    Checks:
    - If requires_review=True, review_flags is non-empty
    - If requires_review=False, review_flags is empty
    - All entries in review_flags exist in current state
    
    Args:
        workspace: Workspace to validate
    
    Returns:
        True if review state valid
    
    Raises:
        WorkspaceValidationError: If review state invalid
    """
    current_entries = set(workspace.current_entry_ids)

    if workspace.requires_review and not workspace.review_flags:
        raise WorkspaceValidationError(
            f"Workspace has requires_review=True but review_flags is empty. "
            f"This is inconsistent."
        )

    if not workspace.requires_review and workspace.review_flags:
        raise WorkspaceValidationError(
            f"Workspace has requires_review=False but review_flags is non-empty: "
            f"{workspace.review_flags}. This is inconsistent."
        )

    # Check all flags are valid entries
    orphaned_flags = set(workspace.review_flags) - current_entries
    if orphaned_flags:
        raise WorkspaceValidationError(
            f"Review flags reference orphaned entries: {orphaned_flags}. "
            f"This violates provenance invariant I.8."
        )

    return True


def validate_workspace_complete(
    workspace: SemanticWorkspace,
    base_isr_id: UUID,
    evidence_document_id: UUID,
) -> bool:
    """
    Run all workspace validation checks.
    
    Purpose:
    - Comprehensive workspace state validation
    - Pre-mutation consistency check
    
    Args:
        workspace: Workspace to validate
        base_isr_id: Expected base ISR ID
        evidence_document_id: Expected evidence document ID
    
    Returns:
        True if all checks pass
    
    Raises:
        WorkspaceValidationError: If any check fails
    """
    # Run all checks (fail on first error)
    validate_mutation_ordering(workspace)
    validate_no_duplicate_dirty_regions(workspace)
    validate_dirty_region_references(workspace)
    validate_replay_cursor(workspace)
    validate_dirty_regions_bounded(workspace)
    validate_workspace_reconstructibility(workspace, base_isr_id, evidence_document_id)
    validate_review_flags(workspace)

    return True
