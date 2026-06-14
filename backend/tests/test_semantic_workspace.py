"""
Tests for SemanticWorkspace layer

Test suite validates:
- Deterministic workspace creation and state transitions
- Mutation ordering enforcement
- Dirty region tracking and deduplication
- Projection immutability
- Invariant validation

Core tests:
1. Workspace creation deterministic
2. Mutation ordering preserved
3. Dirty region serialization stable
4. Projection immutable
5. Duplicate mutation validation failure
6. Replay cursor validation
7. RecomputeScope boundedness
8. No mutation of frozen projections
9. Workspace rebuild consistency
10. Deterministic equality across reruns
"""

import pytest
from datetime import datetime
from uuid import UUID, uuid4

from backend.semantic.workspace import (
    DirtyRegion,
    DirtyRegionType,
    MutationState,
    ProjectionState,
    RecomputeLevel,
    RecomputeScope,
    ReviewState,
    SemanticWorkspace,
    WorkspaceState,
    WorkspaceMutationResult,
    WorkspaceProjection,
    WorkspaceValidationError,
    create_empty_projection,
    create_entry_dirty_region,
    create_projection_from_workspace,
    create_recompute_scope,
    merge_dirty_regions,
    validate_mutation_ordering,
    validate_no_duplicate_dirty_regions,
    validate_workspace_complete,
)


class TestWorkspaceCreationDeterministic:
    """Test 1: Workspace creation deterministic"""

    def test_workspace_creation_identical_inputs_same_output(self):
        """Creating workspaces with identical inputs produces identical state"""
        workspace_id = uuid4()
        document_id = uuid4()
        base_isr_id = uuid4()
        evidence_doc_id = uuid4()

        # Create first workspace
        ws1 = SemanticWorkspace(
            workspace_id=workspace_id,
            document_id=document_id,
            base_isr_id=base_isr_id,
            evidence_document_id=evidence_doc_id,
            state=WorkspaceState.ACTIVE,
            workspace_version="1.0",
            created_at=datetime(2024, 1, 1, 12, 0, 0),
            updated_at=datetime(2024, 1, 1, 12, 0, 0),
        )

        # Create second workspace (identical inputs)
        ws2 = SemanticWorkspace(
            workspace_id=workspace_id,
            document_id=document_id,
            base_isr_id=base_isr_id,
            evidence_document_id=evidence_doc_id,
            state=WorkspaceState.ACTIVE,
            workspace_version="1.0",
            created_at=datetime(2024, 1, 1, 12, 0, 0),
            updated_at=datetime(2024, 1, 1, 12, 0, 0),
        )

        # Assert identical state
        assert ws1.workspace_id == ws2.workspace_id
        assert ws1.document_id == ws2.document_id
        assert ws1.base_isr_id == ws2.base_isr_id
        assert ws1.evidence_document_id == ws2.evidence_document_id
        assert ws1.state == ws2.state
        assert ws1.mutation_ids == ws2.mutation_ids
        assert ws1.current_entry_ids == ws2.current_entry_ids
        assert ws1.dirty_regions == ws2.dirty_regions

    def test_empty_workspace_initial_state(self):
        """Empty workspace has correct initial state"""
        ws = SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
        )

        assert ws.state == WorkspaceState.EMPTY
        assert len(ws.mutation_ids) == 0
        assert len(ws.current_entry_ids) == 0
        assert len(ws.current_section_ids) == 0
        assert len(ws.dirty_regions) == 0
        assert ws.mutation_cursor == 0
        assert ws.requires_review is False


class TestMutationOrderingPreserved:
    """Test 2: Mutation ordering preserved"""

    def test_mutation_list_ordering_deterministic(self):
        """Mutation IDs maintain deterministic order"""
        mutation_ids = [uuid4() for _ in range(5)]

        ws = SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            mutation_ids=mutation_ids.copy(),
        )

        # Order must be preserved
        assert ws.mutation_ids == mutation_ids
        # Verify mutation count
        assert len(ws.mutation_ids) == 5

    def test_mutation_cursor_respects_mutation_count(self):
        """Mutation cursor stays within bounds"""
        mutation_ids = [uuid4() for _ in range(3)]

        ws = SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            mutation_ids=mutation_ids,
            mutation_cursor=2,
        )

        assert ws.mutation_cursor <= len(ws.mutation_ids)
        assert ws.can_redo()
        assert ws.can_undo()

    def test_duplicate_mutations_detected_by_validation(self):
        """Validation fails on duplicate mutation IDs"""
        mutation_id = uuid4()
        duplicate_mutations = [mutation_id, mutation_id, uuid4()]

        ws = SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            mutation_ids=duplicate_mutations,
        )

        with pytest.raises(WorkspaceValidationError, match="Duplicate mutation"):
            validate_mutation_ordering(ws)


