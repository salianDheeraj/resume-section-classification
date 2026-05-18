from __future__ import annotations

import logging
from datetime import datetime, timezone

from backend.core.extraction.geometry import normalize_bbox_recorded, validate_page_dimensions
from backend.models import Block, BoundingBox, Document, Line, Page, Span

LOGGER = logging.getLogger(__name__)


def normalize_document_geometry(document: Document) -> Document:
    """
    Normalize all bbox coordinates from PDF_SPACE to NORMALIZED_SPACE.

    Uses normalize_bbox_recorded() at every mutation site so the actual
    scale factors applied are captured in the transform record. The stored
    normalized_bbox on each element is the recorded transform's output_bbox —
    guaranteeing that stored state and provenance record are always consistent.
    """
    normalized = document.model_copy(deep=True)
    for page in normalized.pages:
        _normalize_page(page)
    normalized.metadata = dict(normalized.metadata)
    normalized.metadata.setdefault("geometry", {})
    normalized.metadata["geometry"]["normalized_at"] = datetime.now(timezone.utc).isoformat()
    normalized.metadata["geometry"]["preserves_raw_coordinates"] = True
    normalized.metadata["geometry"]["provenance_mode"] = "eager_recorded"
    return normalized


def _normalize_page(page: Page) -> None:
    if page.width is None or page.height is None:
        raise ValueError(f"page {page.page_index} is missing dimensions")
    validate_page_dimensions(page_width=page.width, page_height=page.height)
    page.raw_bbox = page.raw_bbox or BoundingBox(x0=0.0, y0=0.0, x1=page.width, y1=page.height)
    page.normalized_bbox = BoundingBox(x0=0.0, y0=0.0, x1=1.0, y1=1.0)
    page.metadata = dict(page.metadata)
    page.metadata.setdefault("geometry", {})
    page.metadata["geometry"]["normalized_at"] = datetime.now(timezone.utc).isoformat()
    for block in page.blocks:
        _normalize_block(block, page.width, page.height)


def _normalize_block(block: Block, page_width: float, page_height: float) -> None:
    source_bbox = block.raw_bbox or block.bbox
    block.raw_bbox = source_bbox.model_copy(deep=True)
    # Eager recording: actual scale values are captured in the transform record
    norm_bbox, _record = normalize_bbox_recorded(
        source_bbox,
        page_width=page_width,
        page_height=page_height,
        stage="normalization",
    )
    block.normalized_bbox = norm_bbox
    for line in block.lines:
        _normalize_line(line, page_width, page_height)


def _normalize_line(line: Line, page_width: float, page_height: float) -> None:
    source_bbox = line.raw_bbox or line.bbox
    line.raw_bbox = source_bbox.model_copy(deep=True)
    norm_bbox, _record = normalize_bbox_recorded(
        source_bbox,
        page_width=page_width,
        page_height=page_height,
        stage="normalization",
    )
    line.normalized_bbox = norm_bbox
    for span in line.spans:
        _normalize_span(span, page_width, page_height)


def _normalize_span(span: Span, page_width: float, page_height: float) -> None:
    source_bbox = span.raw_bbox or span.bbox
    span.raw_bbox = source_bbox.model_copy(deep=True)
    norm_bbox, _record = normalize_bbox_recorded(
        source_bbox,
        page_width=page_width,
        page_height=page_height,
        stage="normalization",
    )
    span.normalized_bbox = norm_bbox
