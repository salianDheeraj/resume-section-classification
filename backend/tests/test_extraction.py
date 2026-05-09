from pathlib import Path

import fitz
import pytest

from backend.core.extraction import PdfExtractionPipeline, RotationRejectedError, extract_pdf_document, normalize_bbox
from backend.storage import ArtifactStore, StorageLayout


def _create_sample_pdf(path: Path, *, rotation: int = 0) -> Path:
    document = fitz.open()
    page = document.new_page(width=200, height=300)
    page.insert_text((20, 40), "Hello World", fontsize=12)
    if rotation:
        page.set_rotation(rotation)
    document.save(path)
    document.close()
    return path


def test_extraction_preserves_raw_and_normalized_geometry(tmp_path: Path) -> None:
    pdf_path = _create_sample_pdf(tmp_path / "sample.pdf")
    store = ArtifactStore(StorageLayout(root=tmp_path / "artifacts"))
    pipeline = PdfExtractionPipeline(store=store, render_page_images_enabled=True, image_scale=1.0)

    result = pipeline.extract(pdf_path)

    raw_page = result.raw_document.pages[0]
    normalized_page = result.normalized_document.pages[0]
    raw_block = raw_page.blocks[0]
    raw_line = raw_block.lines[0]
    raw_span = raw_line.spans[0]

    assert result.raw_document.page_count == 1
    assert raw_block.raw_bbox == raw_block.bbox
    assert raw_line.raw_bbox == raw_line.bbox
    assert raw_span.raw_bbox == raw_span.bbox
    assert normalized_page.normalized_bbox.x0 == 0.0
    assert normalized_page.normalized_bbox.x1 == 1.0
    assert normalized_page.blocks[0].normalized_bbox is not None
    assert result.artifacts.stage1_raw_json is not None and result.artifacts.stage1_raw_json.name.startswith(result.raw_document.document_id)
    assert result.artifacts.stage2_normalized_json is not None and result.artifacts.stage2_normalized_json.name.startswith(result.normalized_document.document_id)
    assert result.artifacts.stage1_raw_json.exists()
    assert result.artifacts.stage2_normalized_json.exists()
    assert result.artifacts.trace_json is not None and result.artifacts.trace_json.exists()
    assert result.artifacts.page_images
    assert result.artifacts.page_images[0].exists()
    assert raw_line.text == "Hello World"
    assert raw_span.font_name is not None
    assert result.raw_document.fingerprint is not None


def test_rotation_is_rejected(tmp_path: Path) -> None:
    pdf_path = _create_sample_pdf(tmp_path / "rotated.pdf", rotation=90)

    with pytest.raises(RotationRejectedError):
        extract_pdf_document(pdf_path)


def test_normalize_bbox_clamps_to_page_bounds() -> None:
    normalized = normalize_bbox(
        bbox=fitz.Rect(-10, -5, 250, 320),
        page_width=200,
        page_height=300,
    )
    assert normalized.x0 == -0.05
    assert normalized.y0 == -0.016666666666666666
    assert normalized.x1 == 1.25
    assert normalized.y1 == 1.0666666666666667
