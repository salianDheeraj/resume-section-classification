"""
Deterministic replay engine.
"""

from __future__ import annotations

from datetime import timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from backend.semantic.ambiguity.projections import AmbiguityProjection
from backend.semantic.workspace.models import SemanticWorkspace, WorkspaceProjection

from .replay_validation import ReplayValidator


class ReplayEngine:
    def __init__(self):
        self.validator = ReplayValidator()
        self.ambiguity_projection = AmbiguityProjection()

    def replay_to_cursor(self, workspace: SemanticWorkspace, cursor: int) -> WorkspaceProjection:
        self.validator.validate_cursor(workspace, cursor)
        ambiguity_projection = self.ambiguity_projection.build_projection(workspace)
        visible_mutations = workspace.mutation_ids[:cursor]
        projection_id = uuid5(
            NAMESPACE_URL,
            f"replay-projection:{workspace.workspace_id}:{cursor}:{','.join(str(mutation_id) for mutation_id in visible_mutations)}",
        )
        return WorkspaceProjection(
            projection_id=projection_id,
            workspace_id=workspace.workspace_id,
            visible_entry_ids=list(workspace.current_entry_ids),
            visible_section_ids=list(workspace.current_section_ids),
            ambiguous_entry_ids=list(ambiguity_projection.ambiguous_entry_ids),
            low_confidence_entry_ids=list(ambiguity_projection.low_confidence_entry_ids),
            parser_uncertain_entry_ids=list(ambiguity_projection.parser_uncertain_entry_ids),
            requires_review_entry_ids=list(ambiguity_projection.requires_review_entry_ids),
            confidence_overlay_ids=list(ambiguity_projection.confidence_overlay_ids),
            ambiguity_overlay_ids=list(ambiguity_projection.ambiguity_overlay_ids),
            generated_at=workspace.created_at + timedelta(seconds=cursor),
            mutation_cursor_at_generation=cursor,
        )
