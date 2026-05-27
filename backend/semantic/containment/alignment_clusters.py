from __future__ import annotations

import math
from typing import List, Dict
from collections import defaultdict
from backend.semantic.models.evidence import EvidenceSpan
from backend.semantic.containment.containment_models import AlignmentCluster, AlignmentClusterResult

class AlignmentClusterAnalyzer:
    """
    Groups EvidenceSpans on a page into vertical alignment bands (fuzzy coordinate clustering).
    Helps detect left-hand margins, column start positions, and indentation levels.
    """

    @classmethod
    def analyze_document(cls, spans: List[EvidenceSpan]) -> Dict[int, AlignmentClusterResult]:
        """
        Runs alignment clustering analysis for all pages in the document.
        Returns a dictionary mapping page index to AlignmentClusterResult.
        """
        page_spans = defaultdict(list)
        for span in spans:
            page_spans[span.page].append(span)

        results = {}
        for page_idx, spans_on_page in page_spans.items():
            results[page_idx] = cls.analyze_page(page_idx, spans_on_page)
        return results

    @classmethod
    def analyze_page(cls, page_index: int, spans: List[EvidenceSpan]) -> AlignmentClusterResult:
        if not spans:
            return AlignmentClusterResult(page_index=page_index)

        # 1. Sort spans by their starting x0 coordinate
        sorted_spans = sorted(spans, key=lambda s: s.bbox.x0)

        # 2. Fuzzy 1D clustering (tolerance = 5.0 points)
        tolerance = 5.0
        clusters_raw = []
        current_cluster = [sorted_spans[0]]

        for span in sorted_spans[1:]:
            # If within tolerance of the last element in the current cluster
            if abs(span.bbox.x0 - current_cluster[-1].bbox.x0) <= tolerance:
                current_cluster.append(span)
            else:
                clusters_raw.append(current_cluster)
                current_cluster = [span]
        clusters_raw.append(current_cluster)

        # 3. Build canonical AlignmentCluster instances
        alignment_clusters = []
        for i, raw_group in enumerate(clusters_raw):
            x0_values = [s.bbox.x0 for s in raw_group]
            mean_x0 = sum(x0_values) / len(x0_values)
            
            # Compute variance
            if len(x0_values) > 1:
                variance = sum((x - mean_x0) ** 2 for x in x0_values) / (len(x0_values) - 1)
            else:
                variance = 0.0

            # Confidence is scaled based on item frequency (recurring alignment has higher weight)
            confidence = min(1.0, len(raw_group) / 4.0)

            alignment_clusters.append(AlignmentCluster(
                cluster_id=f"c_{page_index}_{i}",
                mean_x0=mean_x0,
                variance=variance,
                span_ids=[s.id for s in raw_group],
                confidence=confidence
            ))

        return AlignmentClusterResult(
            page_index=page_index,
            clusters=alignment_clusters
        )
