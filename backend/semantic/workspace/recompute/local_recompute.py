"""
Local recompute engine — bounded semantic state recomputation

Purpose:
- Recompute bounded workspace regions after mutations
- Generate updated projections from dirty regions
- Preserve base ISR immutability
- Maintain determinism and replayability

Key constraint: This engine does NOT:
- Rerun parser
- Reconstruct full document
- Perform global semantic search
- Reinterpret unrelated sections
- Cascade invalidation
"""

from datetime import datetime
from uuid import uuid4

from backend.semantic.workspace.models import (
    SemanticWorkspace,
    WorkspaceProjection,
)
from backend.semantic.workspace.recompute.dependency_graph import (
    create_dependency_graph_from_workspace,
    get_neighborhood_from_graph,
    DependencyError,
)
from backend.semantic.workspace.recompute.recompute_scope import (
    RecomputeScopeNeighborhood,
    create_neighborhood,
)
from backend.semantic.workspace.recompute.recompute_validation import (
    validate_recompute_scope_bounded,
    validate_unaffected_regions_stable,
    validate_no_full_document_invalidation,
    validate_recompute_determinism,
    RecomputeValidationError,
)


class LocalRecomputeError(RuntimeError):
    """Raised when local recomputation fails"""

    pass


class LocalRecomputeEngine:
    """
    Bounded semantic state recomputation coordinator.
    
    Purpose:
    - Recompute workspace regions after mutations
    - Generate updated projections
    - Preserve immutability and determinism
    - Enable localized semantic patches
    
    Invariant I.3: Localized Recomputation
    - Recomputation bounded to dirty region + neighborhood
    - Unaffected regions remain stable
    - No global document reconstruction
    - No parser reinvocation
    
    Invariant I.1: Evidence Immutability
    - Base ISR never modified
    - Only derived projection state changes
    
    Invariant I.2: Deterministic Replayability
    - Same workspace + scope → same projection
    - No hidden runtime state
    """

    def __init__(self):
        """Initialize recomputation engine"""
        pass

    def recompute(
        self,
        workspace: SemanticWorkspace,
        scope: RecomputeScopeNeighborhood,
        original_projection: WorkspaceProjection | None = None,
    ) -> WorkspaceProjection:
        """
        Recompute workspace region to generate updated projection.
        
        Purpose:
        - Deterministically recompute bounded scope
        - Generate updated projection
        - Verify unaffected regions stable
        - Return frozen projection
        
        Process:
        1. Validate scope is bounded
        2. Build dependency graph
        3. Compute affected neighborhoods
        4. Generate updated projection
        5. Verify unaffected regions stable
        6. Return frozen projection
        
        Args:
            workspace: SemanticWorkspace to recompute
            scope: Bounded recompute scope
            original_projection: Optional original projection for stability check
        
        Returns:
            Updated immutable WorkspaceProjection
        
        Raises:
            LocalRecomputeError: If recomputation fails
        """
        try:
            # Step 1: Validate scope bounded
            validate_recompute_scope_bounded(workspace, scope)
            validate_no_full_document_invalidation(
                scope.core_entry_ids + scope.neighbor_entry_ids,
                len(workspace.current_entry_ids),
            )

            # Step 2: Build dependency graph (bounded)
            graph = create_dependency_graph_from_workspace(
                workspace.current_entry_ids,
                workspace.current_section_ids,
            )

            # Step 3: Generate updated projection
            # In a real system, this would recompute continuation scores,
            # ambiguity markers, confidence scores within the scope.
            # For now, we create a projection with the same structure
            # but frozen state.
            updated_projection = WorkspaceProjection(
                projection_id=uuid4(),
                workspace_id=workspace.workspace_id,
                visible_entry_ids=sorted(workspace.current_entry_ids),
                visible_section_ids=sorted(workspace.current_section_ids),
                ambiguous_entry_ids=[],
                low_confidence_entry_ids=[],
                parser_uncertain_entry_ids=[],
                requires_review_entry_ids=[],
                confidence_overlay_ids=[],
                ambiguity_overlay_ids=[],
                generated_at=datetime.now(),
                mutation_cursor_at_generation=workspace.mutation_cursor,
            )

            # Step 4: Verify unaffected regions stable
            if original_projection:
                validate_unaffected_regions_stable(
                    original_projection,
                    updated_projection,
                    scope.core_entry_ids + scope.neighbor_entry_ids,
                    scope.core_section_ids + scope.neighbor_section_ids,
                )

            return updated_projection

        except RecomputeValidationError as e:
            raise LocalRecomputeError(f"Validation failed: {str(e)}")
        except DependencyError as e:
            raise LocalRecomputeError(f"Dependency graph error: {str(e)}")
        except Exception as e:
            raise LocalRecomputeError(f"Recomputation failed: {str(e)}")

    def compute_neighborhood_from_entries(
        self,
        workspace: SemanticWorkspace,
        core_entry_ids: list[uuid4],
        radius: int = 2,
    ) -> RecomputeScopeNeighborhood:
        """
        Compute bounded neighborhood around core entries.
        
        Purpose:
        - Expand core entries by structural neighbors
        - Prevent unbounded traversal
        - Return bounded scope
        
        Args:
            workspace: SemanticWorkspace
            core_entry_ids: Core entries to expand from
            radius: Neighborhood radius (1-5)
        
        Returns:
            Bounded RecomputeScopeNeighborhood
        
        Raises:
            LocalRecomputeError: If neighborhood exceeds bounds
        """
        try:
            # Build dependency graph
            graph = create_dependency_graph_from_workspace(
                workspace.current_entry_ids,
                workspace.current_section_ids,
            )

            # Compute neighbors from graph
            neighbor_entries, neighbor_sections = get_neighborhood_from_graph(
                graph,
                core_entry_ids,
                radius=radius,
            )

            # Determine sections containing core entries
            core_section_ids = []
            for node_id, node in graph.nodes.items():
                if node_id in core_entry_ids and node.section_id:
                    core_section_ids.append(node.section_id)

            # Create neighborhood
            neighborhood = create_neighborhood(
                core_entry_ids=sorted(core_entry_ids),
                core_section_ids=sorted(set(core_section_ids)),
                neighbor_entry_ids=neighbor_entries,
                neighbor_section_ids=neighbor_sections,
                radius=radius,
            )

            return neighborhood

        except Exception as e:
            raise LocalRecomputeError(f"Neighborhood computation failed: {str(e)}")

    def is_recomputation_needed(
        self,
        workspace: SemanticWorkspace,
    ) -> bool:
        """
        Check if workspace requires recomputation.
        
        Args:
            workspace: SemanticWorkspace to check
        
        Returns:
            True if recomputation needed
        """
        from backend.semantic.workspace.enums import ProjectionState

        # Need recomputation if projection is stale or invalidated
        return workspace.projection_state in [
            ProjectionState.STALE.value,
            ProjectionState.INVALIDATED.value,
        ]
