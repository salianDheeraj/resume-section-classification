"""
Tests for split and merge workflows.
"""
from uuid import uuid4

from backend.semantic.workflows.entry_operations import SplitWorkflow, MergeWorkflow
from backend.semantic.workspace.models import SemanticWorkspace


def make_workspace():
    entry_ids = sorted([uuid4() for _ in range(6)])
    return SemanticWorkspace(
        workspace_id=uuid4(),
        document_id=uuid4(),
        base_isr_id=uuid4(),
        evidence_document_id=uuid4(),
        current_entry_ids=entry_ids,
        current_section_ids=[],
        mutation_ids=[],
        dirty_regions=[],
        mutation_cursor=0,
        review_flags=[],
    )


def test_split_replaces_entry_with_two_children():
    ws = make_workspace()
    workflow = SplitWorkflow()

    entry = ws.current_entry_ids[1]
    result = workflow.split_entry(ws, entry, uuid4(), reason="Split test")

    assert result["success"] is True
    assert len(result["workspace"].current_entry_ids) == 7
    assert entry not in result["workspace"].current_entry_ids


def test_merge_adjacent_entries():
    ws = make_workspace()
    workflow = MergeWorkflow()

    a, b = ws.current_entry_ids[1], ws.current_entry_ids[2]
    result = workflow.merge_entries(ws, [a, b], reason="Merge test")

    assert result["success"] is True
    assert len(result["workspace"].current_entry_ids) == 5
    # merged id present
    # ensure a not present
    assert a not in result["workspace"].current_entry_ids
