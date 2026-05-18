"""Minimal aggressive section boundary detection - deterministic heuristics only."""

from backend.models import CandidateHeading, Block, Page


def is_aggressive_section_boundary(heading: CandidateHeading, block: Block, page: Page) -> bool:
    """
    Determine if a heading should trigger aggressive section boundary reset.
    
    Conservative heuristic: allow resets only for high-confidence boundaries.
    
    Args:
        heading: Candidate heading to evaluate
        block: Block associated with heading
        page: Page containing block
        
    Returns:
        True if heading should trigger aggressive reset, False otherwise
    """
    if not heading.reason_codes:
        return False
    
    # EXACT_MATCH always triggers (high confidence)
    if "EXACT_MATCH" in heading.reason_codes:
        return True
    
    # LEXICAL_MATCH only triggers if not at page bottom (avoid footer noise)
    if "LEXICAL_MATCH" in heading.reason_codes:
        if page.height is None:
            return False
        # Reject if heading is in bottom 10% of page (likely footer)
        threshold = 0.9 * page.height
        if heading.bbox.y0 >= threshold:
            return False
        return True
    
    # FONT_CUE with high score (0.75+) triggers if not at page bottom
    if "FONT_CUE" in heading.reason_codes and heading.score >= 0.75:
        if page.height is None:
            return False
        # Reject if heading is in bottom 10% of page
        threshold = 0.9 * page.height
        if heading.bbox.y0 >= threshold:
            return False
        return True
    
    # All other codes are conservative - don't trigger
    return False


__all__ = ["is_aggressive_section_boundary"]