class TestDirtyRegionSerializationStable:
    """Test 3: Dirty region serialization stable"""

    def test_dirty_region_deterministic_equality(self):
        """DirtyRegion objects with same state are equal"""
        entry_ids = [uuid4() for _ in range(3)]
        section_ids = [uuid4() for _ in range(2)]
        mutation_id = uuid4()

        region1 = DirtyRegion(
            region_id=uuid4(),
            region_type=DirtyRegionType.ENTRY,
            affected_entry_ids=entry_ids,
            affected_section_ids=section_ids,
            created_by_mutation_id=mutation_id,
            reason="Test mutation",
            created_at=datetime(2024, 1, 1, 12, 0, 0),
        )

        region2 = DirtyRegion(
            region_id=uuid4(),
            region_type=DirtyRegionType.ENTRY,
            affected_entry_ids=entry_ids,
            affected_section_ids=section_ids,
            created_by_mutation_id=mutation_id,
            reason="Test mutation",
            created_at=datetime(2024, 1, 1, 12, 0, 0),
        )

        # Same content = equal (except region_id)
        assert region1.region_type == region2.region_type
        assert set(region1.affected_entry_ids) == set(region2.affected_entry_ids)

    def test_dirty_region_serialization_roundtrip(self):
        """DirtyRegion serializes and deserializes deterministically"""
        entry_ids = [uuid4() for _ in range(2)]
        region = DirtyRegion(
            region_id=uuid4(),
            region_type=DirtyRegionType.CONFIDENCE,
            affected_entry_ids=entry_ids,
            created_by_mutation_id=uuid4(),
            reason="Confidence recalc",
            created_at=datetime(2024, 1, 1, 12, 0, 0),
        )

        # Serialize
        json_data = region.model_dump_json()

        # Deserialize
        restored = DirtyRegion.model_validate_json(json_data)

        # Assert identical
        assert restored.region_id == region.region_id
        assert restored.region_type == region.region_type
        assert set(restored.affected_entry_ids) == set(region.affected_entry_ids)

    def test_merge_dirty_regions_deduplicates(self):
        """merge_dirty_regions removes identical regions"""
        entry_ids = [uuid4() for _ in range(2)]
        mutation_id = uuid4()

        region1 = create_entry_dirty_region(entry_ids, [], mutation_id, "Change 1")
        region2 = create_entry_dirty_region(entry_ids, [], mutation_id, "Change 2")
        region3 = create_entry_dirty_region([uuid4()], [], mutation_id, "Change 3")

        # Merge all three
        merged = merge_dirty_regions([region1, region2, region3])

        # Should deduplicate the first two
        assert len(merged) <= 2
        # Should preserve distinct regions
        assert any(
            set(r.affected_entry_ids) == set(entry_ids) for r in merged
        )


class TestProjectionImmutable:
    """Test 4: Projection immutable"""

    def test_workspace_projection_frozen(self):
        """WorkspaceProjection is frozen (immutable)"""
        projection = WorkspaceProjection(
            projection_id=uuid4(),
            workspace_id=uuid4(),
            generated_at=datetime.now(),
            mutation_cursor_at_generation=0,
        )

        # Try to modify (should fail)
        with pytest.raises(Exception):  # pydantic validation error
            projection.visible_entry_ids = [uuid4()]

    def test_projection_from_workspace_immutable(self):
        """Projections created from workspace are immutable"""
        ws = SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            current_entry_ids=[uuid4() for _ in range(3)],
        )

        projection = create_projection_from_workspace(ws)

        # Assert frozen
        assert projection.model_config.get("frozen") is True
        # Try to modify (should fail)
        with pytest.raises(Exception):
            projection.visible_entry_ids = []

    def test_empty_projection_immutable(self):
        """Empty projections are immutable"""
        projection = create_empty_projection(uuid4())

        with pytest.raises(Exception):
            projection.visible_entry_ids = [uuid4()]


