"""
Inspectors for mutation timeline and replay cursor observability.
"""

from __future__ import annotations

from uuid import UUID

from backend.semantic.ambiguity.hotspots import AmbiguityHotspotGenerator
from backend.semantic.replay.replay_cursor import ReplayCursor
from backend.semantic.workspace.models import SemanticWorkspace

from .events import TimelineEvent
from .timeline import MutationTimelineBuilder


class TimelineInspector:
    def __init__(self, workspace: SemanticWorkspace):
        self.workspace = workspace
        self.builder = MutationTimelineBuilder()

    def get_timeline(self):
        return self.builder.build_timeline(self.workspace)

    def get_events(self) -> list[TimelineEvent]:
        return self.builder.build_events(self.workspace)

    def get_mutation_sequence(self) -> list[UUID]:
        return list(self.get_timeline().mutation_ids)

    def get_replay_checkpoints(self) -> list[int]:
        return list(range(0, self.workspace.mutation_cursor + 1))

    def get_ambiguity_spikes(self) -> list[UUID]:
        generator = AmbiguityHotspotGenerator()
        return [overlay.overlay_id for overlay in generator.generate_hotspots(self.workspace) if overlay.overlay_severity == "high"]

    def get_confidence_shifts(self) -> list[UUID]:
        generator = AmbiguityHotspotGenerator()
        return [overlay.overlay_id for overlay in generator.generate_hotspots(self.workspace) if overlay.confidence_spread <= 0.5]


class MutationChainInspector:
    def __init__(self, workspace: SemanticWorkspace):
        self.workspace = workspace

    def get_ancestry_chain(self) -> list[dict]:
        chain = []
        previous_id: UUID | None = None
        for mutation_id in self.workspace.mutation_ids:
            chain.append(
                {
                    "mutation_id": mutation_id,
                    "parent_mutation_id": previous_id,
                }
            )
            previous_id = mutation_id
        return chain


class ReplayCursorInspector:
    def __init__(self, workspace: SemanticWorkspace):
        self.workspace = workspace
        self.hotspot_generator = AmbiguityHotspotGenerator()

    def get_cursor(self, cursor: int):
        visible_mutation_ids = self.workspace.mutation_ids[:cursor]
        overlays = self.hotspot_generator.generate_hotspots(self.workspace)
        return ReplayCursor(
            cursor_position=cursor,
            visible_mutation_ids=visible_mutation_ids,
            active_entry_ids=sorted(self.workspace.current_entry_ids),
            active_section_ids=sorted(self.workspace.current_section_ids),
            ambiguity_overlay_ids=[overlay.overlay_id for overlay in overlays],
        )
