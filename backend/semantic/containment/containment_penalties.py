from __future__ import annotations

import re
import logging
from typing import List, Any
from backend.semantic.models.evidence import EvidenceSpan
from backend.semantic.containment.containment_models import Valley, AlignmentCluster, LocalizedValley

logger = logging.getLogger(__name__)

class ContainmentPenaltyEngine:
    """
    Applies visual containment rules to calculate gradient penalties for span-to-span transitions.
    Penalizes crossing whitespace columns (X-valleys), horizontal whitespace bands (Y-valleys),
    and escaping native margin alignment bands.
    """

    # Compiled regex to detect common floating dates or metadata expressions
    DATE_REGEX = re.compile(
        r"\b(19|20)\d{2}\b|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b",
        re.IGNORECASE
    )

    @classmethod
    def calculate_transition_penalty(
        cls,
        span_a: EvidenceSpan,
        span_b: EvidenceSpan,
        x_valleys: List[Valley],
        y_valleys: List[Valley],
        clusters: List[AlignmentCluster],
        containment_graphics: List[Any] = None,
        localized_valleys: List[LocalizedValley] = None
    ) -> float:
        """
        Calculates the total containment penalty for transitioning from span_a to span_b.
        Integrates global valleys, alignment penalties, vector graphics, and localized valleys.
        Returns a float between 0.0 and 1.0.
        """
        # Guard: Validate inputs
        try:
            span_a_id = getattr(span_a, 'id', 'UNKNOWN')
            span_b_id = getattr(span_b, 'id', 'UNKNOWN')
            
            if not hasattr(span_a, 'page') or not hasattr(span_b, 'page'):
                logger.warning(f"[ContainmentPenalty] Spans missing page attribute: {span_a_id} -> {span_b_id}")
                return 0.0
            if not hasattr(span_a, 'bbox') or span_a.bbox is None:
                logger.warning(f"[ContainmentPenalty] Span {span_a_id} missing bbox")
                return 0.0
            if not hasattr(span_b, 'bbox') or span_b.bbox is None:
                logger.warning(f"[ContainmentPenalty] Span {span_b_id} missing bbox")
                return 0.0
        except (AttributeError, TypeError) as e:
            logger.error(f"[ContainmentPenalty] ERROR validating spans: {type(e).__name__}: {e}")
            return 0.0
        
        if span_a.page != span_b.page:
            # Different pages are heavily penalized unless they represent sequential page flow
            logger.debug(f"[ContainmentPenalty] Cross-page transition: {span_a_id} (page {span_a.page}) -> {span_b_id} (page {span_b.page})")
            return 0.80

        total_penalty = 0.0

        # 1. Check X-Axis (vertical columns) valley crossings
        try:
            x0_min = min(span_a.bbox.x1, span_b.bbox.x1)
            x0_max = max(span_a.bbox.x0, span_b.bbox.x0)
            
            if x0_min is None or x0_max is None:
                logger.warning(f"[ContainmentPenalty] X coordinates None: x0_min={x0_min}, x0_max={x0_max}")
            else:
                for valley in x_valleys:
                    # A crossing occurs if one span is fully to the left and the other is fully to the right of the valley
                    if x0_min <= valley.start and x0_max >= valley.end:
                        # Calculate penalty proportional to valley severity
                        total_penalty += valley.severity * 0.40
        except (AttributeError, TypeError, ValueError) as e:
            # Gracefully skip x-valley calculation if coordinates are invalid
            logger.error(f"[ContainmentPenalty] ERROR in X-valley calculation: {type(e).__name__}: {e}")
            pass

        # 2. Check Y-Axis (horizontal gutters) valley crossings
        try:
            y0_min = min(span_a.bbox.y1, span_b.bbox.y1)
            y0_max = max(span_a.bbox.y0, span_b.bbox.y0)
            
            if y0_min is None or y0_max is None:
                logger.warning(f"[ContainmentPenalty] Y coordinates None: y0_min={y0_min}, y0_max={y0_max}")
            else:
                for valley in y_valleys:
                    if y0_min <= valley.start and y0_max >= valley.end:
                        total_penalty += valley.severity * 0.15
        except (AttributeError, TypeError, ValueError) as e:
            # Gracefully skip y-valley calculation if coordinates are invalid
            logger.error(f"[ContainmentPenalty] ERROR in Y-valley calculation: {type(e).__name__}: {e}")
            pass

        # 3. Check Alignment Escape penalty
        # Find which cluster span_a and span_b belong to
        cluster_a = cls._find_span_cluster(span_a, clusters)
        cluster_b = cls._find_span_cluster(span_b, clusters)

        if cluster_a and cluster_b and cluster_a.cluster_id != cluster_b.cluster_id:
            # They belong to different alignment bands
            x_diff = abs(span_a.bbox.x0 - span_b.bbox.x0)
            if x_diff > 15.0:
                # Is span_b likely a floating date/metadata span?
                # If so, we grant a bounded escape path by skipping or heavily reducing the penalty
                text_b = (span_b.text or "").strip()
                is_date_metadata = bool(cls.DATE_REGEX.search(text_b)) or len(text_b) < 15
                
                if is_date_metadata:
                    # Permitted escape path (very small penalty)
                    total_penalty += 0.05
                else:
                    # Alignment band escape penalty
                    total_penalty += min(0.30, x_diff * 0.008)

        # 4. Check Explicit Vector Divider Penalty (Tier 1 - Strongest containment signal)
        if containment_graphics:
            total_penalty += cls.calculate_graphic_penalty(span_a, span_b, containment_graphics)

        # 5. PHASE 6: Localized Valley Penalty (Advisory resistance, not hard partitioning)
        if localized_valleys:
            total_penalty += cls.localized_valley_penalty(span_a, span_b, localized_valleys)

        return min(0.95, total_penalty)

    @classmethod
    def calculate_graphic_penalty(
        cls,
        span_a: EvidenceSpan,
        span_b: EvidenceSpan,
        containment_graphics: List[Any]
    ) -> float:
        """
        Calculates penalty for transitioning between span_a and span_b if a vector divider
        or layout barrier is crossed.
        """
        # Guard: Validate spans and graphics
        try:
            if span_a.page != span_b.page or not containment_graphics:
                return 0.0
            if not hasattr(span_a, 'bbox') or span_a.bbox is None:
                return 0.0
            if not hasattr(span_b, 'bbox') or span_b.bbox is None:
                return 0.0
        except (AttributeError, TypeError):
            return 0.0

        penalty = 0.0
        page_idx = span_a.page

        for g in containment_graphics:
            try:
                g_page = int(g.graphic_id.split("_")[1])
            except Exception:
                continue

            if g_page != page_idx:
                continue

            # Compare in normalized space if normalized_bbox is available
            g_bbox = g.normalized_bbox if getattr(g, "normalized_bbox", None) is not None else g.bbox

            # Check divider crossing
            if g.graphic_type in ("horizontal-divider", "filled-bar"):
                # Horizontal barrier check
                y_min = min(span_a.bbox.y1, span_b.bbox.y1)
                y_max = max(span_a.bbox.y0, span_b.bbox.y0)
                divider_y = (g_bbox.y0 + g_bbox.y1) / 2.0

                if y_min <= divider_y <= y_max:
                    # Check horizontal overlap
                    overlap_x0 = max(min(span_a.bbox.x0, span_b.bbox.x0), g_bbox.x0)
                    overlap_x1 = min(max(span_a.bbox.x1, span_b.bbox.x1), g_bbox.x1)
                    if overlap_x1 >= overlap_x0:
                        penalty += 0.70 * g.confidence

            elif g.graphic_type == "vertical-divider":
                # Vertical column divider check
                x_min = min(span_a.bbox.x1, span_b.bbox.x1)
                x_max = max(span_a.bbox.x0, span_b.bbox.x0)
                divider_x = (g_bbox.x0 + g_bbox.x1) / 2.0

                if x_min <= divider_x <= x_max:
                    # Check vertical overlap
                    overlap_y0 = max(min(span_a.bbox.y0, span_b.bbox.y0), g_bbox.y0)
                    overlap_y1 = min(max(span_a.bbox.y1, span_b.bbox.y1), g_bbox.y1)
                    if overlap_y1 >= overlap_y0:
                        penalty += 0.70 * g.confidence

            elif g.graphic_type == "candidate-container":
                # Container box boundary check: Local escape penalty
                center_a_x = (span_a.bbox.x0 + span_a.bbox.x1) / 2.0
                center_a_y = (span_a.bbox.y0 + span_a.bbox.y1) / 2.0
                center_b_x = (span_b.bbox.x0 + span_b.bbox.x1) / 2.0
                center_b_y = (span_b.bbox.y0 + span_b.bbox.y1) / 2.0

                is_inside_a = (g_bbox.x0 - 0.01 <= center_a_x <= g_bbox.x1 + 0.01) and (g_bbox.y0 - 0.01 <= center_a_y <= g_bbox.y1 + 0.01)
                is_inside_b = (g_bbox.x0 - 0.01 <= center_b_x <= g_bbox.x1 + 0.01) and (g_bbox.y0 - 0.01 <= center_b_y <= g_bbox.y1 + 0.01)

                if is_inside_a != is_inside_b:
                    # Containment escape! Apply local friction penalty
                    penalty += 0.65 * g.confidence

        return penalty

    @classmethod
    def _find_span_cluster(cls, span: EvidenceSpan, clusters: List[AlignmentCluster]) -> AlignmentCluster | None:
        for c in clusters:
            if span.id in c.span_ids:
                return c
        return None

    @classmethod
    def localized_valley_penalty(
        cls,
        span_a: EvidenceSpan,
        span_b: EvidenceSpan,
        localized_valleys: List[LocalizedValley]
    ) -> float:
        """
        PHASE 6: Applies probabilistic resistance for localized X-valleys.
        
        A localized valley is ACTIVE only if:
        - The continuation transition intersects its X-range
        - AND the transition Y coordinate lies inside the valley band
        
        Returns probabilistic resistance (0.0 to 1.0), NOT hard partitioning.
        """
        if not localized_valleys or span_a.page != span_b.page:
            return 0.0
        
        # Guard: Check if spans have valid bounding boxes
        try:
            if not hasattr(span_a, 'bbox') or span_a.bbox is None:
                return 0.0
            if not hasattr(span_b, 'bbox') or span_b.bbox is None:
                return 0.0
        except (AttributeError, TypeError):
            return 0.0

        penalty = 0.0

        # Transition geometry
        x0_min = min(span_a.bbox.x1, span_b.bbox.x1)
        x0_max = max(span_a.bbox.x0, span_b.bbox.x0)
        y_transition = max(span_a.bbox.y1, span_b.bbox.y0)  # Connection point Y

        for valley in localized_valleys:
            # Check X-range intersection with transition
            if x0_min <= valley.x1 and x0_max >= valley.x0:
                # Check Y-band containment of transition
                if valley.y0 <= y_transition <= valley.y1:
                    # Valley is ACTIVE: apply probabilistic resistance
                    # Localized penalty is lower than global (local context is weaker signal)
                    penalty += valley.confidence * 0.25  # Max 0.25 per valley

        return min(0.60, penalty)  # Cap at 0.60 for localized valleys
