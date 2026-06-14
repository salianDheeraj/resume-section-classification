"""
backend/extraction
==================
OCR fallback extraction pipeline for resume parsing.

Public surface
--------------
TextSpan            -- unified span data contract
BoundingBox         -- axis-aligned bbox named tuple
ExtractionSource    -- Literal["PDF_TEXT", "OCR", "OCR_FAILED"]
strip_html          -- stdlib HTML-to-text converter
LOW_CONFIDENCE_THRESHOLD

TextLayerDetector   -- per-page text layer detection
DocumentTextProfile -- detection results for a full document
PageTextProfile     -- detection result for one page

PyMuPDFTextExtractor  -- digital PDF extraction path
SuryaOCRExtractor     -- scanned PDF extraction path (Surya v2)

ExtractionPipeline  -- orchestrates routing + merging
ExtractionResult    -- pipeline output: spans + metadata
"""

from .batch_report import run_batch
from .debug_overlay import render_ocr_overlay
from .extraction_pipeline import ExtractionPipeline, ExtractionResult, PageExtractionSummary
from .pymupdf_extractor import PyMuPDFTextExtractor
from .surya_ocr_extractor import SuryaOCRExtractor
from .text_layer_detector import DocumentTextProfile, PageTextProfile, TextLayerDetector
from .unified_text_span import (
    BoundingBox,
    ExtractionSource,
    LOW_CONFIDENCE_THRESHOLD,
    TextSpan,
    strip_html,
)

__all__ = [
    # Core data model
    "TextSpan",
    "BoundingBox",
    "ExtractionSource",
    "LOW_CONFIDENCE_THRESHOLD",
    "strip_html",
    # Detection
    "TextLayerDetector",
    "DocumentTextProfile",
    "PageTextProfile",
    # Extractors
    "PyMuPDFTextExtractor",
    "SuryaOCRExtractor",
    # Pipeline
    "ExtractionPipeline",
    "ExtractionResult",
    "PageExtractionSummary",
    # Utilities
    "render_ocr_overlay",
    "run_batch",
]
