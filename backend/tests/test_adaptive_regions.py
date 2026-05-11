"""Tests for adaptive region formation and visualization.

Validates:
- Adaptive metrics computation
- Region formation with adaptive thresholds
- Orphan block detection
- Visualization generation
"""

from __future__ import annotations

from pathlib import Path
from statistics import median

from backend.core.grouping.adaptive import AdaptiveMetrics, compute_adaptive_metrics
from backend.core.grouping.regions import form_regions
from backend.core.headings import detect_headings
from backend.core.grouping.visualization import build_grouping_visualization, build_orphan_analysis
from backend.core.reading_graph import build_reading_graph
from backend.core.sections import reconstruct_sections
from backend.models import Block, BoundingBox, Document, Line, Page, Span


def _make_span(text: str, font_name: str = "Helvetica", font_size: float = 11.0) -> Span:
    """Create a span with specified font properties."""
    bbox = BoundingBox(x0=0.0, y0=0.0, x1=100.0, y1=14.0)
    return Span(text=text, bbox=bbox, raw_bbox=bbox, font_name=font_name, font_size=font_size)


def _make_line(text: str, y0: float, font_name: str = "Helvetica", font_size: float = 11.0) -> Line:
    """Create a line with specified y-coordinate."""
    bbox = BoundingBox(x0=20.0, y0=y0, x1=150.0, y1=y0 + 14.0)
    span = _make_span(text, font_name=font_name, font_size=font_size)
    span.bbox = bbox
    span.raw_bbox = bbox
    return Line(line_index=0, text=text, bbox=bbox, raw_bbox=bbox, spans=[span])


def _make_block(
    block_index: int,
    y0: float,
    text: str,
    x0: float = 20.0,
    font_name: str = "Helvetica",
    font_size: float = 11.0,
) -> Block:
    """Create a block at specified position and y-coordinate."""
    line = _make_line(text, y0, font_name=font_name, font_size=font_size)
    bbox = BoundingBox(x0=x0, y0=y0, x1=x0 + 130.0, y1=y0 + 14.0)
    return Block(block_index=block_index, text=text, bbox=bbox, raw_bbox=bbox, lines=[line])


def _make_document(blocks: list[Block], width: float = 600.0, height: float = 800.0) -> Document:
    """Create a document with specified blocks."""
    page = Page(
        page_index=0,
        width=width,
        height=height,
        raw_bbox=BoundingBox(x0=0.0, y0=0.0, x1=width, y1=height),
        blocks=blocks,
    )
    return Document(source_path=Path("test.pdf"), pages=[page])


def _make_resume_like_document() -> Document:
    blocks = [
        _make_block(0, 20.0, "PERSONAL DETAILS", x0=18.0, font_name="Helvetica-Bold", font_size=14.0),
        _make_block(1, 56.0, "Jane Doe", x0=18.0, font_size=11.0),
        _make_block(2, 92.0, "jane@example.com", x0=18.0, font_size=11.0),
        _make_block(3, 132.0, "CAREER OBJECTIVE", x0=18.0, font_name="Helvetica-Bold", font_size=14.0),
        _make_block(4, 168.0, "Seeking software role", x0=18.0, font_size=11.0),
        _make_block(5, 216.0, "Education Qualification", x0=18.0, font_name="Helvetica-Bold", font_size=14.0),
        _make_block(6, 252.0, "B.E. Computer Science", x0=18.0, font_size=11.0),
        _make_block(7, 302.0, "TECHNICAL SKILLS", x0=18.0, font_name="Helvetica-Bold", font_size=14.0),
        _make_block(8, 338.0, "Python, Java, SQL", x0=18.0, font_size=11.0),
        _make_block(9, 392.0, "PROJECTS", x0=18.0, font_name="Helvetica-Bold", font_size=14.0),
        _make_block(10, 428.0, "Resume parser", x0=18.0, font_size=11.0),
        _make_block(11, 482.0, "INTERNSHIPS", x0=18.0, font_name="Helvetica-Bold", font_size=14.0),
        _make_block(12, 518.0, "Software intern", x0=18.0, font_size=11.0),
        _make_block(13, 572.0, "ACHIEVEMENTS", x0=18.0, font_name="Helvetica-Bold", font_size=14.0),
        _make_block(14, 608.0, "Dean list", x0=18.0, font_size=11.0),
    ]
    return _make_document(blocks, width=612.0, height=792.0)


def test_adaptive_metrics_computation_uses_document_geometry() -> None:
    """Verify adaptive metrics are computed from document geometry."""
    blocks = [
        _make_block(0, 50.0, "Title"),
        _make_block(1, 70.0, "Body text"),
        _make_block(2, 90.0, "More body"),
        _make_block(3, 110.0, "Conclusion"),
    ]
    document = _make_document(blocks)
    metrics = compute_adaptive_metrics(document)

    assert metrics.median_line_height == 14.0
    assert metrics.median_vertical_gap > 0.0
    assert metrics.median_block_width == 130.0
    assert metrics.median_font_size == 11.0
    assert metrics.page_width == 600.0
    assert metrics.page_height == 800.0


