"""
Stage 5: Section Classifier Fusion

Integrates the existing section classifier as supporting evidence.

CRITICAL: The existing classifier does NOT make heading decisions.
It only provides additional evidence to boost confidence.

Example:
    heading_score = 0.76
    classifier: EXPERIENCE = 0.95
    → boost confidence slightly
    
    heading_score = 0.76
    classifier: UNKNOWN = 0.12
    → no boost
"""

from __future__ import annotations

import logging
from typing import Optional

from backend.semantic.heading_detection.models import (
    HeadingCandidate,
    SectionClassifierEvidence,
)

LOGGER = logging.getLogger(__name__)

# Temporary boost multipliers (placeholder)
TEMP_HIGH_CONFIDENCE_BOOST = 0.05  # +5% confidence if classifier is confident
TEMP_LOW_CONFIDENCE_BOOST = 0.0    # No boost if classifier is uncertain
TEMP_CONFIDENCE_THRESHOLD = 0.70   # Classifier confidence needed for boost


class SectionClassifierFusion:
    """
    Fuses existing section classifier predictions as supporting evidence.
    
    Does NOT allow classifier to make primary decisions.
    Uses classifier only to boost confidence when available.
    """
    
    def __init__(
        self,
        section_classifier_func: Optional[callable] = None,
        boost_multiplier: float = TEMP_HIGH_CONFIDENCE_BOOST,
        confidence_threshold: float = TEMP_CONFIDENCE_THRESHOLD,
    ):
        """
        Initialize fusion engine.
        
        Args:
            section_classifier_func: Function that classifies heading text
                                   Returns dict[str, float] (label -> confidence)
            boost_multiplier: How much to boost confidence (0.0-0.1 typical)
            confidence_threshold: Min classifier confidence needed for boost
        """
        self.section_classifier_func = section_classifier_func
        self.boost_multiplier = boost_multiplier
        self.confidence_threshold = confidence_threshold
    
    def fuse_candidate(
        self,
        candidate: HeadingCandidate,
    ) -> tuple[HeadingCandidate, Optional[SectionClassifierEvidence]]:
        """
        Fuse classifier evidence with a heading candidate.
        
        Returns:
            (updated_candidate, evidence_used)
        """
        
        if self.section_classifier_func is None:
            return candidate, None
        
        # Get classifier prediction
        try:
            prediction = self.section_classifier_func(candidate.text)
        except Exception as e:
            LOGGER.warning("Section classifier failed for '%s': %s", candidate.text, e)
            return candidate, None
        
        if not prediction or not isinstance(prediction, dict):
            return candidate, None
        
        # Find best prediction
        best_label = max(prediction.items(), key=lambda x: x[1], default=("UNKNOWN", 0.0))
        best_label_name, best_confidence = best_label
        
        # Create evidence record
        evidence = SectionClassifierEvidence(
            classifier_prediction=best_label_name,
            classifier_confidence=float(best_confidence),
            boost_applied=0.0,
        )
        
        # Apply boost if classifier is confident
        if best_confidence >= self.confidence_threshold:
            boost = self.boost_multiplier * best_confidence
            evidence.boost_applied = float(boost)
            
            # Update candidate heading score
            updated_score = min(
                candidate.heading_score + boost,
                1.0,
            )
            candidate.heading_score = float(updated_score)
            
            # Also boost section probability if classified as known section type
            if best_label_name != "UNKNOWN":
                updated_section_prob = min(
                    candidate.section_probability + (boost * 0.5),
                    1.0,
                )
                candidate.section_probability = float(updated_section_prob)
        
        return candidate, evidence
    
    def fuse_candidates(
        self,
        candidates: list[HeadingCandidate],
    ) -> tuple[list[HeadingCandidate], list[SectionClassifierEvidence]]:
        """
        Fuse classifier evidence with multiple candidates.
        
        Returns:
            (updated_candidates, evidence_records)
        """
        
        updated_candidates = []
        evidence_records = []
        
        for candidate in candidates:
            updated_candidate, evidence = self.fuse_candidate(candidate)
            updated_candidates.append(updated_candidate)
            
            if evidence is not None:
                evidence_records.append(evidence)
        
        LOGGER.info(
            "Fused %d candidates with classifier evidence (%d boosts applied)",
            len(candidates),
            len([e for e in evidence_records if e.boost_applied > 0]),
        )
        
        return updated_candidates, evidence_records
