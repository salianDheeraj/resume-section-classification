from __future__ import annotations

from typing import List, Dict
from backend.models import Document
from backend.semantic.models.evidence import EvidenceSpan
from backend.semantic.containment.containment_models import ProjectionProfileResult, AlignmentClusterResult
from backend.semantic.containment.projection_profiles import ProjectionProfileAnalyzer
from backend.semantic.containment.alignment_clusters import AlignmentClusterAnalyzer
from backend.semantic.containment.containment_penalties import ContainmentPenaltyEngine

class ContainmentRuntimeContext:
    """
    Ephemeral workspace holding the results of horizontal and vertical containment analysis
    and alignment clustering. Exposes fast query APIs used during continuation walks.
    Exists only at runtime and is never saved into the final ResumeISR schema.
    """

    def __init__(self, spans: List[EvidenceSpan], document: Document = None):
        # Analyze valleys per page
        self.profiles: Dict[int, ProjectionProfileResult] = ProjectionProfileAnalyzer.analyze_document(spans)
        
        # Analyze alignment bands per page
        self.clusters: Dict[int, AlignmentClusterResult] = AlignmentClusterAnalyzer.analyze_document(spans)

        # Track penalty transitions
        self.penalty_crossings: list[dict] = []

        # Ephemeral containment graphics derived from vector drawings
        from pathlib import Path
        import fitz
        import logging
        from backend.semantic.containment.vector_extraction import VectorDrawingExtractor, ContainmentGraphic
        
        self.containment_graphics: List[ContainmentGraphic] = []
        
        if document and document.source_path:
            pdf_path = Path(document.source_path)
            if pdf_path.exists():
                try:
                    with fitz.open(pdf_path) as pdf:
                        for page in pdf:
                            graphics = VectorDrawingExtractor.extract_page_graphics(page)
                            self.containment_graphics.extend(graphics)
                except Exception as e:
                    logging.getLogger(__name__).warning("Failed to extract vector drawings from %s: %s", pdf_path, e)

    def get_transition_penalty(self, span_a: EvidenceSpan, span_b: EvidenceSpan) -> float:
        """
        Calculates the containment penalty between two spans based on detected gutters and alignment clusters.
        """
        page_idx = span_a.page
        profile = self.profiles.get(page_idx)
        cluster_res = self.clusters.get(page_idx)

        x_valleys = profile.x_valleys if profile else []
        y_valleys = profile.y_valleys if profile else []
        clusters = cluster_res.clusters if cluster_res else []

        return ContainmentPenaltyEngine.calculate_transition_penalty(
            span_a=span_a,
            span_b=span_b,
            x_valleys=x_valleys,
            y_valleys=y_valleys,
            clusters=clusters,
            containment_graphics=self.containment_graphics
        )
