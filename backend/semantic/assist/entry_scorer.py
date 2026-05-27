from __future__ import annotations

import logging

LOGGER = logging.getLogger(__name__)

class EntryBoundaryScorer:
    """
    Bounded ML scorer that arbitrates challenging entry boundary transition decisions.
    Integrates a clean, deterministic heuristic fallback.
    """

    @classmethod
    def score_transition(
        cls, 
        prev_block_text: str, 
        curr_block_text: str, 
        gap_y: float
    ) -> float:
        """
        Calculates a probability score indicating whether the transition represents
        the start of a new entry boundary (1.0 = highly likely new entry, 0.0 = continuation).
        """
        # Hard deterministic fallback logic
        # 1. Large gap
        if gap_y > 40.0:
            return 0.90
        
        # 2. Text indicates new date range or organizational anchor
        prev_text = prev_block_text.lower()
        curr_text = curr_block_text.lower()
        
        if "present" in curr_text or "20" in curr_text or "19" in curr_text:
            if "•" not in curr_text and "-" not in curr_text:
                return 0.85
                
        # Defaults to continuation score
        return 0.10
