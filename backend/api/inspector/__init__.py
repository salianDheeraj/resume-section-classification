"""
API inspector module - REST endpoints for entry-centric inspection.

Exports:
- router: FastAPI router with all inspector endpoints
- API schema models for request/response serialization
"""

from .router import router
from .schemas import (
    AmbiguityAnalysisResponse,
    AmbiguityStatisticsResponse,
    ConfidenceBreakdownResponse,
    ConfidenceStatisticsResponse,
    CursorStateResponse,
    EntryInspectionContextResponse,
    EntryStateResponse,
    ErrorResponse,
    FilterParams,
    MutationRecordResponse,
    MutationTimelineResponse,
    PaginationParams,
    ReplayQueryParams,
    WorkspaceInfoResponse,
)

__all__ = [
    "router",
    "AmbiguityAnalysisResponse",
    "AmbiguityStatisticsResponse",
    "ConfidenceBreakdownResponse",
    "ConfidenceStatisticsResponse",
    "CursorStateResponse",
    "EntryInspectionContextResponse",
    "EntryStateResponse",
    "ErrorResponse",
    "FilterParams",
    "MutationRecordResponse",
    "MutationTimelineResponse",
    "PaginationParams",
    "ReplayQueryParams",
    "WorkspaceInfoResponse",
]
