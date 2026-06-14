"""
Tests for local recompute engine — bounded semantic recomputation

Test coverage:
- RecomputeScope creation and validation
- DependencyGraph construction and traversal
- LocalRecomputeEngine recomputation
- Boundedness enforcement
- Unaffected region stability
- Determinism verification
"""

import pytest
from datetime import datetime
from uuid import uuid4

from backend.semantic.workspace.enums import WorkspaceState, ProjectionState
from backend.semantic.workspace.models import SemanticWorkspace, WorkspaceProjection
from backend.semantic.workspace.recompute.recompute_scope import (
    RecomputeScopeNeighborhood,
    create_neighborhood,
    validate_scope_bounded,
    ScopeValidationError,
)
from backend.semantic.workspace.recompute.dependency_graph import (
    create_dependency_graph_from_workspace,
    get_neighborhood_from_graph,
    DependencyError,
)
from backend.semantic.workspace.recompute.recompute_validation import (
    validate_recompute_scope_bounded,
    validate_no_full_document_invalidation,
    validate_recompute_determinism,
    RecomputeValidationError,
)
from backend.semantic.workspace.recompute.local_recompute import (
    LocalRecomputeEngine,
    LocalRecomputeError,
)


class TestRecomputeScope:
    """Test recompute scope creation and validation"""

    def test_create_neighborhood_basic(self):
        """Verify basic neighborhood creation"""
        core_entries = [uuid4(), uuid4()]
        core_sections = [uuid4()]

        neighborhood = create_neighborhood(
            core_entry_ids=core_entries,
            core_section_ids=core_sections,
        )

        assert set(neighborhood.core_entry_ids) == set(core_entries)
        assert set(neighborhood.core_section_ids) == set(core_sections)
        assert len(neighborhood.neighbor_entry_ids) == 0
        assert neighborhood.radius == 2

    def test_create_neighborhood_with_neighbors(self):
        """Verify neighborhood with neighbors"""
        core_entries = [uuid4()]
        neighbor_entries = [uuid4(), uuid4()]

        neighborhood = create_neighborhood(
            core_entry_ids=core_entries,
            core_section_ids=[],
            neighbor_entry_ids=neighbor_entries,
        )

        assert len(neighborhood.core_entry_ids) == 1
        assert len(neighborhood.neighbor_entry_ids) == 2
        assert neighborhood.is_bounded()

    def test_neighborhood_is_frozen(self):
        """Verify neighborhood is immutable"""
        neighborhood = create_neighborhood(
            core_entry_ids=[uuid4()],
            core_section_ids=[],
        )

        # Verify model is configured as frozen
        assert neighborhood.model_config.get("frozen") is True

    def test_validate_scope_bounded_success(self):
        """Verify valid bounded scope passes validation"""
        neighborhood = create_neighborhood(
            core_entry_ids=[uuid4() for _ in range(50)],
            core_section_ids=[uuid4() for _ in range(5)],
        )

        assert validate_scope_bounded(neighborhood)

    def test_validate_scope_unbounded_entries(self):
        """Verify unbounded entry count rejected"""
        neighborhood = RecomputeScopeNeighborhood(
            core_entry_ids=[uuid4() for _ in range(150)],  # Exceeds limit
            core_section_ids=[],
            neighbor_entry_ids=[],
            neighbor_section_ids=[],
        )

        with pytest.raises(ScopeValidationError):
            validate_scope_bounded(neighborhood)

    def test_validate_scope_unbounded_sections(self):
        """Verify unbounded section count rejected"""
        neighborhood = RecomputeScopeNeighborhood(
            core_entry_ids=[],
            core_section_ids=[uuid4() for _ in range(25)],  # Exceeds limit
            neighbor_entry_ids=[],
            neighbor_section_ids=[],
        )

        with pytest.raises(ScopeValidationError):
            validate_scope_bounded(neighborhood)


