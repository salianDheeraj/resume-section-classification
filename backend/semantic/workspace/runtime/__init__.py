"""
Mutation runtime — deterministic mutation application coordinator

Core concept:
- Mutations are applied deterministically
- Bounded semantic state updates only
- Base ISR never modified
- Replayable and auditable

Modules:
- mutation_context: Immutable execution context
- mutation_registry: Explicit handler dispatch
- mutation_application: Bounded mutation application
- mutation_runtime: Main coordinator
- runtime_validation: Runtime constraint enforcement

Invariants enforced:
- I.4: Mutation Boundaries (base ISR immutable)
- I.3: Localized Recomputation (bounded updates)
- I.2: Deterministic Replayability (ordered, deterministic)
- I.7: Human Correction Priority (mutations are primary path)
"""

from backend.semantic.workspace.runtime.mutation_context import (
    MutationContext,
)
from backend.semantic.workspace.runtime.mutation_registry import (
    MutationRegistry,
    MutationHandlerError,
)
from backend.semantic.workspace.runtime.mutation_application import (
    apply_mutation_to_workspace,
    collect_affected_regions_for_mutation,
    MutationApplicationError,
)
from backend.semantic.workspace.runtime.mutation_runtime import (
    MutationRuntime,
    MutationRuntimeError,
)
from backend.semantic.workspace.runtime.runtime_validation import (
    validate_mutation_can_be_applied,
    validate_mutation_result_consistency,
    validate_replay_determinism,
    RuntimeValidationError,
)

__all__ = [
    # Context
    "MutationContext",
    # Registry
    "MutationRegistry",
    "MutationHandlerError",
    # Application
    "apply_mutation_to_workspace",
    "collect_affected_regions_for_mutation",
    "MutationApplicationError",
    # Runtime
    "MutationRuntime",
    "MutationRuntimeError",
    # Validation
    "validate_mutation_can_be_applied",
    "validate_mutation_result_consistency",
    "validate_replay_determinism",
    "RuntimeValidationError",
]
