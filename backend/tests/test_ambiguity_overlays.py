"""
Tests for ambiguity overlay observability.
"""

from datetime import datetime
from uuid import uuid4

from backend.semantic.ambiguity import (
    AmbiguityHotspotGenerator,
    AmbiguityInspector,
    AmbiguityProjection,
    AmbiguityValidator,
)
from backend.semantic.workspace.enums import DirtyRegionType
from backend.semantic.workspace.models import DirtyRegion, SemanticWorkspace


def make_workspace() -> SemanticWorkspace:
    entry_ids = sorted([uuid4() for _ in range(6)])
    section_ids = sorted([uuid4() for _ in range(2)])
    mutation_ids = [uuid4() for _ in range(3)]
    return SemanticWorkspace(
        workspace_id=uuid4(),
        document_id=uuid4(),
        base_isr_id=uuid4(),
        evidence_document_id=uuid4(),
        current_entry_ids=entry_ids,
        current_section_ids=section_ids,
        mutation_ids=mutation_ids,
        dirty_regions=[
            DirtyRegion(
                region_id=uuid4(),
                region_type=DirtyRegionType.AMBIGUITY,
                affected_entry_ids=[entry_ids[1], entry_ids[2]],
                affected_section_ids=[section_ids[0]],
                created_by_mutation_id=mutation_ids[0],
                reason="Ambiguity hotspot",
                created_at=datetime.now(),
            ),
            DirtyRegion(
                region_id=uuid4(),
                region_type=DirtyRegionType.CONFIDENCE,
                affected_entry_ids=[entry_ids[4]],
                affected_section_ids=[],
                created_by_mutation_id=mutation_ids[1],
                reason="Confidence hotspot",
                created_at=datetime.now(),
            ),
        ],
        mutation_cursor=3,
        review_flags=[str(entry_ids[3])],
    )


def test_deterministic_overlay_generation():
    workspace = make_workspace()
    generator = AmbiguityHotspotGenerator()

    first = generator.generate_hotspots(workspace)
    second = generator.generate_hotspots(workspace)

    assert [overlay.overlay_id for overlay in first] == [overlay.overlay_id for overlay in second]
    assert [overlay.model_dump() for overlay in first] == [overlay.model_dump() for overlay in second]


def test_stable_overlay_ordering():
    workspace = make_workspace()
    overlays = AmbiguityHotspotGenerator().generate_hotspots(workspace)

    keys = [
        (overlay.ambiguity_type, [str(entry_id) for entry_id in overlay.affected_entry_ids], str(overlay.overlay_id))
        for overlay in overlays
    ]
    assert keys == sorted(keys)


def test_hotspot_detection_and_confidence_spread_bounds():
    workspace = make_workspace()
    overlays = AmbiguityHotspotGenerator().generate_hotspots(workspace)

    assert overlays
    assert all(0.0 <= overlay.confidence_spread <= 1.0 for overlay in overlays)
    assert any(overlay.ambiguity_type == "review_flag" for overlay in overlays)


def test_projection_replay_consistency():
    workspace = make_workspace()
    projection = AmbiguityProjection().build_projection(workspace)
    overlays = AmbiguityHotspotGenerator().generate_hotspots(workspace)

    assert projection.workspace_id == workspace.workspace_id
    assert projection.mutation_cursor_at_generation == workspace.mutation_cursor
    assert projection.ambiguity_overlay_ids == sorted([overlay.overlay_id for overlay in overlays])
    assert set(projection.ambiguous_entry_ids).issubset(set(workspace.current_entry_ids))


def test_unaffected_overlays_stable():
    workspace = make_workspace()
    projection = AmbiguityProjection().build_projection(workspace)
    validator = AmbiguityValidator()

    assert validator.validate_overlays(workspace, AmbiguityHotspotGenerator().generate_hotspots(workspace))
    assert projection.visible_entry_ids == workspace.current_entry_ids


def test_confidence_spread_preserved_for_review_flags():
    workspace = make_workspace()
    overlays = AmbiguityHotspotGenerator().generate_hotspots(workspace)

    review_overlay = next(overlay for overlay in overlays if overlay.ambiguity_type == "review_flag")
    assert review_overlay.candidate_labels == ["manual_review"]
    assert review_overlay.supporting_edge_ids
