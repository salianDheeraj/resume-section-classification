"""
Mutation application — bounded semantic state mutation

Purpose:
- Apply mutations to workspace state
- Generate dirty regions
- Preserve determinism and replayability
- Maintain append-only mutation semantics
"""

from datetime import datetime
from uuid import uuid4

from backend.semantic.workspace.mutations.base import SemanticMutation
from backend.semantic.workspace.mutations.validation import validate_mutation_complete
from backend.semantic.workspace.models import (
    DirtyRegion,
    SemanticWorkspace,
    WorkspaceMutationResult,
)
from backend.semantic.workspace.dirty_regions import (
    create_entry_dirty_region,
    create_recompute_scope,
)
from backend.semantic.workspace.enums import DirtyRegionType, RecomputeLevel


class MutationApplicationError(RuntimeError):
    """Raised when mutation application fails"""

    pass


def apply_mutation_to_workspace(
    workspace: SemanticWorkspace,
    mutation: SemanticMutation,
) -> WorkspaceMutationResult:
    """
    Apply mutation to workspace, generating dirty regions and result.
    
    Purpose:
    - Deterministic mutation application
    - Bounded side effect generation
    - Preserve immutability of base ISR
    
    Process:
    1. Validate mutation schema
    2. Create dirty regions from mutation targets
    3. Create recompute scope
    4. Generate mutation result
    5. Return result (workspace not mutated here)
    
    Args:
        workspace: SemanticWorkspace to mutate
        mutation: Mutation to apply
    
    Returns:
        WorkspaceMutationResult with side effects
    
    Raises:
        MutationApplicationError: If application fails
    """
    try:
        # Step 1: Validate mutation
        validate_mutation_complete(mutation)

        # Step 2: Create dirty region
        dirty_region = create_entry_dirty_region(
            affected_entry_ids=mutation.target_entry_ids,
            affected_section_ids=mutation.target_section_ids,
            mutation_id=mutation.mutation_id,
            reason=f"{mutation.mutation_type.value}: {mutation.reason or '(no reason)'}",
        )

        # Step 3: Create recompute scope (bounded)
        recompute_scope = create_recompute_scope(
            [dirty_region],
            mutation.mutation_id,
            level=RecomputeLevel.ENTRY_NEIGHBORS,
        )

        # Step 4: Create mutation result
        result = WorkspaceMutationResult(
            applied_mutation_id=mutation.mutation_id,
            applied_at=datetime.now(),
            affected_entry_ids=sorted(mutation.target_entry_ids),
            affected_section_ids=sorted(mutation.target_section_ids),
            invalidated_regions=[dirty_region.region_id],
            recompute_scope=recompute_scope,
            recompute_scope_size=recompute_scope.get_bounded_entry_count(),
            requires_reprojection=True,
            requires_review=False,
            success=True,
        )

        return result

    except Exception as e:
        raise MutationApplicationError(
            f"Failed to apply mutation {mutation.mutation_id}: {str(e)}"
        )


def collect_affected_regions_for_mutation(
    mutation: SemanticMutation,
) -> list[DirtyRegion]:
    """
    Collect all dirty regions affected by mutation.
    
    Purpose:
    - Determine localized regions requiring recomputation
    - Bounded collection (never full document)
    
    Args:
        mutation: Mutation to analyze
    
    Returns:
        List of affected DirtyRegions
    """
    regions = []

    # Entry-level dirty region
    if mutation.target_entry_ids:
        entry_region = DirtyRegion(
            region_id=uuid4(),
            region_type=DirtyRegionType.ENTRY,
            affected_entry_ids=sorted(mutation.target_entry_ids),
            affected_section_ids=sorted(mutation.target_section_ids),
            created_by_mutation_id=mutation.mutation_id,
            reason=f"Entry mutation: {mutation.mutation_type.value}",
            created_at=datetime.now(),
        )
        regions.append(entry_region)

    return regions
