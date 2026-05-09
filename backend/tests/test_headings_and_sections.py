from pathlib import Path

from backend.core.grouping import form_regions
from backend.core.headings import detect_headings, normalize_heading_text
from backend.core.reading_graph import build_reading_graph
from backend.core.sections import reconstruct_sections
from backend.models import Block, BoundingBox, Document, Line, Page, Region, Span, UnknownRegion


def _make_block(
    block_index: int,
    x0: float,
    y0: float,
    text: str,
    *,
    font_name: str = "Helvetica",
    font_size: float = 11.0,
) -> Block:
    bbox = BoundingBox(x0=x0, y0=y0, x1=x0 + 130.0, y1=y0 + 24.0)
    span = Span(text=text, bbox=bbox, raw_bbox=bbox, sequence_index=0, font_name=font_name, font_size=font_size)
    line = Line(line_index=0, text=text, bbox=bbox, raw_bbox=bbox, spans=[span])
    return Block(block_index=block_index, text=text, bbox=bbox, raw_bbox=bbox, lines=[line])


def _make_document(blocks: list[Block]) -> Document:
    page = Page(
        page_index=0,
        width=240.0,
        height=420.0,
        raw_bbox=BoundingBox(x0=0.0, y0=0.0, x1=240.0, y1=420.0),
        blocks=blocks,
    )
    return Document(source_path=Path("resume.pdf"), pages=[page])


def _make_region(region_index: int, page_index: int, block: Block) -> Region:
    return Region(
        region_id=f"region_{region_index}",
        page_index=page_index,
        bbox=block.bbox.model_copy(deep=True),
        raw_bbox=block.raw_bbox.model_copy(deep=True) if block.raw_bbox else block.bbox.model_copy(deep=True),
        block_ids=[block.block_id],
        confidence=0.9,
    )


def _make_unknown_region(unknown_index: int, page_index: int, block: Block) -> UnknownRegion:
    return UnknownRegion(
        unknown_region_id=f"unknown_{unknown_index}",
        page_index=page_index,
        bbox=block.bbox.model_copy(deep=True),
        raw_bbox=block.raw_bbox.model_copy(deep=True) if block.raw_bbox else block.bbox.model_copy(deep=True),
        reason="isolated block with weak spatial continuity",
        block_ids=[block.block_id],
    )


def test_heading_normalization_strips_punctuation_and_whitespace() -> None:
    assert normalize_heading_text("  Work Experience:  ") == "work experience"


def test_exact_heading_detection_and_section_reconstruction() -> None:
    blocks = [
            _make_block(0, 20.0, 18.0, "EXPERIENCE:", font_name="Helvetica-Bold", font_size=16.0),
            _make_block(1, 150.0, 58.0, "Acme Corp engineer", font_size=11.0),
            _make_block(2, 20.0, 118.0, "Education", font_name="Helvetica-Bold", font_size=15.0),
            _make_block(3, 150.0, 158.0, "State University", font_size=11.0),
    ]
    document = _make_document(blocks)

    ordered = build_reading_graph(document)
    grouped = ordered.model_copy(deep=True)
    grouped.regions = [
        _make_region(0, 0, grouped.pages[0].blocks[0]),
        _make_region(1, 0, grouped.pages[0].blocks[1]),
        _make_region(2, 0, grouped.pages[0].blocks[2]),
        _make_region(3, 0, grouped.pages[0].blocks[3]),
    ]
    grouped.unknown_regions = []
    detected = detect_headings(grouped)

    assert [heading.text for heading in detected.candidate_headings] == ["Experience", "Education"]
    assert detected.candidate_headings[0].reason_codes[0] == "EXACT_MATCH"
    assert detected.candidate_headings[0].score >= 0.85
    assert detected.candidate_headings[0].region_id == "region_0"

    headed = grouped.model_copy(deep=True)
    headed.candidate_headings = detected.candidate_headings
    reconstructed = reconstruct_sections(headed)

    assert [section.title for section in reconstructed.sections] == ["Experience", "Education"]
    assert reconstructed.sections[0].region_ids
    assert reconstructed.sections[1].region_ids
    assert reconstructed.sections[0].confidence >= 0.8


def test_heuristic_heading_uses_font_and_spacing_cues() -> None:
    document = _make_document(
        [
            _make_block(0, 20.0, 18.0, "Highlights", font_name="Helvetica-Bold", font_size=16.0),
            _make_block(1, 150.0, 58.0, "short supporting text", font_size=11.0),
        ]
    )

    ordered = build_reading_graph(document)
    grouped = form_regions(ordered)
    detected = detect_headings(grouped)

    assert len(detected.candidate_headings) == 1
    assert detected.candidate_headings[0].text == "Highlights"
    assert "FONT_CUE" in detected.candidate_headings[0].reason_codes
    assert "STRUCTURAL_ISOLATION" in detected.candidate_headings[0].reason_codes
    assert detected.candidate_headings[0].score >= 0.75


def test_unknown_regions_remain_visible_when_no_heading_matches() -> None:
    blocks = [
            _make_block(0, 20.0, 18.0, "misc note one", font_size=10.0),
            _make_block(1, 170.0, 58.0, "misc note two", font_size=10.0),
            _make_block(2, 20.0, 118.0, "another fragment", font_size=10.0),
    ]
    document = _make_document(blocks)

    ordered = build_reading_graph(document)
    grouped = ordered.model_copy(deep=True)
    grouped.regions = [_make_region(0, 0, grouped.pages[0].blocks[0])]
    grouped.unknown_regions = [
        _make_unknown_region(0, 0, grouped.pages[0].blocks[1]),
        _make_unknown_region(1, 0, grouped.pages[0].blocks[2]),
    ]
    detected = detect_headings(grouped)

    assert detected.candidate_headings == []
    assert grouped.unknown_regions

    headed = grouped.model_copy(deep=True)
    headed.candidate_headings = detected.candidate_headings
    reconstructed = reconstruct_sections(headed)

    assert reconstructed.sections[0].title == "Unclassified"
    assert reconstructed.sections[0].unknown_region_ids
    assert "UNCLASSIFIED_LOW_CONFIDENCE" in reconstructed.sections[0].reason_codes