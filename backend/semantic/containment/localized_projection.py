"""
Bounded Localized Projection Refinement.

Runs localized X-axis projections ONLY inside major Y-bounded bands
to recover local columns and nested valleys missed by global projections.

CRITICAL CONSTRAINTS:
- Maximum subdivision depth: 1 (global pass + one localized refinement pass)
- NO recursive decomposition
- NO persistent topology objects
- Localized valleys are runtime hints ONLY, not semantic truth
- Single-level, bounded, temporary bands
"""

from __future__ import annotations

import logging
from typing import List, Dict
from backend.semantic.models.evidence import EvidenceSpan
from backend.semantic.containment.containment_models import Valley, LocalizedBand, LocalizedValley

logger = logging.getLogger(__name__)


class LocalizedProjectionRefiner:
    """
    Runs localized X-axis projections inside major Y-bounded bands.
    Detects local whitespace valleys and column separation missed by global analysis.
    
    This is NOT spatial decomposition. These are runtime hints ONLY.
    """

    @classmethod
    def refine_document(
        cls,
        spans: List[EvidenceSpan],
        global_y_valleys: Dict[int, List[Valley]],
        global_x_valleys: Dict[int, List[Valley]]
    ) -> Dict[int, List[LocalizedValley]]:
        """
        Refines global projection analysis with localized X-projections inside Y-bands.
        
        Args:
            spans: All EvidenceSpans in document
            global_y_valleys: Dict[page_idx] -> List[Valley] from global Y-projection
            global_x_valleys: Dict[page_idx] -> List[Valley] from global X-projection (for reference)
        
        Returns:
            Dict[page_idx] -> List[LocalizedValley] ephemeral refinement valleys
        """
        try:
            logger.debug(f"[LocalizedProjection] Starting refinement with {len(spans)} spans")
            
            # Group spans by page
            spans_by_page = {}
            for span in spans:
                # Guard: Skip spans with invalid page
                if not hasattr(span, 'page') or span.page is None:
                    logger.warning(f"[LocalizedProjection] Span {getattr(span, 'id', 'UNKNOWN')} has invalid page attribute")
                    continue
                spans_by_page.setdefault(span.page, []).append(span)

            results = {}
            for page_idx, page_spans in spans_by_page.items():
                y_valleys = global_y_valleys.get(page_idx, [])
                try:
                    logger.debug(f"[LocalizedProjection] Page {page_idx}: {len(page_spans)} spans, {len(y_valleys)} Y-valleys")
                    localized = cls._refine_page(page_idx, page_spans, y_valleys)
                    if localized:
                        results[page_idx] = localized
                        logger.debug(f"[LocalizedProjection] Page {page_idx}: Detected {len(localized)} local valleys")
                except Exception as e:
                    logger.error(f"[LocalizedProjection] ERROR on page {page_idx}: {type(e).__name__}: {e}", exc_info=True)
                    continue

            return results
            
        except Exception as e:
            logger.error(f"[LocalizedProjection] FATAL ERROR in refine_document: {type(e).__name__}: {e}", exc_info=True)
            return {}

    @classmethod
    def _refine_page(
        cls,
        page_index: int,
        spans: List[EvidenceSpan],
        y_valleys: List[Valley]
    ) -> List[LocalizedValley]:
        """
        Refines a single page by running localized X-projections inside Y-bands.
        
        PHASE 3: Generate Y-band boundaries from major Y valleys.
        PHASE 4: Run localized X-projections inside each band.
        """
        if not spans or not y_valleys:
            return []

        # PHASE 3: Generate Y-bands from major Y valleys
        # Bands are single-level, bounded, temporary
        # Only from large vertical whitespace regions with strong confidence
        bands = cls._generate_bands(spans, y_valleys)

        if not bands:
            return []

        # PHASE 4: For each Y-band, run localized X-projection
        localized_valleys = []
        for band in bands:
            # Collect spans overlapping this band's Y-range
            band_spans = cls._collect_band_spans(spans, band)

            if len(band_spans) >= 2:  # Need at least 2 spans to detect columns
                # Run local X-axis projection histogram
                local_x_valleys = cls._detect_local_x_valleys(band_spans, band)
                localized_valleys.extend(local_x_valleys)

        return localized_valleys

    @classmethod
    def _generate_bands(
        cls,
        spans: List[EvidenceSpan],
        y_valleys: List[Valley]
    ) -> List[LocalizedBand]:
        """
        PHASE 3: Generate Y-band boundaries from major Y valleys.
        
        Bands are generated ONLY from:
        - Major Y valleys (large whitespace regions)
        - High confidence valleys (strong horizontal separators)
        
        DO NOT recursively subdivide. Single-level only.
        """
        bands = []

        # Filter for major valleys: width > 15pt and confidence > 0.5
        major_valleys = [
            v for v in y_valleys
            if v.width > 15.0 and v.severity > 0.5
        ]

        if not major_valleys:
            return bands

        # Compute page bounds from spans
        if not spans:
            return bands

        max_y = max(s.bbox.y1 for s in spans)
        page_height = max(792.0, max_y + 50.0)

        # Generate bands from interstitial regions between valleys
        # Bands are the spaces where text actually resides (between valleys)
        sorted_valleys = sorted(major_valleys, key=lambda v: v.start)

        page_top = 0.0
        for idx, valley in enumerate(sorted_valleys):
            band_y0 = page_top
            band_y1 = valley.start

            if band_y1 - band_y0 > 10.0:  # Minimum band height
                # Ensure source_valley_id is a string
                valley_id = str(valley.start) if hasattr(valley, "start") else f"valley_{idx}"
                band = LocalizedBand(
                    y0=band_y0,
                    y1=band_y1,
                    source_valley_id=valley_id,
                    confidence=0.7
                )
                bands.append(band)

            page_top = valley.end

        # Final band from last valley to page bottom
        if page_height - page_top > 10.0:
            band = LocalizedBand(
                y0=page_top,
                y1=page_height,
                source_valley_id="final",
                confidence=0.6
            )
            bands.append(band)

        return bands

    @classmethod
    def _collect_band_spans(cls, spans: List[EvidenceSpan], band: LocalizedBand) -> List[EvidenceSpan]:
        """
        Collect spans that overlap the Y-range of this band.
        A span overlaps if any part of it intersects [band.y0, band.y1].
        """
        result = []
        for span in spans:
            # Guard: Skip spans with invalid bbox
            if not hasattr(span, 'bbox') or span.bbox is None:
                continue
            if span.bbox.y0 is None or span.bbox.y1 is None:
                continue
            
            # Check vertical overlap
            overlap_start = max(span.bbox.y0, band.y0)
            overlap_end = min(span.bbox.y1, band.y1)
            if overlap_end > overlap_start:
                result.append(span)
        return result

    @classmethod
    def _detect_local_x_valleys(
        cls,
        band_spans: List[EvidenceSpan],
        band: LocalizedBand
    ) -> List[LocalizedValley]:
        """
        PHASE 4: Run local X-axis projection inside band boundaries.
        
        Collect spans in band, build local X histogram, detect whitespace valleys.
        """
        if not band_spans:
            return []

        # Determine X-coordinate bounds for this band from the spans
        try:
            min_x = min(s.bbox.x0 for s in band_spans)
            max_x = max(s.bbox.x1 for s in band_spans)
            logger.debug(f"[LocalizedProjection] Band {band.band_id}: X-range [{min_x:.1f}, {max_x:.1f}] from {len(band_spans)} spans")
        except (AttributeError, TypeError, ValueError) as e:
            logger.error(f"[LocalizedProjection] ERROR getting X bounds in band {band.band_id}: {type(e).__name__}: {e}")
            return []
        
        # Ensure min_x and max_x are valid numbers
        if min_x is None or max_x is None or min_x >= max_x:
            logger.warning(f"[LocalizedProjection] Invalid X bounds in band {band.band_id}: min_x={min_x}, max_x={max_x}")
            return []

        # Create local X-projection histogram
        # Bin width = 1pt for precision
        local_width = int(max_x - min_x + 10.0)
        if local_width < 10:
            return []

        x_bins = [0.0] * local_width
        offset_x = int(min_x) - 5
        
        # Validate offset_x
        if offset_x is None or not isinstance(offset_x, (int, float)):
            return []

        # Fill histogram with spans in this band
        for span in band_spans:
            # Guard: Check if span has valid bbox
            if not hasattr(span, 'bbox') or span.bbox is None:
                logger.debug(f"[LocalizedProjection] Skipping span {getattr(span, 'id', 'UNKNOWN')}: no bbox")
                continue
            if span.bbox.x0 is None or span.bbox.x1 is None:
                logger.debug(f"[LocalizedProjection] Skipping span {getattr(span, 'id', 'UNKNOWN')}: x0={span.bbox.x0}, x1={span.bbox.x1}")
                continue
            
            try:
                x_start = max(0, int(span.bbox.x0) - offset_x)
                x_end = min(local_width, int(span.bbox.x1) - offset_x)
            except (TypeError, ValueError) as e:
                logger.error(f"[LocalizedProjection] ERROR converting coordinates for span {getattr(span, 'id', 'UNKNOWN')}: x0={span.bbox.x0}, x1={span.bbox.x1}, offset_x={offset_x}: {e}")
                continue

            # Weight by font size for prominence
            font_size = 10.0
            if span.provenance:
                raw_font_size = span.provenance.get("font_size", 10.0)
                if raw_font_size is not None:
                    font_size = raw_font_size
            weight = max(1.0, font_size / 10.0)

            for x in range(x_start, x_end):
                x_bins[x] += weight

        # Smooth and detect local valleys
        x_smooth = cls._smooth_profile(x_bins, window=3)
        valleys = cls._detect_local_valleys(x_smooth, offset_x, band)

        return valleys

    @classmethod
    def _smooth_profile(cls, bins: List[float], window: int) -> List[float]:
        """Smooth histogram with moving average."""
        half = window // 2
        smoothed = []
        n = len(bins)
        for i in range(n):
            start = max(0, i - half)
            end = min(n, i + half + 1)
            sub = bins[start:end]
            smoothed.append(sum(sub) / len(sub) if sub else 0.0)
        return smoothed

    @classmethod
    def _detect_local_valleys(
        cls,
        smoothed: List[float],
        offset_x: float,
        band: LocalizedBand
    ) -> List[LocalizedValley]:
        """
        Detect whitespace valleys in local X-projection.
        More permissive than global valley detection (single level, localized context).
        """
        valleys = []
        n = len(smoothed)
        if n == 0:
            return valleys

        # Local threshold: more lenient than global (detect finer structure)
        avg_density = sum(smoothed) / n
        threshold = max(0.05, avg_density * 0.10)  # More lenient than global 0.15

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

                    # Minimum valley width: 2pt (more lenient than global 4pt)
                    if width >= 2.0:
                        # Convert back to document coordinates
                        doc_x0 = valley_start + offset_x
                        doc_x1 = valley_end + offset_x

                        # Calculate confidence based on width and sparseness
                        width_factor = min(1.0, width / 15.0)
                        density_sub = smoothed[int(valley_start):int(valley_end)]
                        mean_density = sum(density_sub) / len(density_sub) if density_sub else 0.0
                        
                        # Ensure threshold is valid before division
                        if threshold is None or threshold <= 0:
                            logger.debug(f"[LocalizedProjection] Using default density_factor: threshold={threshold}")
                            density_factor = 0.5
                        else:
                            try:
                                density_factor = max(0.1, 1.0 - (mean_density / threshold))
                            except (TypeError, ZeroDivisionError) as e:
                                logger.error(f"[LocalizedProjection] ERROR calculating density_factor: mean_density={mean_density}, threshold={threshold}: {e}")
                                density_factor = 0.5
                        confidence = width_factor * density_factor * 0.8  # Localized values < 1.0

                        valley = LocalizedValley(
                            x0=doc_x0,
                            x1=doc_x1,
                            y0=band.y0,
                            y1=band.y1,
                            axis="x",
                            confidence=confidence,
                            source_band_id=band.band_id,
                            runtime_metadata={
                                "width": width,
                                "density": mean_density,
                                "local_context": True
                            }
                        )
                        valleys.append(valley)

        # Handle final edge valley
        if in_valley:
            valley_end = float(n)
            width = valley_end - valley_start
            if width >= 2.0:
                doc_x0 = valley_start + offset_x
                doc_x1 = valley_end + offset_x

                width_factor = min(1.0, width / 15.0)
                density_sub = smoothed[int(valley_start):int(valley_end)]
                mean_density = sum(density_sub) / len(density_sub) if density_sub else 0.0
                
                # Ensure threshold is valid before division
                if threshold is None or threshold <= 0:
                    density_factor = 0.5
                else:
                    density_factor = max(0.1, 1.0 - (mean_density / threshold))
                confidence = width_factor * density_factor * 0.8

                valley = LocalizedValley(
                    x0=doc_x0,
                    x1=doc_x1,
                    y0=band.y0,
                    y1=band.y1,
                    axis="x",
                    confidence=confidence,
                    source_band_id=band.band_id,
                    runtime_metadata={
                        "width": width,
                        "density": mean_density,
                        "local_context": True
                    }
                )
                valleys.append(valley)

        return valleys
