"""
Confidence penalty definitions.
"""
from enum import Enum


class ConfidencePenalty(str, Enum):
    MICRO_GAP_BOUNDARY = "micro_gap_boundary"
    VECTOR_DIVIDER_CROSSING = "vector_divider_crossing"
    WEAK_ALIGNMENT_SHIFT = "weak_alignment_shift"
    AMBIGUITY_OVERLAP = "ambiguity_overlap"
    CONTINUATION_DECAY = "continuation_decay"


__all__ = [p.name for p in ConfidencePenalty]
