"""
Replay-safe review projections.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field

from backend.semantic.ambiguity.overlays import AmbiguityOverlay
from backend.semantic.workspace.models import SemanticWorkspace

from .models import HumanReviewEscalation, ReviewSeverity, ReviewStatus


class ReviewSeverityRegion(BaseModel):
    model_config = ConfigDict(frozen=True)

    region_id: UUID = Field(...)
    severity: ReviewSeverity = Field(...)
    affected_entry_ids: list[UUID] = Field(default_factory=list)
    affected_section_ids: list[UUID] = Field(default_factory=list)
    escalation_ids: list[UUID] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)


class ReviewProjection(BaseModel):
    model_config = ConfigDict(frozen=True)

    projection_id: UUID = Field(...)
    workspace_id: UUID = Field(...)
    active_escalation_ids: list[UUID] = Field(default_factory=list)
    unresolved_escalation_ids: list[UUID] = Field(default_factory=list)
    severity_regions: list[ReviewSeverityRegion] = Field(default_factory=list)
    escalation_history: list[HumanReviewEscalation] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    mutation_cursor_at_generation: int = Field(...)


class ReviewProjectionBuilder:
    """Build deterministic review projections from escalations."""

    def build_projection(
        self,
        workspace: SemanticWorkspace,
        escalations: list[HumanReviewEscalation],
        ambiguity_overlays: list[AmbiguityOverlay] | None = None,
    ) -> ReviewProjection:
        ordered_escalations = sorted(
            escalations,
            key=lambda escalation: (
                self._severity_rank(escalation.severity),
                [str(entry_id) for entry_id in escalation.affected_entry_ids],
                str(escalation.escalation_id),
            ),
        )

        active_ids = [escalation.escalation_id for escalation in ordered_escalations]
        unresolved_ids = [
            escalation.escalation_id
            for escalation in ordered_escalations
            if escalation.status in {ReviewStatus.PENDING, ReviewStatus.ACKNOWLEDGED}
        ]

        severity_regions = self._build_severity_regions(ordered_escalations)
        overlay_ids = [overlay.overlay_id for overlay in (ambiguity_overlays or [])]
        projection_id = uuid5(
            NAMESPACE_URL,
            f"review-projection:{workspace.workspace_id}:{workspace.mutation_cursor}:{','.join(str(escalation_id) for escalation_id in active_ids)}",
        )
        return ReviewProjection(
            projection_id=projection_id,
            workspace_id=workspace.workspace_id,
            active_escalation_ids=active_ids,
            unresolved_escalation_ids=unresolved_ids,
            severity_regions=severity_regions,
            escalation_history=ordered_escalations,
            created_at=workspace.created_at,
            mutation_cursor_at_generation=workspace.mutation_cursor,
        )

    def _build_severity_regions(
        self, escalations: list[HumanReviewEscalation]
    ) -> list[ReviewSeverityRegion]:
        regions: list[ReviewSeverityRegion] = []
        for index, escalation in enumerate(escalations):
            region_id = uuid5(
                NAMESPACE_URL,
                f"review-region:{escalation.workspace_id}:{escalation.escalation_id}:{index}",
            )
            regions.append(
                ReviewSeverityRegion(
                    region_id=region_id,
                    severity=escalation.severity,
                    affected_entry_ids=sorted(escalation.affected_entry_ids),
                    affected_section_ids=sorted(escalation.affected_section_ids),
                    escalation_ids=[escalation.escalation_id],
                    created_at=escalation.created_at + timedelta(seconds=index),
                )
            )
        return regions

    @staticmethod
    def _severity_rank(severity: ReviewSeverity) -> int:
        ordering = {
            ReviewSeverity.LOW: 0,
            ReviewSeverity.MEDIUM: 1,
            ReviewSeverity.HIGH: 2,
            ReviewSeverity.CRITICAL: 3,
        }
        return ordering[severity]
