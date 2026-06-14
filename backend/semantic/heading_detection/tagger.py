"""
Stage 3: Heading Candidate Tagging

Produces HeadingCandidate objects from scored blocks.

Does NOT assign ownership. Does NOT build hierarchy.
Only tags candidates with confidence scores.
"""

from __future__ import annotations

import logging
from typing import Optional

from backend.semantic.heading_detection.models import (
    HeadingScore,
    HeadingCandidate,
)

LOGGER = logging.getLogger(__name__)

# Thresholds for considering a block a candidate
# (These are TEMPORARY - subject to calibration)
TEMP_HEADING_SCORE_THRESHOLD = 0.40
TEMP_MIN_SECTION_PROBABILITY = 0.35


class HeadingCandidateTagger:
    """
    Tags heading candidates from scored blocks.
    
    Converts HeadingScore objects to HeadingCandidate objects.
    Does NOT filter or classify - just tags all viable candidates.
    """
    
    def __init__(
        self,
        heading_score_threshold: float = TEMP_HEADING_SCORE_THRESHOLD,
        min_section_probability: float = TEMP_MIN_SECTION_PROBABILITY,
    ):
        """Initialize tagger with (temporary) thresholds."""
        self.heading_score_threshold = heading_score_threshold
        self.min_section_probability = min_section_probability
    
    def tag_candidate(
        self,
        heading_score: HeadingScore,
        block_text: str,
        page_index: int,
        source_block_id: str | None = None,
    ) -> Optional[HeadingCandidate]:
        """
        Convert a HeadingScore to a HeadingCandidate.
        
        Returns None if score is below threshold, otherwise returns candidate.
        """
        
        # Check if meets minimum heading threshold
        if heading_score.heading_score < self.heading_score_threshold:
            return None
        
        # Tag as candidate
        candidate = HeadingCandidate(
            block_id=heading_score.block_id,
            text=block_text,
            page_index=page_index,
            heading_score=heading_score.heading_score,
            section_probability=heading_score.section_probability,
            entry_probability=heading_score.entry_probability,
            evidence=heading_score.evidence,
            source_block_id=source_block_id,
        )
        
        return candidate
    
    def tag_candidates(
        self,
        heading_scores: list[HeadingScore],
        block_map: dict[str, tuple[str, int]],  # block_id -> (text, page_index)
    ) -> tuple[list[HeadingCandidate], list[HeadingScore]]:
        """
        Tag multiple scoring results into candidates.
        
        Returns:
            (tagged_candidates, rejected_scores)
        """
        
        tagged_candidates = []
        rejected_scores = []
        
        for score in heading_scores:
            block_text, page_index = block_map.get(score.block_id, ("", 0))
            
            candidate = self.tag_candidate(
                heading_score=score,
                block_text=block_text,
                page_index=page_index,
                source_block_id=score.block_id,
            )
            
            if candidate is not None:
                tagged_candidates.append(candidate)
            else:
                rejected_scores.append(score)
        
        LOGGER.info(
            "Tagged %d candidates, rejected %d scores",
            len(tagged_candidates),
            len(rejected_scores),
        )
        
        return tagged_candidates, rejected_scores
