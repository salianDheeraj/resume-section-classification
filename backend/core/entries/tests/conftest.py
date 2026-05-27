"""
Fixtures for entry assembly tests.
"""

from __future__ import annotations

import pytest

from backend.models.entities import BoundingBox, Block, Line, Span


@pytest.fixture
def sample_spans() -> list[Span]:
    """Create sample spans for testing."""
    return [
        Span(
            text="Senior Software Engineer",
            bbox=BoundingBox(x0=50, y0=100, x1=250, y1=120),
            font_size=14,
        ),
        Span(
            text="Google",
            bbox=BoundingBox(x0=50, y0=125, x1=150, y1=140),
            font_size=11,
        ),
        Span(
            text="2020 - 2023",
            bbox=BoundingBox(x0=50, y0=145, x1=200, y1=155),
            font_size=10,
        ),
        Span(
            text="• Led team of 5 engineers",
            bbox=BoundingBox(x0=60, y0=160, x1=350, y1=175),
            font_size=10,
        ),
    ]


@pytest.fixture
def sample_blocks(sample_spans) -> list[Block]:
    """Create sample blocks for testing."""
    blocks = []
    
    # Block 1: Title (Senior Software Engineer)
    line1 = Line(
        line_index=0,
        text="Senior Software Engineer",
        bbox=BoundingBox(x0=50, y0=100, x1=250, y1=120),
        spans=[sample_spans[0]],
    )
    block1 = Block(
        block_index=0,
        text="Senior Software Engineer",
        bbox=BoundingBox(x0=50, y0=100, x1=250, y1=120),
        lines=[line1],
    )
    blocks.append(block1)
    
    # Block 2: Organization (Google)
    line2 = Line(
        line_index=1,
        text="Google",
        bbox=BoundingBox(x0=50, y0=125, x1=150, y1=140),
        spans=[sample_spans[1]],
    )
    block2 = Block(
        block_index=1,
        text="Google",
        bbox=BoundingBox(x0=50, y0=125, x1=150, y1=140),
        lines=[line2],
    )
    blocks.append(block2)
    
    # Block 3: Date range (2020 - 2023)
    line3 = Line(
        line_index=2,
        text="2020 - 2023",
        bbox=BoundingBox(x0=50, y0=145, x1=200, y1=155),
        spans=[sample_spans[2]],
    )
    block3 = Block(
        block_index=2,
        text="2020 - 2023",
        bbox=BoundingBox(x0=50, y0=145, x1=200, y1=155),
        lines=[line3],
    )
    blocks.append(block3)
    
    # Block 4: Bullet (achievement)
    line4 = Line(
        line_index=3,
        text="• Led team of 5 engineers",
        bbox=BoundingBox(x0=60, y0=160, x1=350, y1=175),
        spans=[sample_spans[3]],
    )
    block4 = Block(
        block_index=3,
        text="• Led team of 5 engineers",
        bbox=BoundingBox(x0=60, y0=160, x1=350, y1=175),
        lines=[line4],
    )
    blocks.append(block4)
    
    return blocks


@pytest.fixture
def section_blocks() -> list[Block]:
    """Create blocks with section heading."""
    # Create section heading span
    section_span = Span(
        text="EXPERIENCE",
        bbox=BoundingBox(x0=40, y0=50, x1=200, y1=70),
        font_size=16,
        font_name="Helvetica-Bold",
    )
    
    section_line = Line(
        line_index=0,
        text="EXPERIENCE",
        bbox=BoundingBox(x0=40, y0=50, x1=200, y1=70),
        spans=[section_span],
    )
    
    block0 = Block(
        block_index=0,
        text="EXPERIENCE",
        bbox=BoundingBox(x0=40, y0=50, x1=200, y1=70),
        lines=[section_line],
    )
    
    return [block0]
