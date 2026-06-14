"""
Tests for relabel workflow.
"""
from uuid import uuid4

from backend.semantic.workflows.relabel import RelabelWorkflow
from backend.semantic.workspace.models import SemanticWorkspace


def make_workspace():
    entry_ids = sorted([uuid4() for _ in range(5)])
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


def test_relabel_preserves_entry_id_and_updates_cursor():
    ws = make_workspace()
    workflow = RelabelWorkflow()

    entry = ws.current_entry_ids[2]
    result = workflow.relabel_entry(ws, entry, "Senior", reason="Test")

    assert result.success is True
    assert result.mutation_id is not None
    assert result.workspace.mutation_cursor == 1
    assert entry in result.workspace.current_entry_ids


def test_relabel_invalid_entry_fails():
    ws = make_workspace()
    workflow = RelabelWorkflow()

    import uuid
    fake = uuid.uuid4()
    result = workflow.relabel_entry(ws, fake, "Senior")
    assert result.success is False
    assert result.error_message is not None
