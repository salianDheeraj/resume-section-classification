"""
Replay inspection tooling.
"""

from __future__ import annotations

from datetime import timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from backend.semantic.ambiguity.inspectors import AmbiguityInspector, AmbiguityTimelineInspector
from backend.semantic.timeline.inspectors import ReplayCursorInspector, TimelineInspector
from backend.semantic.workspace.models import SemanticWorkspace, WorkspaceProjection

from .replay_cursor import ReplayCursor
from .replay_diff import ReplayDiff
from .replay_engine import ReplayEngine
from .replay_snapshot import ReplaySnapshot
from .replay_validation import ReplayValidator


class ReplayInspector:
    def __init__(self, workspace: SemanticWorkspace):
        self.workspace = workspace
        self.engine = ReplayEngine()
        self.validator = ReplayValidator()
        self.ambiguity_inspector = AmbiguityInspector(workspace)
        self.timeline_inspector = TimelineInspector(workspace)
        self.cursor_inspector = ReplayCursorInspector(workspace)

    def get_mutation_sequence(self) -> list[UUID]:
        return list(self.workspace.mutation_ids)

    def get_replay_projection(self, cursor: int) -> WorkspaceProjection:
        return self.engine.replay_to_cursor(self.workspace, cursor)

    def get_replay_cursor(self, cursor: int) -> ReplayCursor:
        self.validator.validate_cursor(self.workspace, cursor)
        cursor_state = self.cursor_inspector.get_cursor(cursor)
        return cursor_state

    def get_snapshot(self, cursor: int) -> ReplaySnapshot:
        projection = self.get_replay_projection(cursor)
        return ReplaySnapshot(
            snapshot_id=uuid5(NAMESPACE_URL, f"replay-snapshot:{self.workspace.workspace_id}:{cursor}:{projection.projection_id}"),
            replay_cursor=cursor,
            workspace_projection_id=projection.projection_id,
            visible_mutation_ids=self.workspace.mutation_ids[:cursor],
            ambiguity_overlay_ids=list(projection.ambiguity_overlay_ids),
            confidence_graph_id=uuid5(NAMESPACE_URL, f"replay-confidence:{self.workspace.workspace_id}:{cursor}"),
            created_at=self.workspace.created_at + timedelta(seconds=cursor),
        )

    def get_ambiguity_evolution(self) -> list[dict]:
        overlays = self.ambiguity_inspector.get_overlays()
        timeline = []
        for index in range(self.workspace.mutation_cursor + 1):
            timeline.append(
                {
                    "cursor": index,
                    "overlay_count": len(overlays),
                    "high_severity_count": sum(1 for overlay in overlays if overlay.overlay_severity == "high"),
                }
            )
        return timeline

    def get_confidence_evolution(self) -> list[dict]:
        overlays = self.ambiguity_inspector.get_overlays()
        timeline = []
        for index in range(self.workspace.mutation_cursor + 1):
            timeline.append(
                {
                    "cursor": index,
                    "low_confidence_overlay_count": sum(1 for overlay in overlays if overlay.confidence_spread <= 0.5),
                }
            )
        return timeline


class ReplayDiffInspector:
    def __init__(self, workspace: SemanticWorkspace):
        self.workspace = workspace
        self.engine = ReplayEngine()

    def diff(self, from_cursor: int, to_cursor: int) -> ReplayDiff:
        from_projection = self.engine.replay_to_cursor(self.workspace, from_cursor)
        to_projection = self.engine.replay_to_cursor(self.workspace, to_cursor)
        return ReplayDiff(
            from_cursor=from_cursor,
            to_cursor=to_cursor,
            added_entry_ids=[entry_id for entry_id in to_projection.visible_entry_ids if entry_id not in from_projection.visible_entry_ids],
            removed_entry_ids=[entry_id for entry_id in from_projection.visible_entry_ids if entry_id not in to_projection.visible_entry_ids],
            added_mutation_ids=self.workspace.mutation_ids[from_cursor:to_cursor],
            changed_overlay_ids=[overlay_id for overlay_id in to_projection.ambiguity_overlay_ids if overlay_id not in from_projection.ambiguity_overlay_ids],
            changed_confidence_edge_ids=[edge_id for edge_id in to_projection.confidence_overlay_ids if edge_id not in from_projection.confidence_overlay_ids],
        )


class ReplayConsistencyInspector:
    def __init__(self, workspace: SemanticWorkspace):
        self.workspace = workspace
        self.engine = ReplayEngine()

    def validate_equivalence(self, cursor: int) -> bool:
        first = self.engine.replay_to_cursor(self.workspace, cursor)
        second = self.engine.replay_to_cursor(self.workspace, cursor)
        return first.model_dump() == second.model_dump()
