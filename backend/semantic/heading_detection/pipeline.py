"""
Heading Detection Pipeline Orchestrator

Coordinates all 5 stages to produce complete heading detection results.
"""

from __future__ import annotations

import logging
from typing import Optional

from backend.models import Document
from backend.semantic.heading_detection.models import (
    BlockFeatures,
    HeadingCandidate,
    HeadingDetectionResult,
    HeadingLevelCluster,
)
from backend.semantic.heading_detection.extractor import FeatureExtractor
from backend.semantic.heading_detection.scorer import HeadingScorer
from backend.semantic.heading_detection.tagger import HeadingCandidateTagger
from backend.semantic.heading_detection.clusterer import GlobalHeadingClusterer
from backend.semantic.heading_detection.fusion import SectionClassifierFusion

LOGGER = logging.getLogger(__name__)


class HeadingDetectionPipeline:
    """
    Complete heading detection pipeline.
    
    Orchestrates all 5 stages:
    1. FeatureExtractor → BlockFeatures
    2. HeadingScorer → HeadingScore
    3. HeadingCandidateTagger → HeadingCandidate
    4. GlobalHeadingClusterer → HeadingLevelCluster
    5. SectionClassifierFusion → boosted scores
    
    Output: HeadingDetectionResult with all candidates and clusters
    """
    
    def __init__(
        self,
        section_classifier_func: Optional[callable] = None,
    ):
        """Initialize pipeline stages."""
        self.extractor = FeatureExtractor()
        self.scorer = HeadingScorer()
        self.tagger = HeadingCandidateTagger()
        self.clusterer = GlobalHeadingClusterer()
        self.fusion = SectionClassifierFusion(section_classifier_func)
    
    def detect(self, document: Document) -> HeadingDetectionResult:
        """
        Run complete heading detection pipeline on document.
        
        Args:
            document: Document with pages and blocks
        
        Returns:
            HeadingDetectionResult with candidates and clusters
        """
        
        LOGGER.info("Starting heading detection for document %s", document.document_id)
        
        # ====================================================================
        # Stage 1: Feature Extraction
        # ====================================================================
        
        all_block_features = self.extractor.extract_all_blocks(document)
        LOGGER.debug("Extracted features for %d blocks", len(all_block_features))
        
        # ====================================================================
        # Stage 2: Heading Scoring
        # ====================================================================
        
        heading_scores = []
        block_map = {}  # block_id -> (text, page_index)
        features_map = {}  # block_id -> feature dict
        
        for block_features in all_block_features:
            score = self.scorer.score_block(block_features)
            heading_scores.append(score)
            
            # Build lookup maps
            block_map[block_features.block_id] = (block_features.text, block_features.page_index)
            features_map[block_features.block_id] = block_features.typography.font_size_percentile
        
        LOGGER.debug("Scored %d blocks", len(heading_scores))
        
        # ====================================================================
        # Stage 3: Candidate Tagging
        # ====================================================================
        
        tagged_candidates, rejected_scores = self.tagger.tag_candidates(
            heading_scores,
            block_map,
        )
        LOGGER.info("Tagged %d candidates, rejected %d", len(tagged_candidates), len(rejected_scores))
        
        # ====================================================================
        # Stage 4: Global Heading Clustering
        # ====================================================================
        
        if tagged_candidates:
            # Build enhanced features map for clustering
            clustering_features_map = {}
            for features in all_block_features:
                clustering_features_map[features.block_id] = {
                    "font_percentile": features.typography.font_size_percentile,
                    "is_bold": features.typography.is_bold,
                    "caps_ratio": features.typography.caps_ratio,
                    "gap_above": features.structural.gap_above,
                    "gap_below": features.structural.gap_below,
                    "alignment": features.positional.alignment_bucket,
                }
            
            heading_clusters = self.clusterer.cluster_candidates(
                tagged_candidates,
                clustering_features_map,
            )
            
            # Update candidates with cluster information
            cluster_map = {}
            for cluster in heading_clusters:
                for candidate_id in cluster.candidate_ids:
                    cluster_map[candidate_id] = (cluster.heading_level, cluster.cluster_id)
            
            for candidate in tagged_candidates:
                if candidate.heading_id in cluster_map:
                    level, cluster_id = cluster_map[candidate.heading_id]
                    candidate.heading_level = level
                    candidate.cluster_id = cluster_id
        else:
            heading_clusters = []
        
        LOGGER.info("Discovered %d heading levels", len(heading_clusters))
        
        # ====================================================================
        # Stage 5: Section Classifier Fusion
        # ====================================================================
        
        fused_candidates, fusion_evidence = self.fusion.fuse_candidates(tagged_candidates)
        LOGGER.debug("Applied classifier fusion to %d candidates", len(fused_candidates))
        
        # ====================================================================
        # Build Result
        # ====================================================================
        
        result = HeadingDetectionResult(
            document_id=document.document_id,
            candidates=fused_candidates,
            heading_level_clusters=[
                {
                    "cluster_id": c.cluster_id,
                    "heading_level": c.heading_level,
                    "member_count": c.member_count,
                    "representative_font_size": c.representative_font_size,
                    "representative_bold": c.representative_bold,
                    "representative_caps_ratio": c.representative_caps_ratio,
                    "representative_gap_above": c.representative_gap_above,
                    "representative_gap_below": c.representative_gap_below,
                    "representative_alignment": c.representative_alignment,
                    "compactness_score": c.compactness_score,
                }
                for c in heading_clusters
            ],
            total_blocks_processed=len(all_block_features),
            candidate_count=len(fused_candidates),
            cluster_count=len(heading_clusters),
            metadata={
                "rejected_count": len(rejected_scores),
                "fusion_evidence_count": len(fusion_evidence),
                "stages_completed": 5,
            },
        )
        
        LOGGER.info(
            "Heading detection complete: %d candidates in %d levels",
            result.candidate_count,
            result.cluster_count,
        )
        
        return result
