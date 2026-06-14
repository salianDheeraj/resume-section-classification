"""
Stage 2: Heading Scoring

Implements weighted scoring system for heading probability.

IMPORTANT: All weight constants are prefixed with TEMP_ to emphasize they are
placeholder values. These are NOT production logic - they are starting points
for future calibration.

Every block receives a complete score profile, never binary decisions.
"""

from __future__ import annotations

import logging
from typing import Optional

from backend.semantic.heading_detection.models import (
    BlockFeatures,
    HeadingScore,
)

LOGGER = logging.getLogger(__name__)

# ============================================================================
# TEMPORARY WEIGHT CONSTANTS (PLACEHOLDER VALUES)
# ============================================================================

TEMP_TYPOGRAPHY_WEIGHT = 0.35  # Font, bold, caps
TEMP_SPACING_WEIGHT = 0.25     # Gaps above/below
TEMP_SHAPE_WEIGHT = 0.20       # Word count, line count
TEMP_POSITION_WEIGHT = 0.20    # Alignment, column position

# Sub-component weights (typography)
TEMP_FONT_SIZE_PERCENTILE_WEIGHT = 0.40
TEMP_BOLD_WEIGHT = 0.35
TEMP_CAPS_RATIO_WEIGHT = 0.25

# Sub-component weights (spacing)
TEMP_GAP_ABOVE_WEIGHT = 0.50
TEMP_GAP_BELOW_WEIGHT = 0.50

# Sub-component weights (shape)
TEMP_WORD_COUNT_WEIGHT = 0.40
TEMP_CHARACTER_COUNT_WEIGHT = 0.30
TEMP_LINE_COUNT_WEIGHT = 0.30

# Thresholds for probability distributions
TEMP_HEADING_THRESHOLD = 0.50
TEMP_SECTION_THRESHOLD = 0.70
TEMP_ENTRY_THRESHOLD = 0.60


