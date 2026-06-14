"""
Append-only mutation timeline model and builder.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field

from backend.semantic.ambiguity.hotspots import AmbiguityHotspotGenerator
from backend.semantic.workspace.enums import DirtyRegionType
from backend.semantic.workspace.models import SemanticWorkspace

from .events import TimelineEvent


class MutationTimeline(BaseModel):
    model_config = ConfigDict(frozen=True)

    timeline_id: UUID = Field(...)
    workspace_id: UUID = Field(...)
    mutation_ids: list[UUID] = Field(default_factory=list)
    current_cursor: int = Field(...)
    created_at: datetime = Field(default_factory=datetime.now)


class MutationTimelineBuilder:
    """Build deterministic mutation timelines from workspace state."""

    def __init__(self):
        self.hotspot_generator = AmbiguityHotspotGenerator()

    def build_timeline(self, workspace: SemanticWorkspace) -> MutationTimeline:
        return MutationTimeline(
            timeline_id=self._timeline_id(workspace),
            workspace_id=workspace.workspace_id,
            mutation_ids=list(workspace.mutation_ids),
            current_cursor=workspace.mutation_cursor,
            created_at=workspace.created_at,
        )

    def build_events(self, workspace: SemanticWorkspace) -> list[TimelineEvent]:
        mutation_ids = list(workspace.mutation_ids)
        events: list[TimelineEvent] = []
        for index, mutation_id in enumerate(mutation_ids):
            affected_entry_ids = []
            affected_section_ids = []
            for region in workspace.dirty_regions:
                if region.created_by_mutation_id == mutation_id:
                    affected_entry_ids.extend(region.affected_entry_ids)
                    affected_section_ids.extend(region.affected_section_ids)
            events.append(
                TimelineEvent(
                    event_id=uuid5(NAMESPACE_URL, f"timeline-event:{workspace.workspace_id}:{mutation_id}:{index}"),
                    mutation_id=mutation_id,
                    event_type="mutation_applied",
                    affected_entry_ids=sorted(set(affected_entry_ids)),
                    affected_section_ids=sorted(set(affected_section_ids)),
                    replay_cursor_position=index + 1,
                    timestamp=workspace.created_at + timedelta(seconds=index),
                )
            )
        return events

    def build_projection_summary(self, workspace: SemanticWorkspace) -> dict:
        hotspots = self.hotspot_generator.generate_hotspots(workspace)
        events = self.build_events(workspace)
        return {
            "mutation_sequence": [event.mutation_id for event in events],
            "replay_checkpoints": [0, workspace.mutation_cursor],
            "ambiguity_spikes": [overlay.overlay_id for overlay in hotspots if overlay.overlay_severity == "high"],
            "confidence_shifts": [overlay.overlay_id for overlay in hotspots if overlay.confidence_spread <= 0.5],
            "mutation_ancestry_chain": [str(mutation_id) for mutation_id in workspace.mutation_ids],
        }

    def _timeline_id(self, workspace: SemanticWorkspace) -> UUID:
        seed = f"mutation-timeline:{workspace.workspace_id}:{workspace.mutation_cursor}:{','.join(str(mutation_id) for mutation_id in workspace.mutation_ids)}"
        return uuid5(NAMESPACE_URL, seed)
