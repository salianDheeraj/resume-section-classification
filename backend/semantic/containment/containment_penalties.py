from __future__ import annotations

import re
from typing import List
from backend.semantic.models.evidence import EvidenceSpan
from backend.semantic.containment.containment_models import Valley, AlignmentCluster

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
        containment_graphics: List[Any] = None
    ) -> float:
        """
        Calculates the total containment penalty for transitioning from span_a to span_b.
        Returns a float between 0.0 and 1.0.
        """
        if span_a.page != span_b.page:
            # Different pages are heavily penalized unless they represent sequential page flow
            return 0.80

        total_penalty = 0.0

        # 1. Check X-Axis (vertical columns) valley crossings
        x0_min = min(span_a.bbox.x1, span_b.bbox.x1)
        x0_max = max(span_a.bbox.x0, span_b.bbox.x0)
        
        for valley in x_valleys:
            # A crossing occurs if one span is fully to the left and the other is fully to the right of the valley
            if x0_min <= valley.start and x0_max >= valley.end:
                # Calculate penalty proportional to valley severity
                total_penalty += valley.severity * 0.40

        # 2. Check Y-Axis (horizontal gutters) valley crossings
        y0_min = min(span_a.bbox.y1, span_b.bbox.y1)
        y0_max = max(span_a.bbox.y0, span_b.bbox.y0)
        
        for valley in y_valleys:
            if y0_min <= valley.start and y0_max >= valley.end:
                total_penalty += valley.severity * 0.15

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
        if span_a.page != span_b.page or not containment_graphics:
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
