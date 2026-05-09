from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fitz

from backend.core.extraction.artifacts import ExtractionArtifactBundle, save_extraction_artifacts
from backend.core.extraction.geometry import (
    RotationRejectedError,
    bbox_from_sequence,
    bbox_union,
    reject_rotation,
    validate_bbox,
)
from backend.core.extraction.rendering import render_page_image, save_page_image
from backend.core.normalization.geometry import normalize_document_geometry
from backend.core.versioning import PARSER_VERSION, parser_fingerprint
from backend.models import Block, BoundingBox, Document, Line, Page, ParseTrace, Span
from backend.storage.artifacts import ArtifactStore

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class ExtractionResult:
    raw_document: Document
    normalized_document: Document
    artifacts: ExtractionArtifactBundle = field(default_factory=ExtractionArtifactBundle)


@dataclass(slots=True)
class PdfExtractionPipeline:
    store: ArtifactStore | None = None
    render_page_images_enabled: bool = False
    image_scale: float = 2.0

    def extract(self, source_path: Path) -> ExtractionResult:
        resolved_path = source_path.resolve()
        LOGGER.debug("starting pdf extraction path=%s", resolved_path)
        with fitz.open(resolved_path) as pdf:
            raw_document, extraction_index, traces = _extract_raw_document(pdf, resolved_path)
            normalized_document = normalize_document_geometry(raw_document)
            page_images: list[Path] = []
            if self.store is not None and self.render_page_images_enabled:
                page_images = _render_page_images(pdf, self.store, raw_document.document_id, self.image_scale)
            artifacts = ExtractionArtifactBundle(page_images=page_images)
            if self.store is not None:
                artifacts = save_extraction_artifacts(
                    self.store,
                    raw_document=raw_document,
                    normalized_document=normalized_document,
                    extraction_index=extraction_index,
                    traces=traces,
                    page_images=page_images,
                )
            return ExtractionResult(raw_document=raw_document, normalized_document=normalized_document, artifacts=artifacts)

    async def run(self, source_path: Path) -> ExtractionResult:
        import asyncio

        return await asyncio.to_thread(self.extract, source_path)


def extract_pdf_document(
    source_path: Path,
    *,
    store: ArtifactStore | None = None,
    render_page_images_enabled: bool = False,
    image_scale: float = 2.0,
) -> ExtractionResult:
    pipeline = PdfExtractionPipeline(
        store=store,
        render_page_images_enabled=render_page_images_enabled,
        image_scale=image_scale,
    )
    return pipeline.extract(source_path)


def _extract_raw_document(pdf: fitz.Document, source_path: Path) -> tuple[Document, dict[str, Any], list[ParseTrace]]:
    pages: list[Page] = []
    traces: list[ParseTrace] = []
    extraction_pages: list[dict[str, Any]] = []
    extracted_at = datetime.now(timezone.utc).isoformat()
    source_pdf_id = str(source_path.resolve())

    for page in pdf:
        reject_rotation(page.rotation, page_index=page.number)
        page_model, page_index_entry, page_trace = _extract_page(page)
        pages.append(page_model)
        extraction_pages.append(page_index_entry)
        traces.append(page_trace)

    extraction_index = {
        "pages": extraction_pages,
    }
    metadata = {
        "extracted_at": extracted_at,
        "parser_version": PARSER_VERSION,
        "source_path": str(source_path),
        "source_pdf_id": source_pdf_id,
        "page_count": len(pages),
        "extraction_index": extraction_index,
        "preserves_raw_geometry": True,
    }
    document = Document(
        source_path=source_path,
        parser_version=PARSER_VERSION,
        fingerprint=parser_fingerprint(),
        metadata=metadata,
        pages=pages,
        traces=traces,
    )
    for trace in traces:
        trace.document_id = document.document_id
    return document, extraction_index, traces


def _extract_page(page: fitz.Page) -> tuple[Page, dict[str, Any], ParseTrace]:
    page_dict = page.get_text("dict")
    width = float(page.rect.width)
    height = float(page.rect.height)
    page_bbox = BoundingBox(x0=0.0, y0=0.0, x1=width, y1=height)
    blocks: list[Block] = []
    page_index_entry: dict[str, Any] = {
        "page_index": page.number,
        "rotation": page.rotation,
        "width": width,
        "height": height,
        "blocks": [],
    }

    for block_index, block_data in enumerate(page_dict.get("blocks", [])):
        block_model, block_index_entry = _extract_block(block_data, page.number, block_index, width, height)
        blocks.append(block_model)
        page_index_entry["blocks"].append(block_index_entry)

    page_model = Page(
        page_index=page.number,
        width=width,
        height=height,
        rotation=page.rotation,
        raw_bbox=page_bbox.model_copy(deep=True),
        blocks=blocks,
        metadata={
            "extracted_at": datetime.now(timezone.utc).isoformat(),
            "rotation": page.rotation,
            "page_dict_keys": list(page_dict.keys()),
            "block_count": len(blocks),
        },
    )
    page_trace = ParseTrace(
        document_id="pending",
        stage="extraction",
        event="page_extracted",
        details={
            "page_index": page.number,
            "block_count": len(blocks),
            "rotation": page.rotation,
        },
    )
    return page_model, page_index_entry, page_trace