class TestDuplicateMutationValidationFailure:
    """Test 5: Duplicate mutation validation failure"""

    def test_validate_duplicate_mutations_fails(self):
        """Validation fails hard on duplicate mutations"""
        mutation_id = uuid4()
        mutations = [mutation_id, uuid4(), mutation_id]  # Duplicate at end

        ws = SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            mutation_ids=mutations,
        )

        with pytest.raises(WorkspaceValidationError):
            validate_mutation_ordering(ws)

    def test_validate_no_duplicate_dirty_regions_fails(self):
        """Validation fails on duplicate dirty regions"""
        entry_ids = [uuid4() for _ in range(2)]
        mutation_id = uuid4()

        region1 = DirtyRegion(
            region_id=uuid4(),
            region_type=DirtyRegionType.ENTRY,
            affected_entry_ids=entry_ids,
            created_by_mutation_id=mutation_id,
            reason="Change",
            created_at=datetime.now(),
        )

        # Create duplicate (different region_id, same type/entries)
        region2 = DirtyRegion(
            region_id=uuid4(),
            region_type=DirtyRegionType.ENTRY,
            affected_entry_ids=entry_ids,
            created_by_mutation_id=mutation_id,
            reason="Change",
            created_at=datetime.now(),
        )

        ws = SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            dirty_regions=[region1, region2],
            current_entry_ids=entry_ids,
        )

        with pytest.raises(WorkspaceValidationError):
            validate_no_duplicate_dirty_regions(ws)


class TestReplayCursorValidation:
    """Test 6: Replay cursor validation"""

    def test_replay_cursor_bounds_enforcement(self):
        """Cursor must be within [0, len(mutations)]"""
        mutations = [uuid4() for _ in range(3)]

        # Valid: cursor at start
        ws1 = SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            mutation_ids=mutations,
            mutation_cursor=0,
        )
        assert validate_mutation_ordering(ws1)

        # Valid: cursor at end
        ws2 = SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            mutation_ids=mutations,
            mutation_cursor=3,
        )
        assert validate_mutation_ordering(ws2)

        # Invalid: cursor past end
        ws3 = SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            mutation_ids=mutations,
            mutation_cursor=10,
        )
        with pytest.raises(WorkspaceValidationError):
            validate_mutation_ordering(ws3)


class TestRecomputeScopeBoundedness:
    """Test 7: RecomputeScope boundedness"""

    def test_recompute_scope_respects_entry_bounds(self):
        """RecomputeScope fails if entries exceed 100"""
        # Create many dirty regions
        big_entry_list = [uuid4() for _ in range(150)]

        region = DirtyRegion(
            region_id=uuid4(),
            region_type=DirtyRegionType.ENTRY,
            affected_entry_ids=big_entry_list,
            created_by_mutation_id=uuid4(),
            reason="Too many",
            created_at=datetime.now(),
        )

        # Should fail to create scope
        with pytest.raises(ValueError, match="too large"):
            create_recompute_scope([region], uuid4())

    def test_recompute_scope_bounded_returns_true(self):
        """RecomputeScope within bounds validates"""
        entry_ids = [uuid4() for _ in range(50)]

        region = DirtyRegion(
            region_id=uuid4(),
            region_type=DirtyRegionType.ENTRY,
            affected_entry_ids=entry_ids,
            created_by_mutation_id=uuid4(),
            reason="Within bounds",
            created_at=datetime.now(),
        )

        scope = create_recompute_scope([region], uuid4())

        assert scope.is_bounded()
        assert len(scope.entry_ids) == 50


class TestNoMutationOfFrozenProjections:
    """Test 8: No mutation of frozen projections"""

    def test_frozen_projection_rejects_modification(self):
        """Frozen WorkspaceProjection rejects direct reassignment"""
        projection = create_empty_projection(uuid4())

        # Try to reassign field (should fail)
        with pytest.raises(Exception):  # pydantic validation
            projection.visible_entry_ids = [uuid4()]

        # Try to reassign other fields
        with pytest.raises(Exception):
            projection.ambiguous_entry_ids = [uuid4()]

        with pytest.raises(Exception):
            projection.confidence_overlay_ids = [uuid4()]


