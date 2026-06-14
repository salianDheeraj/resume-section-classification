"""
Validation for replay determinism and equivalence.
"""

from __future__ import annotations

from backend.semantic.workspace.models import SemanticWorkspace, WorkspaceProjection

from .replay_cursor import ReplayCursor
from .replay_diff import ReplayDiff
from .replay_snapshot import ReplaySnapshot


class ReplayValidationError(ValueError):
    pass


class ReplayValidator:
    def validate_cursor(self, workspace: SemanticWorkspace, cursor: int) -> bool:
        if cursor < 0 or cursor > len(workspace.mutation_ids):
            raise ReplayValidationError(f"Cursor {cursor} out of bounds")
        return True

    def validate_projection(self, workspace: SemanticWorkspace, projection: WorkspaceProjection, cursor: int) -> bool:
        if projection.workspace_id != workspace.workspace_id:
            raise ReplayValidationError("Projection workspace mismatch")
        if projection.mutation_cursor_at_generation != cursor:
            raise ReplayValidationError("Projection cursor mismatch")
        return True

    def validate_snapshot(self, snapshot: ReplaySnapshot) -> bool:
        if snapshot.replay_cursor < 0:
            raise ReplayValidationError("Snapshot cursor invalid")
        return True

    def validate_diff(self, replay_diff: ReplayDiff) -> bool:
        if replay_diff.to_cursor < replay_diff.from_cursor:
            raise ReplayValidationError("Replay diff cursor order invalid")
        return True
