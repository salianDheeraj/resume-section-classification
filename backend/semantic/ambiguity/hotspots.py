"""
Localized ambiguity hotspot generation.
"""

from __future__ import annotations

from datetime import timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from backend.semantic.workspace.enums import DirtyRegionType
from backend.semantic.workspace.models import SemanticWorkspace

from .overlays import AmbiguityOverlay


class AmbiguityHotspotGenerator:
    """Generate deterministic ambiguity overlays from workspace state."""

    def generate_hotspots(self, workspace: SemanticWorkspace) -> list[AmbiguityOverlay]:
        overlays: list[AmbiguityOverlay] = []

        # Review flags are explicit ambiguity/review surfaces.
        for flag in sorted(workspace.review_flags):
            try:
                entry_id = UUID(flag)
            except ValueError:
                continue
            if entry_id not in workspace.current_entry_ids:
                continue
            overlays.append(
                self._build_overlay(
                    workspace=workspace,
                    ambiguity_type="review_flag",
                    affected_entry_ids=[entry_id],
                    affected_section_ids=[],
                    confidence_spread=0.35,
                    candidate_labels=["manual_review"],
                    supporting_seed_ids=[entry_id],
                    overlay_severity="high",
                    created_at=workspace.created_at + timedelta(seconds=len(overlays)),
                )
            )

        # Dirty regions surface localized uncertainty, but do not infer truth.
        for region in workspace.dirty_regions:
            if not region.affected_entry_ids and not region.affected_section_ids:
                continue

            if region.region_type == DirtyRegionType.AMBIGUITY:
                spread = 0.25
                severity = "high"
                ambiguity_type = "ambiguity_region"
            elif region.region_type == DirtyRegionType.CONFIDENCE:
                spread = 0.45
                severity = "medium"
                ambiguity_type = "confidence_region"
            elif region.region_type == DirtyRegionType.SECTION:
                spread = 0.55
                severity = "medium"
                ambiguity_type = "section_boundary"
            else:
                spread = 0.65
                severity = "low"
                ambiguity_type = region.region_type.value

            overlays.append(
                self._build_overlay(
                    workspace=workspace,
                    ambiguity_type=ambiguity_type,
                    affected_entry_ids=sorted(region.affected_entry_ids),
                    affected_section_ids=sorted(region.affected_section_ids),
                    confidence_spread=spread,
                    candidate_labels=[],
                    supporting_seed_ids=sorted(region.affected_entry_ids or region.affected_section_ids),
                    overlay_severity=severity,
                    created_at=workspace.created_at + timedelta(seconds=len(overlays)),
                )
            )

        # Stable order: type, then affected IDs, then overlay ID.
        overlays.sort(
            key=lambda overlay: (
                overlay.ambiguity_type,
                [str(entry_id) for entry_id in overlay.affected_entry_ids],
                str(overlay.overlay_id),
            )
        )
        return overlays

    def _build_overlay(
        self,
        workspace: SemanticWorkspace,
        ambiguity_type: str,
        affected_entry_ids: list[UUID],
        affected_section_ids: list[UUID],
        confidence_spread: float,
        candidate_labels: list[str],
        supporting_seed_ids: list[UUID],
        overlay_severity: str,
        created_at,
    ) -> AmbiguityOverlay:
        overlay_seed = "|".join(
            [
                str(workspace.workspace_id),
                ambiguity_type,
                ",".join(str(entry_id) for entry_id in affected_entry_ids),
                ",".join(str(section_id) for section_id in affected_section_ids),
                ",".join(candidate_labels),
                overlay_severity,
                f"{confidence_spread:.3f}",
            ]
        )
        overlay_id = uuid5(NAMESPACE_URL, overlay_seed)

        supporting_edge_ids = [
            uuid5(
                NAMESPACE_URL,
                f"support:{workspace.workspace_id}:{ambiguity_type}:{seed_id}:{index}",
            )
            for index, seed_id in enumerate(supporting_seed_ids)
        ]

        return AmbiguityOverlay(
            overlay_id=overlay_id,
            workspace_id=workspace.workspace_id,
            ambiguity_type=ambiguity_type,
            affected_entry_ids=affected_entry_ids,
            affected_section_ids=affected_section_ids,
            confidence_spread=max(0.0, min(1.0, confidence_spread)),
            candidate_labels=sorted(candidate_labels),
            supporting_edge_ids=sorted(supporting_edge_ids),
            overlay_severity=overlay_severity,
            created_at=created_at,
        )
