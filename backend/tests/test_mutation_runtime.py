"""
Tests for mutation runtime — deterministic mutation application

Test coverage:
- MutationContext immutability
- MutationRegistry dispatch and error handling
- apply_mutation determinism
- Bounded recompute scope generation
- Sequence replay determinism
- Validation enforcement
- Error handling and recovery
"""

import pytest
from datetime import datetime
from uuid import uuid4

from backend.semantic.workspace.enums import WorkspaceState, DirtyRegionType, ProjectionState
from backend.semantic.workspace.models import SemanticWorkspace, DirtyRegion
from backend.semantic.workspace.mutations.base import SemanticMutation, MutationType
from backend.semantic.workspace.mutations.relabel import RelabelMutation
from backend.semantic.workspace.mutations.split import SplitEntryMutation
from backend.semantic.workspace.mutations.merge import MergeEntryMutation
from backend.semantic.workspace.runtime.mutation_context import MutationContext
from backend.semantic.workspace.runtime.mutation_registry import (
    MutationRegistry,
    MutationHandlerError,
)
from backend.semantic.workspace.runtime.mutation_runtime import (
    MutationRuntime,
    MutationRuntimeError,
)
from backend.semantic.workspace.runtime.runtime_validation import RuntimeValidationError


def sorted_ids(ids: list) -> list:
    """Ensure IDs are sorted for deterministic mutation validation"""
    return sorted(ids)


class TestMutationContext:
    """Test MutationContext immutability and properties"""

    def test_context_is_frozen(self):
        """Verify context is immutable after creation"""
        context = MutationContext(
            context_id=uuid4(),
            execution_timestamp=datetime.now(),
            workspace_id=uuid4(),
            mutation_cursor=0,
            mutation_id=uuid4(),
            mutation_type="relabel",
            affected_entry_ids=[],
            affected_section_ids=[],
        )

        with pytest.raises(Exception):  # Pydantic ValidationError on frozen
            context.handler_name = "modified"

    def test_context_tracks_affected_regions(self):
        """Verify context correctly tracks affected regions"""
        entry_ids = [uuid4(), uuid4()]
        section_ids = [uuid4()]

        context = MutationContext(
            context_id=uuid4(),
            execution_timestamp=datetime.now(),
            workspace_id=uuid4(),
            mutation_cursor=5,
            mutation_id=uuid4(),
            mutation_type="split",
            affected_entry_ids=entry_ids,
            affected_section_ids=section_ids,
            estimated_recompute_count=10,
        )

        assert context.affected_entry_ids == entry_ids
        assert context.affected_section_ids == section_ids
        assert context.estimated_recompute_count == 10

    def test_context_is_bounded(self):
        """Verify context bounded check"""
        # Bounded context
        bounded_context = MutationContext(
            context_id=uuid4(),
            execution_timestamp=datetime.now(),
            workspace_id=uuid4(),
            mutation_cursor=0,
            mutation_id=uuid4(),
            mutation_type="relabel",
            affected_entry_ids=[uuid4() for _ in range(50)],
            affected_section_ids=[],
            estimated_recompute_count=100,
        )
        assert bounded_context.is_bounded()

        # Unbounded context (too many entries)
        unbounded_context = MutationContext(
            context_id=uuid4(),
            execution_timestamp=datetime.now(),
            workspace_id=uuid4(),
            mutation_cursor=0,
            mutation_id=uuid4(),
            mutation_type="relabel",
            affected_entry_ids=[uuid4() for _ in range(150)],
            affected_section_ids=[],
            estimated_recompute_count=300,
        )
        assert not unbounded_context.is_bounded()


