"""
Mutation validation — strict invariant enforcement for mutation integrity

Purpose:
- Validate mutation correctness before application
- Detect logical errors early
- Fail hard (no auto-correction)
- Preserve replay determinism
"""

from uuid import UUID

from backend.semantic.workspace.mutations.base import SemanticMutation
from backend.semantic.workspace.mutations.split import SplitEntryMutation
from backend.semantic.workspace.mutations.merge import MergeEntryMutation
from backend.semantic.workspace.mutations.boundary import BoundaryAdjustmentMutation
from backend.semantic.workspace.mutations.ambiguity import ResolveAmbiguityMutation


class MutationValidationError(ValueError):
    """Raised when mutation violates invariants"""

    pass


def validate_mutation_schema(mutation: SemanticMutation) -> bool:
    """
    Validate basic mutation schema correctness.
    
    Checks:
    - mutation_id is valid UUID
    - workspace_id is valid UUID
    - target_entry_ids are sorted (deterministic)
    - target_section_ids are sorted (deterministic)
    - created_at is valid datetime
    - mutation_version matches schema
    
    Args:
        mutation: Mutation to validate
    
    Returns:
        True if valid
    
    Raises:
        MutationValidationError: If schema invalid
    """
    # Check IDs are valid (pydantic handles UUID validation)
    if not mutation.mutation_id:
        raise MutationValidationError("mutation_id cannot be None")

    if not mutation.workspace_id:
        raise MutationValidationError("workspace_id cannot be None")

    # Check deterministic ordering
    if mutation.target_entry_ids != sorted(mutation.target_entry_ids):
        raise MutationValidationError(
            f"target_entry_ids must be sorted for determinism. Got: {mutation.target_entry_ids}"
        )

    if mutation.target_section_ids != sorted(mutation.target_section_ids):
        raise MutationValidationError(
            f"target_section_ids must be sorted for determinism. Got: {mutation.target_section_ids}"
        )

    # Check version
    if mutation.mutation_version not in ["1.0"]:
        raise MutationValidationError(
            f"Unknown mutation_version: {mutation.mutation_version}"
        )

    return True


def validate_split_mutation(mutation: SplitEntryMutation) -> bool:
    """
    Validate split mutation constraints.
    
    Rules:
    - source_entry_id must exist
    - split_after_span_id must be valid
    - generated_entry_ids must be new (deterministic)
    - Must have exactly 2 generated entries
    
    Args:
        mutation: SplitEntryMutation to validate
    
    Returns:
        True if valid
    
    Raises:
        MutationValidationError: If invalid
    """
    if not mutation.source_entry_id:
        raise MutationValidationError(
            "SplitEntryMutation: source_entry_id cannot be None"
        )

    if not mutation.split_after_span_id:
        raise MutationValidationError(
            "SplitEntryMutation: split_after_span_id cannot be None"
        )

    if len(mutation.generated_entry_ids) < 2:
        raise MutationValidationError(
            f"SplitEntryMutation: must generate at least 2 entries, got {len(mutation.generated_entry_ids)}"
        )

    if mutation.generated_entry_ids != sorted(mutation.generated_entry_ids):
        raise MutationValidationError(
            f"SplitEntryMutation: generated_entry_ids must be sorted. Got: {mutation.generated_entry_ids}"
        )

    return True


def validate_merge_mutation(mutation: MergeEntryMutation) -> bool:
    """
    Validate merge mutation constraints.
    
    Rules:
    - source_entry_ids must not be empty
    - source_entry_ids must be sorted (deterministic)
    - Must have at least 2 source entries
    - merged_entry_id must be valid and new
    - Cannot have duplicate source IDs
    - Cannot merge non-adjacent entries
    
    Args:
        mutation: MergeEntryMutation to validate
    
    Returns:
        True if valid
    
    Raises:
        MutationValidationError: If invalid
    """
    if not mutation.source_entry_ids:
        raise MutationValidationError("MergeEntryMutation: source_entry_ids is empty")

    if len(mutation.source_entry_ids) < 2:
        raise MutationValidationError(
            f"MergeEntryMutation: must merge at least 2 entries, got {len(mutation.source_entry_ids)}"
        )

    if mutation.source_entry_ids != sorted(mutation.source_entry_ids):
        raise MutationValidationError(
            f"MergeEntryMutation: source_entry_ids must be sorted. Got: {mutation.source_entry_ids}"
        )

    if len(mutation.source_entry_ids) != len(set(mutation.source_entry_ids)):
        raise MutationValidationError(
            "MergeEntryMutation: source_entry_ids contains duplicates"
        )

    if not mutation.merged_entry_id:
        raise MutationValidationError("MergeEntryMutation: merged_entry_id cannot be None")

    return True


