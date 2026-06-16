"""
Data models for entry-level semantic assembly.

Represents roles, entry boundaries, and hierarchical structure at entry level.
All models are deterministic and fully traceable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class RoleType(str, Enum):
    """Types of roles detected in entries."""
    ORGANIZATION = "organization"
    ROLE_TITLE = "role_title"
    DATE_RANGE = "date_range"
    LOCATION = "location"
    BULLET = "bullet"
    SECTION_HEADING = "section_heading"


class EntryType(str, Enum):
    """Types of entries detected in sections."""
    EXPERIENCE = "experience"
    EDUCATION = "education"
    PROJECT = "project"
    ACHIEVEMENT = "achievement"
    UNKNOWN = "unknown"


class RoleCandidate(BaseModel):
    """Detected role instance within a block."""
    
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    
    role_id: str = Field(default_factory=lambda: f"role_{uuid4().hex}")
    role_type: RoleType
    
    # Content
    text: str                             # Matched text
    block_id: str                         # Parent block ID
    
    # Scoring
    confidence: float = Field(ge=0.0, le=1.0)
    confidence_reason: str = ""           # Why confident
    
    # Evidence breakdown
    typography_score: float = Field(ge=0.0, le=1.0)  # Font signals (size, bold)
    lexical_score: float = Field(ge=0.0, le=1.0)    # Pattern/keyword match quality
    contextual_score: float = Field(ge=0.0, le=1.0) # Neighbor boost
    
    # Traceability
    reasoning_signals: list[str] = Field(default_factory=list)
    # Examples: ["bold_flag", "date_regex_match", "keyword_match", "font_size_large"]
    
    evidence_references: list[str] = Field(default_factory=list)
    # IDs of supporting evidence (e.g., matched patterns)
    
    # Ambiguity handling
    ambiguity_markers: list[str] = Field(default_factory=list)
    # Examples: ["PARTIAL_ORG_NAME", "UNCLEAR_DATE", "MULTIPLE_MATCHES"]
    
    # Provenance
    trace_id: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class EntryBoundaryCandidate(BaseModel):
    """Hypothesis of entry boundaries within a section."""
    
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    
    boundary_id: str = Field(default_factory=lambda: f"boundary_{uuid4().hex}")
    entry_id: str = Field(default_factory=lambda: f"entry_{uuid4().hex}")
    section_id: str
    
    # Boundary location
    start_block_index: int                # First block index of entry (0-based)
    end_block_index: int                  # Last block index of entry (inclusive)
    
    # Confidence scores
    boundary_confidence: float = Field(ge=0.0, le=1.0)
    internal_coherence_score: float = Field(ge=0.0, le=1.0)
    
    # Signal breakdown
    signals: dict[str, float] = Field(default_factory=dict)
    # Examples: {"title_detected": 0.8, "spacing_gap_below": 0.9, "metadata_present": 0.7}
    
    title_score: float = Field(default=0.0, ge=0.0, le=1.0)
    spacing_score: float = Field(default=0.0, ge=0.0, le=1.0)
    typography_score: float = Field(default=0.0, ge=0.0, le=1.0)
    metadata_score: float = Field(default=0.0, ge=0.0, le=1.0)
    
    # Ambiguity handling
    ambiguity_markers: list[str] = Field(default_factory=list)
    # Examples: ["UNCLEAR_END_BOUNDARY", "NO_METADATA", "OVERLAPS_WITH_ADJACENT"]
    
    reason_codes: list[str] = Field(default_factory=list)
    # Why boundary was detected
    
    # Traceability
    trace_id: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class CohesionSignals:
    """Signals for entry internal semantic coherence."""
    
    indentation_consistency: float         # 0.0-1.0: consistency of indentation levels
    typography_consistency: float          # 0.0-1.0: font size consistency
    timeline_continuity: float             # 0.0-1.0: date progression makes sense
    bullet_structure: float                # 0.0-1.0: bullets well-formed and grouped
    organization_proximity: float          # 0.0-1.0: org close to title
    lexical_similarity: float              # 0.0-1.0: blocks share vocabulary


class BlockContinuationTrace(BaseModel):
    """Trace record for a single block evaluation during entry extension."""
    
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    
    block_index: int
    block_text_preview: str
    
    # Scores
    spacing_score: float
    indentation_score: float
    typography_score: float
    content_signal_score: float
    streak_bonus: float
    total_block_score: float
    
    # State snapshot
    running_confidence_before: float
    running_confidence_after: float
    bullet_chain_length: int
    indent_streak: int
    
    # Decision
    attached: bool
    reject_reason: str = ""
    veto_signal: str = ""


class EntryExtensionTrace(BaseModel):
    """Complete trace for one entry's extension from anchor."""
    
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    
    anchor_block_index: int
    anchor_text: str
    anchor_confidence: float
    
    block_traces: list[BlockContinuationTrace] = Field(default_factory=list)
    
    final_block_count: int
    final_running_confidence: float
    termination_reason: str


class BulletGroup(BaseModel):
    """A contiguous sequence of bullet blocks owned by one entry."""
    
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    
    group_id: str = Field(default_factory=lambda: f"bullet_group_{uuid4().hex}")
    entry_id: str
    block_indices: list[int]          # Ordered block indices
    bullet_type: str                  # "marker" | "numbered" | "mixed"
    indentation_level: float          # Avg x0 of bullet blocks
    indentation_consistency: float    # 0.0-1.0
    typography_consistency: float     # 0.0-1.0 (font uniformity)
    block_count: int
    confidence: float                 # Group-level coherence confidence


