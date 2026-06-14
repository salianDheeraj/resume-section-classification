"""
debug_overlay.py
================
OCR validation visualiser.

For every page that contains OCR spans, renders the PDF page to an RGB image
and draws annotated bounding boxes showing:
  - Span text (truncated)
  - Confidence score
  - Bounding box rectangle

Colour coding:
  - Green  : OCR, confidence ≥ LOW_CONFIDENCE_THRESHOLD
  - Red    : OCR, low confidence (is_low_confidence=True)
  - Blue   : PDF_TEXT spans (drawn when show_pdf_text=True)

Output: one PNG per page saved to *output_dir*.

This module does NOT perform heading detection or classification.
Its sole purpose is to validate OCR extraction quality visually.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont

from .unified_text_span import LOW_CONFIDENCE_THRESHOLD, TextSpan

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Colour palette (RGBA)
# ---------------------------------------------------------------------------
_OCR_HIGH_CONF: Tuple[int, int, int, int] = (0, 200, 80, 180)    # green
_OCR_LOW_CONF: Tuple[int, int, int, int] = (220, 40, 40, 180)    # red
_PDF_TEXT_COLOR: Tuple[int, int, int, int] = (40, 120, 220, 160)  # blue
_TEXT_BG: Tuple[int, int, int, int] = (0, 0, 0, 160)              # dark label bg


def render_ocr_overlay(
    pdf_path: str,
    spans: List[TextSpan],
    output_dir: str,
    dpi: int = 150,
    show_pdf_text: bool = False,
    max_label_chars: int = 40,
) -> List[str]:
    """Render annotated page images and save as PNG files.

    Parameters
    ----------
    pdf_path:
        Source PDF file.
    spans:
        All TextSpan objects to annotate.  Filtered by page and source
        inside this function.
    output_dir:
        Directory where output PNGs are written.
        Created if it does not exist.
    dpi:
        Rendering resolution.  Should match the DPI used during OCR for
        accurate bbox alignment.
    show_pdf_text:
        If True, also draws blue boxes for PDF_TEXT spans.
    max_label_chars:
        Maximum characters shown in the span label before truncation.

    Returns
    -------
    List[str]
        Absolute paths to the generated PNG files (one per page that has
        at least one visible span).
    """
    output_dir_path = Path(output_dir)
    output_dir_path.mkdir(parents=True, exist_ok=True)

    # Group spans by page
    spans_by_page: Dict[int, List[TextSpan]] = {}
    for span in spans:
        if span.source == "PDF_TEXT" and not show_pdf_text:
            continue
        spans_by_page.setdefault(span.page_index, []).append(span)

    if not spans_by_page:
        logger.info("No spans to render (show_pdf_text=%s).", show_pdf_text)
        return []

    doc = fitz.open(pdf_path)
    output_paths: List[str] = []
    mat = fitz.Matrix(dpi / 72.0, dpi / 72.0)

    try:
        for page_idx, page_spans in sorted(spans_by_page.items()):
            page = doc[page_idx]
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples).convert("RGBA")

            # Compute scale from PDF points to image pixels
            scale_x = pix.width / page.rect.width if page.rect.width else 1.0
            scale_y = pix.height / page.rect.height if page.rect.height else 1.0

            overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(overlay)

            for span in page_spans:
                _draw_span(
                    draw,
                    span,
                    scale_x,
                    scale_y,
                    max_label_chars,
                )

            composite = Image.alpha_composite(img, overlay).convert("RGB")

            stem = Path(pdf_path).stem
            out_name = f"{stem}_page{page_idx:03d}_overlay.png"
            out_path = output_dir_path / out_name
            composite.save(out_path, format="PNG")
            output_paths.append(str(out_path))
            logger.info(
                "Overlay saved: %s (%d spans)", out_path.name, len(page_spans)
            )

    finally:
        doc.close()

    return output_paths


# ---------------------------------------------------------------------------
# Internal drawing helpers
# ---------------------------------------------------------------------------


def _draw_span(
    draw: ImageDraw.ImageDraw,
    span: TextSpan,
    scale_x: float,
    scale_y: float,
    max_label_chars: int,
) -> None:
    """Draw a single span's bbox and label onto *draw*."""
    # Convert PDF point coordinates → image pixel coordinates
    px0 = int(span.bbox.x0 * scale_x)
    py0 = int(span.bbox.y0 * scale_y)
    px1 = int(span.bbox.x1 * scale_x)
    py1 = int(span.bbox.y1 * scale_y)

    # Skip degenerate boxes
    if px1 <= px0 or py1 <= py0:
        return

    # Choose colour
    if span.source == "OCR":
        color = _OCR_LOW_CONF if span.is_low_confidence else _OCR_HIGH_CONF
    else:
        color = _PDF_TEXT_COLOR

    # Bounding box rectangle
    draw.rectangle([px0, py0, px1, py1], outline=color, width=2)

    # Label: "text… (conf)"
    label_text = span.text[:max_label_chars]
    if len(span.text) > max_label_chars:
        label_text += "…"
    if span.source == "OCR":
        label = f"{label_text} ({span.confidence:.2f})"
    else:
        label = label_text

    # Minimal text background for readability
    font_size = max(10, int((py1 - py0) * 0.35))
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", font_size)
    except OSError:
        font = ImageFont.load_default()

    bbox_text = draw.textbbox((px0, py0 - font_size - 2), label, font=font)
    draw.rectangle(bbox_text, fill=_TEXT_BG)
    draw.text(
        (px0, py0 - font_size - 2),
        label,
        fill=(255, 255, 255, 255),
        font=font,
    )