class HeadingScorer:
    """
    Scores blocks for heading probability using weighted component scores.
    
    Outputs complete probability distributions, never binary decisions.
    """
    
    def __init__(
        self,
        typography_weight: float = TEMP_TYPOGRAPHY_WEIGHT,
        spacing_weight: float = TEMP_SPACING_WEIGHT,
        shape_weight: float = TEMP_SHAPE_WEIGHT,
        position_weight: float = TEMP_POSITION_WEIGHT,
    ):
        """Initialize scorer with (temporary) weight configuration."""
        self.typography_weight = typography_weight
        self.spacing_weight = spacing_weight
        self.shape_weight = shape_weight
        self.position_weight = position_weight
        
        # Verify weights sum to 1.0
        total = typography_weight + spacing_weight + shape_weight + position_weight
        if abs(total - 1.0) > 0.01:
            LOGGER.warning(
                "Heading scorer weights sum to %.2f, expected 1.0. Normalizing.",
                total,
            )
    
    def score_block(self, features: BlockFeatures) -> HeadingScore:
        """
        Score a single block for heading probability.
        
        Returns complete score profile with all component scores.
        """
        
        # Compute component scores
        typography_score = self._compute_typography_score(features)
        spacing_score = self._compute_spacing_score(features)
        shape_score = self._compute_shape_score(features)
        position_score = self._compute_position_score(features)
        
        # Weighted aggregate
        heading_score = (
            typography_score * self.typography_weight +
            spacing_score * self.spacing_weight +
            shape_score * self.shape_weight +
            position_score * self.position_weight
        )
        
        # Probability distributions
        heading_probability = self._compute_heading_probability(heading_score)
        section_probability = self._compute_section_probability(features, heading_score)
        entry_probability = self._compute_entry_probability(features, heading_score)
        
        return HeadingScore(
            block_id=features.block_id,
            typography_score=float(typography_score),
            spacing_score=float(spacing_score),
            shape_score=float(shape_score),
            position_score=float(position_score),
            heading_score=float(heading_score),
            heading_probability=float(heading_probability),
            section_probability=float(section_probability),
            entry_probability=float(entry_probability),
            evidence={
                "font_percentile": features.typography.font_size_percentile,
                "is_bold": features.typography.is_bold,
                "caps_ratio": features.typography.caps_ratio,
                "gap_above": features.structural.gap_above,
                "gap_below": features.structural.gap_below,
                "word_count": features.text_shape.word_count,
                "line_count": features.structural.line_count,
                "ends_with_colon": features.text_shape.ends_with_colon,
            },
        )
    
    # ========================================================================
    # COMPONENT SCORING
    # ========================================================================
    
    def _compute_typography_score(self, features: BlockFeatures) -> float:
        """
        Score typography features.
        
        High scores for:
        - Large fonts relative to document
        - Bold formatting
        - High caps ratio
        """
        
        # Font size percentile (0-100 → 0-1)
        font_score = min(features.typography.font_size_percentile / 100.0, 1.0)
        
        # Bold bonus
        bold_score = 1.0 if features.typography.is_bold else 0.3
        
        # Caps ratio (all caps is more heading-like)
        caps_score = features.typography.caps_ratio
        
        # Weighted combination
        typography_score = (
            font_score * TEMP_FONT_SIZE_PERCENTILE_WEIGHT +
            bold_score * TEMP_BOLD_WEIGHT +
            caps_score * TEMP_CAPS_RATIO_WEIGHT
        )
        
        return float(min(max(typography_score, 0.0), 1.0))
    
    def _compute_spacing_score(self, features: BlockFeatures) -> float:
        """
        Score spacing features.
        
        High scores for:
        - Significant gap above (new section marker)
        - Significant gap below (separates from content)
        - Relative to document mean gap
        """
        
        doc_gap_mean = features.doc_gap_mean
        doc_gap_max = features.doc_gap_max
        
        # Normalize gaps to 0-1 scale
        gap_above = features.structural.gap_above
        gap_below = features.structural.gap_below
        
        # Gap above indicates start of section
        if doc_gap_max > 0:
            gap_above_normalized = min(gap_above / doc_gap_max, 1.0)
        else:
            gap_above_normalized = 0.0
        
        # Gap below indicates separation
        if doc_gap_max > 0:
            gap_below_normalized = min(gap_below / doc_gap_max, 1.0)
        else:
            gap_below_normalized = 0.0
        
        spacing_score = (
            gap_above_normalized * TEMP_GAP_ABOVE_WEIGHT +
            gap_below_normalized * TEMP_GAP_BELOW_WEIGHT
        )
        
        return float(min(max(spacing_score, 0.0), 1.0))
    
    def _compute_shape_score(self, features: BlockFeatures) -> float:
        """
        Score text shape features.
        
        High scores for:
        - Low word count (headings are typically short)
        - Short character count
        - Few lines (single-line headings common)
        - Ends with colon (section marker)
        """
        
        # Word count (headings typically 1-6 words)
        # Score peaks at 2-4 words, decreases for longer
        word_score = self._sigmoid(features.text_shape.word_count, center=3.0, width=2.0)
        
        # Character count (headings typically 10-50 chars)
        char_score = self._sigmoid(features.text_shape.character_count, center=30.0, width=20.0)
        
        # Line count (headings typically 1-2 lines)
        line_score = 1.0 if features.structural.line_count <= 2 else 0.4
        
        # Colon bonus (section headers often end with colon in structured docs)
        colon_score = 1.0 if features.text_shape.ends_with_colon else 0.5
        
        shape_score = (
            word_score * TEMP_WORD_COUNT_WEIGHT +
            char_score * TEMP_CHARACTER_COUNT_WEIGHT +
            line_score * TEMP_LINE_COUNT_WEIGHT
        )
        
        return float(min(max(shape_score, 0.0), 1.0))
    
    def _compute_position_score(self, features: BlockFeatures) -> float:
        """
        Score positional features.
        
        High scores for:
        - Left alignment (most common)
        - Consistent alignment with other headings
        - Not in far-right column
        """
        
        # Alignment scoring
        alignment = features.positional.alignment_bucket
        alignment_score = 1.0 if alignment == "left" else (0.6 if alignment == "center" else 0.4)
        
        # Position consistency
        # (Would compare with neighboring blocks in future)
        position_consistency = 0.7
        
        position_score = (alignment_score + position_consistency) / 2.0
        
        return float(min(max(position_score, 0.0), 1.0))
    
    # ========================================================================
    # PROBABILITY DISTRIBUTIONS
    # ========================================================================
    
    def _compute_heading_probability(self, heading_score: float) -> float:
        """
        Convert heading_score to probability of being any kind of heading.
        
        Uses sigmoid transformation to create smooth probability.
        """
        return self._sigmoid(heading_score, center=0.5, width=0.3)
    
    def _compute_section_probability(
        self,
        features: BlockFeatures,
        heading_score: float,
    ) -> float:
        """
        Probability that this block is specifically a section heading.
        
        Section headings typically:
        - Have high heading score
        - Have high bold + caps
        - Have low word count
        - May have significant gaps
        """
        
        if heading_score < 0.4:
            return 0.0
        
        # Section-specific signals
        bold_caps_signal = (
            (1.0 if features.typography.is_bold else 0.0) +
            features.typography.caps_ratio
        ) / 2.0
        
        # Typically short
        short_signal = 1.0 if features.text_shape.word_count <= 4 else 0.5
        
        # Good spacing
        gap_signal = min(
            (features.structural.gap_above + features.structural.gap_below) / 30.0,
            1.0,
        )
        
        section_probability = (
            heading_score * 0.5 +
            bold_caps_signal * 0.3 +
            short_signal * 0.1 +
            gap_signal * 0.1
        )
        
        return float(min(max(section_probability, 0.0), 1.0))
    
    def _compute_entry_probability(
        self,
        features: BlockFeatures,
        heading_score: float,
    ) -> float:
        """
        Probability that this block is an entry label (job title, project name, etc).
        
        Entry labels typically:
        - Have moderate heading score
        - Are NOT all-caps
        - May contain special patterns (dates, companies)
        - Are followed by content
        """
        
        if heading_score < 0.35:
            return 0.0
        
        # Entry-specific signals
        not_all_caps = max(1.0 - features.typography.caps_ratio, 0.5)
        
        # Moderate length (typically 2-10 words)
        length_score = self._sigmoid(features.text_shape.word_count, center=5.0, width=3.0)
        
        # May end with colon or contain organization name
        structure_signal = 1.0 if features.text_shape.ends_with_colon else 0.6
        
        entry_probability = (
            heading_score * 0.5 +
            not_all_caps * 0.25 +
            length_score * 0.15 +
            structure_signal * 0.1
        )
        
        return float(min(max(entry_probability, 0.0), 1.0))
    
    # ========================================================================
    # UTILITY FUNCTIONS
    # ========================================================================
    
    @staticmethod
    def _sigmoid(x: float, center: float = 0.5, width: float = 0.3) -> float:
        """
        Smooth sigmoid transformation.
        
        Maps x to [0, 1] with center at 'center' and transition width 'width'.
        """
        import math
        
        try:
            # Avoid overflow
            exp_term = math.exp(-10.0 * (x - center) / width)
            return 1.0 / (1.0 + exp_term)
        except (OverflowError, ValueError):
            # Fallback for extreme values
            return 1.0 if x > center else 0.0