class TestDependencyGraph:
    """Test dependency graph construction and traversal"""

    def test_create_dependency_graph_basic(self):
        """Verify basic dependency graph creation"""
        entry_ids = [uuid4(), uuid4(), uuid4()]
        section_ids = [uuid4()]

        graph = create_dependency_graph_from_workspace(
            entry_ids=entry_ids,
            section_ids=section_ids,
        )

        assert len(graph.nodes) == 4  # 3 entries + 1 section
        assert all(nid in graph.nodes for nid in entry_ids)
        assert all(nid in graph.nodes for nid in section_ids)

    def test_graph_bounded(self):
        """Verify graph bounded to 150 nodes"""
        # Create more than 150 nodes
        entry_ids = [uuid4() for _ in range(200)]

        with pytest.raises(DependencyError):
            create_dependency_graph_from_workspace(
                entry_ids=entry_ids,
                section_ids=[],
            )

    def test_get_neighborhood_from_graph(self):
        """Verify neighborhood computation from graph"""
        core_entries = [uuid4(), uuid4()]
        other_entries = [uuid4() for _ in range(3)]
        all_entries = core_entries + other_entries

        graph = create_dependency_graph_from_workspace(
            entry_ids=all_entries,
            section_ids=[],
            entry_adjacency={
                core_entries[0]: (None, core_entries[1]),
                core_entries[1]: (core_entries[0], other_entries[0]),
                other_entries[0]: (core_entries[1], other_entries[1]),
                other_entries[1]: (other_entries[0], other_entries[2]),
                other_entries[2]: (other_entries[1], None),
            },
        )

        neighbors, _ = get_neighborhood_from_graph(
            graph,
            core_entries,
            radius=1,
        )

        # Should include entries adjacent to core
        assert other_entries[0] in neighbors  # Adjacent to core_entries[1]

    def test_graph_prevents_global_traversal(self):
        """Verify radius limit prevents runaway traversal"""
        # Create chain of entries
        entries = [uuid4() for _ in range(20)]
        adjacency = {}
        for i in range(len(entries) - 1):
            adjacency[entries[i]] = (entries[i - 1] if i > 0 else None, entries[i + 1])
        adjacency[entries[-1]] = (entries[-2], None)

        graph = create_dependency_graph_from_workspace(
            entry_ids=entries,
            section_ids=[],
            entry_adjacency=adjacency,
        )

        # Small radius should limit neighbors
        neighbors, _ = get_neighborhood_from_graph(
            graph,
            [entries[0]],
            radius=1,
        )

        # Should only expand by radius=1
        assert len(neighbors) <= 5  # Reasonable bound for radius 1


