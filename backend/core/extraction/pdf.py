from __future__ import annotations

import json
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
from backend.core.extraction.tracer import LineageTracer
from backend.core.normalization.geometry import normalize_document_geometry
from backend.core.versioning import PARSER_VERSION, parser_fingerprint
from backend.models import Block, BoundingBox, Document, Line, Page, ParseTrace, Span
from backend.storage.artifacts import ArtifactStore

# OCR Fallback Pipeline integration
from backend.extraction.text_layer_detector import TextLayerDetector
from backend.extraction.surya_ocr_extractor import SuryaOCRExtractor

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
    lineage_tracer: LineageTracer | None = None

    def extract(self, source_path: Path) -> ExtractionResult:
        resolved_path = source_path.resolve()
        LOGGER.debug("starting pdf extraction path=%s", resolved_path)
        with fitz.open(resolved_path) as pdf:
            raw_document, extraction_index, traces = _extract_raw_document(
                pdf, resolved_path, tracer=self.lineage_tracer
            )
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
    lineage_tracer: LineageTracer | None = None,
) -> ExtractionResult:
    pipeline = PdfExtractionPipeline(
        store=store,
        render_page_images_enabled=render_page_images_enabled,
        image_scale=image_scale,
        lineage_tracer=lineage_tracer,
    )
    return pipeline.extract(source_path)


def _extract_raw_document(
    pdf: fitz.Document, source_path: Path, tracer: LineageTracer | None = None
) -> tuple[Document, dict[str, Any], list[ParseTrace]]:
    pages: list[Page] = []
    traces: list[ParseTrace] = []
    extraction_pages: list[dict[str, Any]] = []
    extracted_at = datetime.now(timezone.utc).isoformat()
    source_pdf_id = str(source_path.resolve())
    resume_id = source_path.name

    # 1. Detect text layer per page
    detector = TextLayerDetector()
    try:
        text_profile = detector.detect_document(str(source_path))
    except Exception as exc:
        LOGGER.error("Text layer detection failed, defaulting to digital text profile: %s", exc)
        from backend.extraction.text_layer_detector import PageTextProfile, DocumentTextProfile
        text_profile = DocumentTextProfile(
            pdf_path=str(source_path),
            pages=[PageTextProfile(page_index=p.number, char_count=100, has_text=True) for p in pdf],
        )

    # 2. Lazy load SuryaOCRExtractor if needed
    ocr_extractor = None

    for page in pdf:
        reject_rotation(page.rotation, page_index=page.number)
        page_profile = text_profile.pages[page.number]

        if page_profile.has_text:
            page_model, page_index_entry, page_trace = _extract_page(page, tracer=tracer)
        else:
            LOGGER.info("Scanned page detected (page_index=%d), running Surya OCR", page.number)
            if ocr_extractor is None:
                ocr_extractor = SuryaOCRExtractor()
            try:
                ocr_spans = ocr_extractor.extract_pages(pdf, [page.number], resume_id=resume_id)
            except Exception as exc:
                LOGGER.error("Surya OCR failed on page %d: %s", page.number, exc)
                ocr_spans = []

            page_model, page_index_entry, page_trace = _build_ocr_page_models(
                page, ocr_spans, extracted_at, tracer=tracer
            )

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


