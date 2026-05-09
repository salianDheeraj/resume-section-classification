"""Adaptive thresholds computed from document geometry.

Analyzes document characteristics to derive per-document adaptive spacing,
alignment, and typography thresholds for region formation.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median, quantiles
from typing import Any

from backend.models import Block, Document, Page


@dataclass(slots=True)
class AdaptiveMetrics:
    """Per-document adaptive threshold metrics."""

    median_line_height: float
    """Median height of text lines in the document."""

    median_vertical_gap: float
    """Median vertical gap between consecutive blocks."""

    median_block_width: float
    """Median block width."""

    q75_vertical_gap: float
    """75th percentile of vertical gaps (upper quartile)."""

    q25_vertical_gap: float
    """25th percentile of vertical gaps (lower quartile)."""

    mean_x_indent: float
    """Mean left indentation of blocks."""

    median_font_size: float
    """Median font size across all spans."""

    q75_font_size: float
    """75th percentile of font sizes."""

    q25_font_size: float
    """25th percentile of font sizes."""

    page_width: float
    """Typical page width (used for normalization)."""

    page_height: float
    """Typical page height (used for normalization)."""

    orphan_block_height_threshold: float
    """Height threshold below which blocks are considered orphans."""

    def spacing_threshold(self, multiplier: float = 1.0) -> float:
        """Adaptive vertical spacing threshold for region grouping.
        
        Args:
            multiplier: Adjustment factor (< 1.0 for tighter grouping).
        
        Returns:
            Adaptive gap limit based on document median vertical gap.
        """
        return max(self.median_vertical_gap * multiplier, 4.0)

    def alignment_threshold(self, multiplier: float = 1.0) -> float:
        """Adaptive horizontal alignment threshold.
        
        Args:
            multiplier: Adjustment factor (< 1.0 for stricter alignment).
        
        Returns:
            Adaptive alignment limit based on page width.
        """
        return max(self.page_width * 0.06 * multiplier, 6.0)

    def font_size_delta_threshold(self, multiplier: float = 1.0) -> float:
        """Adaptive font size difference threshold.
        
        Args:
            multiplier: Adjustment factor.
        
        Returns:
            Threshold for acceptable font size variations within a region.
        """
        size_range = self.q75_font_size - self.q25_font_size
        return max(size_range * 0.25 * multiplier, 1.0)

    def width_variance_threshold(self, multiplier: float = 1.0) -> float:
        """Adaptive block width variance threshold.
        
        Args:
            multiplier: Adjustment factor.
        
        Returns:
            Threshold for acceptable width variations within a region.
        """
        return max(self.median_block_width * 0.15 * multiplier, 12.0)

    def to_dict(self) -> dict[str, Any]:
        """Export metrics for debugging and persistence."""
        return {
            "median_line_height": round(self.median_line_height, 2),
            "median_vertical_gap": round(self.median_vertical_gap, 2),
            "median_block_width": round(self.median_block_width, 2),
            "q75_vertical_gap": round(self.q75_vertical_gap, 2),
            "q25_vertical_gap": round(self.q25_vertical_gap, 2),
            "mean_x_indent": round(self.mean_x_indent, 2),
            "median_font_size": round(self.median_font_size, 2),
            "q75_font_size": round(self.q75_font_size, 2),
            "q25_font_size": round(self.q25_font_size, 2),
            "page_width": round(self.page_width, 2),
            "page_height": round(self.page_height, 2),
            "orphan_block_height_threshold": round(self.orphan_block_height_threshold, 2),
        }


def compute_adaptive_metrics(document: Document) -> AdaptiveMetrics:
    """Analyze document geometry to compute adaptive thresholds.
    
    Samples line heights, vertical gaps, block widths, font sizes, and
    indentation patterns to establish per-document adaptive constraints.
    
    Args:
        document: The extracted and normalized document.
    
    Returns:
        AdaptiveMetrics object with computed thresholds.
    """
    line_heights = _sample_line_heights(document)
    vertical_gaps = _sample_vertical_gaps(document)
    block_widths = _sample_block_widths(document)
    font_sizes = _sample_font_sizes(document)
    x_indents = _sample_x_indents(document)

    median_line_height = float(median(line_heights)) if line_heights else 12.0
    median_vertical_gap = float(median(vertical_gaps)) if vertical_gaps else 6.0
    median_block_width = float(median(block_widths)) if block_widths else 400.0
    median_font_size = float(median(font_sizes)) if font_sizes else 11.0
    mean_x_indent = sum(x_indents) / len(x_indents) if x_indents else 20.0

    q75_vertical_gap = _percentile(vertical_gaps, 0.75)
    q25_vertical_gap = _percentile(vertical_gaps, 0.25)
    q75_font_size = _percentile(font_sizes, 0.75)
    q25_font_size = _percentile(font_sizes, 0.25)

    page_width = _typical_page_width(document)
    page_height = _typical_page_height(document)

    orphan_block_height_threshold = median_line_height * 0.8

    return AdaptiveMetrics(
        median_line_height=median_line_height,
        median_vertical_gap=median_vertical_gap,
        median_block_width=median_block_width,
        q75_vertical_gap=q75_vertical_gap,
        q25_vertical_gap=q25_vertical_gap,
        mean_x_indent=mean_x_indent,
        median_font_size=median_font_size,
        q75_font_size=q75_font_size,
        q25_font_size=q25_font_size,
        page_width=page_width,
        page_height=page_height,
        orphan_block_height_threshold=orphan_block_height_threshold,
    )


def _sample_line_heights(document: Document) -> list[float]:
    """Extract line heights from document blocks."""
    heights = []
    for page in document.pages:
        for block in page.blocks:
            for line in block.lines:
                height = line.bbox.height
                if 2.0 <= height <= 100.0:
                    heights.append(height)
    return heights


def _sample_vertical_gaps(document: Document) -> list[float]:
    """Extract vertical gaps between consecutive blocks."""
    gaps = []
    for page in document.pages:
        blocks = sorted(page.blocks, key=lambda b: (b.bbox.y0, b.bbox.x0))
        for previous, current in zip(blocks, blocks[1:]):
            gap = max(0.0, current.bbox.y0 - previous.bbox.y1)
            if 0.0 <= gap <= page.height or 0.0 <= gap <= 200.0:
                gaps.append(gap)
    return gaps


def _sample_block_widths(document: Document) -> list[float]:
    """Extract block widths from document."""
    widths = []
    for page in document.pages:
        for block in page.blocks:
            width = block.bbox.width
            if 10.0 <= width <= (page.width or 1000.0):
                widths.append(width)
    return widths


def _sample_font_sizes(document: Document) -> list[float]:
    """Extract font sizes from all spans."""
    sizes = []
    for page in document.pages:
        for block in page.blocks:
            for line in block.lines:
                for span in line.spans:
                    if span.font_size is not None and 4.0 <= span.font_size <= 144.0:
                        sizes.append(span.font_size)
    return sizes


def _sample_x_indents(document: Document) -> list[float]:
    """Extract left indentation (x0 coordinate) of blocks."""
    indents = []
    for page in document.pages:
        for block in page.blocks:
            indents.append(block.bbox.x0)
    return indents


def _percentile(values: list[float], p: float) -> float:
    """Compute percentile of a value list.
    
    Args:
        values: List of numeric values.
        p: Percentile (0.0 to 1.0).
    
    Returns:
        Percentile value, or median if fewer than 2 values.
    """
    if not values:
        return 0.0
    if len(values) < 2:
        return float(values[0])
    try:
        qs = quantiles(values, n=4)
        if p <= 0.25:
            return qs[0]
        elif p <= 0.5:
            return float(median(values))
        elif p <= 0.75:
            return qs[2]
        else:
            return max(values)
    except Exception:
        return float(median(values))


def _typical_page_width(document: Document) -> float:
    """Determine typical page width from pages."""
    widths = [page.width for page in document.pages if page.width is not None and page.width > 0]
    return float(median(widths)) if widths else 612.0


def _typical_page_height(document: Document) -> float:
    """Determine typical page height from pages."""
    heights = [page.height for page in document.pages if page.height is not None and page.height > 0]
    return float(median(heights)) if heights else 792.0
