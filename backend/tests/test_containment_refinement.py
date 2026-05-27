from __future__ import annotations

import uuid
import pytest
from backend.models.entities import BoundingBox
from backend.semantic.models.evidence import EvidenceSpan
from backend.semantic.containment.containment_models import Valley, AlignmentCluster
from backend.semantic.containment.projection_profiles import ProjectionProfileAnalyzer
from backend.semantic.containment.alignment_clusters import AlignmentClusterAnalyzer
from backend.semantic.containment.containment_penalties import ContainmentPenaltyEngine
from backend.semantic.containment.containment_runtime import ContainmentRuntimeContext
from backend.semantic.reconstruction.continuation import ContinuationReconstructor

class MockRole:
    """Mock role candidate to act as explicit anchor inside continuation tests."""
    def __init__(self, role_type: str, confidence: float = 1.0, text: str = ""):
        self.role_type = role_type
        self.confidence = confidence
        self.text = text

def test_valley_detection_stability():
    """Verify that clear vertical whitespace columns generate stable X-axis valleys."""
    # Group of left-column spans and right-column spans leaving a 50pt empty gap in between
    left_span = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=50.0, y0=100.0, x1=200.0, y1=120.0),
        text="Left column block text",
        reading_order_index=0
    )
    right_span = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=250.0, y0=100.0, x1=400.0, y1=120.0),
        text="Right column block text",
        reading_order_index=1
    )

    profile = ProjectionProfileAnalyzer.analyze_page(0, [left_span, right_span])
    
    # We expect an X-valley in the whitespace range [200, 250]
    assert len(profile.x_valleys) >= 1
    found_gutter = False
    for valley in profile.x_valleys:
        if valley.start >= 190.0 and valley.end <= 260.0:
            found_gutter = True
            assert valley.width >= 30.0
            assert valley.severity > 0.30
    assert found_gutter


def test_alignment_cluster_detection():
    """Verify that multiple spans with fuzzy left margins cluster accurately."""
    spans = [
        EvidenceSpan(id=uuid.uuid4(), page=0, bbox=BoundingBox(x0=50.0, y0=100.0, x1=150.0, y1=115.0), text="A", reading_order_index=0),
        EvidenceSpan(id=uuid.uuid4(), page=0, bbox=BoundingBox(x0=52.0, y0=130.0, x1=150.0, y1=145.0), text="B", reading_order_index=1),
        EvidenceSpan(id=uuid.uuid4(), page=0, bbox=BoundingBox(x0=49.0, y0=160.0, x1=150.0, y1=175.0), text="C", reading_order_index=2),
        # Separate indentation band
        EvidenceSpan(id=uuid.uuid4(), page=0, bbox=BoundingBox(x0=120.0, y0=200.0, x1=250.0, y1=215.0), text="D", reading_order_index=3),
    ]

    result = AlignmentClusterAnalyzer.analyze_page(0, spans)
    
    # We expect 2 primary alignment clusters
    assert len(result.clusters) == 2
    
    # Find the primary margin cluster (around x0=50)
    primary_cluster = next(c for c in result.clusters if abs(c.mean_x0 - 50.0) < 3.0)
    assert len(primary_cluster.span_ids) == 3
    assert primary_cluster.confidence >= 0.75
    assert primary_cluster.variance < 3.0


def test_sidebar_bleed_prevention_and_two_column_separation():
    """Verify that a multi-column document blocks sidebar text from bleeding into main content."""
    # Left sidebar item
    sidebar_span = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=50.0, y0=100.0, x1=180.0, y1=120.0),
        text="Skills: Python, Go, C++",
        reading_order_index=0
    )
    # Right main body item: parallel y range but separated horizontally by a column gutter
    main_span = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=230.0, y0=105.0, x1=500.0, y1=125.0),
        text="Senior Software Engineer at Apple",
        reading_order_index=1
    )

    # Provide explicit anchors for both columns to trigger parallel grouping analysis
    roles_by_span_id = {
        sidebar_span.id: [MockRole("ROLE_TITLE", 1.0, "Skills")],
        main_span.id: [MockRole("ROLE_TITLE", 1.0, "Apple")]
    }

    # Walk from sidebar to main body
    groups = ContinuationReconstructor.reconstruct_groups([sidebar_span, main_span], roles_by_span_id)
    
    # They MUST NOT merge into a single group! We must get two distinct groups.
    assert len(groups) == 2
    assert groups[0].anchor_span_id == sidebar_span.id
    assert groups[1].anchor_span_id == main_span.id


