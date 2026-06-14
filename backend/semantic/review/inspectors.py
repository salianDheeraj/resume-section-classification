"""
Inspectors for human review escalation observability.
"""

from __future__ import annotations

from uuid import UUID

from backend.semantic.ambiguity.inspectors import AmbiguityInspector
from backend.semantic.replay.replay_inspector import ReplayInspector
from backend.semantic.workspace.models import SemanticWorkspace

from .escalation import ReviewEscalationEngine
from .models import HumanReviewEscalation, ReviewStatus
from .projections import ReviewProjection, ReviewProjectionBuilder


class ReviewInspector:
    def __init__(self, workspace: SemanticWorkspace):
        self.workspace = workspace
        self.engine = ReviewEscalationEngine()
        self.projection_builder = ReviewProjectionBuilder()
        self.ambiguity_inspector = AmbiguityInspector(workspace)
        self.replay_inspector = ReplayInspector(workspace)

    def get_escalations(self) -> list[HumanReviewEscalation]:
        return self.engine.evaluate_workspace(self.workspace)

    def get_projection(self) -> ReviewProjection:
        escalations = self.get_escalations()
        return self.projection_builder.build_projection(
            self.workspace,
            escalations,
            ambiguity_overlays=self.ambiguity_inspector.get_overlays(),
        )

    def get_escalation_history(self) -> list[dict]:
        projection = self.get_projection()
        return [
            {
                "escalation_id": escalation.escalation_id,
                "severity": escalation.severity.value,
                "status": escalation.status.value,
                "cursor": self.workspace.mutation_cursor,
            }
            for escalation in projection.escalation_history
        ]

    def get_active_escalations(self) -> list[HumanReviewEscalation]:
        return [
            escalation
            for escalation in self.get_escalations()
            if escalation.status in {ReviewStatus.PENDING, ReviewStatus.ACKNOWLEDGED}
        ]

    def get_unresolved_escalations(self) -> list[HumanReviewEscalation]:
        return self.get_active_escalations()

    def get_replay_cursor(self) -> int:
        return self.replay_inspector.get_current_cursor()


class EscalationInspector:
    def __init__(self, workspace: SemanticWorkspace):
        self.workspace = workspace
        self.review_inspector = ReviewInspector(workspace)

    def get_escalation_source(self, escalation_id: UUID) -> dict:
        for escalation in self.review_inspector.get_escalations():
            if escalation.escalation_id == escalation_id:
                return {
                    "escalation": escalation,
                    "triggering_mutation_ids": escalation.triggering_mutation_ids,
                    "related_ambiguity_overlay_ids": escalation.related_ambiguity_overlay_ids,
                    "related_confidence_edge_ids": escalation.related_confidence_edge_ids,
                    "confidence_score": escalation.confidence_score,
                }
        raise ValueError(f"Escalation {escalation_id} not found")

    def get_confidence_collapse_evidence(self) -> list[dict]:
        return [
            {
                "escalation_id": escalation.escalation_id,
                "reason": escalation.escalation_reason,
                "confidence_score": escalation.confidence_score,
            }
            for escalation in self.review_inspector.get_escalations()
            if escalation.escalation_type == "confidence_collapse"
        ]


class UnsafeRegionInspector:
    def __init__(self, workspace: SemanticWorkspace):
        self.workspace = workspace
        self.review_inspector = ReviewInspector(workspace)

    def get_unsafe_regions(self) -> list[dict]:
        projection = self.review_inspector.get_projection()
        return [
            {
                "region_id": region.region_id,
                "severity": region.severity.value,
                "affected_entry_ids": region.affected_entry_ids,
                "affected_section_ids": region.affected_section_ids,
                "escalation_ids": region.escalation_ids,
            }
            for region in projection.severity_regions
        ]


class ReviewTimelineInspector:
    def __init__(self, workspace: SemanticWorkspace):
        self.workspace = workspace
        self.review_inspector = ReviewInspector(workspace)

    def get_timeline(self) -> list[dict]:
        projection = self.review_inspector.get_projection()
        timeline = []
        for index, escalation in enumerate(projection.escalation_history):
            timeline.append(
                {
                    "cursor": index,
                    "escalation_id": escalation.escalation_id,
                    "severity": escalation.severity.value,
                    "status": escalation.status.value,
                    "affected_entry_ids": escalation.affected_entry_ids,
                }
            )
        return timeline
