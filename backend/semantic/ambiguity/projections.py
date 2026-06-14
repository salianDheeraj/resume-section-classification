"""
Projection layer for ambiguity overlays.
"""

from __future__ import annotations

from uuid import UUID, uuid5, NAMESPACE_URL

from backend.semantic.workspace.models import SemanticWorkspace, WorkspaceProjection

from .hotspots import AmbiguityHotspotGenerator
from .overlays import AmbiguityOverlay


class AmbiguityProjection:
    """Build stable workspace projections with ambiguity overlays."""

    def __init__(self, generator: AmbiguityHotspotGenerator | None = None):
        self.generator = generator or AmbiguityHotspotGenerator()

    def build_projection(self, workspace: SemanticWorkspace) -> WorkspaceProjection:
        overlays = self.generator.generate_hotspots(workspace)
        ambiguous_entry_ids = sorted(
            {
                entry_id
                for overlay in overlays
                for entry_id in overlay.affected_entry_ids
            }
        )
        requires_review_entry_ids = sorted(
            {
                UUID(flag)
                for flag in workspace.review_flags
                if self._is_uuid(flag)
            }
        )
        low_confidence_entry_ids = sorted(
            {
                entry_id
                for overlay in overlays
                if overlay.confidence_spread <= 0.5
                for entry_id in overlay.affected_entry_ids
            }
        )

        overlay_ids = [overlay.overlay_id for overlay in overlays]
        projection_id = uuid5(
            NAMESPACE_URL,
            f"ambiguity-projection:{workspace.workspace_id}:{workspace.mutation_cursor}:{','.join(str(oid) for oid in overlay_ids)}",
        )
        return WorkspaceProjection(
            projection_id=projection_id,
            workspace_id=workspace.workspace_id,
            visible_entry_ids=sorted(workspace.current_entry_ids),
            visible_section_ids=sorted(workspace.current_section_ids),
            ambiguous_entry_ids=ambiguous_entry_ids,
            low_confidence_entry_ids=low_confidence_entry_ids,
            parser_uncertain_entry_ids=[],
            requires_review_entry_ids=requires_review_entry_ids,
            confidence_overlay_ids=sorted(
                {
                    edge_id
                    for overlay in overlays
                    for edge_id in overlay.supporting_edge_ids
                }
            ),
            ambiguity_overlay_ids=sorted(overlay_ids),
            generated_at=workspace.updated_at,
            mutation_cursor_at_generation=workspace.mutation_cursor,
        )

    def get_overlays(self, workspace: SemanticWorkspace) -> list[AmbiguityOverlay]:
        return self.generator.generate_hotspots(workspace)

    @staticmethod
    def _is_uuid(value: str) -> bool:
        try:
            UUID(value)
            return True
        except ValueError:
            return False
