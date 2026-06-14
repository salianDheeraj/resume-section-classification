from __future__ import annotations

import logging
from typing import List, Dict
from backend.models import Document
from backend.semantic.models.evidence import EvidenceSpan
from backend.semantic.containment.containment_models import ProjectionProfileResult, AlignmentClusterResult, LocalizedValley
from backend.semantic.containment.projection_profiles import ProjectionProfileAnalyzer
from backend.semantic.containment.alignment_clusters import AlignmentClusterAnalyzer
from backend.semantic.containment.localized_projection import LocalizedProjectionRefiner
from backend.semantic.containment.containment_penalties import ContainmentPenaltyEngine

logger = logging.getLogger(__name__)

class ContainmentRuntimeContext:
    """
    Ephemeral workspace holding the results of horizontal and vertical containment analysis
    and alignment clustering. Exposes fast query APIs used during continuation walks.
    Exists only at runtime and is never saved into the final ResumeISR schema.
    
    PHASE 2 INTEGRATION: Includes localized projection refinement valleys.
    """

    def __init__(self, spans: List[EvidenceSpan], document: Document = None):
        try:
            logger.debug(f"[ContainmentRuntime] Initializing with {len(spans)} spans")
            doc_id = getattr(document, 'id', 'UNKNOWN') if document else 'UNKNOWN'
            logger.debug(f"[ContainmentRuntime] Document ID: {doc_id}")
            
            # Analyze valleys per page
            logger.debug(f"[ContainmentRuntime] Analyzing projection profiles...")
            self.profiles: Dict[int, ProjectionProfileResult] = ProjectionProfileAnalyzer.analyze_document(spans)
            logger.debug(f"[ContainmentRuntime] Found profiles for {len(self.profiles)} pages")
            
            # Analyze alignment bands per page
            logger.debug(f"[ContainmentRuntime] Analyzing alignment clusters...")
            self.clusters: Dict[int, AlignmentClusterResult] = AlignmentClusterAnalyzer.analyze_document(spans)
            logger.debug(f"[ContainmentRuntime] Found clusters for {len(self.clusters)} pages")

            # PHASE 2: Localized projection refinement
            # Extract global Y valleys for localized band generation
            global_y_valleys = {}
            global_x_valleys = {}
            for page_idx, profile in self.profiles.items():
                global_y_valleys[page_idx] = profile.y_valleys
                global_x_valleys[page_idx] = profile.x_valleys
            
            logger.debug(f"[ContainmentRuntime] Running localized projection refinement...")
            # Run localized refinement to detect local X-valleys inside Y-bands
            self.localized_valleys: Dict[int, List[LocalizedValley]] = (
                LocalizedProjectionRefiner.refine_document(spans, global_y_valleys, global_x_valleys)
            )
            logger.info(f"[ContainmentRuntime] Localized refinement complete: {sum(len(v) for v in self.localized_valleys.values())} total valleys")

            # Track penalty transitions
            self.penalty_crossings: list[dict] = []

            # Ephemeral containment graphics derived from vector drawings
            from pathlib import Path
            import fitz
            from backend.semantic.containment.vector_extraction import VectorDrawingExtractor, ContainmentGraphic
            
            self.containment_graphics: List[ContainmentGraphic] = []
            
            if document and document.source_path:
                pdf_path = Path(document.source_path)
                if pdf_path.exists():
                    try:
                        logger.debug(f"[ContainmentRuntime] Extracting vector graphics from {pdf_path}...")
                        with fitz.open(pdf_path) as pdf:
                            for page in pdf:
                                graphics = VectorDrawingExtractor.extract_page_graphics(page)
                                self.containment_graphics.extend(graphics)
                        logger.debug(f"[ContainmentRuntime] Extracted {len(self.containment_graphics)} graphics")
                    except Exception as e:
                        logger.warning(f"[ContainmentRuntime] Failed to extract vector drawings from {pdf_path}: {type(e).__name__}: {e}")
        
        except Exception as e:
            logger.error(f"[ContainmentRuntime] FATAL ERROR in __init__: {type(e).__name__}: {e}", exc_info=True)
            raise

    def get_transition_penalty(self, span_a: EvidenceSpan, span_b: EvidenceSpan) -> float:
        """
        Calculates the containment penalty between two spans based on detected gutters,
        alignment clusters, and localized projection valleys.
        """
        try:
            page_idx = span_a.page
            span_a_id = getattr(span_a, 'id', 'UNKNOWN')
            span_b_id = getattr(span_b, 'id', 'UNKNOWN')
            
            logger.debug(f"[ContainmentRuntime] Calculating penalty: {span_a_id} -> {span_b_id} on page {page_idx}")
            
            profile = self.profiles.get(page_idx)
            cluster_res = self.clusters.get(page_idx)
            localized_vys = self.localized_valleys.get(page_idx, [])

            x_valleys = profile.x_valleys if profile else []
            y_valleys = profile.y_valleys if profile else []
            clusters = cluster_res.clusters if cluster_res else []
            
            logger.debug(f"[ContainmentRuntime] Using {len(x_valleys)} X-valleys, {len(y_valleys)} Y-valleys, {len(clusters)} clusters, {len(localized_vys)} localized valleys")

            penalty = ContainmentPenaltyEngine.calculate_transition_penalty(
                span_a=span_a,
                span_b=span_b,
                x_valleys=x_valleys,
                y_valleys=y_valleys,
                clusters=clusters,
                containment_graphics=self.containment_graphics,
                localized_valleys=localized_vys
            )
            
            logger.debug(f"[ContainmentRuntime] Penalty calculated: {penalty}")
            return penalty
        
        except Exception as e:
            logger.error(f"[ContainmentRuntime] ERROR in get_transition_penalty ({span_a_id} -> {span_b_id}): {type(e).__name__}: {e}", exc_info=True)
            raise
