"""
pymupdf_extractor.py
====================
Digital PDF text extractor using PyMuPDF.

Produces TextSpan objects with source="PDF_TEXT" and confidence=1.0.
Font size, font name, and raw PyMuPDF span metadata are preserved.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional

import fitz  # PyMuPDF

from .unified_text_span import BoundingBox, TextSpan

logger = logging.getLogger(__name__)


class PyMuPDFTextExtractor:
    """Extract text spans from digital PDFs using PyMuPDF.

    Iterates ``page.get_text("dict")`` blocks → lines → spans and converts
    each PyMuPDF span into a :class:`TextSpan` with ``source="PDF_TEXT"``.

    Reading order is assigned as the sequential span index within each page
    (PyMuPDF returns spans in natural top-down, left-right document order).

    Parameters
    ----------
    min_text_length:
        Spans whose stripped text is shorter than this are skipped.
        Default is ``1`` (skip empty spans only).

    Example
    -------
    >>> extractor = PyMuPDFTextExtractor()
    >>> spans = extractor.extract("resume.pdf", resume_id="candidate_001")
    >>> spans[0].source
    'PDF_TEXT'
    >>> spans[0].confidence
    1.0
    """

    def __init__(self, min_text_length: int = 1) -> None:
        self.min_text_length = min_text_length

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def extract(
        self,
        pdf_path: str,
        resume_id: Optional[str] = None,
        page_indices: Optional[List[int]] = None,
    ) -> List[TextSpan]:
        """Extract all text spans from *pdf_path*.

        Parameters
        ----------
        pdf_path:
            Path to the PDF file.
        resume_id:
            Document identifier.  Defaults to the PDF filename stem.
        page_indices:
            If provided, only extract from these 0-based page indices.
            Used by the pipeline for page-level routing (mixed PDFs).

        Returns
        -------
        List[TextSpan]
            All extracted spans, sorted by (page_index, reading_order).
        """
        _resume_id = resume_id or Path(pdf_path).stem
        doc = fitz.open(pdf_path)
        all_spans: List[TextSpan] = []

        try:
            pages_to_process = (
                [doc[i] for i in page_indices]
                if page_indices is not None
                else list(doc)
            )
            for page in pages_to_process:
                page_spans = self._extract_page(page, _resume_id)
                all_spans.extend(page_spans)
        finally:
            doc.close()

        logger.info(
            "[%s] PyMuPDF extracted %d spans from %d pages",
            _resume_id,
            len(all_spans),
            len(pages_to_process),
        )
        return all_spans

    def extract_page(
        self,
        page: fitz.Page,
        resume_id: str,
    ) -> List[TextSpan]:
        """Extract spans from a single, already-open ``fitz.Page``.

        Used by the pipeline when it already holds an open document.
        """
        return self._extract_page(page, resume_id)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _extract_page(self, page: fitz.Page, resume_id: str) -> List[TextSpan]:
        page_dict = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)
        spans: List[TextSpan] = []
        reading_order = 0

        for block in page_dict.get("blocks", []):
            # block type 0 = text, type 1 = image
            if block.get("type") != 0:
                continue

            for line in block.get("lines", []):
                for raw_span in line.get("spans", []):
                    text = raw_span.get("text", "").strip()
                    if len(text) < self.min_text_length:
                        continue

                    raw_bbox = raw_span.get("bbox", (0.0, 0.0, 0.0, 0.0))
                    bbox = BoundingBox(*raw_bbox)

                    span = TextSpan(
                        text=text,
                        bbox=bbox,
                        page_index=page.number,
                        confidence=1.0,
                        source="PDF_TEXT",
                        resume_id=resume_id,
                        reading_order=reading_order,
                        font_size=raw_span.get("size"),
                        font_name=raw_span.get("font"),
                        # is_low_confidence is auto-computed in __post_init__
                        metadata={
                            "flags": raw_span.get("flags", 0),
                            "color": raw_span.get("color", 0),
                            "origin": raw_span.get("origin"),
                        },
                    )
                    spans.append(span)
                    reading_order += 1

        logger.debug(
            "[%s] Page %d: %d PDF_TEXT spans extracted",
            resume_id,
            page.number,
            len(spans),
        )
        return spans
