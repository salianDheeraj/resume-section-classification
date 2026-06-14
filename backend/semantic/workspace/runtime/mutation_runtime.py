"""
Mutation runtime — deterministic mutation application coordinator

Purpose:
- Coordinate mutation application workflow
- Bounded semantic state updates
- Localized invalidation generation
- Replay-safe semantics
"""

from datetime import datetime
from uuid import uuid4

from backend.semantic.workspace.mutations.base import SemanticMutation
from backend.semantic.workspace.mutations.validation import validate_mutation_complete
from backend.semantic.workspace.models import (
    SemanticWorkspace,
    WorkspaceMutationResult,
)
from backend.semantic.workspace.runtime.mutation_context import MutationContext
from backend.semantic.workspace.runtime.mutation_registry import MutationRegistry
from backend.semantic.workspace.runtime.mutation_application import (
    apply_mutation_to_workspace,
)
from backend.semantic.workspace.runtime.runtime_validation import (
    validate_mutation_can_be_applied,
    validate_mutation_result_consistency,
    validate_replay_determinism,
    RuntimeValidationError,
)


class MutationRuntimeError(RuntimeError):
    """Raised when mutation runtime operation fails"""

    pass


class MutationRuntime:
    """
    Deterministic mutation application coordinator.
    
    Purpose:
    - Coordinate mutation application workflow
    - Generate bounded semantic side effects
    - Preserve replayability and determinism
    - Maintain append-only mutation semantics
    
    Responsibilities:
    - Validate mutations
    - Generate dirty regions
    - Create recompute scopes
    - Generate mutation results
    - Preserve base ISR immutability
    
    DOES NOT:
    - Rerun parser
    - Mutate ISR
    - Perform semantic inference
    - Globally recompute structure
    
    Invariant I.4: Mutation Boundaries
    - Base ISR never modified
    - Mutations are appended only
    - Mutations never removed
    
    Invariant I.3: Localized Recomputation
    - Mutations generate bounded dirty regions
    - Recompute scopes limited to neighborhoods
    - No full-document invalidation
    """

    def __init__(self, registry: MutationRegistry | None = None):
        """
        Initialize mutation runtime.
        
        Args:
            registry: Optional pre-configured mutation registry
        """
        self.registry = registry or MutationRegistry()

    def apply_mutation(
        self,
        workspace: SemanticWorkspace,
        mutation: SemanticMutation,
    ) -> WorkspaceMutationResult:
        """
        Apply mutation to workspace, generating side effects.
        
        Purpose:
        - Deterministic mutation application
        - Bounded semantic state update
        - Preserve replayability
        
        Process:
        1. Validate mutation schema
        2. Validate mutation can be applied to workspace
        3. Generate dirty regions
        4. Create recompute scope
        5. Generate mutation result
        6. Validate result consistency
        7. Return result
        
        Note: This returns the mutation result (containing dirty regions
        and recompute scope) but does NOT modify the workspace. The workspace
        is updated separately by the calling code.
        
        Args:
            workspace: SemanticWorkspace to mutate
            mutation: SemanticMutation to apply
        
        Returns:
            WorkspaceMutationResult containing side effects
        
        Raises:
            MutationRuntimeError: If application fails
        """
        try:
            # Step 1: Validate mutation schema
            validate_mutation_complete(mutation)

            # Step 2: Validate mutation can be applied
            validate_mutation_can_be_applied(workspace, mutation)

            # Step 3: Apply mutation (get dirty regions and recompute scope)
            result = apply_mutation_to_workspace(workspace, mutation)

            # Step 4: Validate result consistency
            validate_mutation_result_consistency(workspace, mutation, result)

            return result

        except RuntimeValidationError as e:
            raise MutationRuntimeError(f"Validation failed: {str(e)}")
        except Exception as e:
            raise MutationRuntimeError(f"Mutation application failed: {str(e)}")

    def apply_mutations_sequence(
        self,
        workspace: SemanticWorkspace,
        mutations: list[SemanticMutation],
    ) -> list[WorkspaceMutationResult]:
        """
        Apply sequence of mutations deterministically.
        
        Purpose:
        - Replay mutations in order
        - Generate cumulative side effects
        - Preserve determinism
        
        Args:
            workspace: SemanticWorkspace to mutate
            mutations: Ordered sequence of mutations
        
        Returns:
            List of mutation results (parallel to input mutations)
        
        Raises:
            MutationRuntimeError: If sequence application fails
        """
        # Validate sequence determinism
        validate_replay_determinism(mutations)

        results = []

        for mutation in mutations:
            result = self.apply_mutation(workspace, mutation)
            results.append(result)

        return results

    def create_mutation_context(
        self,
        workspace: SemanticWorkspace,
        mutation: SemanticMutation,
    ) -> MutationContext:
        """
        Create immutable context for mutation handler.
        
        Purpose:
        - Provide bounded handler context
        - Preserve determinism
        - Enable audit trail
        
        Args:
            workspace: Workspace being mutated
            mutation: Mutation being applied
        
        Returns:
            Immutable MutationContext
        """
        return MutationContext(
            context_id=uuid4(),
            execution_timestamp=datetime.now(),
            workspace_id=workspace.workspace_id,
            mutation_cursor=workspace.mutation_cursor,
            mutation_id=mutation.mutation_id,
            mutation_type=mutation.mutation_type.value,
            affected_entry_ids=sorted(mutation.target_entry_ids),
            affected_section_ids=sorted(mutation.target_section_ids),
            estimated_recompute_count=min(len(mutation.target_entry_ids) * 3, 200),
        )

    def get_registry(self) -> MutationRegistry:
        """
        Get mutation registry.
        
        Returns:
            MutationRegistry used by runtime
        """
        return self.registry

    def is_mutation_type_supported(self, mutation: SemanticMutation) -> bool:
        """
        Check if mutation type is supported.
        
        Args:
            mutation: Mutation to check
        
        Returns:
            True if supported
        """
        return self.registry.is_registered(mutation.mutation_type)
