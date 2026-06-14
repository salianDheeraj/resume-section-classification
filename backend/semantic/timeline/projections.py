"""
Projection helpers for mutation timeline observability.
"""

from backend.semantic.workspace.models import SemanticWorkspace

from .timeline import MutationTimelineBuilder


class TimelineProjection:
    def __init__(self, builder: MutationTimelineBuilder | None = None):
        self.builder = builder or MutationTimelineBuilder()

    def build_projection(self, workspace: SemanticWorkspace) -> dict:
        timeline = self.builder.build_timeline(workspace)
        events = self.builder.build_events(workspace)
        return {
            "timeline": timeline,
            "events": events,
            "summary": self.builder.build_projection_summary(workspace),
        }