def test_adaptive_metrics_thresholds_scale_with_document() -> None:
    """Verify adaptive thresholds scale with document geometry."""
    blocks = [
        _make_block(0, 50.0, "Title"),
        _make_block(1, 70.0, "Body"),
    ]
    document = _make_document(blocks, width=300.0, height=400.0)
    metrics = compute_adaptive_metrics(document)

    spacing_threshold = metrics.spacing_threshold(1.0)
    alignment_threshold = metrics.alignment_threshold(1.0)

    assert spacing_threshold > 0.0
    assert alignment_threshold > 0.0
    assert spacing_threshold <= 50.0
    assert alignment_threshold <= 20.0


def test_region_formation_uses_adaptive_metrics() -> None:
    """Verify region formation uses adaptive metrics for grouping."""
    blocks = [
        _make_block(0, 50.0, "EXPERIENCE", font_size=16.0),
        _make_block(1, 70.0, "Company A (2020-2021)"),
        _make_block(2, 88.0, "Developed features"),
        _make_block(3, 200.0, "EDUCATION", font_size=16.0),
        _make_block(4, 220.0, "University Name"),
    ]
    document = _make_document(blocks)

    ordered = build_reading_graph(document)
    grouped = form_regions(ordered)

    assert len(grouped.regions) >= 1
    assert len(grouped.unknown_regions) >= 0
    metrics_in_metadata = grouped.metadata.get("regions", {}).get("adaptive_metrics", {})
    assert metrics_in_metadata.get("median_vertical_gap") is not None


def test_orphan_block_detection_with_adaptive_thresholds() -> None:
    """Verify orphan blocks are detected using adaptive metrics."""
    blocks = [
        _make_block(0, 50.0, "Title"),
        _make_block(1, 70.0, "Content line 1"),
        _make_block(2, 88.0, "Content line 2"),
        _make_block(3, 300.0, "floating text"),
    ]
    document = _make_document(blocks)

    ordered = build_reading_graph(document)
    grouped = form_regions(ordered)

    assert len(grouped.unknown_regions) > 0
    unknown_reasons = [u.reason for u in grouped.unknown_regions]
    assert any("isolated" in reason or "weak" in reason for reason in unknown_reasons)


def test_indentation_continuity_affects_grouping() -> None:
    """Verify blocks with consistent indentation and spacing are grouped together."""
    blocks = [
        _make_block(0, 50.0, "Title", x0=20.0),
        _make_block(1, 67.0, "First indent", x0=40.0),
        _make_block(2, 82.0, "Second indent", x0=40.0),
        _make_block(3, 97.0, "Third indent", x0=40.0),
    ]
    document = _make_document(blocks)

    ordered = build_reading_graph(document)
    grouped = form_regions(ordered)

    regions_with_multiple_blocks = [r for r in grouped.regions if len(r.block_ids) > 1]
    assert len(regions_with_multiple_blocks) > 0


def test_visualization_includes_grouping_confidence() -> None:
    """Verify visualization payload includes confidence information."""
    blocks = [
        _make_block(0, 50.0, "Title"),
        _make_block(1, 70.0, "Content"),
    ]
    document = _make_document(blocks)

    ordered = build_reading_graph(document)
    grouped = form_regions(ordered)
    metrics = compute_adaptive_metrics(ordered)

    viz = build_grouping_visualization(grouped, metrics, grouped.regions, grouped.unknown_regions)

    assert viz["metadata"]["total_regions"] == len(grouped.regions)
    assert viz["metadata"]["total_unknowns"] == len(grouped.unknown_regions)
    assert "adaptive_metrics" in viz["metadata"]
    assert len(viz["pages"]) > 0
    page_viz = viz["pages"][0]
    assert "regions" in page_viz
    assert "unknowns" in page_viz
    assert "blocks" in page_viz
    assert "indentation_patterns" in page_viz
    assert "gaps_analysis" in page_viz


def test_visualization_regions_have_confidence_colors() -> None:
    """Verify visualization assigns colors based on region confidence."""
    blocks = [
        _make_block(0, 50.0, "Title"),
        _make_block(1, 70.0, "Content 1"),
        _make_block(2, 88.0, "Content 2"),
    ]
    document = _make_document(blocks)

    ordered = build_reading_graph(document)
    grouped = form_regions(ordered)
    metrics = compute_adaptive_metrics(ordered)

    viz = build_grouping_visualization(grouped, metrics, grouped.regions, grouped.unknown_regions)
    page_viz = viz["pages"][0]

    for region_overlay in page_viz["regions"]:
        assert "color" in region_overlay
        assert "confidence" in region_overlay
        assert region_overlay["confidence"] >= 0.0 and region_overlay["confidence"] <= 1.0


