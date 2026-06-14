"""
FastAPI routes for entry-centric inspector operations.

Provides REST endpoints for:
- Entry inspection and state queries
- Ambiguity analysis and filtering
- Confidence component analysis
- Replay and timeline operations
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import ValidationError

from backend.semantic.workspace.inspector import (
    AmbiguityInspectionError,
    AmbiguityInspector,
    ConfidenceInspectionError,
    ConfidenceInspector,
    EntryInspectionError,
    EntryInspector,
    ReplayInspectionError,
    ReplayInspector,
)
from backend.semantic.workspace.models import SemanticWorkspace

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
    MutationTimelineResponse,
    WorkspaceInfoResponse,
)

router = APIRouter(prefix="/api/inspector", tags=["inspector"])


def get_current_workspace() -> SemanticWorkspace:
    """
    Dependency: Get current workspace context.
    
    TODO: Replace with actual workspace resolution from request context
    """
    # Placeholder - will be populated from request context in Phase 5b
    raise HTTPException(status_code=501, detail="Workspace context not yet initialized")


@router.get("/health", response_model=dict)
async def health_check() -> dict:
    """Health check for inspector API"""
    return {"status": "healthy", "service": "inspector"}


@router.get("/workspace/info", response_model=WorkspaceInfoResponse)
async def get_workspace_info(workspace: SemanticWorkspace = Depends(get_current_workspace)) -> WorkspaceInfoResponse:
    """Get workspace metadata and statistics"""
    try:
        return WorkspaceInfoResponse(
            success=True,
            message="Workspace info retrieved",
            workspace_id=workspace.workspace_id,
            document_id=workspace.document_id,
            entry_count=len(workspace.current_entry_ids),
            section_count=len(workspace.current_section_ids),
            mutation_count=workspace.mutation_cursor,
            dirty_region_count=len(workspace.dirty_regions),
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/entry/{entry_id}/state", response_model=EntryStateResponse)
async def get_entry_state(
    entry_id: UUID,
    workspace: SemanticWorkspace = Depends(get_current_workspace),
) -> EntryStateResponse:
    """Get current state of specific entry"""
    try:
        inspector = EntryInspector(workspace)
        state = inspector.get_entry_state(entry_id)
        
        return EntryStateResponse(
            success=True,
            message=f"Entry {entry_id} state retrieved",
            entry_id=state.entry_id,
            workspace_id=state.workspace_id,
            current_label=state.current_label,
            human_corrected_label=state.human_corrected_label,
            section_id=state.section_id,
            text_content=state.text_content,
            confidence=state.confidence,
            is_ambiguous=state.is_ambiguous,
            requires_review=state.requires_review,
            mutation_count=state.mutation_count,
            last_mutation_cursor=state.last_mutation_cursor,
        )
    except EntryInspectionError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/entry/{entry_id}/inspect", response_model=EntryInspectionContextResponse)
async def inspect_entry(
    entry_id: UUID,
    include_mutations: bool = Query(True),
    include_ambiguity: bool = Query(True),
    include_confidence: bool = Query(True),
    workspace: SemanticWorkspace = Depends(get_current_workspace),
) -> EntryInspectionContextResponse:
    """Get comprehensive inspection context for entry"""
    try:
        inspector = EntryInspector(workspace)
        context = inspector.inspect_entry(
            entry_id,
            include_mutations=include_mutations,
            include_ambiguity=include_ambiguity,
            include_confidence=include_confidence,
            inspected_by="api",
            reason="REST API inspection request",
        )
        
        # Convert to response model
        current_state = EntryStateResponse(
            success=True,
            message="",
            entry_id=context.current_state.entry_id,
            workspace_id=context.current_state.workspace_id,
            current_label=context.current_state.current_label,
            human_corrected_label=context.current_state.human_corrected_label,
            section_id=context.current_state.section_id,
            text_content=context.current_state.text_content,
            confidence=context.current_state.confidence,
            is_ambiguous=context.current_state.is_ambiguous,
            requires_review=context.current_state.requires_review,
            mutation_count=context.current_state.mutation_count,
            last_mutation_cursor=context.current_state.last_mutation_cursor,
        )
        
        ambiguity = AmbiguityAnalysisResponse(
            success=True,
            message="",
            entry_id=context.ambiguity_analysis.entry_id,
            is_ambiguous=context.ambiguity_analysis.is_ambiguous,
            reasons=[str(r) for r in context.ambiguity_analysis.reasons],
            conflicting_labels=context.ambiguity_analysis.conflicting_labels,
            human_notes=context.ambiguity_analysis.human_notes,
        )
        
        confidence = ConfidenceBreakdownResponse(
            success=True,
            message="",
            entry_id=context.confidence_breakdown.entry_id,
            overall_confidence=context.confidence_breakdown.overall_confidence,
            component_scores=context.confidence_breakdown.component_scores,
            limiting_factor=str(context.confidence_breakdown.limiting_factor),
        )
        
        return EntryInspectionContextResponse(
            success=True,
            message=f"Entry {entry_id} inspected",
            entry_id=context.entry_id,
            workspace_id=context.workspace_id,
            inspection_timestamp=context.inspection_timestamp,
            inspection_at_cursor=context.inspection_at_cursor,
            current_state=current_state,
            mutation_history=[],  # TODO: Implement mutation history conversion
            ambiguity_analysis=ambiguity,
            confidence_breakdown=confidence,
        )
    except EntryInspectionError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/entry/modified/list")
async def get_modified_entries(
    workspace: SemanticWorkspace = Depends(get_current_workspace),
) -> dict:
    """Get list of entries with mutations"""
    try:
        inspector = EntryInspector(workspace)
        modified = inspector.get_modified_entries()
        
        return {
            "success": True,
            "message": "Modified entries retrieved",
            "entries": [str(e) for e in modified],
            "count": len(modified),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/entry/unmodified/list")
async def get_unmodified_entries(
    workspace: SemanticWorkspace = Depends(get_current_workspace),
) -> dict:
    """Get list of entries without mutations"""
    try:
        inspector = EntryInspector(workspace)
        unmodified = inspector.get_unmodified_entries()
        
        return {
            "success": True,
            "message": "Unmodified entries retrieved",
            "entries": [str(e) for e in unmodified],
            "count": len(unmodified),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/ambiguity/entries")
async def get_ambiguous_entries(
    workspace: SemanticWorkspace = Depends(get_current_workspace),
) -> dict:
    """Get list of ambiguous entries"""
    try:
        inspector = AmbiguityInspector(workspace)
        ambiguous = inspector.get_ambiguous_entries()
        
        return {
            "success": True,
            "message": "Ambiguous entries retrieved",
            "entries": [str(e) for e in ambiguous],
            "count": len(ambiguous),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/ambiguity/count")
async def get_ambiguity_count(
    workspace: SemanticWorkspace = Depends(get_current_workspace),
) -> dict:
    """Get total count of ambiguous entries"""
    try:
        inspector = AmbiguityInspector(workspace)
        count = inspector.get_ambiguity_count()
        
        return {
            "success": True,
            "message": "Ambiguity count retrieved",
            "count": count,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/ambiguity/summary", response_model=AmbiguityStatisticsResponse)
async def get_ambiguity_summary(
    workspace: SemanticWorkspace = Depends(get_current_workspace),
) -> AmbiguityStatisticsResponse:
    """Get ambiguity statistics and summary"""
    try:
        inspector = AmbiguityInspector(workspace)
        summary = inspector.get_ambiguity_summary()
        
        return AmbiguityStatisticsResponse(
            success=True,
            message="Ambiguity summary retrieved",
            total_ambiguous=summary.get("total_ambiguous", 0),
            total_entries=summary.get("total_entries", 0),
            ambiguity_percentage=summary.get("ambiguity_percentage", 0.0),
            ambiguous_by_section=summary.get("ambiguous_by_section", {}),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/confidence/breakdown/{entry_id}", response_model=ConfidenceBreakdownResponse)
async def get_confidence_breakdown(
    entry_id: UUID,
    workspace: SemanticWorkspace = Depends(get_current_workspace),
) -> ConfidenceBreakdownResponse:
    """Get confidence component breakdown for entry"""
    try:
        inspector = ConfidenceInspector(workspace)
        breakdown = inspector.get_confidence_breakdown(entry_id)
        
        return ConfidenceBreakdownResponse(
            success=True,
            message=f"Confidence breakdown for {entry_id} retrieved",
            entry_id=breakdown.entry_id,
            overall_confidence=breakdown.overall_confidence,
            component_scores=breakdown.component_scores,
            limiting_factor=str(breakdown.limiting_factor),
        )
    except ConfidenceInspectionError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/confidence/statistics", response_model=ConfidenceStatisticsResponse)
async def get_confidence_statistics(
    threshold: float = Query(0.5, ge=0.0, le=1.0),
    workspace: SemanticWorkspace = Depends(get_current_workspace),
) -> ConfidenceStatisticsResponse:
    """Get confidence statistics across workspace"""
    try:
        inspector = ConfidenceInspector(workspace)
        stats = inspector.get_confidence_statistics()
        
        return ConfidenceStatisticsResponse(
            success=True,
            message="Confidence statistics retrieved",
            mean_confidence=stats.get("mean", 0.5),
            median_confidence=stats.get("median", 0.5),
            min_confidence=stats.get("min", 0.0),
            max_confidence=stats.get("max", 1.0),
            low_confidence_count=stats.get("low_confidence_count", 0),
            threshold=threshold,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/cursor/current", response_model=CursorStateResponse)
async def get_current_cursor(
    workspace: SemanticWorkspace = Depends(get_current_workspace),
) -> CursorStateResponse:
    """Get current mutation cursor position"""
    try:
        inspector = ReplayInspector(workspace)
        cursor = inspector.get_current_cursor()
        min_c, max_c = inspector.get_cursor_range()
        
        return CursorStateResponse(
            success=True,
            message="Cursor position retrieved",
            current_cursor=cursor,
            min_cursor=min_c,
            max_cursor=max_c,
            can_replay=True,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/timeline/mutations", response_model=MutationTimelineResponse)
async def get_mutation_timeline(
    workspace: SemanticWorkspace = Depends(get_current_workspace),
) -> MutationTimelineResponse:
    """Get mutation timeline"""
    try:
        inspector = ReplayInspector(workspace)
        timeline = inspector.get_mutation_timeline()
        
        return MutationTimelineResponse(
            success=True,
            message="Mutation timeline retrieved",
            entries=timeline,
            total_mutations=len(timeline),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/replay/to-cursor")
async def replay_to_cursor(
    target_cursor: int = Query(..., ge=0),
    workspace: SemanticWorkspace = Depends(get_current_workspace),
) -> dict:
    """Replay workspace state to specific mutation cursor"""
    try:
        inspector = ReplayInspector(workspace)
        
        if not inspector.can_replay_to_cursor(target_cursor):
            raise HTTPException(
                status_code=400,
                detail=f"Cursor {target_cursor} out of range",
            )
        
        replayed = inspector.replay_to_cursor(target_cursor)
        
        return {
            "success": True,
            "message": f"Replayed to cursor {target_cursor}",
            "target_cursor": target_cursor,
            "workspace_id": str(replayed.workspace_id),
        }
    except ReplayInspectionError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/error-handler")
async def error_handler_info() -> dict:
    """Get information about error handling"""
    return {
        "supported_errors": [
            "EntryInspectionError",
            "AmbiguityInspectionError",
            "ConfidenceInspectionError",
            "ReplayInspectionError",
        ],
        "error_handling": "All errors return appropriate HTTP status codes with detail messages",
    }
