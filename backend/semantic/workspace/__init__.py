"""
SemanticWorkspace layer — mutation-aware interactive working state

Core concept:
- SemanticWorkspace holds working semantic state during a session
- References immutable base ISR and evidence document
- Tracks mutations and dirty regions
- Remains fully reconstructible from (base_isr + mutations)

Modules:
- enums: WorkspaceState, MutationState, ProjectionState, ReviewState, DirtyRegionType, RecomputeLevel, MutationType
- models: SemanticWorkspace, DirtyRegion, WorkspaceMutationResult, RecomputeScope, WorkspaceProjection
- dirty_regions: Dirty region creation and management utilities
- projections: Workspace projection snapshot generation
- validation: Deterministic invariant enforcement

Invariants enforced:
- I.1: Evidence immutability
- I.2: Deterministic replayability
- I.3: Localized recomputation
- I.4: Mutation boundaries
- I.7: Human correction priority
- I.8: Provenance preservation
"""

from backend.semantic.workspace.dirty_regions import (
    create_ambiguity_dirty_region,
    create_confidence_dirty_region,
    create_entry_dirty_region,
    create_recompute_scope,
    create_section_dirty_region,
    merge_dirty_regions,
    validate_no_duplicate_regions,
)
from backend.semantic.workspace.enums import (
    DirtyRegionType,
    MutationState,
    MutationType,
    ProjectionState,
    RecomputeLevel,
    ReviewState,
    WorkspaceState,
)
from backend.semantic.workspace.models import (
    DirtyRegion,
    RecomputeScope,
    SemanticWorkspace,
    WorkspaceMutationResult,
    WorkspaceProjection,
)
from backend.semantic.workspace.projections import (
    create_empty_projection,
    create_projection_from_workspace,
    extract_projection_delta,
    projection_is_valid_for_workspace,
)
from backend.semantic.workspace.validation import (
    WorkspaceValidationError,
    validate_dirty_region_references,
    validate_dirty_regions_bounded,
    validate_mutation_ordering,
    validate_mutation_result,
    validate_no_duplicate_dirty_regions,
    validate_replay_cursor,
    validate_review_flags,
    validate_workspace_complete,
    validate_workspace_reconstructibility,
)

__all__ = [
    # Enums
    "WorkspaceState",
    "MutationState",
    "ProjectionState",
    "ReviewState",
    "DirtyRegionType",
    "RecomputeLevel",
    "MutationType",
    # Models
    "SemanticWorkspace",
    "DirtyRegion",
    "RecomputeScope",
    "WorkspaceMutationResult",
    "WorkspaceProjection",
    # Dirty regions
    "create_entry_dirty_region",
    "create_confidence_dirty_region",
    "create_ambiguity_dirty_region",
    "create_section_dirty_region",
    "merge_dirty_regions",
    "create_recompute_scope",
    "validate_no_duplicate_regions",
    # Projections
    "create_projection_from_workspace",
    "create_empty_projection",
    "projection_is_valid_for_workspace",
    "extract_projection_delta",
    # Validation
    "WorkspaceValidationError",
    "validate_mutation_ordering",
    "validate_no_duplicate_dirty_regions",
    "validate_dirty_region_references",
    "validate_replay_cursor",
    "validate_dirty_regions_bounded",
    "validate_mutation_result",
    "validate_workspace_reconstructibility",
    "validate_review_flags",
    "validate_workspace_complete",
]