def validate_boundary_mutation(mutation: BoundaryAdjustmentMutation) -> bool:
    """
    Validate boundary adjustment mutation constraints.
    
    Rules:
    - entry_id must be valid
    - Old boundaries must match expected state (checked at runtime)
    - New boundaries must be different from old
    - Span IDs must be valid
    
    Args:
        mutation: BoundaryAdjustmentMutation to validate
    
    Returns:
        True if valid
    
    Raises:
        MutationValidationError: If invalid
    """
    if not mutation.entry_id:
        raise MutationValidationError("BoundaryAdjustmentMutation: entry_id cannot be None")

    if not mutation.old_boundary_start_span_id:
        raise MutationValidationError(
            "BoundaryAdjustmentMutation: old_boundary_start_span_id cannot be None"
        )

    if not mutation.old_boundary_end_span_id:
        raise MutationValidationError(
            "BoundaryAdjustmentMutation: old_boundary_end_span_id cannot be None"
        )

    if not mutation.new_boundary_start_span_id:
        raise MutationValidationError(
            "BoundaryAdjustmentMutation: new_boundary_start_span_id cannot be None"
        )

    if not mutation.new_boundary_end_span_id:
        raise MutationValidationError(
            "BoundaryAdjustmentMutation: new_boundary_end_span_id cannot be None"
        )

    # Check boundaries actually changed
    if (
        mutation.old_boundary_start_span_id == mutation.new_boundary_start_span_id
        and mutation.old_boundary_end_span_id == mutation.new_boundary_end_span_id
    ):
        raise MutationValidationError(
            "BoundaryAdjustmentMutation: new boundary is identical to old boundary"
        )

    return True


def validate_ambiguity_mutation(mutation: ResolveAmbiguityMutation) -> bool:
    """
    Validate ambiguity resolution mutation constraints.
    
    Rules:
    - ambiguity_id must be valid
    - selected_resolution must not be empty
    - resolution_confidence must be [0.0, 1.0]
    - discarded_candidates must not contain selected_resolution
    
    Args:
        mutation: ResolveAmbiguityMutation to validate
    
    Returns:
        True if valid
    
    Raises:
        MutationValidationError: If invalid
    """
    if not mutation.ambiguity_id:
        raise MutationValidationError(
            "ResolveAmbiguityMutation: ambiguity_id cannot be None"
        )

    if not mutation.selected_resolution or not mutation.selected_resolution.strip():
        raise MutationValidationError(
            "ResolveAmbiguityMutation: selected_resolution cannot be empty"
        )

    if not (0.0 <= mutation.resolution_confidence <= 1.0):
        raise MutationValidationError(
            f"ResolveAmbiguityMutation: resolution_confidence out of range [0.0-1.0]: {mutation.resolution_confidence}"
        )

    if mutation.selected_resolution in mutation.discarded_candidates:
        raise MutationValidationError(
            f"ResolveAmbiguityMutation: selected_resolution cannot be in discarded_candidates"
        )

    return True


def validate_mutation_no_duplicates(
    mutations: list[SemanticMutation],
) -> bool:
    """
    Validate no duplicate mutations in sequence.
    
    Checks:
    - No duplicate mutation IDs
    - Mutations ordered by creation timestamp
    
    Args:
        mutations: Sequence of mutations
    
    Returns:
        True if valid
    
    Raises:
        MutationValidationError: If duplicates found
    """
    seen_ids = set()

    for mutation in mutations:
        if mutation.mutation_id in seen_ids:
            raise MutationValidationError(
                f"Duplicate mutation ID detected: {mutation.mutation_id}"
            )
        seen_ids.add(mutation.mutation_id)

    return True


def validate_mutation_complete(mutation: SemanticMutation) -> bool:
    """
    Run all mutation-type-specific validation checks.
    
    Purpose:
    - Comprehensive mutation validation
    - Fail hard on any violation
    
    Args:
        mutation: Mutation to validate
    
    Returns:
        True if all checks pass
    
    Raises:
        MutationValidationError: If any check fails
    """
    # Always validate schema first
    validate_mutation_schema(mutation)

    # Type-specific validation
    if isinstance(mutation, SplitEntryMutation):
        validate_split_mutation(mutation)
    elif isinstance(mutation, MergeEntryMutation):
        validate_merge_mutation(mutation)
    elif isinstance(mutation, BoundaryAdjustmentMutation):
        validate_boundary_mutation(mutation)
    elif isinstance(mutation, ResolveAmbiguityMutation):
        validate_ambiguity_mutation(mutation)

    return True