class TestLocalRecomputeEngine:
    """Test LocalRecomputeEngine recomputation"""

    @pytest.fixture
    def workspace(self):
        """Create test workspace"""
        entry_ids = [uuid4() for _ in range(10)]
        section_ids = [uuid4() for _ in range(2)]

        return SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            mutation_ids=[],
            current_entry_ids=entry_ids,
            current_section_ids=section_ids,
            dirty_regions=[],
            mutation_cursor=0,
            current_projection_id=None,
            projection_state="stale",
            requires_review=False,
            review_flags=[],
            state=WorkspaceState.ACTIVE,
            created_at=datetime.now(),
            updated_at=datetime.now(),
            workspace_version="1",
        )

    @pytest.fixture
    def engine(self):
        """Create test engine"""
        return LocalRecomputeEngine()

    def test_recompute_generates_projection(self, workspace, engine):
        """Verify recomputation generates valid projection"""
        scope = create_neighborhood(
            core_entry_ids=workspace.current_entry_ids[:3],
            core_section_ids=workspace.current_section_ids[:1],
        )

        projection = engine.recompute(workspace, scope)

        assert projection.workspace_id == workspace.workspace_id
        assert len(projection.visible_entry_ids) == len(workspace.current_entry_ids)
        assert len(projection.visible_section_ids) == len(workspace.current_section_ids)

    def test_recompute_determinism(self, workspace, engine):
        """Verify recomputation is deterministic"""
        scope = create_neighborhood(
            core_entry_ids=workspace.current_entry_ids[:3],
            core_section_ids=[],
        )

        proj1 = engine.recompute(workspace, scope)
        proj2 = engine.recompute(workspace, scope)

        assert proj1.visible_entry_ids == proj2.visible_entry_ids
        assert proj1.visible_section_ids == proj2.visible_section_ids

    def test_recompute_fails_unbounded_scope(self, workspace, engine):
        """Verify unbounded scope rejected"""
        # Create unbounded scope (>95% of workspace)
        scope = create_neighborhood(
            core_entry_ids=workspace.current_entry_ids,  # All entries
            core_section_ids=workspace.current_section_ids,  # All sections
        )

        with pytest.raises(LocalRecomputeError):
            engine.recompute(workspace, scope)

    def test_compute_neighborhood_from_entries(self, workspace, engine):
        """Verify neighborhood computation"""
        core_entries = workspace.current_entry_ids[:2]

        neighborhood = engine.compute_neighborhood_from_entries(
            workspace,
            core_entries,
            radius=1,
        )

        assert set(neighborhood.core_entry_ids) == set(core_entries)
        assert neighborhood.is_bounded()

    def test_is_recomputation_needed(self, workspace, engine):
        """Verify recomputation need detection"""
        workspace.projection_state = "stale"
        assert engine.is_recomputation_needed(workspace)

        workspace.projection_state = "fresh"
        assert not engine.is_recomputation_needed(workspace)


class TestBoundednessEnforcement:
    """Test boundedness enforcement"""

    def test_validate_no_full_document_invalidation_bounded(self):
        """Verify bounded scope passes"""
        scope_entries = [uuid4() for _ in range(50)]
        workspace_entry_count = 200

        assert validate_no_full_document_invalidation(scope_entries, workspace_entry_count)

    def test_validate_no_full_document_invalidation_unbounded(self):
        """Verify full-document scope rejected"""
        scope_entries = [uuid4() for _ in range(195)]  # 97.5% of workspace
        workspace_entry_count = 200

        with pytest.raises(RecomputeValidationError):
            validate_no_full_document_invalidation(scope_entries, workspace_entry_count)

    def test_validate_recompute_determinism(self):
        """Verify determinism check"""
        sorted_ids = [uuid4(), uuid4(), uuid4()]
        sorted_ids = sorted(sorted_ids)

        assert validate_recompute_determinism(sorted_ids)

    def test_validate_recompute_determinism_unsorted_fails(self):
        """Verify unsorted IDs rejected"""
        sorted_ids = [uuid4(), uuid4(), uuid4()]
        sorted_ids = sorted(sorted_ids)
        unsorted_ids = list(reversed(sorted_ids))

        with pytest.raises(RecomputeValidationError):
            validate_recompute_determinism(unsorted_ids)


class TestRecomputeIntegration:
    """Integration tests for recompute pipeline"""

    def test_full_recompute_pipeline(self):
        """Verify full recompute pipeline works end-to-end"""
        # Create workspace
        entry_ids = [uuid4() for _ in range(15)]
        section_ids = [uuid4() for _ in range(3)]

        workspace = SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            mutation_ids=[],
            current_entry_ids=entry_ids,
            current_section_ids=section_ids,
            dirty_regions=[],
            mutation_cursor=0,
            current_projection_id=None,
            projection_state="stale",
            requires_review=False,
            review_flags=[],
            state=WorkspaceState.ACTIVE,
            created_at=datetime.now(),
            updated_at=datetime.now(),
            workspace_version="1",
        )

        # Create engine and neighborhood
        engine = LocalRecomputeEngine()
        neighborhood = engine.compute_neighborhood_from_entries(
            workspace,
            entry_ids[:5],
            radius=2,
        )

        # Recompute
        projection = engine.recompute(workspace, neighborhood)

        # Verify
        assert len(projection.visible_entry_ids) == len(workspace.current_entry_ids)
        assert neighborhood.is_bounded()
