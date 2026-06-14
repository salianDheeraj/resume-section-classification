"""
Validation for human review escalation artifacts.
"""

from __future__ import annotations

from uuid import UUID

from backend.semantic.ambiguity.projections import AmbiguityProjection
from backend.semantic.workspace.models import SemanticWorkspace

from .models import HumanReviewEscalation, ReviewSeverity, ReviewStatus
from .projections import ReviewProjection


class ReviewValidationError(ValueError):
    pass


class ReviewValidator:
    """Strict review validation. Fails hard and never autocorrects."""

    def validate_escalations(
        self,
        workspace: SemanticWorkspace,
        escalations: list[HumanReviewEscalation],
        projection: ReviewProjection | None = None,
    ) -> bool:
        ambiguity_projection = AmbiguityProjection().build_projection(workspace)
        valid_overlay_ids = set(ambiguity_projection.ambiguity_overlay_ids)
        current_entries = set(workspace.current_entry_ids)
        current_sections = set(workspace.current_section_ids)

        seen_ids: set[UUID] = set()
        previous_key: tuple[int, list[str], str] | None = None
        for escalation in escalations:
            if escalation.escalation_id in seen_ids:
                raise ReviewValidationError(f"Duplicate escalation ID {escalation.escalation_id}")
            seen_ids.add(escalation.escalation_id)

            if escalation.severity not in ReviewSeverity:
                raise ReviewValidationError(f"Invalid severity: {escalation.severity}")
            if escalation.status not in ReviewStatus:
                raise ReviewValidationError(f"Invalid status: {escalation.status}")
            if not (0.0 <= escalation.confidence_score <= 1.0):
                raise ReviewValidationError("Confidence score out of bounds")

            if any(entry_id not in current_entries for entry_id in escalation.affected_entry_ids):
                raise ReviewValidationError("Escalation references orphaned entry IDs")
            if any(section_id not in current_sections for section_id in escalation.affected_section_ids):
                raise ReviewValidationError("Escalation references orphaned section IDs")
            if any(overlay_id not in valid_overlay_ids for overlay_id in escalation.related_ambiguity_overlay_ids):
                raise ReviewValidationError("Escalation references orphaned ambiguity overlays")
            if escalation.triggering_mutation_ids and any(mutation_id not in workspace.mutation_ids for mutation_id in escalation.triggering_mutation_ids):
                raise ReviewValidationError("Escalation references orphaned mutations")

            current_key = (
                self._severity_rank(escalation.severity),
                [str(entry_id) for entry_id in escalation.affected_entry_ids],
                str(escalation.escalation_id),
            )
            if previous_key is not None and current_key < previous_key:
                raise ReviewValidationError("Escalations must be deterministically ordered")
            previous_key = current_key

        if projection is not None:
            if projection.workspace_id != workspace.workspace_id:
                raise ReviewValidationError("Projection workspace mismatch")
            if projection.mutation_cursor_at_generation != workspace.mutation_cursor:
                raise ReviewValidationError("Projection cursor mismatch")
            if projection.active_escalation_ids != [escalation.escalation_id for escalation in escalations]:
                raise ReviewValidationError("Projection active escalation ordering mismatch")

        return True

    @staticmethod
    def _severity_rank(severity: ReviewSeverity) -> int:
        ordering = {
            ReviewSeverity.LOW: 0,
            ReviewSeverity.MEDIUM: 1,
            ReviewSeverity.HIGH: 2,
            ReviewSeverity.CRITICAL: 3,
        }
        return ordering[severity]
