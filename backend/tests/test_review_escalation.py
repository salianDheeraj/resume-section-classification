"""
Tests for human review escalation.
"""

from datetime import datetime
from uuid import uuid4

from backend.semantic.review import (
    ReviewEscalationEngine,
    ReviewInspector,
    ReviewProjectionBuilder,
    ReviewThresholds,
    ReviewValidator,
)
from backend.semantic.workspace.enums import DirtyRegionType
from backend.semantic.workspace.models import DirtyRegion, SemanticWorkspace


def make_base_workspace() -> SemanticWorkspace:
    entry_ids = sorted([uuid4() for _ in range(6)])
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
        dirty_regions=[],
        mutation_cursor=4,
        review_flags=[],
        requires_review=False,
    )


def make_escalating_workspace() -> SemanticWorkspace:
    workspace = make_base_workspace()
    workspace.dirty_regions = [
        DirtyRegion(
            region_id=uuid4(),
            region_type=DirtyRegionType.AMBIGUITY,
            affected_entry_ids=[workspace.current_entry_ids[1], workspace.current_entry_ids[2]],
            affected_section_ids=[workspace.current_section_ids[0]],
            created_by_mutation_id=workspace.mutation_ids[0],
            reason="Ambiguity",
            created_at=datetime.now(),
        ),
        DirtyRegion(
            region_id=uuid4(),
            region_type=DirtyRegionType.CONFIDENCE,
            affected_entry_ids=[workspace.current_entry_ids[2], workspace.current_entry_ids[3]],
            affected_section_ids=[workspace.current_section_ids[0]],
            created_by_mutation_id=workspace.mutation_ids[1],
            reason="Confidence collapse",
            created_at=datetime.now(),
        ),
        DirtyRegion(
            region_id=uuid4(),
            region_type=DirtyRegionType.SECTION,
            affected_entry_ids=[workspace.current_entry_ids[3]],
            affected_section_ids=[workspace.current_section_ids[1]],
            created_by_mutation_id=workspace.mutation_ids[2],
            reason="Structural uncertainty",
            created_at=datetime.now(),
        ),
        DirtyRegion(
            region_id=uuid4(),
            region_type=DirtyRegionType.ENTRY,
            affected_entry_ids=[workspace.current_entry_ids[4]],
            affected_section_ids=[],
            created_by_mutation_id=workspace.mutation_ids[3],
            reason="Mutation churn",
            created_at=datetime.now(),
        ),
        DirtyRegion(
            region_id=uuid4(),
            region_type=DirtyRegionType.ENTRY,
            affected_entry_ids=[workspace.current_entry_ids[4]],
            affected_section_ids=[],
            created_by_mutation_id=workspace.mutation_ids[2],
            reason="Mutation churn again",
            created_at=datetime.now(),
        ),
    ]
    workspace.review_flags = [str(workspace.current_entry_ids[1])]
    workspace.requires_review = True
    return workspace


def test_deterministic_escalation_generation():
    workspace = make_escalating_workspace()
    engine = ReviewEscalationEngine()

    first = engine.evaluate_workspace(workspace)
    second = engine.evaluate_workspace(workspace)

    assert [e.escalation_id for e in first] == [e.escalation_id for e in second]
    assert [e.model_dump() for e in first] == [e.model_dump() for e in second]


def test_stable_escalation_ordering():
    workspace = make_escalating_workspace()
    escalations = ReviewEscalationEngine().evaluate_workspace(workspace)
    severity_rank = {
        "low": 0,
        "medium": 1,
        "high": 2,
        "critical": 3,
    }
    keys = [
        (
            escalation.severity.value,
            [str(entry_id) for entry_id in escalation.affected_entry_ids],
            str(escalation.escalation_id),
        )
        for escalation in escalations
    ]
    assert keys == sorted(keys, key=lambda key: (severity_rank[key[0]], key[1], key[2]))


def test_confidence_collapse_detection():
    workspace = make_escalating_workspace()
    escalations = ReviewEscalationEngine().evaluate_workspace(workspace)
    assert any(e.escalation_type == "confidence_collapse" for e in escalations)


def test_ambiguity_overlap_escalation():
    workspace = make_escalating_workspace()
    escalations = ReviewEscalationEngine().evaluate_workspace(workspace)
    assert any(e.escalation_type == "ambiguity_concentration" for e in escalations)


def test_mutation_instability_escalation():
    workspace = make_escalating_workspace()
    escalations = ReviewEscalationEngine().evaluate_workspace(workspace)
    assert any(e.escalation_type == "mutation_instability" for e in escalations)


def test_replay_safe_escalation_rebuild():
    workspace = make_escalating_workspace()
    inspector = ReviewInspector(workspace)
    first = inspector.get_projection()
    second = inspector.get_projection()
    assert first.model_dump() == second.model_dump()


def test_stable_unaffected_escalations():
    workspace = make_base_workspace()
    escalations = ReviewEscalationEngine().evaluate_workspace(workspace)
    assert escalations == []


def test_escalation_provenance_preservation():
    workspace = make_escalating_workspace()
    escalations = ReviewEscalationEngine().evaluate_workspace(workspace)
    assert all(e.triggering_mutation_ids == sorted(e.triggering_mutation_ids) for e in escalations)


def test_threshold_determinism():
    thresholds = ReviewThresholds()
    assert thresholds.model_dump() == ReviewThresholds().model_dump()


def test_no_autonomous_repair_behavior():
    workspace = make_escalating_workspace()
    original_dump = workspace.model_dump()
    ReviewEscalationEngine().evaluate_workspace(workspace)
    assert workspace.model_dump() == original_dump
