"""
Heading Detection Subsystem - Standalone Detection Pipeline

This module is the sole responsibility of identifying likely headings and assigning
confidence scores to all blocks. It does NOT:
- Make binary decisions
- Build section ownership
- Propagate section information
- Reconstruct document hierarchy
- Handle entry ownership

All outputs are probabilistic scores suitable for future systems to reinterpret.
"""

from backend.semantic.heading_detection.models import (
    BlockFeatures,
    HeadingScore,
    HeadingCandidate,
    HeadingLevelCluster,
    HeadingDetectionResult,
    SectionClassifierEvidence,
)
from backend.semantic.heading_detection.extractor import FeatureExtractor
from backend.semantic.heading_detection.scorer import HeadingScorer
from backend.semantic.heading_detection.tagger import HeadingCandidateTagger
from backend.semantic.heading_detection.clusterer import GlobalHeadingClusterer
from backend.semantic.heading_detection.fusion import SectionClassifierFusion
from backend.semantic.heading_detection.pipeline import HeadingDetectionPipeline
from backend.semantic.heading_detection.validation import (
    FeatureValidationExporter,
    validate_feature_extraction,
)

__all__ = [
    "BlockFeatures",
    "HeadingScore",
    "HeadingCandidate",
    "HeadingLevelCluster",
    "HeadingDetectionResult",
    "SectionClassifierEvidence",
    "FeatureExtractor",
    "HeadingScorer",
    "HeadingCandidateTagger",
    "GlobalHeadingClusterer",
    "SectionClassifierFusion",
    "HeadingDetectionPipeline",
    "FeatureValidationExporter",
    "validate_feature_extraction",
]
