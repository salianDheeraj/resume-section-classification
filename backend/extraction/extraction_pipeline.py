"""
extraction_pipeline.py
======================
Orchestrator for the OCR fallback extraction pipeline.

Routing logic (page-level):
  For each page in the PDF:
    ├── TextLayerDetector.page_has_text() → True
    │       └── PyMuPDFTextExtractor.extract_page()  → source="PDF_TEXT"
    └── TextLayerDetector.page_has_text() → False
            └── SuryaOCRExtractor.extract_pages()   → source="OCR"

Both paths produce List[TextSpan].  The pipeline merges them into a single
sorted list and returns an ExtractionResult.

Error handling:
  - If Surya OCR fails for a page, that page is marked OCR_FAILED.
  - Individual page failures never crash the whole document extraction.
  - Batch extraction continues even if a document fails entirely.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import fitz  # PyMuPDF

from .pymupdf_extractor import PyMuPDFTextExtractor
from .surya_ocr_extractor import SuryaOCRExtractor
from .text_layer_detector import DocumentTextProfile, TextLayerDetector
from .unified_text_span import ExtractionSource, TextSpan

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------


@dataclass
class PageExtractionSummary:
    """Per-page extraction result summary."""

    page_index: int
    method: ExtractionSource
    span_count: int
    error: Optional[str] = None


@dataclass
class ExtractionResult:
    """Complete extraction result for one PDF.

    Attributes
    ----------
    resume_id:
        Document identifier (e.g. PDF filename stem).
    pdf_path:
        Absolute path to the source PDF.
    spans:
        All extracted TextSpan objects, sorted by (page_index, reading_order).
    text_profile:
        Per-page text layer detection results.
    page_summaries:
        Per-page extraction method and span count.
    processing_time_s:
        Wall-clock seconds for the full extraction.
    error:
        Top-level error message if extraction failed entirely.
    """

    resume_id: str
    pdf_path: str
    spans: List[TextSpan]
    text_profile: DocumentTextProfile
    page_summaries: List[PageExtractionSummary]
    processing_time_s: float
    error: Optional[str] = None

    # ------------------------------------------------------------------
    # Convenience properties
    # ------------------------------------------------------------------

    @property
    def extraction_method(self) -> str:
        """Summary label: ``PDF_TEXT``, ``OCR``, ``MIXED``, or ``OCR_FAILED``."""
        if self.error:
            return "OCR_FAILED"
        methods: set[str] = {s.method for s in self.page_summaries}
        if "OCR_FAILED" in methods:
            return "OCR_FAILED"
        if len(methods) == 1:
            return next(iter(methods))
        return "MIXED"

    @property
    def page_count(self) -> int:
        return len(self.page_summaries)

    @property
    def span_count(self) -> int:
        return len(self.spans)

    @property
    def average_confidence(self) -> float:
        if not self.spans:
            return 0.0
        return sum(s.confidence for s in self.spans) / len(self.spans)

    @property
    def ocr_span_count(self) -> int:
        return sum(1 for s in self.spans if s.source == "OCR")

    @property
    def pdf_text_span_count(self) -> int:
        return sum(1 for s in self.spans if s.source == "PDF_TEXT")

    def stats(self) -> Dict[str, object]:
        """Return a flat dict suitable for CSV export."""
        return {
            "resume_id": self.resume_id,
            "pdf_path": self.pdf_path,
            "extraction_method": self.extraction_method,
            "page_count": self.page_count,
            "span_count": self.span_count,
            "pdf_text_spans": self.pdf_text_span_count,
            "ocr_spans": self.ocr_span_count,
            "average_confidence": round(self.average_confidence, 4),
            "processing_time_s": round(self.processing_time_s, 3),
            "error": self.error or "",
        }


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------


class ExtractionPipeline:
    """Orchestrate page-level routing between PyMuPDF and Surya OCR.

    Parameters
    ----------
    detector:
        Optional pre-constructed ``TextLayerDetector``.
        Defaults to ``TextLayerDetector(char_threshold=50)``.
    pdf_extractor:
        Optional pre-constructed ``PyMuPDFTextExtractor``.
    ocr_extractor:
        Optional pre-constructed ``SuryaOCRExtractor``.
        Shared across batch calls to avoid re-spawning the Surya server.

    Example
    -------
    >>> pipeline = ExtractionPipeline()
    >>> result = pipeline.extract("resume.pdf")
    >>> result.extraction_method
    'PDF_TEXT'
    >>> result.spans[0].source
    'PDF_TEXT'
    """

    def __init__(
        self,
        detector: Optional[TextLayerDetector] = None,
        pdf_extractor: Optional[PyMuPDFTextExtractor] = None,
        ocr_extractor: Optional[SuryaOCRExtractor] = None,
    ) -> None:
        self._detector = detector or TextLayerDetector()
        self._pdf_extractor = pdf_extractor or PyMuPDFTextExtractor()
        self._ocr_extractor = ocr_extractor or SuryaOCRExtractor()

    # ------------------------------------------------------------------
    # Single document
    # ------------------------------------------------------------------

    def extract(
        self,
        pdf_path: str,
        resume_id: Optional[str] = None,
    ) -> ExtractionResult:
        """Extract all spans from *pdf_path* using page-level routing.

        Parameters
        ----------
        pdf_path:
            Path to a PDF file.
        resume_id:
            Document identifier.  Defaults to the PDF filename stem.

        Returns
        -------
        ExtractionResult
            Merged spans sorted by (page_index, reading_order), plus
            per-page extraction summaries and timing.
        """
        _resume_id = resume_id or Path(pdf_path).stem
        t_start = time.perf_counter()

        logger.info("[%s] Starting extraction: %s", _resume_id, pdf_path)

        # ----------------------------------------------------------------
        # 1. Detect text layer per page
        # ----------------------------------------------------------------
        try:
            text_profile = self._detector.detect_document(pdf_path)
        except Exception as exc:
            logger.error("[%s] Text layer detection failed: %s", _resume_id, exc)
            return self._failed_result(_resume_id, pdf_path, str(exc), t_start)

        # ----------------------------------------------------------------
        # 2. Open document once; route pages individually
        # ----------------------------------------------------------------
        all_spans: List[TextSpan] = []
        page_summaries: List[PageExtractionSummary] = []

        try:
            doc = fitz.open(pdf_path)
        except Exception as exc:
            logger.error("[%s] Cannot open PDF: %s", _resume_id, exc)
            return self._failed_result(_resume_id, pdf_path, str(exc), t_start)

        try:
            # Collect image pages for a single batched Surya call
            image_page_indices: List[int] = []

            for page_profile in text_profile.pages:
                page_idx = page_profile.page_index
                page = doc[page_idx]

                if page_profile.has_text:
                    # --- Digital page: PyMuPDF ---
                    try:
                        page_spans = self._pdf_extractor.extract_page(
                            page, resume_id=_resume_id
                        )
                        all_spans.extend(page_spans)
                        page_summaries.append(PageExtractionSummary(
                            page_index=page_idx,
                            method="PDF_TEXT",
                            span_count=len(page_spans),
                        ))
                    except Exception as exc:
                        logger.warning(
                            "[%s] PyMuPDF failed on page %d: %s",
                            _resume_id, page_idx, exc,
                        )
                        page_summaries.append(PageExtractionSummary(
                            page_index=page_idx,
                            method="OCR_FAILED",
                            span_count=0,
                            error=str(exc),
                        ))
                else:
                    # --- Image page: queue for Surya ---
                    image_page_indices.append(page_idx)

            # ----------------------------------------------------------------
            # 3. Batch OCR all image pages in one predictor call
            # ----------------------------------------------------------------
            if image_page_indices:
                try:
                    ocr_spans = self._ocr_extractor.extract_pages(
                        doc, image_page_indices, resume_id=_resume_id
                    )
                    all_spans.extend(ocr_spans)

                    # Build per-page summaries from OCR results
                    ocr_counts: Dict[int, int] = {i: 0 for i in image_page_indices}
                    for span in ocr_spans:
                        ocr_counts[span.page_index] = (
                            ocr_counts.get(span.page_index, 0) + 1
                        )
                    for page_idx in image_page_indices:
                        page_summaries.append(PageExtractionSummary(
                            page_index=page_idx,
                            method="OCR",
                            span_count=ocr_counts.get(page_idx, 0),
                        ))

                except Exception as exc:
                    logger.error(
                        "[%s] Surya OCR failed for pages %s: %s",
                        _resume_id, image_page_indices, exc,
                    )
                    for page_idx in image_page_indices:
                        page_summaries.append(PageExtractionSummary(
                            page_index=page_idx,
                            method="OCR_FAILED",
                            span_count=0,
                            error=str(exc),
                        ))

        finally:
            doc.close()

        # ----------------------------------------------------------------
        # 4. Sort spans and return
        # ----------------------------------------------------------------
        all_spans.sort(key=lambda s: (s.page_index, s.reading_order))
        page_summaries.sort(key=lambda ps: ps.page_index)

        elapsed = time.perf_counter() - t_start
        logger.info(
            "[%s] Done: %d spans in %.2fs (method=%s)",
            _resume_id,
            len(all_spans),
            elapsed,
            ExtractionResult(
                resume_id=_resume_id,
                pdf_path=pdf_path,
                spans=all_spans,
                text_profile=text_profile,
                page_summaries=page_summaries,
                processing_time_s=elapsed,
            ).extraction_method,
        )
        return ExtractionResult(
            resume_id=_resume_id,
            pdf_path=pdf_path,
            spans=all_spans,
            text_profile=text_profile,
            page_summaries=page_summaries,
            processing_time_s=elapsed,
        )

    # ------------------------------------------------------------------
    # Batch
    # ------------------------------------------------------------------

    def extract_batch(
        self,
        pdf_paths: List[str],
        resume_ids: Optional[List[str]] = None,
    ) -> List[ExtractionResult]:
        """Extract from multiple PDFs, sharing the Surya server instance.

        Failures for individual documents are logged and returned as
        ``ExtractionResult`` objects with ``error`` set; batch processing
        never crashes.

        Parameters
        ----------
        pdf_paths:
            List of PDF file paths.
        resume_ids:
            Optional list of IDs aligned with *pdf_paths*.
            Defaults to filename stems.
        """
        ids = resume_ids or [Path(p).stem for p in pdf_paths]
        results: List[ExtractionResult] = []

        for pdf_path, resume_id in zip(pdf_paths, ids):
            try:
                result = self.extract(pdf_path, resume_id=resume_id)
            except Exception as exc:
                logger.error(
                    "[%s] Unhandled error during batch extraction: %s",
                    resume_id, exc,
                )
                result = self._failed_result(
                    resume_id, pdf_path, str(exc), time.perf_counter()
                )
            results.append(result)

        return results

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _failed_result(
        self,
        resume_id: str,
        pdf_path: str,
        error: str,
        t_start: float,
    ) -> ExtractionResult:
        from .text_layer_detector import DocumentTextProfile
        return ExtractionResult(
            resume_id=resume_id,
            pdf_path=pdf_path,
            spans=[],
            text_profile=DocumentTextProfile(pdf_path=pdf_path, pages=[]),
            page_summaries=[],
            processing_time_s=time.perf_counter() - t_start,
            error=error,
        )