def _extract_page(page: fitz.Page, tracer: LineageTracer | None = None) -> tuple[Page, dict[str, Any], ParseTrace]:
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
        block_model, block_index_entry = _extract_block(
            block_data, page.number, block_index, width, height, tracer=tracer
        )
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
    tracer: LineageTracer | None = None,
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
            line_model, line_index_entry = _extract_line(
                line_data, page_index, block_index, line_index, page_width, page_height, tracer=tracer
            )
            lines.append(line_model)
            block_index_entry["lines"].append(line_index_entry)
        block_index_entry["line_count"] = len(lines)
        block_index_entry["span_count"] = sum(line_entry["span_count"] for line_entry in block_index_entry["lines"])

    block_text = block_data.get("text")
    if not block_text and lines:
        block_text = "\n".join(line.text for line in lines if line.text)

    # Construct lineage: collect all source line and span IDs
    source_line_ids = [line.line_id for line in lines]
    source_span_ids = [span.span_id for line in lines for span in line.spans]

    block_model = Block(
        block_index=block_index,
        text=block_text or "",
        bbox=block_bbox,
        raw_bbox=block_bbox.model_copy(deep=True),
        block_type="text" if block_type == 0 else str(block_type),
        lines=lines,
        # Lineage fields
        pymupdf_block_index=block_index,
        pymupdf_block_size_bytes=_safe_payload_size(block_data),
        created_by_stage="block_construction",
        source_line_ids=source_line_ids,
        source_span_ids=source_span_ids,
    )

    # Record block construction in tracer
    if tracer is not None:
        tracer.record_block_construction(
            block_id=block_model.block_id,
            pymupdf_block_index=block_index,
            pymupdf_block_type=block_type or 0,
            pymupdf_bbox=list(block_data["bbox"]),
            pymupdf_block_size_bytes=_safe_payload_size(block_data),
            source_line_ids=source_line_ids,
            source_span_ids=source_span_ids,
            bbox=list(block_bbox),
            text=block_text or "",
            lines_were_merged=False,
        )

    return block_model, block_index_entry


