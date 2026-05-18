"""
Test aggressive section boundary detection.
Validates that weaker headings still reset ownership appropriately.
"""

import pytest
from backend.core.ownership.reset_strategy import is_aggressive_section_boundary
from backend.models import Block, Page, BoundingBox, CandidateHeading, Line, Span


def _make_block(
    block_index: int,
    x0: float,
    y0: float,
    text: str,
) -> Block:
    """Helper to create test blocks."""
    bbox = BoundingBox(x0=x0, y0=y0, x1=x0 + 100.0, y1=y0 + 15.0)
    span = Span(
        text=text,
        bbox=bbox,
        raw_bbox=bbox,
        sequence_index=0,
        font_name="Helvetica",
        font_size=12.0,
    )
    line = Line(line_index=0, text=text, bbox=bbox, raw_bbox=bbox, spans=[span])
    return Block(
        block_index=block_index,
        text=text,
        bbox=bbox,
        raw_bbox=bbox,
        lines=[line],
    )


def test_aggressive_boundary_exact_match_with_isolation():
    """EXACT_MATCH + STRUCTURAL_ISOLATION should trigger aggressive reset."""
    heading = CandidateHeading(
        text="EDUCATION",
        page_index=0,
        bbox=BoundingBox(x0=10.0, y0=150.0, x1=110.0, y1=165.0),
        score=0.72,
        reason_codes=["EXACT_MATCH", "STRUCTURAL_ISOLATION"],
    )
    block = _make_block(10, 10.0, 150.0, "EDUCATION")
    page = Page(
        page_index=0,
        width=612,
        height=792,
        blocks=[],
    )

    result = is_aggressive_section_boundary(heading, block, page)
    assert result is True, "Should allow EXACT_MATCH + STRUCTURAL_ISOLATION"


def test_aggressive_boundary_lexical_match_mid_page():
    """LEXICAL_MATCH mid-page should trigger aggressive reset."""
    heading = CandidateHeading(
        text="PROJECTS",
        page_index=0,
        bbox=BoundingBox(x0=10.0, y0=300.0, x1=110.0, y1=315.0),
        score=0.68,
        reason_codes=["LEXICAL_MATCH"],
    )
    block = _make_block(20, 10.0, 300.0, "PROJECTS")
    page = Page(
        page_index=0,
        width=612,
        height=792,
        blocks=[],
    )

    result = is_aggressive_section_boundary(heading, block, page)
    # Should be True for LEXICAL_MATCH not at page bottom (y0=300 is ~38% down)
    assert result is True, "Should allow LEXICAL_MATCH not at page bottom"


def test_aggressive_boundary_lexical_match_bottom_page_rejected():
    """LEXICAL_MATCH at page bottom should be rejected (likely footer/noise)."""
    heading = CandidateHeading(
        text="REFERENCES",
        page_index=0,
        bbox=BoundingBox(x0=10.0, y0=760.0, x1=110.0, y1=775.0),
        score=0.68,
        reason_codes=["LEXICAL_MATCH"],
    )
    block = _make_block(50, 10.0, 760.0, "REFERENCES")  # y0=760 is ~96% of 792
    page = Page(
        page_index=0,
        width=612,
        height=792,
        blocks=[],
    )

    result = is_aggressive_section_boundary(heading, block, page)
    assert (
        result is False
    ), "Should reject LEXICAL_MATCH at page bottom (likely footer)"


def test_aggressive_boundary_moderate_score_with_font_cue():
    """Score 0.75+ with FONT_CUE + good position should trigger reset."""
    heading = CandidateHeading(
        text="SKILLS",
        page_index=0,
        bbox=BoundingBox(x0=10.0, y0=250.0, x1=110.0, y1=265.0),
        score=0.76,
        reason_codes=["FONT_CUE"],
    )
    block = _make_block(25, 10.0, 250.0, "SKILLS")  # y0=250 is ~32% down
    page = Page(
        page_index=0,
        width=612,
        height=792,
        blocks=[],
    )

    result = is_aggressive_section_boundary(heading, block, page)
    assert result is True, "Should allow score 0.75+ with FONT_CUE"


def test_aggressive_boundary_low_score_no_signals_rejected():
    """Score 0.65 without signals should be rejected."""
    heading = CandidateHeading(
        text="Some text",
        page_index=0,
        bbox=BoundingBox(x0=10.0, y0=200.0, x1=110.0, y1=215.0),
        score=0.65,
        reason_codes=[],
    )
    block = _make_block(15, 10.0, 200.0, "Some text")
    page = Page(
        page_index=0,
        width=612,
        height=792,
        blocks=[],
    )

    result = is_aggressive_section_boundary(heading, block, page)
    assert result is False, "Should reject low score without signals"


def test_aggressive_boundary_exact_match_short_line_early_page():
    """EXACT_MATCH short line at page top should trigger reset."""
    heading = CandidateHeading(
        text="WORK",  # 1 word, very short
        page_index=0,
        bbox=BoundingBox(x0=10.0, y0=50.0, x1=60.0, y1=65.0),
        score=0.72,
        reason_codes=["EXACT_MATCH", "SHORT_LINE"],
    )
    block = _make_block(5, 10.0, 50.0, "WORK")  # y0=50 is ~6% of 792
    page = Page(
        page_index=0,
        width=612,
        height=792,
        blocks=[],
    )

    result = is_aggressive_section_boundary(heading, block, page)
    assert (
        result is True
    ), "Should allow EXACT_MATCH SHORT_LINE at page top"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
