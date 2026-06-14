"""
unified_text_span.py
====================
Shared data contract for the OCR fallback extraction pipeline.

Both PyMuPDFTextExtractor (digital PDFs) and SuryaOCRExtractor (scanned PDFs)
must produce List[TextSpan].  Downstream code must not branch on ``source``.
"""
from __future__ import annotations

import html as _html_stdlib
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any, Dict, Literal, NamedTuple, Optional

# ---------------------------------------------------------------------------
# Coordinate primitive
# ---------------------------------------------------------------------------


class BoundingBox(NamedTuple):
    """Axis-aligned bounding box in PDF point coordinates."""

    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def area(self) -> float:
        return self.width * self.height


# ---------------------------------------------------------------------------
# Source enum (as Literal for strict typing)
# ---------------------------------------------------------------------------

ExtractionSource = Literal["PDF_TEXT", "OCR", "OCR_FAILED"]

#: Confidence below this value sets ``TextSpan.is_low_confidence = True``.
LOW_CONFIDENCE_THRESHOLD: float = 0.5


# ---------------------------------------------------------------------------
# HTML stripping (stdlib only — no beautifulsoup dependency)
# ---------------------------------------------------------------------------


class _TextCollector(HTMLParser):
    """Minimal HTML-to-plaintext converter using stdlib html.parser.

    Handles Surya v2 block content which may contain ``<math>``,
    ``<table>``, and entity references.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []

    def handle_data(self, data: str) -> None:  # noqa: D102
        self._parts.append(data)

    def get_text(self) -> str:  # noqa: D102
        return "".join(self._parts)


def strip_html(raw: str) -> str:
    """Extract plain text from an HTML fragment produced by Surya OCR.

    Uses ``html.parser.HTMLParser`` for correct entity handling.
    Falls back to ``html.unescape`` on any parse error.

    Parameters
    ----------
    raw:
        Raw HTML string from Surya block.html.

    Returns
    -------
    str
        Whitespace-stripped plain text.
    """
    if not raw:
        return ""
    collector = _TextCollector()
    try:
        collector.feed(raw)
    except Exception:
        return _html_stdlib.unescape(raw).strip()
    return collector.get_text().strip()


# ---------------------------------------------------------------------------
# Core data model
# ---------------------------------------------------------------------------


@dataclass
class TextSpan:
    """Unified representation of a single text span.

    Both extraction paths produce this schema.  Downstream code must not
    branch on ``source``.

    Fields
    ------
    text:
        Cleaned plain-text content (HTML stripped for OCR spans).
    bbox:
        Axis-aligned bounding box in PDF point coordinates.
    page_index:
        0-based page index within the source document.
    confidence:
        Extraction confidence.  Always ``1.0`` for ``PDF_TEXT``;
        mean per-token probability ``[0, 1]`` for ``OCR``.
    source:
        ``"PDF_TEXT"`` | ``"OCR"`` | ``"OCR_FAILED"``.
    resume_id:
        Identifier for the source document (e.g. PDF filename stem).
        Propagated from the pipeline call-site.
    reading_order:
        0-based position in the reading sequence for this page.
        PyMuPDF assigns sequential span indices; Surya provides
        ``block.reading_order`` directly.
    font_size:
        Nominal font size in points.  Populated for ``PDF_TEXT`` only.
    font_name:
        Font family name.  Populated for ``PDF_TEXT`` only.
    is_low_confidence:
        ``True`` when ``confidence < LOW_CONFIDENCE_THRESHOLD``.
        Auto-computed in ``__post_init__``; do not set manually.
    metadata:
        Raw extractor-specific fields.
        PyMuPDF: ``flags``, ``color``, ``origin``.
        Surya: ``label``, ``raw_label``, ``polygon``, ``image_dpi``.
    """

    text: str
    bbox: BoundingBox
    page_index: int
    confidence: float
    source: ExtractionSource
    resume_id: str
    reading_order: int = 0
    font_size: Optional[float] = None
    font_name: Optional[str] = None
    is_low_confidence: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        # Coerce raw tuples/lists to BoundingBox.
        if not isinstance(self.bbox, BoundingBox):
            self.bbox = BoundingBox(*self.bbox)
        # Always derive is_low_confidence from confidence so callers never
        # have to compute it manually.
        self.is_low_confidence = self.confidence < LOW_CONFIDENCE_THRESHOLD

    def __repr__(self) -> str:
        return (
            f"TextSpan(text={self.text!r:.40}, source={self.source!r}, "
            f"page={self.page_index}, conf={self.confidence:.3f}, "
            f"low_conf={self.is_low_confidence})"
        )