class TestWorkspaceRebuildConsistency:
    """Test 9: Workspace rebuild consistency"""

    def test_workspace_deterministic_equality_with_same_state(self):
        """Two workspaces with identical state are equal"""
        workspace_id = uuid4()
        document_id = uuid4()
        base_isr_id = uuid4()
        evidence_doc_id = uuid4()
        entry_ids = [uuid4() for _ in range(3)]
        mutation_ids = [uuid4() for _ in range(2)]

        ws1 = SemanticWorkspace(
            workspace_id=workspace_id,
            document_id=document_id,
            base_isr_id=base_isr_id,
            evidence_document_id=evidence_doc_id,
            current_entry_ids=entry_ids,
            mutation_ids=mutation_ids,
            mutation_cursor=2,
            state=WorkspaceState.ACTIVE,
            created_at=datetime(2024, 1, 1, 12, 0, 0),
            updated_at=datetime(2024, 1, 1, 12, 0, 0),
        )

        ws2 = SemanticWorkspace(
            workspace_id=workspace_id,
            document_id=document_id,
            base_isr_id=base_isr_id,
            evidence_document_id=evidence_doc_id,
            current_entry_ids=entry_ids,
            mutation_ids=mutation_ids,
            mutation_cursor=2,
            state=WorkspaceState.ACTIVE,
            created_at=datetime(2024, 1, 1, 12, 0, 0),
            updated_at=datetime(2024, 1, 1, 12, 0, 0),
        )

        # Should be "equal" in terms of semantic state
        assert ws1.workspace_id == ws2.workspace_id
        assert ws1.mutation_ids == ws2.mutation_ids
        assert ws1.current_entry_ids == ws2.current_entry_ids
        assert ws1.mutation_cursor == ws2.mutation_cursor


class TestDeterministicEqualityAcrossReruns:
    """Test 10: Deterministic equality across reruns"""

    def test_workspace_serialization_deserializaton_preserves_state(self):
        """Workspace serializes and deserializes deterministically"""
        ws = SemanticWorkspace(
            workspace_id=uuid4(),
            document_id=uuid4(),
            base_isr_id=uuid4(),
            evidence_document_id=uuid4(),
            current_entry_ids=[uuid4() for _ in range(3)],
            mutation_ids=[uuid4() for _ in range(2)],
            mutation_cursor=1,
            state=WorkspaceState.ACTIVE,
            requires_review=True,
            review_flags=[str(uuid4()) for _ in range(2)],
        )

        # Serialize
        json_data = ws.model_dump_json()

        # Deserialize
        restored = SemanticWorkspace.model_validate_json(json_data)

        # Assert identical
        assert restored.workspace_id == ws.workspace_id
        assert restored.document_id == ws.document_id
        assert restored.current_entry_ids == ws.current_entry_ids
        assert restored.mutation_ids == ws.mutation_ids
        assert restored.mutation_cursor == ws.mutation_cursor
        assert restored.state == ws.state
        assert restored.requires_review == ws.requires_review

    def test_projection_serialization_deterministic(self):
        """WorkspaceProjection serializes deterministically"""
        ws_id = uuid4()
        entry_ids = [uuid4() for _ in range(5)]

        projection = WorkspaceProjection(
            projection_id=uuid4(),
            workspace_id=ws_id,
            visible_entry_ids=entry_ids,
            visible_section_ids=[uuid4() for _ in range(2)],
            generated_at=datetime(2024, 1, 1, 12, 0, 0),
            mutation_cursor_at_generation=5,
        )

        # Serialize
        json_data = projection.model_dump_json()

        # Deserialize
        restored = WorkspaceProjection.model_validate_json(json_data)

        # Assert identical
        assert restored.projection_id == projection.projection_id
        assert restored.workspace_id == projection.workspace_id
        assert restored.visible_entry_ids == projection.visible_entry_ids
        assert restored.mutation_cursor_at_generation == 5
