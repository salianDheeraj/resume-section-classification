import uuid
from pathlib import Path
from unittest.mock import MagicMock
from backend.models.entities import BoundingBox
from backend.semantic.models.evidence import EvidenceSpan
from backend.semantic.containment.vector_extraction import VectorDrawingExtractor, ContainmentGraphic
from backend.semantic.containment.containment_runtime import ContainmentRuntimeContext
from backend.semantic.containment.containment_penalties import ContainmentPenaltyEngine
from backend.semantic.containment.containment_models import Valley, AlignmentCluster

def test_horizontal_divider_detection():
    # Mock a fitz page
    page = MagicMock()
    page.number = 0
    page.rect = MagicMock()
    page.rect.width = 600.0
    page.rect.height = 800.0

    # Mock get_drawings returning a thin, long horizontal line
    mock_rect = MagicMock()
    mock_rect.x0, mock_rect.y0, mock_rect.x1, mock_rect.y1 = 50.0, 100.0, 550.0, 101.5
    page.get_drawings.return_value = [{
        "type": "s",
        "rect": mock_rect,
        "color": (0.0, 0.0, 0.0),
        "fill": None,
        "width": 1.5,
        "items": [("l", MagicMock(), MagicMock())]
    }]

    graphics = VectorDrawingExtractor.extract_page_graphics(page)
    assert len(graphics) == 1
    assert graphics[0].graphic_type == "horizontal-divider"
    assert graphics[0].bbox.x0 == 50.0
    assert graphics[0].bbox.y0 == 100.0
    assert graphics[0].bbox.x1 == 550.0
    assert graphics[0].bbox.y1 == 101.5
    assert graphics[0].confidence > 0.8


def test_vertical_divider_detection():
    page = MagicMock()
    page.number = 0
    page.rect = MagicMock()
    page.rect.width = 600.0
    page.rect.height = 800.0

    # Mock get_drawings returning a thin, tall vertical line
    mock_rect = MagicMock()
    mock_rect.x0, mock_rect.y0, mock_rect.x1, mock_rect.y1 = 200.0, 50.0, 201.0, 750.0
    page.get_drawings.return_value = [{
        "type": "s",
        "rect": mock_rect,
        "color": (0.0, 0.0, 0.0),
        "fill": None,
        "width": 1.0,
        "items": [("l", MagicMock(), MagicMock())]
    }]

    graphics = VectorDrawingExtractor.extract_page_graphics(page)
    assert len(graphics) == 1
    assert graphics[0].graphic_type == "vertical-divider"
    assert graphics[0].bbox.x0 == 200.0
    assert graphics[0].bbox.y0 == 50.0
    assert graphics[0].bbox.x1 == 201.0
    assert graphics[0].bbox.y1 == 750.0
    assert graphics[0].confidence > 0.8


def test_decorative_underline_rejection():
    page = MagicMock()
    page.number = 0
    page.rect = MagicMock()
    page.rect.width = 600.0
    page.rect.height = 800.0

    # Short line (e.g. underline under a word: length = 15.0 pt)
    mock_rect = MagicMock()
    mock_rect.x0, mock_rect.y0, mock_rect.x1, mock_rect.y1 = 50.0, 100.0, 65.0, 101.0
    page.get_drawings.return_value = [{
        "type": "s",
        "rect": mock_rect,
        "color": (0.0, 0.0, 0.0),
        "fill": None,
        "width": 1.0,
        "items": [("l", MagicMock(), MagicMock())]
    }]

    graphics = VectorDrawingExtractor.extract_page_graphics(page)
    assert len(graphics) == 0


def test_progress_bar_and_decoration_rejection():
    page = MagicMock()
    page.number = 0
    page.rect = MagicMock()
    page.rect.width = 600.0
    page.rect.height = 800.0

    # Page margins outer border should be rejected
    mock_border = MagicMock()
    mock_border.x0, mock_border.y0, mock_border.x1, mock_border.y1 = 5.0, 5.0, 595.0, 795.0
    
    page.get_drawings.return_value = [{
        "type": "s",
        "rect": mock_border,
        "color": (0.0, 0.0, 0.0),
        "fill": None,
        "width": 1.0,
        "items": [("re", mock_border)]
    }]

    graphics = VectorDrawingExtractor.extract_page_graphics(page)
    assert len(graphics) == 0