def test_floating_date_preservation_and_right_aligned_metadata():
    """Verify that right-aligned floating date metadata can bypass column boundaries under strong evidence."""
    # Main body item
    main_span = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=100.0, y0=150.0, x1=350.0, y1=165.0),
        text="Staff Infrastructure Engineer at Netflix",
        reading_order_index=0
    )
    # Floating date on the far right
    date_span = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=480.0, y0=152.0, x1=550.0, y1=163.0),
        text="2021 - Present",
        reading_order_index=1
    )

    # With the date rescue regex inside ContainmentPenaltyEngine,
    # the transition penalty is highly discounted. Thus, they can merge!
    groups = ContinuationReconstructor.reconstruct_groups([main_span, date_span])
    
    # Verify that the date is merged into the main group
    assert len(groups) == 1
    assert date_span.id in groups[0].span_ids


def test_continuation_score_decay_and_over_extension_prevention():
    """Verify that extremely long continuation walks accumulate penalty and decay momentum to terminate locally."""
    # List of 15 short vertical blocks. If there were no score decay, they might grow indefinitely.
    spans = []
    for i in range(15):
        spans.append(EvidenceSpan(
            id=uuid.uuid4(),
            page=0,
            bbox=BoundingBox(x0=100.0, y0=100.0 + (i * 20.0), x1=300.0, y1=115.0 + (i * 20.0)),
            text=f"Task bullet point line number {i}",
            reading_order_index=i
        ))

    groups = ContinuationReconstructor.reconstruct_groups(spans)
    
    # Due to local momentum decay, it must stop extending before the end of the long chain
    assert len(groups[0].span_ids) < 15


def test_nested_bullet_continuation():
    """Verify that nested indented sub-bullet points share containment groups cleanly."""
    bullet = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=80.0, y0=100.0, x1=350.0, y1=115.0),
        text="• Led team of five core systems engineers.",
        reading_order_index=0
    )
    nested_sub = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=105.0, y0=120.0, x1=350.0, y1=135.0),
        text="Achieved 40% latency reduction across cluster database nodes.",
        reading_order_index=1
    )

    groups = ContinuationReconstructor.reconstruct_groups([bullet, nested_sub])
    
    # Indentation shift under 30pt is highly compatible, they must merge!
    assert len(groups) == 1
    assert nested_sub.id in groups[0].span_ids


def test_no_regression_on_single_column_resumes():
    """Verify that a standard single-column text flow continues cleanly with zero containment boundaries."""
    spans = [
        EvidenceSpan(id=uuid.uuid4(), page=0, bbox=BoundingBox(x0=50.0, y0=100.0, x1=400.0, y1=115.0), text="Work experience line 1", reading_order_index=0),
        EvidenceSpan(id=uuid.uuid4(), page=0, bbox=BoundingBox(x0=50.0, y0=120.0, x1=400.0, y1=135.0), text="Work experience line 2", reading_order_index=1),
        EvidenceSpan(id=uuid.uuid4(), page=0, bbox=BoundingBox(x0=50.0, y0=140.0, x1=400.0, y1=155.0), text="Work experience line 3", reading_order_index=2),
    ]

    groups = ContinuationReconstructor.reconstruct_groups(spans)
    
    # Must group all of them into a single coherent group
    assert len(groups) == 1
    assert len(groups[0].span_ids) == 3
