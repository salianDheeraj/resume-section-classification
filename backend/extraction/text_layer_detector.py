"""
text_layer_detector.py
======================
Page-level text layer detection using PyMuPDF.

Each page is evaluated independently.  A PDF with both digital and scanned
pages (mixed PDF) will have some pages routed to PyMuPDF extraction and
others to Surya OCR.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List

import fitz  # PyMuPDF

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------


@dataclass
class PageTextProfile:
    """Text detection result for a single page."""

    page_index: int
    char_count: int
    has_text: bool


@dataclass
class DocumentTextProfile:
    """Aggregated text detection results for a whole PDF."""

    pdf_path: str
    pages: List[PageTextProfile]

    # ------------------------------------------------------------------
    # Convenience accessors
    # ------------------------------------------------------------------

    @property
    def has_any_text(self) -> bool:
        """True if at least one page contains usable text."""
        return any(p.has_text for p in self.pages)

    @property
    def is_fully_digital(self) -> bool:
        """True when every page has a text layer."""
        return all(p.has_text for p in self.pages)

    @property
    def is_fully_scanned(self) -> bool:
        """True when no page has a text layer."""
        return not self.has_any_text

    @property
    def is_mixed(self) -> bool:
        """True when some pages have text and some do not."""
        flags = {p.has_text for p in self.pages}
        return len(flags) == 2  # both True and False present

    @property
    def text_page_indices(self) -> List[int]:
        """0-based indices of pages that have usable text."""
        return [p.page_index for p in self.pages if p.has_text]

    @property
    def image_page_indices(self) -> List[int]:
        """0-based indices of pages that lack a text layer (need OCR)."""
        return [p.page_index for p in self.pages if not p.has_text]

    def summary(self) -> str:
        total = len(self.pages)
        digital = len(self.text_page_indices)
        scanned = len(self.image_page_indices)
        return (
            f"DocumentTextProfile(pages={total}, digital={digital}, "
            f"scanned={scanned}, mixed={self.is_mixed})"
        )


# ---------------------------------------------------------------------------
# Detector
# ---------------------------------------------------------------------------


class TextLayerDetector:
    """Determine — page by page — whether a PDF contains usable text.

    Parameters
    ----------
    char_threshold:
        Minimum character count for a page to be considered *digital*.
        Pages with fewer characters are treated as image-only and will be
        routed to the OCR extractor.  Default is ``50``.

    Example
    -------
    >>> detector = TextLayerDetector(char_threshold=50)
    >>> profile = detector.detect_document("resume.pdf")
    >>> profile.text_page_indices   # pages to send to PyMuPDF
    [0, 1]
    >>> profile.image_page_indices  # pages to send to Surya OCR
    [2]
    """

    def __init__(self, char_threshold: int = 50) -> None:
        self.char_threshold = char_threshold

    # ------------------------------------------------------------------
    # Low-level: single fitz.Page
    # ------------------------------------------------------------------

    def page_has_text(self, page: fitz.Page) -> bool:
        """Return True if *page* contains at least ``char_threshold`` chars.

        This is the primary entry point used by the pipeline when it already
        holds an open ``fitz.Document``.

        Parameters
        ----------
        page:
            An open ``fitz.Page`` object.
        """
        text = page.get_text("text").strip()
        result = len(text) >= self.char_threshold
        logger.debug(
            "Page %d: %d chars → has_text=%s",
            page.number,
            len(text),
            result,
        )
        return result

    def profile_page(self, page: fitz.Page) -> PageTextProfile:
        """Build a ``PageTextProfile`` from an open ``fitz.Page``."""
        text = page.get_text("text").strip()
        char_count = len(text)
        return PageTextProfile(
            page_index=page.number,
            char_count=char_count,
            has_text=char_count >= self.char_threshold,
        )

    # ------------------------------------------------------------------
    # High-level: full document
    # ------------------------------------------------------------------

    def detect_document(self, pdf_path: str) -> DocumentTextProfile:
        """Open *pdf_path* and profile every page.

        Parameters
        ----------
        pdf_path:
            Absolute or relative path to a PDF file.

        Returns
        -------
        DocumentTextProfile
            Per-page detection results plus convenience accessors.
        """
        doc = fitz.open(pdf_path)
        try:
            pages = [self.profile_page(page) for page in doc]
        finally:
            doc.close()

        profile = DocumentTextProfile(pdf_path=pdf_path, pages=pages)
        logger.info("Detected: %s", profile.summary())
        return profile
