"""
Entry-centric inspection models for human review and debugging.

Purpose:
- Immutable snapshots of entry state for inspection
- Mutation history tracking (immutable)
- Ambiguity analysis breakdown
- Confidence component breakdown
- Timeline state captures

All models frozen/immutable to prevent accidental modifications.
No mutation of inspection state; only queries and replay.
"""

from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


class AmbiguityReason(str, Enum):
    """Reasons entry marked as ambiguous"""

    MULTIPLE_POSSIBLE_LABELS = "multiple_possible_labels"
    FORMATTING_AMBIGUITY = "formatting_ambiguity"
    UNCLEAR_BOUNDARY = "unclear_boundary"
    CONFLICTING_SIGNALS = "conflicting_signals"
    PARSER_UNCERTAIN = "parser_uncertain"
    HUMAN_FLAGGED = "human_flagged"


class ConfidenceComponent(str, Enum):
    """Components contributing to confidence score"""

    SEMANTIC_ALIGNMENT = "semantic_alignment"
    FORMATTING_CONSISTENCY = "formatting_consistency"
    ENTRY_COMPLETENESS = "entry_completeness"
    LABEL_UNIQUENESS = "label_uniqueness"
    CONTINUATION_CONFIDENCE = "continuation_confidence"


class MutationType(str, Enum):
    """Types of mutations that can affect entries"""

    LABEL_CORRECTION = "label_correction"
    BOUNDARY_ADJUSTMENT = "boundary_adjustment"
    AMBIGUITY_FLAG = "ambiguity_flag"
    CONFIDENCE_OVERRIDE = "confidence_override"
    SECTION_REASSIGNMENT = "section_reassignment"
    HUMAN_REVIEW_MARK = "human_review_mark"


class MutationRecord(BaseModel):
    """Immutable record of single mutation affecting entry"""

    model_config = {"frozen": True}

    mutation_id: UUID = Field(description="Unique mutation ID")
    mutation_type: MutationType = Field(description="Type of mutation")
    entry_id: UUID = Field(description="Entry affected")
    applied_at_cursor: int = Field(description="Mutation cursor when applied")
    applied_at_timestamp: datetime = Field(description="When mutation applied")
    before_state: dict = Field(description="Entry state before mutation (snapshot)")
    after_state: dict = Field(description="Entry state after mutation (snapshot)")
    affected_fields: list[str] = Field(
        description="Which fields changed in this mutation"
    )
    mutation_reason: str = Field(description="Why mutation was applied")


class AmbiguityAnalysis(BaseModel):
    """Immutable analysis of ambiguity for entry"""

    model_config = {"frozen": True}

    entry_id: UUID = Field(description="Entry analyzed")
    is_ambiguous: bool = Field(description="Whether entry flagged as ambiguous")
    reasons: list[AmbiguityReason] = Field(
        default_factory=list, description="Reasons for ambiguity (if any)"
    )
    conflicting_labels: list[str] = Field(
        default_factory=list, description="Possible labels (if ambiguous)"
    )
    unclear_regions: list[str] = Field(
        default_factory=list, description="Regions with unclear boundaries"
    )
    human_notes: str = Field(
        default="", description="Human-provided clarification (if any)"
    )
    flagged_at_cursor: int = Field(
        default=-1, description="Mutation cursor when flagged (-1 if not flagged)"
    )


class ConfidenceBreakdown(BaseModel):
    """Immutable breakdown of confidence score components"""

    model_config = {"frozen": True}

    entry_id: UUID = Field(description="Entry analyzed")
    overall_confidence: float = Field(
        description="Overall confidence 0.0-1.0", ge=0.0, le=1.0
    )
    component_scores: dict[ConfidenceComponent, float] = Field(
        description="Individual component scores"
    )
    limiting_factor: ConfidenceComponent = Field(
        description="Component with lowest score (limiting overall)"
    )
    contributing_factors: list[str] = Field(
        default_factory=list, description="Textual explanation of scores"
    )
    human_override: bool = Field(
        default=False, description="Whether human overrode confidence"
    )
    override_value: float | None = Field(
        default=None, description="Human override value (if any)"
    )


class EntryState(BaseModel):
    """Immutable snapshot of entry state at point in time"""

    model_config = {"frozen": True}

    entry_id: UUID = Field(description="Entry ID")
    workspace_id: UUID = Field(description="Workspace containing entry")
    current_label: str | None = Field(description="Current inferred label")
    human_corrected_label: str | None = Field(description="Human correction (if any)")
    section_id: UUID | None = Field(description="Parent section (if any)")
    text_content: str = Field(description="Entry text content")
    confidence: float = Field(description="Current confidence 0.0-1.0", ge=0.0, le=1.0)
    is_ambiguous: bool = Field(description="Whether marked ambiguous")
    requires_review: bool = Field(description="Whether flagged for review")
    mutation_count: int = Field(description="Number of mutations affecting entry")
    last_mutation_cursor: int = Field(
        description="Cursor of last mutation (-1 if no mutations)"
    )


class EntryInspectionContext(BaseModel):
    """Immutable context snapshot for entry inspection"""

    model_config = {"frozen": True}

    entry_id: UUID = Field(description="Entry being inspected")
    workspace_id: UUID = Field(description="Workspace context")
    inspection_timestamp: datetime = Field(description="When inspection occurred")
    inspection_at_cursor: int = Field(description="Mutation cursor at inspection time")

    # Current state
    current_state: EntryState = Field(description="Entry state snapshot")

    # Mutation history
    mutation_history: list[MutationRecord] = Field(
        default_factory=list, description="All mutations affecting entry (sorted by cursor)"
    )

    # Analysis
    ambiguity_analysis: AmbiguityAnalysis = Field(
        description="Ambiguity breakdown"
    )
    confidence_breakdown: ConfidenceBreakdown = Field(
        description="Confidence component analysis"
    )

    # Metadata
    inspected_by: str = Field(default="system", description="Who requested inspection")
    inspection_reason: str = Field(default="", description="Why inspection requested")

    def get_mutation_timeline(self) -> list[tuple[int, MutationType, str]]:
        """Get chronological mutation timeline for this entry"""
        return [
            (record.applied_at_cursor, record.mutation_type, record.mutation_reason)
            for record in sorted(self.mutation_history, key=lambda r: r.applied_at_cursor)
        ]

    def get_all_affected_fields(self) -> set[str]:
        """Get all fields modified across all mutations"""
        return set().union(
            *[set(record.affected_fields) for record in self.mutation_history]
        )

    def is_modified_from_base(self) -> bool:
        """Check if entry has been mutated from base state"""
        return len(self.mutation_history) > 0

    def get_mutation_count(self) -> int:
        """Count mutations affecting entry"""
        return len(self.mutation_history)