def _extract_block(
    block_data: dict[str, Any],
    page_index: int,
    block_index: int,
    page_width: float,
    page_height: float,
) -> tuple[Block, dict[str, Any]]:
    block_bbox = bbox_from_sequence(block_data["bbox"])
    block_type = block_data.get("type")
    lines: list[Line] = []
    block_index_entry: dict[str, Any] = {
        "block_index": block_index,
        "block_type": block_type,
        "line_count": 0,
        "span_count": 0,
        "text": block_data.get("text", ""),
        "bbox": block_data["bbox"],
        "lines": [],
    }

    if block_type == 0:
        for line_index, line_data in enumerate(block_data.get("lines", [])):
            line_model, line_index_entry = _extract_line(line_data, page_index, block_index, line_index, page_width, page_height)
            lines.append(line_model)
            block_index_entry["lines"].append(line_index_entry)
        block_index_entry["line_count"] = len(lines)
        block_index_entry["span_count"] = sum(line_entry["span_count"] for line_entry in block_index_entry["lines"])

    block_text = block_data.get("text")
    if not block_text and lines:
        block_text = "\n".join(line.text for line in lines if line.text)

    block_model = Block(
        block_index=block_index,
        text=block_text or "",
        bbox=block_bbox,
        raw_bbox=block_bbox.model_copy(deep=True),
        block_type="text" if block_type == 0 else str(block_type),
        lines=lines,
    )
    return block_model, block_index_entry


def _extract_line(
    line_data: dict[str, Any],
    page_index: int,
    block_index: int,
    line_index: int,
    page_width: float,
    page_height: float,
) -> tuple[Line, dict[str, Any]]:
    spans: list[Span] = []
    line_bbox = bbox_from_sequence(line_data["bbox"])
    line_text = line_data.get("text", "")
    line_index_entry: dict[str, Any] = {
        "line_index": line_index,
        "span_count": 0,
        "text": line_text,
        "bbox": line_data["bbox"],
        "spans": [],
    }
    for span_index, span_data in enumerate(line_data.get("spans", [])):
        span_model, span_index_entry = _extract_span(span_data, page_index, block_index, line_index, span_index, page_width, page_height)
        spans.append(span_model)
        line_index_entry["spans"].append(span_index_entry)
    line_index_entry["span_count"] = len(spans)
    if not line_text:
        line_text = "".join(span.text for span in spans)
    line_model = Line(
        line_index=line_index,
        text=line_text,
        bbox=line_bbox,
        raw_bbox=line_bbox.model_copy(deep=True),
        spans=spans,
    )
    return line_model, line_index_entry


def _extract_span(
    span_data: dict[str, Any],
    page_index: int,
    block_index: int,
    line_index: int,
    span_index: int,
    page_width: float,
    page_height: float,
) -> tuple[Span, dict[str, Any]]:
    span_bbox = bbox_from_sequence(span_data["bbox"])
    span_text = span_data.get("text", "")
    span_model = Span(
        text=span_text,
        bbox=span_bbox,
        raw_bbox=span_bbox.model_copy(deep=True),
        sequence_index=span_index,
        font_name=span_data.get("font"),
        font_size=float(span_data["size"]) if span_data.get("size") is not None else None,
        flags=int(span_data["flags"]) if span_data.get("flags") is not None else None,
        color=_format_color(span_data.get("color")),
    )
    span_index_entry = {
        "span_index": span_index,
        "text": span_text,
        "bbox": span_data["bbox"],
        "font": span_data.get("font"),
        "size": span_data.get("size"),
        "flags": span_data.get("flags"),
        "color": span_data.get("color"),
    }
    return span_model, span_index_entry


def _render_page_images(pdf: fitz.Document, store: ArtifactStore, document_id: str, image_scale: float) -> list[Path]:
    image_paths: list[Path] = []
    for page in pdf:
        image_bytes = render_page_image(page, scale=image_scale)
        image_paths.append(save_page_image(store, document_id=document_id, page_index=page.number, image_bytes=image_bytes))
    return image_paths


def _format_color(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, int):
        return f"#{value:06x}"
    return str(value)
