"""
Heading Detection System - Core Data Models

These models represent the complete data flow through the heading detection pipeline.
Each model stores probabilistic scores, never binary decisions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


# ============================================================================
# TYPOGRAPHY FEATURES
# ============================================================================

@dataclass
class TypographyFeatures:
    """Font and text styling characteristics of a block."""
    
    font_size_mean: float
    font_size_max: float
    font_size_percentile: float  # 0-100 relative to document
    
    is_bold: bool
    is_italic: bool
    
    font_family: str | None = None
    font_family_change: bool = False  # Changed from previous block
    
    caps_ratio: float = 0.0
    
    text_color: str | None = None
    color_change: bool = False  # Changed from previous block
    
    letter_spacing_estimate: float = 0.0


# ============================================================================
# STRUCTURAL FEATURES
# ============================================================================

@dataclass
class StructuralFeatures:
    """Geometry and layout characteristics of a block."""
    
    gap_above: float  # Space before block
    gap_below: float  # Space after block
    
    block_height: float
    
    line_count: int
    span_count: int
    
    avg_line_height: float


# ============================================================================
# POSITIONAL FEATURES
# ============================================================================

@dataclass
class PositionalFeatures:
    """Location and alignment characteristics of a block."""
    
    x0: float  # Left edge
    x1: float  # Right edge
    y0: float  # Top edge
    y1: float  # Bottom edge
    
    page_index: int
    column_id: int | None = None  # Which column if multi-column layout
    
    alignment_bucket: str = "left"  # "left", "center", "right", "justified"


# ============================================================================
# TEXT SHAPE FEATURES (NOT SEMANTIC)
# ============================================================================

@dataclass
class TextShapeFeatures:
    """Pure text statistics, no semantic understanding."""
    
    word_count: int
    character_count: int
    
    ends_with_colon: bool
    
    contains_email: bool
    contains_url: bool
    contains_phone: bool
    
    contains_bullet: bool
    contains_date_pattern: bool
    
    punctuation_ratio: float  # 0-1
    digit_ratio: float  # 0-1


# ============================================================================
# NEIGHBOR FEATURES
# ============================================================================

@dataclass
class NeighborFeatures:
    """Characteristics of adjacent blocks (extremely important for heading detection)."""
    
    previous_gap: float | None = None
    next_gap: float | None = None
    
    previous_font_size: float | None = None
    next_font_size: float | None = None
    
    previous_bold: bool | None = None
    next_bold: bool | None = None
    
    previous_alignment: str | None = None
    next_alignment: str | None = None


# ============================================================================
# AGGREGATED BLOCK FEATURES
# ============================================================================

@dataclass
class BlockFeatures:
    """
    Complete feature extraction result for a single block.
    
    This is the output of Stage 1: FeatureExtractor.
    Every block receives a complete feature set.
    """
    
    block_id: str
    text: str
    page_index: int
    
    typography: TypographyFeatures
    structural: StructuralFeatures
    positional: PositionalFeatures
    text_shape: TextShapeFeatures
    neighbor: NeighborFeatures
    
    # Document-wide statistics (for normalization)
    doc_font_size_mean: float = 0.0
    doc_font_size_max: float = 0.0
    doc_gap_mean: float = 0.0
    doc_gap_max: float = 0.0


# ============================================================================
# HEADING SCORING OUTPUT
# ============================================================================

@dataclass
class HeadingScore:
    """
    Probabilistic scoring output for a block.
    
    This is the output of Stage 2: HeadingScorer.
    Never binary. Every block gets a complete score.
    """
    
    block_id: str
    
    # Component scores (0-1)
    typography_score: float
    spacing_score: float
    shape_score: float
    position_score: float
    
    # Weighted aggregate
    heading_score: float
    
    # Probability distributions
    heading_probability: float  # P(this is a heading)
    section_probability: float  # P(this is a section header specifically)
    entry_probability: float    # P(this is an entry label like "Job Title")
    
    # Component breakdown for debugging
    evidence: dict[str, float] = field(default_factory=dict)


# ============================================================================
# HEADING CANDIDATE TAGGING
# ============================================================================

class HeadingCandidate(BaseModel):
    """
    Tagged heading candidate with all confidence information.
    
    This is the output of Stage 3: HeadingCandidateTagger.
    Does NOT assign ownership. Only tags candidates with scores.
    """
    
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    
    block_id: str
    heading_id: str = Field(default_factory=lambda: f"heading_{uuid4().hex}")
    
    text: str
    page_index: int
    
    # Probability scores (never binary decisions)
    heading_score: float
    section_probability: float
    entry_probability: float
    
    # Clustering information (populated in Stage 4)
    heading_level: int | None = None  # 1, 2, 3... assigned by clustering
    cluster_id: str | None = None      # Cluster identifier
    
    # Supporting evidence
    evidence: dict[str, float] = Field(default_factory=dict)
    
    # Lineage
    source_block_id: str | None = None


# ============================================================================
# HEADING LEVEL CLUSTERING
# ============================================================================

@dataclass
class HeadingLevelCluster:
    """
    Discovered heading level cluster (e.g., Level 1, Level 2).
    
    This is the output of Stage 4: GlobalHeadingClusterer.
    No semantic understanding - pure geometry and typography.
    """
    
    heading_level: int
    
    # Cluster characteristics
    representative_font_size: float
    representative_bold: bool
    representative_caps_ratio: float
    representative_gap_above: float
    representative_gap_below: float
    representative_alignment: str
    
    # Cluster identification
    cluster_id: str = field(default_factory=lambda: f"cluster_{uuid4().hex}")
    
    # Members of this cluster
    candidate_ids: list[str] = field(default_factory=list)
    
    # Cluster statistics
    member_count: int = 0
    compactness_score: float = 0.0  # How tightly clustered members are


# ============================================================================
# SECTION CLASSIFIER FUSION
# ============================================================================

@dataclass
class SectionClassifierEvidence:
    """
    Evidence from the existing section classifier.
    Used to boost confidence, NOT to make primary decisions.
    """
    
    classifier_prediction: str | None = None  # e.g., "EXPERIENCE", "EDUCATION"
    classifier_confidence: float = 0.0
    boost_applied: float = 0.0  # Confidence boost applied


# ============================================================================
# FINAL DETECTION RESULT
# ============================================================================

class HeadingDetectionResult(BaseModel):
    """
    Complete output of the heading detection system.
    
    This is the final output after all 5 stages.
    Contains only candidates, scores, levels, clusters, and evidence.
    Does NOT contain:
    - Section ownership
    - Entry ownership
    - Continuation logic
    - Section reconstruction
    - Semantic hierarchy
    """
    
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    
    document_id: str
    
    # All candidates with scores and cluster assignments
    candidates: list[HeadingCandidate] = Field(default_factory=list)
    
    # Discovered heading levels
    heading_level_clusters: list[dict] = Field(default_factory=list)
    
    # Summary statistics
    total_blocks_processed: int = 0
    candidate_count: int = 0
    cluster_count: int = 0
    
    # Metadata
    metadata: dict = Field(default_factory=dict)
