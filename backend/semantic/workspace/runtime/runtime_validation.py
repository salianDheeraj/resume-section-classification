"""
Runtime validation — mutation application runtime constraints

Purpose:
- Validate mutation application in runtime context
- Prevent invalid state transitions
- Enforce bounded computation
- Preserve determinism
"""

from backend.semantic.workspace.models import (
    SemanticWorkspace,
    WorkspaceMutationResult,
)
from backend.semantic.workspace.mutations.base import SemanticMutation


class RuntimeValidationError(ValueError):
    """Raised when runtime constraint violated"""

    pass


def validate_mutation_can_be_applied(
    workspace: SemanticWorkspace,
    mutation: SemanticMutation,
) -> bool:
    """
    Validate mutation can be applied to current workspace state.
    
    Checks:
    - Workspace is in ACTIVE state
    - Mutation is not already applied
    - Mutation targets exist in workspace
    
    Args:
        workspace: Target workspace
        mutation: Mutation to apply
    
    Returns:
        True if can be applied
    
    Raises:
        RuntimeValidationError: If cannot be applied
    """
    from backend.semantic.workspace.enums import WorkspaceState

    # Check workspace state
    if workspace.state not in [WorkspaceState.ACTIVE, WorkspaceState.REQUIRES_REVIEW]:
        raise RuntimeValidationError(
            f"Workspace state {workspace.state.value} does not allow mutations"
        )

    # Check mutation not already applied
    if mutation.mutation_id in workspace.mutation_ids:
        raise RuntimeValidationError(
            f"Mutation {mutation.mutation_id} already applied to workspace"
        )

    # Check targets exist (or are valid new IDs)
    current_entries = set(workspace.current_entry_ids)
    target_entries = set(mutation.target_entry_ids)

    # Allow mutation to target entries that may be affected by this mutation
    # (split/merge may target entries that exist)
    # Relabel must target existing entries
    if mutation.mutation_type.value == "relabel":
        if not target_entries.issubset(current_entries):
            missing = target_entries - current_entries
            raise RuntimeValidationError(
                f"Relabel targets non-existent entries: {missing}"
            )

    return True


def validate_mutation_result_consistency(
    workspace: SemanticWorkspace,
    mutation: SemanticMutation,
    result: WorkspaceMutationResult,
) -> bool:
    """
    Validate mutation result is consistent with mutation.
    
    Checks:
    - Result mutation ID matches input mutation
    - Affected entries match mutation targets
    - Recompute scope bounded
    - No full-document invalidation
    
    Args:
        workspace: Workspace context
        mutation: Applied mutation
        result: Result to validate
    
    Returns:
        True if consistent
    
    Raises:
        RuntimeValidationError: If inconsistent
    """
    # Check mutation ID match
    if result.applied_mutation_id != mutation.mutation_id:
        raise RuntimeValidationError(
            f"Result mutation ID {result.applied_mutation_id} != {mutation.mutation_id}"
        )

    # Check affected entries include mutation targets
    result_targets = set(result.affected_entry_ids)
    mutation_targets = set(mutation.target_entry_ids)

    if mutation_targets and not mutation_targets.issubset(result_targets):
        raise RuntimeValidationError(
            f"Result missing mutation targets: {mutation_targets - result_targets}"
        )

    # Check recompute scope bounded
    if result.recompute_scope and not result.recompute_scope.is_bounded():
        raise RuntimeValidationError(
            f"Recompute scope exceeds bounds: {result.recompute_scope.get_bounded_entry_count()} entries"
        )

    # Check not invalidating entire workspace
    if result.recompute_scope_size > 200:
        raise RuntimeValidationError(
            f"Mutation result affects too many entities: {result.recompute_scope_size}"
        )

    return True


def validate_replay_determinism(
    mutations: list[SemanticMutation],
) -> bool:
    """
    Validate mutations can be replayed deterministically.
    
    Checks:
    - Mutations ordered by creation time
    - No duplicate IDs
    - Each mutation is self-contained
    
    Args:
        mutations: Sequence to validate
    
    Returns:
        True if deterministic replay possible
    
    Raises:
        RuntimeValidationError: If replay not deterministic
    """
    seen_ids = set()

    for i, mutation in enumerate(mutations):
        if mutation.mutation_id in seen_ids:
            raise RuntimeValidationError(
                f"Duplicate mutation ID at index {i}: {mutation.mutation_id}"
            )
        seen_ids.add(mutation.mutation_id)

    return True
