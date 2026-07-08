"""
surya_ocr_extractor.py
======================
Scanned / image-only PDF extractor using Surya OCR v2.

Uses:
    surya.inference.SuryaInferenceManager
    surya.recognition.RecognitionPredictor

Surya v2 requires an inference backend:
  - NVIDIA GPU: vllm  (pip install vllm; Docker + NVIDIA Container Toolkit)
  - CPU / Apple Silicon: llama.cpp  (brew install llama.cpp or grab a release)

Set SURYA_INFERENCE_BACKEND=vllm or SURYA_INFERENCE_BACKEND=llamacpp.
See: https://github.com/datalab-to/surya#installation

Pipeline
--------
PDF pages (image-only) → PIL Images (via fitz at DPI) → Surya RecognitionPredictor
→ blocks[].html + bbox + confidence + reading_order → TextSpan(source="OCR")

Coordinate normalisation
------------------------
Surya returns bboxes in the pixel space of the rendered image.  This extractor
normalises them back to PDF point coordinates so that all TextSpan.bbox values
are in a consistent unit regardless of extraction path.

    scale_x = page.rect.width  / image.width   (points / pixel)
    scale_y = page.rect.height / image.height
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional, Tuple

import fitz  # PyMuPDF
from PIL import Image

from .unified_text_span import BoundingBox, TextSpan, strip_html

logger = logging.getLogger(__name__)

#: DPI used when rendering PDF pages to images for OCR.
#: 150 DPI is a good throughput/accuracy tradeoff for document text.
DEFAULT_OCR_DPI: int = 150


class SuryaOCRExtractor:
    """Extract text from image-only PDF pages using Surya OCR v2.

    Model loading is deferred to the first call to ``extract`` or
    ``extract_images`` so that importing this module does not trigger a
    server spawn.

    Parameters
    ----------
    dpi:
        Resolution at which PDF pages are rendered before OCR.
    low_confidence_threshold:
        Passed through to ``TextSpan.__post_init__`` via the global constant
        (no override needed here; included for documentation clarity).

    Example
    -------
    >>> extractor = SuryaOCRExtractor(dpi=150)
    >>> spans = extractor.extract("scanned_resume.pdf", resume_id="scan_001")
    >>> spans[0].source
    'OCR'
    >>> spans[0].reading_order  # from Surya block.reading_order
    0
    """

    def __init__(self, dpi: int = DEFAULT_OCR_DPI) -> None:
        self.dpi = dpi
        self._manager = None
        self._predictor = None

    # ------------------------------------------------------------------
    # Model loading (lazy)
    # ------------------------------------------------------------------

    def _ensure_loaded(self) -> None:
        """Load the Surya model and predictors on first use."""
        if self._predictor is not None:
            return
        try:
            from surya.detection import DetectionPredictor
            from surya.recognition import RecognitionPredictor
            from surya.foundation import FoundationPredictor
        except ImportError as exc:
            raise ImportError(
                "surya-ocr is not installed. Run: uv add surya-ocr"
            ) from exc

        logger.info("Initialising Surya v1 predictors (first use) …")
        
        try:
            import torch
            if torch.cuda.is_available():
                device_name = torch.cuda.get_device_name(0)
                print(f"\n🚀 [Surya OCR] USING GPU (CUDA): {device_name}\n", flush=True)
            else:
                print("\n⚠️ [Surya OCR] USING CPU (No CUDA detected)\n", flush=True)
        except Exception:
            pass

        self._foundation = FoundationPredictor()
        self._det_predictor = DetectionPredictor()
        self._predictor = RecognitionPredictor(self._foundation)
        logger.info("Surya predictors ready.")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def extract(
        self,
        pdf_path: str,
        resume_id: Optional[str] = None,
        page_indices: Optional[List[int]] = None,
    ) -> List[TextSpan]:
        """Run OCR on *pdf_path* and return TextSpan objects.

        Parameters
        ----------
        pdf_path:
            Path to the PDF file.
        resume_id:
            Document identifier.  Defaults to the PDF filename stem.
        page_indices:
            If provided, only OCR these 0-based page indices.
            Used by the pipeline for page-level routing (mixed PDFs).

        Returns
        -------
        List[TextSpan]
            OCR-derived spans in reading order.
        """
        _resume_id = resume_id or Path(pdf_path).stem
        self._ensure_loaded()

        doc = fitz.open(pdf_path)
        try:
            indices = page_indices if page_indices is not None else list(range(len(doc)))
            images, scales = self._render_pages(doc, indices)
        finally:
            doc.close()

        if not images:
            return []

        return self._run_ocr(images, scales, indices, _resume_id)

    def extract_pages(
        self,
        doc: fitz.Document,
        page_indices: List[int],
        resume_id: str,
    ) -> List[TextSpan]:
        """Run OCR on specific pages of an already-open ``fitz.Document``.

        Used by ``ExtractionPipeline`` to avoid re-opening the file.

        Parameters
        ----------
        doc:
            Open ``fitz.Document``.
        page_indices:
            0-based page indices to OCR.
        resume_id:
            Document identifier.
        """
        self._ensure_loaded()
        images, scales = self._render_pages(doc, page_indices)
        if not images:
            return []
        return self._run_ocr(images, scales, page_indices, resume_id)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _render_pages(
        self,
        doc: fitz.Document,
        page_indices: List[int],
    ) -> Tuple[List[Image.Image], List[Tuple[float, float]]]:
        """Render PDF pages to PIL images at ``self.dpi``.

        Returns
        -------
        images:
            One PIL Image per page in the same order as *page_indices*.
        scales:
            Per-page ``(scale_x, scale_y)`` tuples for converting pixel
            coordinates back to PDF point coordinates.
        """
        mat = fitz.Matrix(self.dpi / 72.0, self.dpi / 72.0)
        images: List[Image.Image] = []
        scales: List[Tuple[float, float]] = []

        for idx in page_indices:
            page = doc[idx]
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            images.append(img)

            # Normalisation factors: PDF points per pixel
            scale_x = page.rect.width / pix.width if pix.width else 1.0
            scale_y = page.rect.height / pix.height if pix.height else 1.0
            scales.append((scale_x, scale_y))
            logger.debug(
                "Rendered page %d at %d DPI → %dx%d px (scale %.4f, %.4f)",
                idx, self.dpi, pix.width, pix.height, scale_x, scale_y,
            )

        return images, scales

    def _run_ocr(
        self,
        images: List[Image.Image],
        scales: List[Tuple[float, float]],
        page_indices: List[int],
        resume_id: str,
    ) -> List[TextSpan]:
        """Pass images to Surya and convert results to TextSpan objects."""
        logger.info(
            "[%s] Running Surya OCR on %d page(s) …", resume_id, len(images)
        )
        from surya.common.surya.schema import TaskNames
        task_names = [TaskNames.ocr_with_boxes] * len(images)
        predictions = self._predictor(
            images,
            task_names=task_names,
            det_predictor=self._det_predictor,
            highres_images=images,
            math_mode=False
        )

        all_spans: List[TextSpan] = []

        for img_idx, page_result in enumerate(predictions):
            page_index = page_indices[img_idx]
            scale_x, scale_y = scales[img_idx]

            for line_idx, line in enumerate(page_result.text_lines):
                text = getattr(line, "text", "") or ""
                # Skip empty text lines
                if not text:
                    continue

                raw_bbox = line.bbox  # [x0, y0, x1, y1] in pixel space
                bbox = BoundingBox(
                    x0=raw_bbox[0] * scale_x,
                    y0=raw_bbox[1] * scale_y,
                    x1=raw_bbox[2] * scale_x,
                    y1=raw_bbox[3] * scale_y,
                )

                span = TextSpan(
                    text=text,
                    bbox=bbox,
                    page_index=page_index,
                    confidence=float(getattr(line, "confidence", 0.0)),
                    source="OCR",
                    resume_id=resume_id,
                    reading_order=line_idx,
                    font_size=None,
                    font_name=None,
                    metadata={
                        "polygon": getattr(line, "polygon", None),
                        "image_dpi": self.dpi,
                    },
                )
                all_spans.append(span)

        logger.info(
            "[%s] Surya produced %d OCR spans across %d page(s)",
            resume_id, len(all_spans), len(images),
        )
        return all_spans
