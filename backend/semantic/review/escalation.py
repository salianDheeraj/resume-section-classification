"""
Human review escalation engine.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from backend.semantic.ambiguity.projections import AmbiguityProjection
from backend.semantic.workspace.enums import DirtyRegionType
from backend.semantic.workspace.models import SemanticWorkspace

from .models import HumanReviewEscalation, ReviewSeverity, ReviewStatus
from .thresholds import ReviewThresholds, EscalationRules


class ReviewEscalationEngine:
    """Detect unsafe conditions and surface explicit review escalations."""

    def __init__(self, rules: EscalationRules | None = None):
        self.rules = rules or EscalationRules()
        self.thresholds = self.rules.thresholds
        self.ambiguity_projection = AmbiguityProjection()

    def evaluate_workspace(self, workspace: SemanticWorkspace) -> list[HumanReviewEscalation]:
        ambiguity_projection = self.ambiguity_projection.build_projection(workspace)
        overlays = self.ambiguity_projection.get_overlays(workspace)
        escalations: list[HumanReviewEscalation] = []

        if "confidence_collapse" in self.rules.enabled_conditions:
            escalations.extend(self._detect_confidence_collapse(workspace, overlays))
        if "ambiguity_concentration" in self.rules.enabled_conditions:
            escalations.extend(self._detect_ambiguity_concentration(workspace, overlays))
        if "mutation_instability" in self.rules.enabled_conditions:
            escalations.extend(self._detect_mutation_instability(workspace))
        if "structural_uncertainty" in self.rules.enabled_conditions:
            escalations.extend(self._detect_structural_uncertainty(workspace))
        if "replay_inconsistency" in self.rules.enabled_conditions:
            escalations.extend(self._detect_replay_inconsistency(workspace))
        if "human_conflict" in self.rules.enabled_conditions:
            escalations.extend(self._detect_human_conflict(workspace))

        # Make relationship explicit: review flags are always surfaced as review-required.
        for flag in sorted(set(workspace.review_flags)):
            try:
                entry_id = UUID(flag)
            except ValueError:
                continue
            if entry_id in workspace.current_entry_ids:
                escalations.append(
                    self._build_escalation(
                        workspace=workspace,
                        escalation_type="user_flagged",
                        severity=ReviewSeverity.HIGH,
                        affected_entry_ids=[entry_id],
                        affected_section_ids=[],
                        related_ambiguity_overlay_ids=[overlay.overlay_id for overlay in overlays if entry_id in overlay.affected_entry_ids],
                        related_confidence_edge_ids=self._supporting_edges_for_entry(overlays, entry_id),
                        triggering_mutation_ids=list(workspace.mutation_ids),
                        escalation_reason="Entry explicitly flagged for human review",
                        confidence_score=1.0,
                        index=len(escalations),
                    )
                )

        escalations.sort(
            key=lambda escalation: (
                self._severity_rank(escalation.severity),
                [str(entry_id) for entry_id in escalation.affected_entry_ids],
                str(escalation.escalation_id),
            )
        )
        return escalations

    def _detect_confidence_collapse(
        self,
        workspace: SemanticWorkspace,
        overlays,
    ) -> list[HumanReviewEscalation]:
        low_confidence_overlays = [
            overlay for overlay in overlays if overlay.confidence_spread <= self.thresholds.confidence_collapse_threshold
        ]
        if not low_confidence_overlays:
            return []

        affected_entries = sorted({entry_id for overlay in low_confidence_overlays for entry_id in overlay.affected_entry_ids})
        affected_sections = sorted({section_id for overlay in low_confidence_overlays for section_id in overlay.affected_section_ids})
        return [
            self._build_escalation(
                workspace=workspace,
                escalation_type="confidence_collapse",
                severity=ReviewSeverity.CRITICAL if min(overlay.confidence_spread for overlay in low_confidence_overlays) <= 0.25 else ReviewSeverity.HIGH,
                affected_entry_ids=affected_entries,
                affected_section_ids=affected_sections,
                related_ambiguity_overlay_ids=[overlay.overlay_id for overlay in low_confidence_overlays],
                related_confidence_edge_ids=sorted({edge_id for overlay in low_confidence_overlays for edge_id in overlay.supporting_edge_ids}),
                triggering_mutation_ids=self._mutation_ids_for_entries(workspace, affected_entries),
                escalation_reason="Confidence collapsed below safe threshold",
                confidence_score=min(overlay.confidence_spread for overlay in low_confidence_overlays),
                index=0,
            )
        ]

    def _detect_ambiguity_concentration(
        self,
        workspace: SemanticWorkspace,
        overlays,
    ) -> list[HumanReviewEscalation]:
        overlapping_pairs = []
        for left_index, left in enumerate(overlays):
            for right in overlays[left_index + 1:]:
                if set(left.affected_entry_ids) & set(right.affected_entry_ids) or set(left.affected_section_ids) & set(right.affected_section_ids):
                    overlapping_pairs.append((left, right))

        if len(overlapping_pairs) < self.thresholds.ambiguity_overlap_threshold - 1:
            return []

        overlapped_overlays = [overlay for pair in overlapping_pairs for overlay in pair]
        affected_entries = sorted({entry_id for overlay in overlapped_overlays for entry_id in overlay.affected_entry_ids})
        affected_sections = sorted({section_id for overlay in overlapped_overlays for section_id in overlay.affected_section_ids})
        return [
            self._build_escalation(
                workspace=workspace,
                escalation_type="ambiguity_concentration",
                severity=ReviewSeverity.HIGH,
                affected_entry_ids=affected_entries,
                affected_section_ids=affected_sections,
                related_ambiguity_overlay_ids=sorted({overlay.overlay_id for overlay in overlapped_overlays}),
                related_confidence_edge_ids=sorted({edge_id for overlay in overlapped_overlays for edge_id in overlay.supporting_edge_ids}),
                triggering_mutation_ids=self._mutation_ids_for_entries(workspace, affected_entries),
                escalation_reason="Multiple ambiguity overlays overlap in a localized region",
                confidence_score=0.4,
                index=1,
            )
        ]

    def _detect_mutation_instability(self, workspace: SemanticWorkspace) -> list[HumanReviewEscalation]:
        entry_touch_counts: Counter[UUID] = Counter()
        mutation_ids: list[UUID] = []
        for region in workspace.dirty_regions:
            mutation_ids.extend([region.created_by_mutation_id] if region.created_by_mutation_id else [])
            for entry_id in region.affected_entry_ids:
                entry_touch_counts[entry_id] += 1

        unstable_entries = [entry_id for entry_id, count in entry_touch_counts.items() if count >= self.thresholds.mutation_instability_threshold]
        if not unstable_entries:
            return []

        severity = ReviewSeverity.HIGH if len(unstable_entries) > 1 else ReviewSeverity.MEDIUM
        return [
            self._build_escalation(
                workspace=workspace,
                escalation_type="mutation_instability",
                severity=severity,
                affected_entry_ids=sorted(unstable_entries),
                affected_section_ids=[],
                related_ambiguity_overlay_ids=[],
                related_confidence_edge_ids=[],
                triggering_mutation_ids=sorted({mutation_id for mutation_id in mutation_ids if mutation_id is not None}),
                escalation_reason="Repeated localized mutation churn detected",
                confidence_score=0.55,
                index=2,
            )
        ]

    def _detect_structural_uncertainty(self, workspace: SemanticWorkspace) -> list[HumanReviewEscalation]:
        uncertain_regions = [
            region for region in workspace.dirty_regions if region.region_type in {DirtyRegionType.SECTION, DirtyRegionType.CONTAINMENT}
        ]
        if len(uncertain_regions) < self.thresholds.structural_uncertainty_threshold:
            return []
        affected_entries = sorted({entry_id for region in uncertain_regions for entry_id in region.affected_entry_ids})
        affected_sections = sorted({section_id for region in uncertain_regions for section_id in region.affected_section_ids})
        return [
            self._build_escalation(
                workspace=workspace,
                escalation_type="structural_uncertainty",
                severity=ReviewSeverity.MEDIUM,
                affected_entry_ids=affected_entries,
                affected_section_ids=affected_sections,
                related_ambiguity_overlay_ids=[],
                related_confidence_edge_ids=[],
                triggering_mutation_ids=[region.created_by_mutation_id for region in uncertain_regions if region.created_by_mutation_id is not None],
                escalation_reason="Weak structural boundaries require human confirmation",
                confidence_score=0.6,
                index=3,
            )
        ]

    def _detect_replay_inconsistency(self, workspace: SemanticWorkspace) -> list[HumanReviewEscalation]:
        if workspace.mutation_cursor == len(workspace.mutation_ids):
            return []
        return [
            self._build_escalation(
                workspace=workspace,
                escalation_type="replay_inconsistency",
                severity=ReviewSeverity.CRITICAL,
                affected_entry_ids=sorted(workspace.current_entry_ids),
                affected_section_ids=sorted(workspace.current_section_ids),
                related_ambiguity_overlay_ids=[],
                related_confidence_edge_ids=[],
                triggering_mutation_ids=list(workspace.mutation_ids),
                escalation_reason="Replay cursor diverges from mutation history length",
                confidence_score=0.1,
                index=4,
            )
        ]

    def _detect_human_conflict(self, workspace: SemanticWorkspace) -> list[HumanReviewEscalation]:
        duplicate_flags = [flag for flag, count in Counter(workspace.review_flags).items() if count > 1]
        if not duplicate_flags:
            return []
        affected_entries = sorted({UUID(flag) for flag in duplicate_flags if self._is_uuid(flag) and UUID(flag) in workspace.current_entry_ids})
        return [
            self._build_escalation(
                workspace=workspace,
                escalation_type="human_conflict",
                severity=ReviewSeverity.CRITICAL,
                affected_entry_ids=affected_entries,
                affected_section_ids=[],
                related_ambiguity_overlay_ids=[],
                related_confidence_edge_ids=[],
                triggering_mutation_ids=list(workspace.mutation_ids),
                escalation_reason="Conflicting human review flags detected",
                confidence_score=0.2,
                index=5,
            )
        ]

    def _build_escalation(
        self,
        workspace: SemanticWorkspace,
        escalation_type: str,
        severity: ReviewSeverity,
        affected_entry_ids: list[UUID],
        affected_section_ids: list[UUID],
        related_ambiguity_overlay_ids: list[UUID],
        related_confidence_edge_ids: list[UUID],
        triggering_mutation_ids: list[UUID],
        escalation_reason: str,
        confidence_score: float,
        index: int,
    ) -> HumanReviewEscalation:
        escalation_seed = "|".join(
            [
                str(workspace.workspace_id),
                escalation_type,
                severity.value,
                ",".join(str(entry_id) for entry_id in affected_entry_ids),
                ",".join(str(section_id) for section_id in affected_section_ids),
                ",".join(str(overlay_id) for overlay_id in related_ambiguity_overlay_ids),
                ",".join(str(edge_id) for edge_id in related_confidence_edge_ids),
                ",".join(str(mutation_id) for mutation_id in triggering_mutation_ids),
                escalation_reason,
                f"{confidence_score:.3f}",
            ]
        )
        return HumanReviewEscalation(
            escalation_id=uuid5(NAMESPACE_URL, escalation_seed),
            workspace_id=workspace.workspace_id,
            escalation_type=escalation_type,
            severity=severity,
            status=ReviewStatus.PENDING,
            affected_entry_ids=affected_entry_ids,
            affected_section_ids=affected_section_ids,
            related_ambiguity_overlay_ids=sorted(related_ambiguity_overlay_ids),
            related_confidence_edge_ids=sorted(related_confidence_edge_ids),
            triggering_mutation_ids=sorted(triggering_mutation_ids),
            escalation_reason=escalation_reason,
            confidence_score=max(0.0, min(1.0, confidence_score)),
            created_at=workspace.created_at + timedelta(seconds=index),
        )

    def _mutation_ids_for_entries(self, workspace: SemanticWorkspace, entry_ids: list[UUID]) -> list[UUID]:
        mutation_ids: list[UUID] = []
        for region in workspace.dirty_regions:
            if set(region.affected_entry_ids) & set(entry_ids) and region.created_by_mutation_id is not None:
                mutation_ids.append(region.created_by_mutation_id)
        return sorted(set(mutation_ids))

    def _supporting_edges_for_entry(self, overlays, entry_id: UUID) -> list[UUID]:
        supporting_edge_ids = []
        for overlay in overlays:
            if entry_id in overlay.affected_entry_ids:
                supporting_edge_ids.extend(overlay.supporting_edge_ids)
        return sorted(set(supporting_edge_ids))

    @staticmethod
    def _severity_rank(severity: ReviewSeverity) -> int:
        ordering = {
            ReviewSeverity.LOW: 0,
            ReviewSeverity.MEDIUM: 1,
            ReviewSeverity.HIGH: 2,
            ReviewSeverity.CRITICAL: 3,
        }
        return ordering[severity]

    @staticmethod
    def _is_uuid(value: str) -> bool:
        try:
            UUID(value)
            return True
        except ValueError:
            return False