def test_orphan_analysis_categorizes_by_reason_and_size() -> None:
    """Verify orphan analysis categorizes orphans by reason and size."""
    blocks = [
        _make_block(0, 50.0, "Title"),
        _make_block(1, 70.0, "Content"),
        _make_block(2, 300.0, "isolated text"),
    ]
    document = _make_document(blocks)

    ordered = build_reading_graph(document)
    grouped = form_regions(ordered)

    orphan_analysis = build_orphan_analysis(grouped.unknown_regions, grouped)

    assert orphan_analysis["total_orphans"] == len(grouped.unknown_regions)
    assert "by_reason" in orphan_analysis
    assert "by_page" in orphan_analysis
    assert "by_size" in orphan_analysis
    assert sum(orphan_analysis["by_size"].values()) == orphan_analysis["total_orphans"]


def test_indentation_patterns_identified_on_page() -> None:
    """Verify indentation patterns are correctly identified."""
    blocks = [
        _make_block(0, 50.0, "Main text", x0=20.0),
        _make_block(1, 68.0, "Indented 1", x0=40.0),
        _make_block(2, 86.0, "Indented 2", x0=40.0),
        _make_block(3, 104.0, "Main text 2", x0=20.0),
    ]
    document = _make_document(blocks)

    ordered = build_reading_graph(document)
    grouped = form_regions(ordered)
    metrics = compute_adaptive_metrics(ordered)

    viz = build_grouping_visualization(grouped, metrics, grouped.regions, grouped.unknown_regions)
    page_viz = viz["pages"][0]
    indentation_patterns = page_viz["indentation_patterns"]

    assert indentation_patterns["pattern_count"] > 0
    assert len(indentation_patterns["patterns"]) > 0
    for pattern in indentation_patterns["patterns"]:
        assert "indent_x0" in pattern
        assert "count" in pattern
        assert "block_ids" in pattern


def test_vertical_gaps_categorized_as_tight_normal_loose_or_break() -> None:
    """Verify vertical gaps are correctly categorized."""
    blocks = [
        _make_block(0, 50.0, "Title"),
        _make_block(1, 64.0, "Next line (tight gap)"),
        _make_block(2, 100.0, "After space (large gap)"),
    ]
    document = _make_document(blocks)

    ordered = build_reading_graph(document)
    grouped = form_regions(ordered)
    metrics = compute_adaptive_metrics(ordered)

    viz = build_grouping_visualization(grouped, metrics, grouped.regions, grouped.unknown_regions)
    page_viz = viz["pages"][0]
    gaps_analysis = page_viz["gaps_analysis"]

    assert gaps_analysis["total_gaps"] > 0
    for gap_info in gaps_analysis["gaps"]:
        assert "gap" in gap_info
        assert "category" in gap_info
        assert gap_info["category"] in ("tight", "normal", "loose", "large_break")


def test_adaptive_metrics_exported_to_dict_for_debugging() -> None:
    """Verify adaptive metrics can be exported to dict."""
    blocks = [_make_block(0, 50.0, "Text")]
    document = _make_document(blocks)
    metrics = compute_adaptive_metrics(document)

    metrics_dict = metrics.to_dict()

    assert "median_line_height" in metrics_dict
    assert "median_vertical_gap" in metrics_dict
    assert "median_block_width" in metrics_dict
    assert "median_font_size" in metrics_dict
    assert "q75_font_size" in metrics_dict
    assert "q25_font_size" in metrics_dict
    assert all(isinstance(v, (int, float)) for v in metrics_dict.values())


def test_resume_like_document_forms_multiple_regions_and_sections() -> None:
    document = _make_resume_like_document()

    ordered = build_reading_graph(document)
    grouped = form_regions(ordered)
    detected = detect_headings(grouped)
    headed = grouped.model_copy(deep=True)
    headed.candidate_headings = detected.candidate_headings
    reconstructed = reconstruct_sections(headed)

    region_debug = grouped.metadata.get("regions", {})
    summary = region_debug.get("summary", {})
    all_decisions = [decision for page_debug in region_debug.get("pages", []) for cluster in page_debug.get("merge_decisions", []) for decision in ([cluster] if isinstance(cluster, dict) else [])]
    section_titles = [section.title for section in reconstructed.sections]
    section_debug = reconstructed.page_debug[0]

    assert len(grouped.regions) >= 7
    assert summary.get("largest_region_size", 0) < len(document.pages[0].blocks)
    assert any(decision.get("decision") == "break" for decision in all_decisions)
    assert section_titles == ["Personal Details", "Career Objective", "Education Qualification", "Skills", "Projects", "Internship", "Achievements"]
    assert section_debug["section_count"] >= 7
    assert len(section_debug.get("top_level_sections", [])) >= 7
    assert section_debug["ownership_validation_issues"] == []

    heading_region_ids = {heading.region_id for heading in detected.candidate_headings if heading.region_id is not None}
    assert len(heading_region_ids) >= 7
