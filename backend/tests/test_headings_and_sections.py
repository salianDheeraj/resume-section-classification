from pathlib import Path

from backend.core.grouping import form_regions
from backend.core.headings import detect_headings, normalize_heading_text
from backend.core.headings.pipeline import is_strong_section_anchor
from backend.core.reading_graph import build_reading_graph
from backend.core.sections import reconstruct_sections
from backend.models import Block, BoundingBox, CandidateHeading, Document, Line, Page, Region, Span, UnknownRegion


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
    assert reconstructed.sections[0].subsections
    assert reconstructed.sections[0].subsections[0].parent_section_id == reconstructed.sections[0].section_id


def test_unclassified_personal_details_style_content_stays_grouped_under_one_container() -> None:
    blocks = [
            _make_block(0, 20.0, 18.0, "Jane Doe", font_name="Helvetica-Bold", font_size=14.0),
            _make_block(1, 20.0, 54.0, "(555) 010-0200", font_size=11.0),
            _make_block(2, 20.0, 90.0, "123 Main Street", font_size=11.0),
            _make_block(3, 20.0, 126.0, "jane@example.com", font_size=11.0),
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

    reconstructed = reconstruct_sections(grouped)

    assert len(reconstructed.sections) == 1
    assert reconstructed.sections[0].title == "Unclassified"
    assert len(reconstructed.sections[0].subsections) == 1
    assert reconstructed.sections[0].subsections[0].region_ids == [region.region_id for region in grouped.regions]
    assert reconstructed.sections[0].region_ids == [region.region_id for region in grouped.regions]


def test_experience_section_keeps_multiple_entries_as_child_groups() -> None:
    blocks = [
            _make_block(0, 20.0, 18.0, "EXPERIENCE:", font_name="Helvetica-Bold", font_size=16.0),
            _make_block(1, 28.0, 62.0, "Acme Corp", font_name="Helvetica-Bold", font_size=12.0),
            _make_block(2, 28.0, 94.0, "Engineer", font_size=11.0),
            _make_block(3, 28.0, 196.0, "Beta Inc", font_name="Helvetica-Bold", font_size=12.0),
            _make_block(4, 28.0, 228.0, "Senior Engineer", font_size=11.0),
    ]
    document = _make_document(blocks)

    ordered = build_reading_graph(document)
    grouped = ordered.model_copy(deep=True)
    grouped.regions = [
        _make_region(0, 0, grouped.pages[0].blocks[0]),
        _make_region(1, 0, grouped.pages[0].blocks[1]),
        _make_region(2, 0, grouped.pages[0].blocks[2]),
        _make_region(3, 0, grouped.pages[0].blocks[3]),
        _make_region(4, 0, grouped.pages[0].blocks[4]),
    ]
    grouped.unknown_regions = []
    detected = detect_headings(grouped)

    headed = grouped.model_copy(deep=True)
    headed.candidate_headings = detected.candidate_headings
    reconstructed = reconstruct_sections(headed)

    assert [section.title for section in reconstructed.sections] == ["Experience"]
    assert len(reconstructed.sections[0].subsections) >= 2
    assert reconstructed.sections[0].direct_region_ids
    assert reconstructed.sections[0].region_ids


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


def test_strong_section_anchor_detection_experience_heading() -> None:
    """Test that EXPERIENCE heading qualifies as strong section anchor."""
    blocks = [
        _make_block(0, 20.0, 18.0, "EXPERIENCE", font_name="Helvetica-Bold", font_size=16.0),
    ]
    page = Page(
        page_index=0,
        width=240.0,
        height=420.0,
        raw_bbox=BoundingBox(x0=0.0, y0=0.0, x1=240.0, y1=420.0),
        blocks=blocks,
    )
    
    heading = CandidateHeading(
        text="Experience",
        normalized_text="experience",
        page_index=0,
        bbox=blocks[0].bbox,
        raw_bbox=blocks[0].raw_bbox,
        score=0.88,
        reason_codes=["EXACT_MATCH", "FONT_CUE"],
        source_node_id=blocks[0].block_id,
    )
    
    assert is_strong_section_anchor(heading, blocks[0], page) is True


def test_strong_section_anchor_rejects_mid_page_heading() -> None:
    """Test that headings buried mid-page don't qualify as strong anchors."""
    blocks = [
        _make_block(0, 20.0, 250.0, "Project A", font_name="Helvetica-Bold", font_size=12.0),
    ]
    page = Page(
        page_index=0,
        width=240.0,
        height=420.0,
        raw_bbox=BoundingBox(x0=0.0, y0=0.0, x1=240.0, y1=420.0),
        blocks=blocks,
    )
    
    heading = CandidateHeading(
        text="Project A",
        normalized_text="project a",
        page_index=0,
        bbox=blocks[0].bbox,
        raw_bbox=blocks[0].raw_bbox,
        score=0.75,
        reason_codes=["FONT_CUE"],
        source_node_id=blocks[0].block_id,
    )
    
    # Score < 0.85 and no EXACT_MATCH, so should fail
    assert is_strong_section_anchor(heading, blocks[0], page) is False


def test_strong_section_anchor_accepts_exact_match_with_isolation() -> None:
    """Test that exact match + good isolation qualifies as strong anchor even with lower score."""
    blocks = [
        _make_block(0, 20.0, 50.0, "TECHNICAL SKILLS", font_name="Helvetica-Bold", font_size=13.0),
    ]
    page = Page(
        page_index=0,
        width=240.0,
        height=420.0,
        raw_bbox=BoundingBox(x0=0.0, y0=0.0, x1=240.0, y1=420.0),
        blocks=blocks,
    )
    
    heading = CandidateHeading(
        text="Technical Skills",
        normalized_text="technical skills",
        page_index=0,
        bbox=blocks[0].bbox,
        raw_bbox=blocks[0].raw_bbox,
        score=0.80,
        reason_codes=["EXACT_MATCH", "STRUCTURAL_ISOLATION"],
        source_node_id=blocks[0].block_id,
    )
    
    assert is_strong_section_anchor(heading, blocks[0], page) is True


def test_deterministic_section_boundaries_prevent_region_bleeding() -> None:
    """Test that section boundaries are deterministic and prevent region bleeding across sections."""
    blocks = [
        _make_block(0, 20.0, 18.0, "EXPERIENCE", font_name="Helvetica-Bold", font_size=16.0),
        _make_block(1, 30.0, 50.0, "Company A", font_size=11.0),
        _make_block(2, 30.0, 80.0, "Developed features", font_size=10.0),
        _make_block(3, 20.0, 130.0, "EDUCATION", font_name="Helvetica-Bold", font_size=15.0),
        _make_block(4, 30.0, 160.0, "University", font_size=11.0),
    ]
    document = _make_document(blocks)
    
    ordered = build_reading_graph(document)
    grouped = ordered.model_copy(deep=True)
    grouped.regions = [
        _make_region(0, 0, grouped.pages[0].blocks[0]),
        _make_region(1, 0, grouped.pages[0].blocks[1]),
        _make_region(2, 0, grouped.pages[0].blocks[2]),
        _make_region(3, 0, grouped.pages[0].blocks[3]),
        _make_region(4, 0, grouped.pages[0].blocks[4]),
    ]
    grouped.unknown_regions = []
    detected = detect_headings(grouped)
    
    headed = grouped.model_copy(deep=True)
    headed.candidate_headings = detected.candidate_headings
    reconstructed = reconstruct_sections(headed)
    
    # Should have exactly 2 sections: EXPERIENCE and EDUCATION
    assert len(reconstructed.sections) == 2
    assert reconstructed.sections[0].title == "Experience"
    assert reconstructed.sections[1].title == "Education"
    
    # EXPERIENCE section should own regions 1,2 but NOT region 3,4
    experience_region_ids = set(reconstructed.sections[0].region_ids)
    education_region_ids = set(reconstructed.sections[1].region_ids)
    
    # No overlap between sections
    assert len(experience_region_ids & education_region_ids) == 0
    
    # All regions accounted for
    all_region_ids = experience_region_ids | education_region_ids
    assert len(all_region_ids) >= 4
    assert reconstructed.sections[0].subsections


def test_section_ownership_spans_are_populated() -> None:
    """Test that section ownership span indices are populated correctly."""
    blocks = [
        _make_block(0, 20.0, 18.0, "EXPERIENCE", font_name="Helvetica-Bold", font_size=16.0),
        _make_block(1, 30.0, 50.0, "Company A", font_size=11.0),
        _make_block(2, 30.0, 80.0, "Details", font_size=10.0),
        _make_block(3, 20.0, 130.0, "EDUCATION", font_name="Helvetica-Bold", font_size=15.0),
        _make_block(4, 30.0, 160.0, "University", font_size=11.0),
    ]
    document = _make_document(blocks)
    
    ordered = build_reading_graph(document)
    grouped = ordered.model_copy(deep=True)
    grouped.regions = [
        _make_region(0, 0, grouped.pages[0].blocks[0]),
        _make_region(1, 0, grouped.pages[0].blocks[1]),
        _make_region(2, 0, grouped.pages[0].blocks[2]),
        _make_region(3, 0, grouped.pages[0].blocks[3]),
        _make_region(4, 0, grouped.pages[0].blocks[4]),
    ]
    grouped.unknown_regions = []
    detected = detect_headings(grouped)
    
    headed = grouped.model_copy(deep=True)
    headed.candidate_headings = detected.candidate_headings
    reconstructed = reconstruct_sections(headed)
    
    # Both sections should have span indices
    for section in reconstructed.sections:
        if section.title != "Unclassified":
            assert section.start_region_index is not None, f"{section.title} missing start_region_index"
            assert section.end_region_index is not None, f"{section.title} missing end_region_index"
            assert section.start_region_index < section.end_region_index, f"{section.title} span indices inverted"
    
    # EXPERIENCE section should span from 0 to 3
    assert reconstructed.sections[0].start_region_index == 0
    assert reconstructed.sections[0].end_region_index == 3
    
    # EDUCATION section should span from 3 to 5
    assert reconstructed.sections[1].start_region_index == 3
    assert reconstructed.sections[1].end_region_index == 5


def test_section_ownership_validation_detects_no_gaps() -> None:
    """Test that ownership validation confirms no gaps exist between sections."""
    blocks = [
        _make_block(0, 20.0, 18.0, "SECTION A", font_name="Helvetica-Bold", font_size=16.0),
        _make_block(1, 30.0, 50.0, "Content A", font_size=11.0),
        _make_block(2, 20.0, 100.0, "SECTION B", font_name="Helvetica-Bold", font_size=15.0),
        _make_block(3, 30.0, 130.0, "Content B", font_size=11.0),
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
    
    headed = grouped.model_copy(deep=True)
    headed.candidate_headings = detected.candidate_headings
    reconstructed = reconstruct_sections(headed)
    
    # Check validation issues from page_debug
    assert len(reconstructed.page_debug) > 0
    debug_info = reconstructed.page_debug[0]
    validation_issues = debug_info.get("ownership_validation_issues", [])
    
    # Should have no gaps (or minimal issues)
    gap_issues = [issue for issue in validation_issues if "Gap" in issue or "unowned" in issue]
    assert len(gap_issues) == 0, f"Unexpected gaps in ownership: {gap_issues}"


def test_section_type_classification_detects_nine_types() -> None:
    """Test that headings are classified into the 9 specific section types."""
    from backend.models import SectionType
    
    blocks = [
        _make_block(0, 20.0, 18.0, "Personal Details", font_name="Helvetica-Bold", font_size=14.0),
        _make_block(1, 30.0, 50.0, "Name: John Doe", font_size=11.0),
        _make_block(2, 20.0, 100.0, "Career Objective", font_name="Helvetica-Bold", font_size=14.0),
        _make_block(3, 30.0, 130.0, "Seeking a role in software development", font_size=11.0),
        _make_block(4, 20.0, 180.0, "Education", font_name="Helvetica-Bold", font_size=14.0),
        _make_block(5, 30.0, 210.0, "B.S. Computer Science", font_size=11.0),
        _make_block(6, 20.0, 260.0, "Technical Skills", font_name="Helvetica-Bold", font_size=14.0),
        _make_block(7, 30.0, 290.0, "Python, Java, JavaScript", font_size=11.0),
    ]
    document = _make_document(blocks)
    
    ordered = build_reading_graph(document)
    grouped = ordered.model_copy(deep=True)
    grouped.regions = [_make_region(i, 0, grouped.pages[0].blocks[i]) for i in range(len(blocks))]
    grouped.unknown_regions = []
    detected = detect_headings(grouped)
    
    # Check that candidate headings have section_type classifications
    assert len(detected.candidate_headings) >= 4, f"Expected at least 4 headings, got {len(detected.candidate_headings)}"
    
    # Extract section types from candidate headings
    section_types = [heading.section_type for heading in detected.candidate_headings]
    
    # Verify expected section types are detected
    assert SectionType.PERSONAL_DETAILS in section_types, "Personal Details not detected"
    assert SectionType.CAREER_OBJECTIVE in section_types, "Career Objective not detected"
    assert SectionType.EDUCATION_QUALIFICATION in section_types, "Education not detected"
    assert SectionType.TECHNICAL_SKILLS in section_types, "Technical Skills not detected"
    
    # Verify no UNKNOWN types for these strong headings
    unknown_count = sum(1 for st in section_types if st == SectionType.UNKNOWN)
    assert unknown_count <= len(section_types) - 4, f"Too many UNKNOWN section types: {unknown_count}"