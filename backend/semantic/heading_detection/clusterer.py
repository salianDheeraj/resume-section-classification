"""
Stage 4: Global Heading Clusterer

Discovers heading levels automatically using clustering.

No semantic understanding required - uses pure geometry and typography.
Clusters candidates by font, spacing, alignment, and layout patterns.

Recommended algorithms:
- HDBSCAN (more robust to varying cluster sizes)
- AgglomerativeClustering (if HDBSCAN unavailable)
"""

from __future__ import annotations

import logging
from typing import Optional
from collections import defaultdict

import numpy as np
from scipy.cluster.hierarchy import dendrogram, linkage, fcluster
from scipy.spatial.distance import pdist, squareform

from backend.semantic.heading_detection.models import (
    HeadingCandidate,
    HeadingLevelCluster,
)

LOGGER = logging.getLogger(__name__)

# Try to import HDBSCAN, fall back to scipy
try:
    import hdbscan
    HAS_HDBSCAN = True
except ImportError:
    HAS_HDBSCAN = False
    LOGGER.warning("HDBSCAN not installed, will use AgglomerativeClustering")


class GlobalHeadingClusterer:
    """
    Discovers heading levels automatically through clustering.
    
    Features used:
    - Font size percentile
    - Bold/italic flags
    - Caps ratio
    - Gap above/below
    - Alignment bucket
    - Column position
    
    No semantic knowledge required.
    """
    
    def __init__(
        self,
        use_hdbscan: bool = HAS_HDBSCAN,
        min_cluster_size: int = 2,
        distance_threshold: float = 3.0,
    ):
        """Initialize clusterer."""
        self.use_hdbscan = use_hdbscan and HAS_HDBSCAN
        self.min_cluster_size = min_cluster_size
        self.distance_threshold = distance_threshold
    
    def cluster_candidates(
        self,
        candidates: list[HeadingCandidate],
        features_map: dict[str, dict[str, float]],  # block_id -> feature dict
    ) -> list[HeadingLevelCluster]:
        """
        Cluster heading candidates into levels.
        
        Args:
            candidates: List of HeadingCandidate objects
            features_map: Dict mapping block_id to feature values
        
        Returns:
            List of discovered HeadingLevelCluster objects
        """
        
        if len(candidates) < 2:
            # Can't cluster less than 2 candidates
            if candidates:
                cluster = HeadingLevelCluster(
                    heading_level=1,
                    candidate_ids=[c.heading_id for c in candidates],
                    representative_font_size=candidates[0].evidence.get("font_percentile", 80.0),
                    representative_bold=candidates[0].evidence.get("is_bold", False),
                    representative_caps_ratio=candidates[0].evidence.get("caps_ratio", 0.5),
                    representative_gap_above=candidates[0].evidence.get("gap_above", 10.0),
                    representative_gap_below=candidates[0].evidence.get("gap_below", 5.0),
                    representative_alignment="left",
                    member_count=1,
                    compactness_score=1.0,
                )
                return [cluster]
            return []
        
        # Extract feature vectors
        feature_vectors, candidate_map = self._extract_feature_vectors(
            candidates, features_map
        )
        
        if len(candidates) < self.min_cluster_size:
            # Treat all as one level
            return self._create_single_level_cluster(candidates, 1)
        
        # Cluster
        if self.use_hdbscan:
            cluster_labels = self._cluster_with_hdbscan(feature_vectors)
        else:
            cluster_labels = self._cluster_with_agglomerative(feature_vectors)
        
        # Group candidates by cluster
        clusters_dict = self._group_by_cluster(
            cluster_labels, candidates, candidate_map
        )
        
        # Create HeadingLevelCluster objects
        heading_clusters = []
        for cluster_id, (cluster_candidates, feature_subset) in sorted(clusters_dict.items()):
            cluster = self._create_level_cluster(
                cluster_id=cluster_id,
                candidates=cluster_candidates,
                feature_subset=feature_subset,
            )
            heading_clusters.append(cluster)
        
        # Assign heading levels based on typography (larger fonts = lower level numbers)
        heading_clusters = self._assign_heading_levels(heading_clusters)
        
        LOGGER.info(
            "Discovered %d heading levels from %d candidates",
            len(heading_clusters),
            len(candidates),
        )
        
        return heading_clusters
    
    # ========================================================================
    # FEATURE EXTRACTION
    # ========================================================================
    
    def _extract_feature_vectors(
        self,
        candidates: list[HeadingCandidate],
        features_map: dict[str, dict[str, float]],
    ) -> tuple[np.ndarray, dict[int, HeadingCandidate]]:
        """
        Extract normalized feature vectors for clustering.
        
        Features:
        1. Font size percentile (0-100)
        2. Is bold (0/1)
        3. Caps ratio (0-1)
        4. Gap above (normalized)
        5. Gap below (normalized)
        6. Alignment (categorical: 0=left, 1=center, 2=right)
        """
        
        vectors = []
        candidate_map = {}
        
        # Collect statistics for normalization
        font_percentiles = []
        gaps_above = []
        gaps_below = []
        
        for candidate in candidates:
            feat = features_map.get(candidate.block_id, {})
            font_percentiles.append(feat.get("font_percentile", 50.0))
            gaps_above.append(feat.get("gap_above", 0.0))
            gaps_below.append(feat.get("gap_below", 0.0))
        
        # Normalization parameters
        font_mean = np.mean(font_percentiles) if font_percentiles else 50.0
        font_std = np.std(font_percentiles) if len(font_percentiles) > 1 else 1.0
        
        gap_above_mean = np.mean(gaps_above) if gaps_above else 5.0
        gap_above_std = np.std(gaps_above) if len(gaps_above) > 1 else 1.0
        
        gap_below_mean = np.mean(gaps_below) if gaps_below else 3.0
        gap_below_std = np.std(gaps_below) if len(gaps_below) > 1 else 1.0
        
        # Extract vectors
        for idx, candidate in enumerate(candidates):
            feat = features_map.get(candidate.block_id, {})
            
            # Normalize features to roughly [0, 1] or [-1, 1]
            font_norm = (feat.get("font_percentile", 50.0) - font_mean) / max(font_std, 1.0)
            is_bold = 1.0 if feat.get("is_bold", False) else 0.0
            caps_ratio = feat.get("caps_ratio", 0.5)
            gap_above_norm = (feat.get("gap_above", 0.0) - gap_above_mean) / max(gap_above_std, 0.1)
            gap_below_norm = (feat.get("gap_below", 0.0) - gap_below_mean) / max(gap_below_std, 0.1)
            
            # Alignment (categorical)
            alignment = feat.get("alignment", "left")
            alignment_code = 0 if alignment == "left" else (1 if alignment == "center" else 2)
            
            vector = np.array([
                font_norm,      # Font size (normalized)
                is_bold,        # Bold flag
                caps_ratio,     # Caps ratio
                gap_above_norm, # Gap above (normalized)
                gap_below_norm, # Gap below (normalized)
                alignment_code, # Alignment
            ], dtype=np.float64)
            
            vectors.append(vector)
            candidate_map[idx] = candidate
        
        return np.array(vectors), candidate_map
    
    # ========================================================================
    # CLUSTERING ALGORITHMS
    # ========================================================================
    
    def _cluster_with_hdbscan(self, feature_vectors: np.ndarray) -> np.ndarray:
        """Cluster using HDBSCAN if available."""
        
        clusterer = hdbscan.HDBSCAN(
            min_cluster_size=self.min_cluster_size,
            metric='euclidean',
            cluster_selection_epsilon=0.5,
        )
        cluster_labels = clusterer.fit_predict(feature_vectors)
        
        LOGGER.debug("HDBSCAN found %d clusters", len(set(cluster_labels)) - (1 if -1 in cluster_labels else 0))
        
        return cluster_labels
    
    def _cluster_with_agglomerative(self, feature_vectors: np.ndarray) -> np.ndarray:
        """Cluster using agglomerative hierarchical clustering."""
        
        # Compute linkage
        Z = linkage(feature_vectors, method='ward')
        
        # Cut dendrogram
        cluster_labels = fcluster(Z, self.distance_threshold, criterion='distance')
        
        # Convert to 0-indexed
        cluster_labels = cluster_labels - 1
        
        LOGGER.debug("Agglomerative clustering found %d clusters", len(set(cluster_labels)))
        
        return cluster_labels
    
    # ========================================================================
    # CLUSTER ORGANIZATION
    # ========================================================================
    
    def _group_by_cluster(
        self,
        cluster_labels: np.ndarray,
        candidates: list[HeadingCandidate],
        candidate_map: dict[int, HeadingCandidate],
    ) -> dict[int, tuple[list[HeadingCandidate], np.ndarray]]:
        """Group candidates by cluster label."""
        
        clusters = defaultdict(lambda: ([], []))
        
        for idx, label in enumerate(cluster_labels):
            # Skip noise points (label == -1)
            if label == -1:
                label = len(set(cluster_labels)) - 1  # Assign to last cluster
            
            candidate = candidate_map[idx]
            clusters[label][0].append(candidate)
        
        # Now we need to rebuild feature subsets
        clusters_with_features = {}
        for label, (cluster_candidates, _) in clusters.items():
            # Extract features for this cluster (simplified - just store for reference)
            clusters_with_features[label] = (cluster_candidates, [])
        
        return clusters_with_features
    
    def _create_level_cluster(
        self,
        cluster_id: int,
        candidates: list[HeadingCandidate],
        feature_subset: list,
    ) -> HeadingLevelCluster:
        """Create a HeadingLevelCluster from grouped candidates."""
        
        # Compute representative features
        font_sizes = []
        bolds = []
        caps_ratios = []
        gaps_above = []
        gaps_below = []
        alignments = []
        
        for candidate in candidates:
            evidence = candidate.evidence
            font_sizes.append(evidence.get("font_percentile", 50.0))
            bolds.append(evidence.get("is_bold", False))
            caps_ratios.append(evidence.get("caps_ratio", 0.0))
            gaps_above.append(evidence.get("gap_above", 0.0))
            gaps_below.append(evidence.get("gap_below", 0.0))
            alignments.append("left")  # Simplified
        
        rep_font_size = np.mean(font_sizes) if font_sizes else 50.0
        rep_bold = sum(bolds) / len(bolds) > 0.5 if bolds else False
        rep_caps = np.mean(caps_ratios) if caps_ratios else 0.0
        rep_gap_above = np.mean(gaps_above) if gaps_above else 0.0
        rep_gap_below = np.mean(gaps_below) if gaps_below else 0.0
        rep_alignment = alignments[0] if alignments else "left"
        
        # Compactness: how similar members are
        if len(candidates) > 1:
            # Simplified: based on font size variance
            font_variance = np.var(font_sizes) if len(font_sizes) > 1 else 0.0
            compactness = max(1.0 - (font_variance / 100.0), 0.0)
        else:
            compactness = 1.0
        
        return HeadingLevelCluster(
            cluster_id=f"cluster_{cluster_id}",
            heading_level=cluster_id + 1,  # Will be reordered
            candidate_ids=[c.heading_id for c in candidates],
            representative_font_size=float(rep_font_size),
            representative_bold=rep_bold,
            representative_caps_ratio=float(rep_caps),
            representative_gap_above=float(rep_gap_above),
            representative_gap_below=float(rep_gap_below),
            representative_alignment=rep_alignment,
            member_count=len(candidates),
            compactness_score=float(compactness),
        )
    
    def _create_single_level_cluster(
        self,
        candidates: list[HeadingCandidate],
        level: int,
    ) -> list[HeadingLevelCluster]:
        """Create a single cluster for all candidates."""
        
        if not candidates:
            return []
        
        cluster = HeadingLevelCluster(
            cluster_id="cluster_0",
            heading_level=level,
            candidate_ids=[c.heading_id for c in candidates],
            representative_font_size=np.mean([c.evidence.get("font_percentile", 50.0) for c in candidates]),
            representative_bold=any(c.evidence.get("is_bold", False) for c in candidates),
            representative_caps_ratio=np.mean([c.evidence.get("caps_ratio", 0.0) for c in candidates]),
            representative_gap_above=np.mean([c.evidence.get("gap_above", 0.0) for c in candidates]),
            representative_gap_below=np.mean([c.evidence.get("gap_below", 0.0) for c in candidates]),
            representative_alignment="left",
            member_count=len(candidates),
            compactness_score=1.0,
        )
        
        return [cluster]
    
    def _assign_heading_levels(
        self,
        clusters: list[HeadingLevelCluster],
    ) -> list[HeadingLevelCluster]:
        """
        Assign heading levels based on typography.
        
        Larger fonts (higher percentile) = lower level numbers (Level 1, etc).
        Smaller fonts = higher level numbers (Level 2, Level 3, etc).
        """
        
        # Sort by representative font size descending
        sorted_clusters = sorted(
            clusters,
            key=lambda c: c.representative_font_size,
            reverse=True,
        )
        
        # Assign levels
        for level, cluster in enumerate(sorted_clusters, start=1):
            cluster.heading_level = level
        
        return sorted_clusters