def _extract_line(
    line_data: dict[str, Any],
    page_index: int,
    block_index: int,
    line_index: int,
    page_width: float,
    page_height: float,
    tracer: LineageTracer | None = None,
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
        span_model, span_index_entry = _extract_span(
            span_data, page_index, block_index, line_index, span_index, page_width, page_height, tracer=tracer
        )
        spans.append(span_model)
        line_index_entry["spans"].append(span_index_entry)
    line_index_entry["span_count"] = len(spans)
    if not line_text:
        line_text = "".join(span.text for span in spans)

    # Construct lineage: collect all source span IDs
    source_span_ids = [span.span_id for span in spans]

    line_model = Line(
        line_index=line_index,
        text=line_text,
        bbox=line_bbox,
        raw_bbox=line_bbox.model_copy(deep=True),
        spans=spans,
        # Lineage fields
        pymupdf_line_index=line_index,
        created_by_stage="line_assembly",
        source_span_ids=source_span_ids,
    )

    # Record line assembly in tracer
    if tracer is not None:
        tracer.record_line_assembly(
            line_id=line_model.line_id,
            pymupdf_line_index=line_index,
            source_span_ids=source_span_ids,
            bbox=list(line_bbox),
            text=line_text,
            spans_were_stitched=False,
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
    tracer: LineageTracer | None = None,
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
        # Lineage fields
        pymupdf_span_index=span_index,
        created_by_stage="span_extraction",
    )

    # Record span extraction in tracer
    if tracer is not None:
        tracer.record_span_extraction(
            span_id=span_model.span_id,
            pymupdf_span_index=span_index,
            bbox=list(span_bbox),
            text=span_text,
            font_name=span_data.get("font"),
            font_size=float(span_data["size"]) if span_data.get("size") is not None else None,
            flags=int(span_data["flags"]) if span_data.get("flags") is not None else None,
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


def _safe_payload_size(value: Any) -> int:
    """Return a stable JSON size estimate for PyMuPDF payloads with bytes fields."""
    return len(json.dumps(value, default=_json_default))


def _json_default(value: Any) -> Any:
    if isinstance(value, bytes):
        return {"__bytes__": len(value)}
    return str(value)


def _build_ocr_page_models(
    page: fitz.Page,
    ocr_spans: list[Any],
    extracted_at: str,
    tracer: LineageTracer | None = None,
) -> tuple[Page, dict[str, Any], ParseTrace]:
    width = float(page.rect.width)
    height = float(page.rect.height)
    page_bbox = BoundingBox(x0=0.0, y0=0.0, x1=width, y1=height)
    
    blocks: list[Block] = []
    page_index_entry: dict[str, Any] = {
        "page_index": page.number,
        "rotation": page.rotation,
        "width": width,
        "height": height,
        "block_count": 0,
        "blocks": [],
    }

    for block_index, ocr_span in enumerate(ocr_spans):
        span_bbox = BoundingBox(
            x0=ocr_span.bbox.x0,
            y0=ocr_span.bbox.y0,
            x1=ocr_span.bbox.x1,
            y1=ocr_span.bbox.y1
        )
        span_model = Span(
            text=ocr_span.text,
            bbox=span_bbox,
            raw_bbox=span_bbox.model_copy(deep=True),
            sequence_index=0,
            font_name=None,
            font_size=None,
            flags=None,
            color=None,
            pymupdf_span_index=None,
            created_by_stage="span_extraction",
        )
        
        if tracer is not None:
            tracer.record_span_extraction(
                span_id=span_model.span_id,
                pymupdf_span_index=None,
                bbox=list(span_bbox),
                text=ocr_span.text,
                font_name=None,
                font_size=None,
                flags=None,
            )
            
        span_index_entry = {
            "span_index": 0,
            "text": ocr_span.text,
            "bbox": [span_bbox.x0, span_bbox.y0, span_bbox.x1, span_bbox.y1],
            "font": None,
            "size": None,
            "flags": None,
            "color": None,
        }
        
        line_model = Line(
            line_index=0,
            text=ocr_span.text,
            bbox=span_bbox,
            raw_bbox=span_bbox.model_copy(deep=True),
            spans=[span_model],
            source_span_ids=[span_model.span_id],
            pymupdf_line_index=None,
            created_by_stage="line_assembly",
        )
        
        if tracer is not None:
            tracer.record_line_assembly(
                line_id=line_model.line_id,
                pymupdf_line_index=None,
                source_span_ids=[span_model.span_id],
                bbox=list(span_bbox),
                text=ocr_span.text,
                spans_were_stitched=False,
            )
            
        line_index_entry = {
            "line_index": 0,
            "span_count": 1,
            "text": ocr_span.text,
            "bbox": [span_bbox.x0, span_bbox.y0, span_bbox.x1, span_bbox.y1],
            "spans": [span_index_entry],
        }
        
        block_model = Block(
            block_index=block_index,
            text=ocr_span.text,
            bbox=span_bbox,
            raw_bbox=span_bbox.model_copy(deep=True),
            block_type="text",
            lines=[line_model],
            source_line_ids=[line_model.line_id],
            source_span_ids=[span_model.span_id],
            pymupdf_block_index=None,
            pymupdf_block_size_bytes=0,
            created_by_stage="block_construction",
        )
        
        if tracer is not None:
            tracer.record_block_construction(
                block_id=block_model.block_id,
                pymupdf_block_index=None,
                pymupdf_block_type=0,
                pymupdf_bbox=[span_bbox.x0, span_bbox.y0, span_bbox.x1, span_bbox.y1],
                pymupdf_block_size_bytes=0,
                source_line_ids=[line_model.line_id],
                source_span_ids=[span_model.span_id],
                bbox=list(span_bbox),
                text=ocr_span.text,
                lines_were_merged=False,
            )
            
        block_index_entry = {
            "block_index": block_index,
            "block_type": 0,
            "line_count": 1,
            "span_count": 1,
            "text": ocr_span.text,
            "bbox": [span_bbox.x0, span_bbox.y0, span_bbox.x1, span_bbox.y1],
            "lines": [line_index_entry],
        }
        
        blocks.append(block_model)
        page_index_entry["blocks"].append(block_index_entry)
        
    page_index_entry["block_count"] = len(blocks)
    
    page_model = Page(
        page_index=page.number,
        width=width,
        height=height,
        rotation=page.rotation,
        raw_bbox=page_bbox.model_copy(deep=True),
        blocks=blocks,
        metadata={
            "extracted_at": extracted_at,
            "rotation": page.rotation,
            "page_dict_keys": ["blocks"],
            "block_count": len(blocks),
            "extraction_source": "OCR",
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
            "extraction_source": "OCR",
        },
    )
    
    return page_model, page_index_entry, page_trace
