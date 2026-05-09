"""Heading stage interfaces."""

from backend.core.headings.pipeline import HeadingDetectionStage, detect_headings, normalize_heading_text

__all__ = ["HeadingDetectionStage", "detect_headings", "normalize_heading_text"]
