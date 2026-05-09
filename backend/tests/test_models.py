from pathlib import Path

from backend.models import BoundingBox, Document, Page, ParseTrace, Section


def test_document_defaults_and_nesting() -> None:
    document = Document(
        source_path=Path("sample.pdf"),
        pages=[Page(page_index=0, width=612.0, height=792.0)],
        sections=[Section(title="Experience", start_page=0, end_page=0)],
        traces=[ParseTrace(document_id="doc_1", stage="parse", event="created")],
    )

    assert document.page_count == 1
    assert document.parser_version == "0.1.0"
    assert document.pages[0].page_index == 0
    assert document.sections[0].title == "Experience"
    assert document.traces[0].event == "created"


def test_bounding_box_dimensions() -> None:
    bbox = BoundingBox(x0=10.0, y0=20.0, x1=35.0, y1=50.0)
    assert bbox.width == 25.0
    assert bbox.height == 30.0
