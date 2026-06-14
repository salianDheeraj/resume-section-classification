"""
Inspectors for ambiguity overlays and timelines.
"""

from __future__ import annotations

from uuid import UUID

from backend.semantic.workspace.models import SemanticWorkspace

from .hotspots import AmbiguityHotspotGenerator
from .overlays import AmbiguityOverlay
from .projections import AmbiguityProjection


class AmbiguityInspector:
    """Workspace-level ambiguity inspection."""

    def __init__(self, workspace: SemanticWorkspace):
        self.workspace = workspace
        self.projection = AmbiguityProjection()

    def get_overlays(self) -> list[AmbiguityOverlay]:
        return self.projection.get_overlays(self.workspace)

    def get_ambiguity_source(self, overlay_id: UUID) -> dict:
        overlay = self.get_overlay(overlay_id)
        if overlay is None:
            raise ValueError(f"Overlay {overlay_id} not found")
        return {
            "overlay_id": overlay.overlay_id,
            "ambiguity_type": overlay.ambiguity_type,
            "confidence_spread": overlay.confidence_spread,
            "candidate_labels": overlay.candidate_labels,
            "supporting_edge_ids": overlay.supporting_edge_ids,
            "overlay_severity": overlay.overlay_severity,
            "mutation_ancestry_impacts": [str(mutation_id) for mutation_id in self.workspace.mutation_ids],
        }

    def get_overlay(self, overlay_id: UUID) -> AmbiguityOverlay | None:
        for overlay in self.get_overlays():
            if overlay.overlay_id == overlay_id:
                return overlay
        return None

    def get_ambiguity_summary(self) -> dict:
        overlays = self.get_overlays()
        return {
            "overlay_count": len(overlays),
            "affected_entry_count": len({entry_id for overlay in overlays for entry_id in overlay.affected_entry_ids}),
            "high_severity_count": sum(1 for overlay in overlays if overlay.overlay_severity == "high"),
            "total_mutations": len(self.workspace.mutation_ids),
        }


class AmbiguityHotspotInspector:
    """Focused ambiguity hotspot analysis."""

    def __init__(self, workspace: SemanticWorkspace):
        self.workspace = workspace
        self.generator = AmbiguityHotspotGenerator()

    def get_hotspots(self) -> list[AmbiguityOverlay]:
        return self.generator.generate_hotspots(self.workspace)

    def inspect_hotspot(self, overlay_id: UUID) -> dict:
        overlays = self.get_hotspots()
        for overlay in overlays:
            if overlay.overlay_id == overlay_id:
                return {
                    "overlay": overlay,
                    "supporting_signals": [],
                    "supporting_penalties": [],
                }
        raise ValueError(f"Hotspot {overlay_id} not found")


class AmbiguityTimelineInspector:
    """Timeline-oriented ambiguity inspection."""

    def __init__(self, workspace: SemanticWorkspace):
        self.workspace = workspace
        self.generator = AmbiguityHotspotGenerator()

    def get_timeline(self) -> list[dict]:
        overlays = self.generator.generate_hotspots(self.workspace)
        timeline = []
        for index, mutation_id in enumerate(self.workspace.mutation_ids):
            timeline.append(
                {
                    "cursor": index + 1,
                    "mutation_id": mutation_id,
                    "overlay_ids": [overlay.overlay_id for overlay in overlays],
                }
            )
        return timeline