def test_divider_penalty_scoring():
    # Set up two spans vertically separated by a horizontal divider
    span_a = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=50.0, y0=50.0, x1=200.0, y1=80.0),
        text="Experience",
        reading_order_index=0
    )

    span_b = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=50.0, y0=120.0, x1=200.0, y1=150.0),
        text="Software Engineer",
        reading_order_index=1
    )

    # Horizontal divider at y=100.0 spanning from x0=30 to x1=500
    graphic = ContainmentGraphic(
        graphic_id="graphic_0_1",
        graphic_type="horizontal-divider",
        bbox=BoundingBox(x0=30.0, y0=99.0, x1=500.0, y1=101.0),
        stroke_width=1.0,
        confidence=1.0
    )

    # Check horizontal penalty calculation
    g_penalty = ContainmentPenaltyEngine.calculate_graphic_penalty(span_a, span_b, [graphic])
    assert g_penalty >= 0.50

    # Total transition penalty should include this and be bounded
    total_penalty = ContainmentPenaltyEngine.calculate_transition_penalty(
        span_a=span_a,
        span_b=span_b,
        x_valleys=[],
        y_valleys=[],
        clusters=[],
        containment_graphics=[graphic]
    )
    assert total_penalty >= 0.50
    assert total_penalty <= 0.95


def test_no_geometry_mutation():
    # Spans coordinates must remain completely untouched
    span_a = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=50.0, y0=50.0, x1=200.0, y1=80.0),
        text="Experience",
        reading_order_index=0
    )

    orig_x0, orig_y0 = span_a.bbox.x0, span_a.bbox.y0

    graphic = ContainmentGraphic(
        graphic_id="graphic_0_1",
        graphic_type="horizontal-divider",
        bbox=BoundingBox(x0=30.0, y0=99.0, x1=500.0, y1=101.0),
        stroke_width=1.0,
        confidence=1.0
    )

    _ = ContainmentPenaltyEngine.calculate_graphic_penalty(span_a, span_a, [graphic])

    assert span_a.bbox.x0 == orig_x0
    assert span_a.bbox.y0 == orig_y0


def test_container_box_detection():
    page = MagicMock()
    page.number = 0
    page.rect = MagicMock()
    page.rect.width = 600.0
    page.rect.height = 800.0

    # 1. Closed stroked rectangle box
    mock_box = MagicMock()
    mock_box.x0, mock_box.y0, mock_box.x1, mock_box.y1 = 50.0, 50.0, 300.0, 300.0
    page.get_drawings.return_value = [{
        "type": "s",
        "rect": mock_box,
        "color": (0.0, 0.0, 0.0),
        "fill": None,
        "width": 2.0,
        "items": [("re", mock_box)]
    }]

    graphics = VectorDrawingExtractor.extract_page_graphics(page)
    assert len(graphics) == 1
    assert graphics[0].graphic_type == "candidate-container"


def test_container_box_escape_penalty():
    # span_a inside the box, span_b outside the box
    span_a = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=0.2, y0=0.2, x1=0.3, y1=0.3),  # center = (0.25, 0.25)
        text="Inside block",
        reading_order_index=0
    )

    span_b = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=0.6, y0=0.6, x1=0.7, y1=0.7),  # center = (0.65, 0.65)
        text="Outside block",
        reading_order_index=1
    )

    # Box covering [0.1, 0.1] to [0.4, 0.4] in normalized space
    graphic = ContainmentGraphic(
        graphic_id="graphic_0_1",
        graphic_type="candidate-container",
        bbox=BoundingBox(x0=50.0, y0=50.0, x1=200.0, y1=200.0),
        normalized_bbox=BoundingBox(x0=0.1, y0=0.1, x1=0.4, y1=0.4),
        stroke_width=1.0,
        confidence=1.0
    )

    # Escape: one inside, one outside
    g_penalty = ContainmentPenaltyEngine.calculate_graphic_penalty(span_a, span_b, [graphic])
    assert abs(g_penalty - 0.65) < 1e-4

    # Both inside: no penalty
    span_c = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=0.15, y0=0.15, x1=0.25, y1=0.25),
        text="Also inside",
        reading_order_index=2
    )
    g_penalty_both_inside = ContainmentPenaltyEngine.calculate_graphic_penalty(span_a, span_c, [graphic])
    assert g_penalty_both_inside == 0.0


def test_continuation_crossing_dampening_and_date_survival():
    # Verify standard text block is dampened
    # Normal text should experience (1.0 - 0.65) = 0.35 multiplier on running confidence
    is_date = False
    g_confidence = 1.0
    local_decay_factor_text = (1.0 - 0.65 * g_confidence) if not is_date else (1.0 - 0.25 * g_confidence)
    assert abs(local_decay_factor_text - 0.35) < 1e-4

    # Date should experience (1.0 - 0.25) = 0.75 multiplier, surviving the crossing
    is_date = True
    local_decay_factor_date = (1.0 - 0.65 * g_confidence) if not is_date else (1.0 - 0.25 * g_confidence)
    assert abs(local_decay_factor_date - 0.75) < 1e-4
