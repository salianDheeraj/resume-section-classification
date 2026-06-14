"""
Tests for deterministic replay tooling.
"""

from datetime import datetime
from uuid import uuid4

from backend.semantic.ambiguity import AmbiguityProjection
from backend.semantic.replay import (
    ReplayConsistencyInspector,
    ReplayDiffInspector,
    ReplayEngine,
    ReplayInspector,
    ReplayValidator,
)
from backend.semantic.workspace.enums import DirtyRegionType
from backend.semantic.workspace.models import DirtyRegion, SemanticWorkspace


def make_workspace() -> SemanticWorkspace:
    entry_ids = sorted([uuid4() for _ in range(4)])
    section_ids = sorted([uuid4() for _ in range(2)])
    mutation_ids = [uuid4() for _ in range(3)]
    return SemanticWorkspace(
        workspace_id=uuid4(),
        document_id=uuid4(),
        base_isr_id=uuid4(),
        evidence_document_id=uuid4(),
        current_entry_ids=entry_ids,
        current_section_ids=section_ids,
        mutation_ids=mutation_ids,
        dirty_regions=[
            DirtyRegion(
                region_id=uuid4(),
                region_type=DirtyRegionType.AMBIGUITY,
                affected_entry_ids=[entry_ids[1], entry_ids[2]],
                affected_section_ids=[section_ids[0]],
                created_by_mutation_id=mutation_ids[0],
                reason="Ambiguity replay",
                created_at=datetime.now(),
            )
        ],
        mutation_cursor=3,
        review_flags=[str(entry_ids[2])],
    )


def test_deterministic_replay_rebuild():
    workspace = make_workspace()
    engine = ReplayEngine()

    first = engine.replay_to_cursor(workspace, workspace.mutation_cursor)
    second = engine.replay_to_cursor(workspace, workspace.mutation_cursor)

    assert first.model_dump() == second.model_dump()


def test_stable_replay_projections():
    workspace = make_workspace()
    inspector = ReplayInspector(workspace)

    projection = inspector.get_replay_projection(workspace.mutation_cursor)
    assert projection.visible_entry_ids == workspace.current_entry_ids
    assert projection.visible_section_ids == workspace.current_section_ids
    assert projection.mutation_cursor_at_generation == workspace.mutation_cursor


def test_stable_ids_preserved():
    workspace = make_workspace()
    inspector = ReplayInspector(workspace)

    first = inspector.get_replay_projection(workspace.mutation_cursor)
    second = inspector.get_replay_projection(workspace.mutation_cursor)

    assert first.projection_id == second.projection_id
    assert first.visible_entry_ids == second.visible_entry_ids


def test_replay_equivalence_and_diff_correctness():
    workspace = make_workspace()
    consistency = ReplayConsistencyInspector(workspace)
    diff = ReplayDiffInspector(workspace).diff(0, workspace.mutation_cursor)

    assert consistency.validate_equivalence(workspace.mutation_cursor) is True
    assert diff.from_cursor == 0
    assert diff.to_cursor == workspace.mutation_cursor
    assert diff.added_mutation_ids == workspace.mutation_ids


def test_no_hidden_runtime_state_leakage():
    workspace = make_workspace()
    inspector = ReplayInspector(workspace)

    first = inspector.get_snapshot(workspace.mutation_cursor)
    second = inspector.get_snapshot(workspace.mutation_cursor)

    assert first.model_dump() == second.model_dump()
    assert first.created_at == second.created_at


def test_unaffected_regions_byte_stable():
    workspace = make_workspace()
    projection = AmbiguityProjection().build_projection(workspace)
    replay_projection = ReplayInspector(workspace).get_replay_projection(workspace.mutation_cursor)

    assert projection.model_dump() == AmbiguityProjection().build_projection(workspace).model_dump()
    assert replay_projection.ambiguous_entry_ids == projection.ambiguous_entry_ids


def test_replay_validator_accepts_valid_cursor():
    workspace = make_workspace()
    assert ReplayValidator().validate_cursor(workspace, workspace.mutation_cursor)