class TestMutationRegistry:
    """Test MutationRegistry dispatch"""

    def test_registry_register_handler(self):
        """Verify handler registration"""
        registry = MutationRegistry()

        def dummy_handler(mutation, context):
            return {"result": "success"}

        registry.register(MutationType.RELABEL, dummy_handler)
        assert registry.is_registered(MutationType.RELABEL)

    def test_registry_dispatch_handler(self):
        """Verify handler dispatch"""
        registry = MutationRegistry()

        def relabel_handler(mutation, context):
            return {"result": "relabeled"}

        registry.register(MutationType.RELABEL, relabel_handler)

        handler = registry.get_handler(MutationType.RELABEL)
        assert handler is not None
        result = handler(None, None)
        assert result["result"] == "relabeled"

    def test_registry_unregistered_handler_error(self):
        """Verify error on unregistered handler access"""
        registry = MutationRegistry()

        with pytest.raises(MutationHandlerError):
            registry.get_handler(MutationType.SPLIT_ENTRY)

    def test_registry_duplicate_registration_error(self):
        """Verify error on duplicate handler registration"""
        registry = MutationRegistry()

        def handler1(m, c):
            return {}

        def handler2(m, c):
            return {}

        registry.register(MutationType.RELABEL, handler1)

        with pytest.raises(ValueError):
            registry.register(MutationType.RELABEL, handler2)

    def test_registry_get_all_registered_types(self):
        """Verify getting all registered types"""
        registry = MutationRegistry()

        def dummy_handler(m, c):
            return {}

        registry.register(MutationType.RELABEL, dummy_handler)
        registry.register(MutationType.SPLIT_ENTRY, dummy_handler)
        registry.register(MutationType.MERGE_ENTRIES, dummy_handler)

        types = registry.get_all_registered_types()
        assert len(types) == 3
        assert MutationType.RELABEL in types
        assert MutationType.SPLIT_ENTRY in types
        assert MutationType.MERGE_ENTRIES in types


class TestMutationRuntimeBasic:
    """Test basic MutationRuntime functionality"""

    @pytest.fixture
    def workspace(self):
        """Create test workspace"""
        entry_id_1 = uuid4()
        entry_id_2 = uuid4()
        section_id = uuid4()

        return SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            mutation_ids=[],
            current_entry_ids=[entry_id_1, entry_id_2],
            current_section_ids=[section_id],
            dirty_regions=[],
            mutation_cursor=0,
            current_projection_id=None,
            projection_state="fresh",
            requires_review=False,
            review_flags=[],
            state=WorkspaceState.ACTIVE,
            created_at=datetime.now(),
            updated_at=datetime.now(),
            workspace_version="1",
        )

    @pytest.fixture
    def runtime(self):
        """Create test runtime"""
        return MutationRuntime()

    def test_runtime_apply_mutation_determinism(self, workspace, runtime):
        """Verify mutation application is deterministic"""
        mutation_id = uuid4()
        entry_id = workspace.current_entry_ids[0]

        mutation = RelabelMutation(
            mutation_id=mutation_id,
            workspace_id=workspace.workspace_id,
            mutation_type=MutationType.RELABEL,
            created_by="test_user",
            created_at=datetime.now(),
            target_entry_ids=[entry_id],
            target_section_ids=[],
            reason="test relabel",
            old_label="Old Title",
            new_label="New Title",
            confidence_override=0.95,
            ambiguity_note=None,
            provenance_reference_ids=[],
            mutation_version="1.0",
        )

        result1 = runtime.apply_mutation(workspace, mutation)
        result2 = runtime.apply_mutation(workspace, mutation)

        # Results should be identical
        assert result1.applied_mutation_id == result2.applied_mutation_id
        assert result1.affected_entry_ids == result2.affected_entry_ids
        assert result1.recompute_scope_size == result2.recompute_scope_size

    def test_runtime_apply_mutation_bounded_scope(self, workspace, runtime):
        """Verify mutation generates bounded recompute scope"""
        mutation_id = uuid4()
        entry_id = workspace.current_entry_ids[0]

        mutation = RelabelMutation(
            mutation_id=mutation_id,
            workspace_id=workspace.workspace_id,
            mutation_type=MutationType.RELABEL,
            created_by="test_user",
            created_at=datetime.now(),
            target_entry_ids=[entry_id],
            target_section_ids=[],
            reason="test",
            old_label="Old",
            new_label="New",
            confidence_override=0.9,
            ambiguity_note=None,
            provenance_reference_ids=[],
            mutation_version="1.0",
        )

        result = runtime.apply_mutation(workspace, mutation)

        # Scope should be bounded
        assert result.recompute_scope_size <= 200
        assert len(result.affected_entry_ids) <= 100

    def test_runtime_create_context(self, workspace, runtime):
        """Verify context creation"""
        mutation_id = uuid4()
        entry_id = workspace.current_entry_ids[0]

        mutation = RelabelMutation(
            mutation_id=mutation_id,
            workspace_id=workspace.workspace_id,
            mutation_type=MutationType.RELABEL,
            created_by="test_user",
            created_at=datetime.now(),
            target_entry_ids=[entry_id],
            target_section_ids=[],
            reason="test",
            old_label="Old",
            new_label="New",
            confidence_override=0.9,
            ambiguity_note=None,
            provenance_reference_ids=[],
            mutation_version="1.0",
        )

        context = runtime.create_mutation_context(workspace, mutation)

        assert context.mutation_id == mutation_id
        assert context.mutation_type == "relabel"
        assert entry_id in context.affected_entry_ids


