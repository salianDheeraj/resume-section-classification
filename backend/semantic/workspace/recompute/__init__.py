"""
Local recompute engine — bounded semantic state recomputation

Core concept:
- Recomputation is bounded to dirty regions + neighborhoods
- Base ISR never modified, only derived projections change
- Deterministic and replayable
- No parser reinvocation or global reconstruction

Modules:
- recompute_scope: Bounded locality boundaries
- dependency_graph: Shallow, local-only dependency tracking
- recompute_validation: Constraint enforcement
- local_recompute: Main recomputation coordinator

Invariants enforced:
- I.1: Evidence Immutability (base ISR frozen)
- I.2: Deterministic Replayability (same inputs → same outputs)
- I.3: Localized Recomputation (bounded, neighborhood-only)
"""

from backend.semantic.workspace.recompute.recompute_scope import (
    RecomputeScopeNeighborhood,
    ScopeValidationError,
    validate_scope_bounded,
    create_neighborhood,
    get_full_scope_entry_ids,
    get_full_scope_section_ids,
)
from backend.semantic.workspace.recompute.dependency_graph import (
    DependencyNode,
    BoundedDependencyGraph,
    DependencyError,
    create_dependency_graph_from_workspace,
    get_neighborhood_from_graph,
)
from backend.semantic.workspace.recompute.recompute_validation import (
    RecomputeValidationError,
    validate_recompute_scope_bounded,
    validate_unaffected_regions_stable,
    validate_no_full_document_invalidation,
    validate_recompute_determinism,
)
from backend.semantic.workspace.recompute.local_recompute import (
    LocalRecomputeEngine,
    LocalRecomputeError,
)

__all__ = [
    # Recompute scope
    "RecomputeScopeNeighborhood",
    "ScopeValidationError",
    "validate_scope_bounded",
    "create_neighborhood",
    "get_full_scope_entry_ids",
    "get_full_scope_section_ids",
    # Dependency graph
    "DependencyNode",
    "BoundedDependencyGraph",
    "DependencyError",
    "create_dependency_graph_from_workspace",
    "get_neighborhood_from_graph",
    # Validation
    "RecomputeValidationError",
    "validate_recompute_scope_bounded",
    "validate_unaffected_regions_stable",
    "validate_no_full_document_invalidation",
    "validate_recompute_determinism",
    # Main engine
    "LocalRecomputeEngine",
    "LocalRecomputeError",
]