class ParagraphGroup(BaseModel):
    """A contiguous sequence of paragraph blocks."""
    
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    
    group_id: str = Field(default_factory=lambda: f"paragraph_group_{uuid4().hex}")
    entry_id: str
    block_indices: list[int]
    position: str                     # "pre_bullets" | "post_bullets" | "standalone"
    typography_consistency: float
    total_char_count: int
    confidence: float


class EntryInterior(BaseModel):
    """Reconstructed interior structure of a single entry."""
    
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    
    entry_id: str
    
    # Metadata cluster (org + role + date + location)
    metadata_block_indices: list[int] = Field(default_factory=list)
    metadata_span: list[int] = Field(default_factory=list)  # [first_idx, last_idx]
    
    # Content groups
    bullet_groups: list[BulletGroup] = Field(default_factory=list)
    paragraph_groups: list[ParagraphGroup] = Field(default_factory=list)
    fragment_indices: list[int] = Field(default_factory=list)        # Unclassified short blocks
    
    # Structural metrics
    has_metadata: bool = False
    has_bullets: bool = False
    has_paragraphs: bool = False
    interior_completeness: float = 0.0       # 0.0-1.0
    
    # Trace/classification mapping
    classification_trace: dict[str, str] = Field(default_factory=dict)  # str(block_index) -> classification label


class BulletGroupTrace(BaseModel):
    """Trace record for bullet group assembly."""
    
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    
    group_id: str
    start_block_index: int
    end_block_index: int
    blocks_evaluated: int
    blocks_accepted: int
    flush_reason: str           # "NON_BULLET" | "GAP_BREAK" | "INDENT_BREAK" | "ANCHOR_HIT" | "CAP"
    indentation_values: list[float] = Field(default_factory=list)
    font_sizes: list[float] = Field(default_factory=list)


class InteriorTrace(BaseModel):
    """Full trace of interior reconstruction for one entry."""
    
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    
    entry_id: str
    block_classifications: dict[str, str] = Field(default_factory=dict)     # str(idx) -> classification
    bullet_group_traces: list[BulletGroupTrace] = Field(default_factory=list)
    paragraph_group_count: int = 0
    metadata_span: list[int] = Field(default_factory=list)
    coherence_signals: dict[str, float] = Field(default_factory=dict)
    coherence_score: float = 0.0
    ambiguity_flags: list[str] = Field(default_factory=list)


class SemanticEntryCandidate(BaseModel):
    """Complete entry hypothesis with all detected semantics."""
    
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    
    entry_id: str
    entry_type: EntryType = EntryType.UNKNOWN
    section_id: str
    
    # Boundary information
    start_block_index: int
    end_block_index: int
    
    # Detected roles
    organization_roles: list[RoleCandidate] = Field(default_factory=list)
    role_title_roles: list[RoleCandidate] = Field(default_factory=list)
    date_range_roles: list[RoleCandidate] = Field(default_factory=list)
    location_roles: list[RoleCandidate] = Field(default_factory=list)
    bullet_roles: list[RoleCandidate] = Field(default_factory=list)
    
    # Block-level ownership (block_id -> confidence)
    block_ownership: dict[str, float] = Field(default_factory=dict)
    
    # Confidence breakdown
    overall_confidence: float = Field(ge=0.0, le=1.0)
    boundary_confidence: float = Field(ge=0.0, le=1.0)
    coherence_score: float = Field(ge=0.0, le=1.0)
    
    # Coherence signal breakdown
    coherence_signals: dict[str, float] = Field(default_factory=dict)
    # Will be populated with CohesionSignals values as dict
    
    # Ambiguity and reasoning
    ambiguity_markers: list[str] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    
    # Continuation debugging trace
    extension_trace: EntryExtensionTrace | None = None
    
    # Interior structural reconstruction
    interior: EntryInterior | None = None
    
    # Traceability
    trace_id: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class OwnershipCandidate(BaseModel):
    """Which entry does a block belong to?"""
    
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    
    ownership_id: str = Field(default_factory=lambda: f"ownership_{uuid4().hex}")
    block_id: str
    entry_id: str
    
    # Confidence
    ownership_confidence: float = Field(ge=0.0, le=1.0)
    
    # Evidence breakdown
    position_score: float = Field(ge=0.0, le=1.0)         # Distance to entry anchor
    semantic_score: float = Field(ge=0.0, le=1.0)         # Lexical similarity
    typography_score: float = Field(ge=0.0, le=1.0)       # Font match
    structural_score: float = Field(ge=0.0, le=1.0)       # Indentation match
    
    # Ambiguity
    ambiguity_markers: list[str] = Field(default_factory=list)
    
    # Traceability
    trace_id: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ContinuationAnalysis(BaseModel):
    """Analysis of continuation between two blocks."""
    
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
    
    continuation_score: float = Field(ge=0.0, le=1.0)
    base_score: float = Field(ge=0.0, le=1.0)
    distance: float                       # Points between blocks
    decay_factor: float                   # Applied decay multiplier
    
    penalties: list[str] = Field(default_factory=list)
    # Examples: ["METADATA_TRANSITION", "TOPIC_SHIFT", "FONT_SIZE_INCREASE"]
    
    veto_reason: str = ""                 # If continuation vetoed, why
    
    reasoning: dict[str, Any] = Field(default_factory=dict)