class TestMutationRuntimeValidation:
    """Test MutationRuntime validation enforcement"""

    @pytest.fixture
    def workspace(self):
        """Create test workspace"""
        entry_id = uuid4()
        section_id = uuid4()

        return SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            mutation_ids=[],
            current_entry_ids=[entry_id],
            current_section_ids=[section_id],
            dirty_regions=[],
            mutation_cursor=0,
            current_projection_id=None,
            projection_state="fresh",
            requires_review=False,
            review_flags=[],
            state=WorkspaceState.ACTIVE,
            created_at=datetime.now(),
            updated_at=datetime.now(),
            workspace_version="1",
        )

    @pytest.fixture
    def runtime(self):
        """Create test runtime"""
        return MutationRuntime()

    def test_runtime_rejects_duplicate_mutation(self, workspace, runtime):
        """Verify duplicate mutations rejected"""
        mutation_id = uuid4()
        entry_id = workspace.current_entry_ids[0]

        # Add mutation to workspace
        workspace.mutation_ids.append(mutation_id)

        mutation = RelabelMutation(
            mutation_id=mutation_id,
            workspace_id=workspace.workspace_id,
            mutation_type=MutationType.RELABEL,
            created_by="test_user",
            created_at=datetime.now(),
            target_entry_ids=[entry_id],
            target_section_ids=[],
            reason="test",
            old_label="Old",
            new_label="New",
            confidence_override=0.9,
            ambiguity_note=None,
            provenance_reference_ids=[],
            mutation_version="1.0",
        )

        with pytest.raises(MutationRuntimeError):
            runtime.apply_mutation(workspace, mutation)

    def test_runtime_rejects_invalid_workspace_state(self, workspace, runtime):
        """Verify invalid workspace state rejected"""
        workspace.state = WorkspaceState.REPLAY_MODE

        mutation = RelabelMutation(
            mutation_id=uuid4(),
            workspace_id=workspace.workspace_id,
            mutation_type=MutationType.RELABEL,
            created_by="test_user",
            created_at=datetime.now(),
            target_entry_ids=[workspace.current_entry_ids[0]],
            target_section_ids=[],
            reason="test",
            old_label="Old",
            new_label="New",
            confidence_override=0.9,
            ambiguity_note=None,
            provenance_reference_ids=[],
            mutation_version="1.0",
        )

        with pytest.raises(MutationRuntimeError):
            runtime.apply_mutation(workspace, mutation)


