"""
Confidence signal definitions.

Signals are explicit and descriptive; not opaque.
"""
from enum import Enum


class ConfidenceSignal(str, Enum):
    ALIGNMENT_MATCH = "alignment_match"
    TYPOGRAPHY_SIMILARITY = "typography_similarity"
    SPACING_SIMILARITY = "spacing_similarity"
    CONTINUATION_PERSISTENCE = "continuation_persistence"
    HEADING_ASSOCIATION = "heading_association"
    BULLET_CONTINUITY = "bullet_continuity"


__all__ = [s.name for s in ConfidenceSignal]
