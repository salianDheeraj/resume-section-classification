"""
API schema models for inspector operations.

Request/response models for REST API endpoints.
All models use ConfigDict(frozen=True) for immutability.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class InspectionResponseBase(BaseModel):
    """Base response model for all inspection operations"""

    model_config = ConfigDict(frozen=True)
    success: bool = Field(..., description="Operation success flag")
    message: str = Field(..., description="Operation status message")
    timestamp: datetime = Field(default_factory=datetime.now, description="Response timestamp")


class WorkspaceInfoResponse(InspectionResponseBase):
    """Response for workspace info query"""

    workspace_id: UUID = Field(..., description="Workspace ID")
    document_id: UUID = Field(..., description="Document ID")
    entry_count: int = Field(..., description="Total entries in workspace")
    section_count: int = Field(..., description="Total sections in workspace")
    mutation_count: int = Field(..., description="Total mutations applied")
    dirty_region_count: int = Field(..., description="Number of dirty regions")


class EntryStateResponse(InspectionResponseBase):
    """Response for entry state query"""

    entry_id: UUID = Field(..., description="Entry ID")
    workspace_id: UUID = Field(..., description="Workspace ID")
    current_label: str | None = Field(default=None, description="Current inferred label")
    human_corrected_label: str | None = Field(
        default=None, description="Human correction if any"
    )
    section_id: UUID | None = Field(default=None, description="Parent section ID")
    text_content: str = Field(default="", description="Entry text content")
    confidence: float = Field(..., description="Confidence score")
    is_ambiguous: bool = Field(..., description="Whether entry is ambiguous")
    requires_review: bool = Field(..., description="Whether entry flagged for review")
    mutation_count: int = Field(..., description="Number of mutations applied")
    last_mutation_cursor: int = Field(..., description="Last mutation cursor position")


class AmbiguityAnalysisResponse(InspectionResponseBase):
    """Response for ambiguity analysis"""

    entry_id: UUID = Field(..., description="Entry ID")
    is_ambiguous: bool = Field(..., description="Whether entry is ambiguous")
    reasons: list[str] = Field(default_factory=list, description="Ambiguity reasons")
    conflicting_labels: list[str] = Field(
        default_factory=list, description="Conflicting label candidates"
    )
    human_notes: str = Field(default="", description="Human notes on ambiguity")


class ConfidenceBreakdownResponse(InspectionResponseBase):
    """Response for confidence analysis"""

    entry_id: UUID = Field(..., description="Entry ID")
    overall_confidence: float = Field(..., description="Overall confidence score")
    component_scores: dict[str, float] = Field(
        default_factory=dict, description="Per-component scores"
    )
    limiting_factor: str = Field(..., description="Most limiting component")


class MutationRecordResponse(InspectionResponseBase):
    """Response for mutation record"""

    mutation_id: UUID = Field(..., description="Mutation ID")
    mutation_type: str = Field(..., description="Type of mutation")
    entry_id: UUID = Field(..., description="Affected entry ID")
    applied_at_cursor: int = Field(..., description="Cursor position when applied")
    before_state: dict = Field(default_factory=dict, description="State before mutation")
    after_state: dict = Field(default_factory=dict, description="State after mutation")
    affected_fields: list[str] = Field(
        default_factory=list, description="Fields affected by mutation"
    )


class EntryInspectionContextResponse(InspectionResponseBase):
    """Response for comprehensive entry inspection"""

    entry_id: UUID = Field(..., description="Entry ID")
    workspace_id: UUID = Field(..., description="Workspace ID")
    inspection_timestamp: datetime = Field(..., description="When inspection occurred")
    inspection_at_cursor: int = Field(..., description="Cursor position at inspection")
    current_state: EntryStateResponse | None = Field(
        default=None, description="Current entry state"
    )
    mutation_history: list[MutationRecordResponse] = Field(
        default_factory=list, description="Mutations affecting entry"
    )
    ambiguity_analysis: AmbiguityAnalysisResponse | None = Field(
        default=None, description="Ambiguity analysis"
    )
    confidence_breakdown: ConfidenceBreakdownResponse | None = Field(
        default=None, description="Confidence breakdown"
    )


class AmbiguityStatisticsResponse(InspectionResponseBase):
    """Response for ambiguity statistics"""

    total_ambiguous: int = Field(..., description="Total ambiguous entries")
    total_entries: int = Field(..., description="Total entries")
    ambiguity_percentage: float = Field(..., description="Percentage ambiguous")
    ambiguous_by_section: dict[str, int] = Field(
        default_factory=dict, description="Ambiguous count per section"
    )


class ConfidenceStatisticsResponse(InspectionResponseBase):
    """Response for confidence statistics"""

    mean_confidence: float = Field(..., description="Mean confidence across entries")
    median_confidence: float = Field(..., description="Median confidence")
    min_confidence: float = Field(..., description="Minimum confidence")
    max_confidence: float = Field(..., description="Maximum confidence")
    low_confidence_count: int = Field(..., description="Entries below threshold")
    threshold: float = Field(..., description="Confidence threshold")


class CursorStateResponse(InspectionResponseBase):
    """Response for cursor/timeline state"""

    current_cursor: int = Field(..., description="Current mutation cursor")
    min_cursor: int = Field(..., description="Minimum cursor value")
    max_cursor: int = Field(..., description="Maximum cursor value")
    can_replay: bool = Field(..., description="Whether replay is available")


class MutationTimelineResponse(InspectionResponseBase):
    """Response for mutation timeline"""

    entries: list[dict] = Field(default_factory=list, description="Timeline entries")
    total_mutations: int = Field(..., description="Total mutations in timeline")


class ErrorResponse(BaseModel):
    """Error response model"""

    model_config = ConfigDict(frozen=True)
    error: str = Field(..., description="Error type/code")
    message: str = Field(..., description="Error message")
    timestamp: datetime = Field(default_factory=datetime.now, description="Error timestamp")


class PaginationParams(BaseModel):
    """Pagination parameters for list endpoints"""

    model_config = ConfigDict(frozen=True)
    skip: int = Field(default=0, ge=0, description="Number of items to skip")
    limit: int = Field(default=100, ge=1, le=1000, description="Maximum items to return")


class FilterParams(BaseModel):
    """Filter parameters for entry queries"""

    model_config = ConfigDict(frozen=True)
    workspace_id: UUID | None = Field(default=None, description="Filter by workspace")
    requires_review: bool | None = Field(default=None, description="Filter by review flag")
    ambiguous_only: bool = Field(default=False, description="Only ambiguous entries")
    min_confidence: float | None = Field(default=None, ge=0.0, le=1.0, description="Min confidence")
    max_confidence: float | None = Field(default=None, ge=0.0, le=1.0, description="Max confidence")


class ReplayQueryParams(BaseModel):
    """Parameters for replay queries"""

    model_config = ConfigDict(frozen=True)
    target_cursor: int = Field(..., ge=0, description="Target mutation cursor")
    include_state: bool = Field(default=True, description="Include workspace state")
    include_timeline: bool = Field(default=False, description="Include mutation timeline")