class TestMutationRuntimeSequence:
    """Test mutation sequence replay"""

    @pytest.fixture
    def workspace(self):
        """Create test workspace"""
        entry_id_1 = uuid4()
        entry_id_2 = uuid4()
        section_id = uuid4()

        return SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            mutation_ids=[],
            current_entry_ids=[entry_id_1, entry_id_2],
            current_section_ids=[section_id],
            dirty_regions=[],
            mutation_cursor=0,
            current_projection_id=None,
            projection_state="fresh",
            requires_review=False,
            review_flags=[],
            state=WorkspaceState.ACTIVE,
            created_at=datetime.now(),
            updated_at=datetime.now(),
            workspace_version="1",
        )

    @pytest.fixture
    def runtime(self):
        """Create test runtime"""
        return MutationRuntime()

    def test_sequence_replay_determinism(self, workspace, runtime):
        """Verify sequence replay is deterministic"""
        mutations = [
            RelabelMutation(
                mutation_id=uuid4(),
                workspace_id=workspace.workspace_id,
                mutation_type=MutationType.RELABEL,
                created_by="test_user",
                created_at=datetime.now(),
                target_entry_ids=[workspace.current_entry_ids[0]],
                target_section_ids=[],
                reason="mut1",
                old_label="Old1",
                new_label="New1",
                confidence_override=0.9,
                ambiguity_note=None,
                provenance_reference_ids=[],
                mutation_version="1.0",
            ),
            RelabelMutation(
                mutation_id=uuid4(),
                workspace_id=workspace.workspace_id,
                mutation_type=MutationType.RELABEL,
                created_by="test_user",
                created_at=datetime.now(),
                target_entry_ids=[workspace.current_entry_ids[1]],
                target_section_ids=[],
                reason="mut2",
                old_label="Old2",
                new_label="New2",
                confidence_override=0.85,
                ambiguity_note=None,
                provenance_reference_ids=[],
                mutation_version="1.0",
            ),
        ]

        results1 = runtime.apply_mutations_sequence(workspace, mutations)
        results2 = runtime.apply_mutations_sequence(workspace, mutations)

        assert len(results1) == len(results2) == 2
        for r1, r2 in zip(results1, results2):
            assert r1.applied_mutation_id == r2.applied_mutation_id
            assert r1.affected_entry_ids == r2.affected_entry_ids

    def test_sequence_maintains_order(self, workspace, runtime):
        """Verify sequence replay maintains mutation order"""
        mutations = [
            RelabelMutation(
                mutation_id=uuid4(),
                workspace_id=workspace.workspace_id,
                mutation_type=MutationType.RELABEL,
                created_by="test_user",
                created_at=datetime.now(),
                target_entry_ids=[workspace.current_entry_ids[0]],
                target_section_ids=[],
                reason="first",
                old_label="A",
                new_label="B",
                confidence_override=0.9,
                ambiguity_note=None,
                provenance_reference_ids=[],
                mutation_version="1.0",
            ),
            RelabelMutation(
                mutation_id=uuid4(),
                workspace_id=workspace.workspace_id,
                mutation_type=MutationType.RELABEL,
                created_by="test_user",
                created_at=datetime.now(),
                target_entry_ids=[workspace.current_entry_ids[1]],
                target_section_ids=[],
                reason="second",
                old_label="C",
                new_label="D",
                confidence_override=0.85,
                ambiguity_note=None,
                provenance_reference_ids=[],
                mutation_version="1.0",
            ),
        ]

        results = runtime.apply_mutations_sequence(workspace, mutations)

        assert results[0].applied_mutation_id == mutations[0].mutation_id
        assert results[1].applied_mutation_id == mutations[1].mutation_id


class TestMutationRuntimeBoundedness:
    """Test mutation runtime enforces boundedness"""

    def test_runtime_enforces_bounded_entry_count(self):
        """Verify runtime enforces bounded entry targets"""
        runtime = MutationRuntime()

        # Create workspace with many entries
        many_entry_ids = [uuid4() for _ in range(200)]

        workspace = SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            mutation_ids=[],
            current_entry_ids=many_entry_ids,
            current_section_ids=[uuid4()],
            dirty_regions=[],
            mutation_cursor=0,
            current_projection_id=None,
            projection_state="fresh",
            requires_review=False,
            review_flags=[],
            state=WorkspaceState.ACTIVE,
            created_at=datetime.now(),
            updated_at=datetime.now(),
            workspace_version="1",
        )

        # Create mutation targeting bounded subset
        mutation = RelabelMutation(
            mutation_id=uuid4(),
            workspace_id=workspace.workspace_id,
            mutation_type=MutationType.RELABEL,
            created_by="test_user",
            created_at=datetime.now(),
            target_entry_ids=sorted_ids(many_entry_ids[:50]),  # Bounded subset
            target_section_ids=[],
            reason="test",
            old_label="Old",
            new_label="New",
            confidence_override=0.9,
            ambiguity_note=None,
            provenance_reference_ids=[],
            mutation_version="1.0",
        )

        result = runtime.apply_mutation(workspace, mutation)

        # Result should be bounded
        assert result.recompute_scope_size <= 200
        assert len(result.affected_entry_ids) <= 100
