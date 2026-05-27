from __future__ import annotations

from typing import List, Dict
from collections import defaultdict
from backend.semantic.models.evidence import EvidenceSpan
from backend.semantic.containment.containment_models import Valley, ProjectionProfileResult

class ProjectionProfileAnalyzer:
    """
    Analyzes horizontal (X) and vertical (Y) text projection density profiles to detect
    whitespace valleys, columns, gutters, and major visual partition bands on each page.
    """

    @classmethod
    def analyze_document(cls, spans: List[EvidenceSpan]) -> Dict[int, ProjectionProfileResult]:
        """
        Runs projection profile analysis for all pages in the document.
        Returns a dictionary mapping page index to ProjectionProfileResult.
        """
        # 1. Group spans by page
        page_spans = defaultdict(list)
        for span in spans:
            page_spans[span.page].append(span)

        results = {}
        for page_idx, spans_on_page in page_spans.items():
            results[page_idx] = cls.analyze_page(page_idx, spans_on_page)
        return results

    @classmethod
    def analyze_page(cls, page_index: int, spans: List[EvidenceSpan]) -> ProjectionProfileResult:
        if not spans:
            return ProjectionProfileResult(page_index=page_index)

        # 2. Determine coordinate bounds
        max_x = max(span.bbox.x1 for span in spans)
        max_y = max(span.bbox.y1 for span in spans)

        # Letter dimensions fallback or dynamic bounds
        width = int(max(612.0, max_x + 50.0))
        height = int(max(792.0, max_y + 50.0))

        # 3. Compute density histograms
        x_bins = [0.0] * width
        y_bins = [0.0] * height

        for span in spans:
            # Map span coverage into coordinate bins
            x_start = max(0, int(span.bbox.x0))
            x_end = min(width, int(span.bbox.x1))
            # Occupancy signal is weighted by span font size to represent visual prominence
            font_size = None
            if span.provenance:
                font_size = span.provenance.get("font_size")
            if font_size is None:
                font_size = 10.0
            weight = max(1.0, font_size / 10.0)

            for x in range(x_start, x_end):
                x_bins[x] += weight

            y_start = max(0, int(span.bbox.y0))
            y_end = min(height, int(span.bbox.y1))
            for y in range(y_start, y_end):
                y_bins[y] += weight

        # 4. Smooth profiles with a moving average filter (window = 5) to remove noise
        x_smooth = cls._smooth_profile(x_bins, window=5)
        y_smooth = cls._smooth_profile(y_bins, window=5)

        # 5. Detect valleys on both axes
        x_valleys = cls._detect_axis_valleys("x", x_smooth)
        y_valleys = cls._detect_axis_valleys("y", y_smooth)

        return ProjectionProfileResult(
            page_index=page_index,
            x_valleys=x_valleys,
            y_valleys=y_valleys
        )

    @classmethod
    def _smooth_profile(cls, bins: List[float], window: int) -> List[float]:
        half = window // 2
        smoothed = []
        n = len(bins)
        for i in range(n):
            start = max(0, i - half)
            end = min(n, i + half + 1)
            sub = bins[start:end]
            smoothed.append(sum(sub) / len(sub))
        return smoothed

    @classmethod
    def _detect_axis_valleys(cls, axis: Literal["x", "y"], smoothed: List[float]) -> List[Valley]:
        valleys = []
        n = len(smoothed)
        if n == 0:
            return valleys

        # Compute average/peak density for scaling thresholds
        avg_density = sum(smoothed) / n
        # Valley definition: density is below a small threshold relative to the average
        threshold = max(0.1, avg_density * 0.15)

        in_valley = False
        valley_start = 0.0

        for i, val in enumerate(smoothed):
            if val < threshold:
                if not in_valley:
                    in_valley = True
                    valley_start = float(i)
            else:
                if in_valley:
                    in_valley = False
                    valley_end = float(i)
                    width = valley_end - valley_start
                    # Only register valleys of meaningful width
                    min_width = 4.0 if axis == "x" else 8.0
                    if width >= min_width:
                        # Calculate mean density inside the valley range
                        density_sub = smoothed[int(valley_start):int(valley_end)]
                        mean_density = sum(density_sub) / len(density_sub) if density_sub else 0.0

                        # Calculate severity based on width and relative sparseness
                        width_factor = min(1.0, width / (20.0 if axis == "x" else 40.0))
                        density_factor = 1.0 - (mean_density / (threshold if threshold > 0 else 1.0))
                        severity = width_factor * max(0.1, density_factor)

                        valleys.append(Valley(
                            axis=axis,
                            start=valley_start,
                            end=valley_end,
                            width=width,
                            density_score=mean_density,
                            severity=severity
                        ))

        # Handle final edge valley
        if in_valley:
            valley_end = float(n)
            width = valley_end - valley_start
            min_width = 4.0 if axis == "x" else 8.0
            if width >= min_width:
                density_sub = smoothed[int(valley_start):int(valley_end)]
                mean_density = sum(density_sub) / len(density_sub) if density_sub else 0.0
                width_factor = min(1.0, width / (20.0 if axis == "x" else 40.0))
                density_factor = 1.0 - (mean_density / (threshold if threshold > 0 else 1.0))
                severity = width_factor * max(0.1, density_factor)
                
                valleys.append(Valley(
                    axis=axis,
                    start=valley_start,
                    end=valley_end,
                    width=width,
                    density_score=mean_density,
                    severity=severity
                ))

        return valleys
