"""
Validation for mutation timeline invariants.
"""

from __future__ import annotations

from backend.semantic.workspace.models import SemanticWorkspace

from .events import TimelineEvent
from .timeline import MutationTimeline


class TimelineValidationError(ValueError):
    pass


class TimelineValidator:
    def validate_timeline(self, workspace: SemanticWorkspace, timeline: MutationTimeline, events: list[TimelineEvent]) -> bool:
        if timeline.current_cursor != workspace.mutation_cursor:
            raise TimelineValidationError("Cursor corruption detected")
        if timeline.mutation_ids != list(workspace.mutation_ids):
            raise TimelineValidationError("Mutation IDs must preserve append order")
        if len(set(timeline.mutation_ids)) != len(timeline.mutation_ids):
            raise TimelineValidationError("Duplicate mutation IDs in timeline")
        if [event.mutation_id for event in events] != timeline.mutation_ids:
            raise TimelineValidationError("Event ordering must match mutation ordering")
        if any(event.replay_cursor_position <= 0 for event in events):
            raise TimelineValidationError("Replay cursor progression invalid")
        return True
