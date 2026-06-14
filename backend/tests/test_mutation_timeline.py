"""
Tests for mutation timeline observability.
"""

from datetime import datetime
from uuid import uuid4

from backend.semantic.timeline import (
    MutationChainInspector,
    MutationTimelineBuilder,
    ReplayCursorInspector,
    TimelineInspector,
    TimelineValidator,
)
from backend.semantic.workspace.enums import DirtyRegionType
from backend.semantic.workspace.models import DirtyRegion, SemanticWorkspace


def make_workspace() -> SemanticWorkspace:
    entry_ids = sorted([uuid4() for _ in range(5)])
    section_ids = sorted([uuid4() for _ in range(2)])
    mutation_ids = [uuid4() for _ in range(4)]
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
                region_type=DirtyRegionType.ENTRY,
                affected_entry_ids=[entry_ids[1]],
                affected_section_ids=[],
                created_by_mutation_id=mutation_ids[0],
                reason="Entry mutation",
                created_at=datetime.now(),
            ),
            DirtyRegion(
                region_id=uuid4(),
                region_type=DirtyRegionType.CONFIDENCE,
                affected_entry_ids=[entry_ids[3]],
                affected_section_ids=[section_ids[1]],
                created_by_mutation_id=mutation_ids[1],
                reason="Confidence mutation",
                created_at=datetime.now(),
            ),
        ],
        mutation_cursor=4,
        review_flags=[str(entry_ids[2])],
    )


def test_append_only_mutation_history():
    workspace = make_workspace()
    builder = MutationTimelineBuilder()

    timeline = builder.build_timeline(workspace)
    events = builder.build_events(workspace)

    assert timeline.mutation_ids == workspace.mutation_ids
    assert [event.mutation_id for event in events] == workspace.mutation_ids


def test_stable_replay_cursor_ordering():
    workspace = make_workspace()
    inspector = TimelineInspector(workspace)

    events = inspector.get_events()
    assert [event.replay_cursor_position for event in events] == [1, 2, 3, 4]
    assert inspector.get_timeline().current_cursor == workspace.mutation_cursor


def test_mutation_ancestry_preservation():
    workspace = make_workspace()
    ancestry = MutationChainInspector(workspace).get_ancestry_chain()

    assert ancestry[0]["parent_mutation_id"] is None
    for index in range(1, len(ancestry)):
        assert ancestry[index]["parent_mutation_id"] == ancestry[index - 1]["mutation_id"]


def test_deterministic_timeline_rebuilds():
    workspace = make_workspace()
    builder = MutationTimelineBuilder()

    first = builder.build_timeline(workspace)
    second = builder.build_timeline(workspace)

    assert first.model_dump() == second.model_dump()


def test_no_mutation_rewriting():
    workspace = make_workspace()
    original_ids = list(workspace.mutation_ids)
    TimelineInspector(workspace).get_timeline()
    assert workspace.mutation_ids == original_ids


def test_replay_cursor_inspector_exposes_overlays():
    workspace = make_workspace()
    cursor = ReplayCursorInspector(workspace).get_cursor(2)

    assert cursor.cursor_position == 2
    assert cursor.visible_mutation_ids == workspace.mutation_ids[:2]
    assert cursor.active_entry_ids == workspace.current_entry_ids
