"""Debugging and replay API endpoints.

Exposes:
- Artifact browser (list, retrieve)
- Trace viewer (list, filter, view)
- Replay system (re-run stages)
- Validation (determinism checks)
- Failure analysis
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from backend.core.config import Settings, get_settings
from backend.core.debugging import (
    DeterminismReport,
    FailureTaxonomy,
    ReplaySession,
    SnapshotManager,
    ValidationResult,
)
from backend.core.pipeline import PipelineContext
from backend.models import Document, ParseTrace, UnknownRegion
from backend.storage.layout import StorageLayout
from backend.utils.json import dumps
from backend.semantic.builders.isr_builder import ISRBuilder
from backend.semantic.models.isr import ResumeISR
from uuid import uuid4
import json


# Response models
class ArtifactInfo(BaseModel):
    """Info about a stored artifact."""

    name: str
    kind: str  # raw, normalized, traces, overlays
    size_bytes: int
    path: str
    created_at: float | None = None


class ArtifactBrowserResponse(BaseModel):
    """Response for artifact browser listing."""

    artifacts: list[ArtifactInfo]
    storage_root: str
    total_count: int


class TraceRecord(BaseModel):
    """Simplified trace record for API response."""

    trace_id: str
    document_id: str
    stage: str
    event: str
    created_at: str
    input_artifacts: list[str]
    output_artifacts: list[str]
    details: dict[str, Any]


class TraceViewerResponse(BaseModel):
    """Response for trace viewer."""

    traces: list[TraceRecord]
    total_count: int
    filtered_by: dict[str, Any] | None = None


class ReplayRequest(BaseModel):
    """Request to replay a pipeline stage."""

    document_id: str
    stage_name: str  # normalization, ordering, grouping
    artifact_name: str  # e.g., stage2_normalized.json


class ReplayResponse(BaseModel):
    """Response from replay operation."""

    success: bool
    stage_name: str
    document_id: str
    message: str
    diff: dict[str, Any] | None = None


class ValidationRequest(BaseModel):
    """Request determinism validation."""

    test_name: str  # deterministic_extraction, deterministic_ordering, parser_version_stable


class ValidationResponse(BaseModel):
    """Response from validation."""

    test_name: str
    passed: bool
    message: str
    details: dict[str, Any]


class FailureAnalysisResponse(BaseModel):
    """Response from failure analysis."""

    document_id: str
    total_failures: int
    failures: list[dict[str, Any]]


class DebugEntryInfo(BaseModel):
    """Debug info for a single entry."""
    entry_id: str
    section_id: str
    start_block_index: int
    end_block_index: int
    role_titles: list[str]
    organizations: list[str]
    date_ranges: list[str]
    bullets_count: int
    overall_confidence: float
    boundary_confidence: float
    block_ownership: dict[str, float]
    ambiguity_markers: list[str]
    extension_trace: dict | None = None
    coherence_score: float = 0.0
    coherence_signals: dict[str, float] | None = None
    interior: dict | None = None


class DebugEntriesResponse(BaseModel):
    """Response containing assembled entries and role candidates for a document."""
    document_id: str
    role_candidates_count: int
    role_candidates: list[dict[str, Any]]
    entries_count: int
    entries: list[DebugEntryInfo]


# Router
router = APIRouter(prefix="/api/debug", tags=["debugging"])


@router.get("/artifacts", response_model=ArtifactBrowserResponse)
async def list_artifacts(
    kind: str | None = Query(None, description="Filter by kind: raw, normalized, traces, overlays"),
    settings: Settings = Depends(get_settings),
) -> ArtifactBrowserResponse:
    """List all stored artifacts.

    Args:
        kind: Optional artifact kind filter.
        settings: Injected settings.

    Returns:
        List of artifacts with metadata.
    """
    layout = StorageLayout(root=settings.storage_root)
    artifacts_list = []

    kinds_to_scan = [kind] if kind else ["raw", "normalized", "traces", "overlays"]

    for artifact_kind in kinds_to_scan:
        try:
            kind_dir = layout.resolve(artifact_kind)  # type: ignore
            if not kind_dir.exists():
                continue

            for artifact_file in kind_dir.glob("**/*.json"):
                stat = artifact_file.stat()
                artifacts_list.append(
                    ArtifactInfo(
                        name=artifact_file.name,
                        kind=artifact_kind,
                        size_bytes=stat.st_size,
                        path=str(artifact_file.relative_to(settings.storage_root)),
                        created_at=stat.st_mtime,
                    )
                )
        except Exception:
            pass

    return ArtifactBrowserResponse(
        artifacts=sorted(artifacts_list, key=lambda a: a.path),
        storage_root=str(settings.storage_root),
        total_count=len(artifacts_list),
    )


@router.get("/artifacts/{artifact_name}", response_model=dict[str, Any])
async def get_artifact(
    artifact_name: str,
    kind: str = Query("normalized", description="Artifact kind"),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Retrieve a specific artifact.

    Args:
        artifact_name: Name of artifact (without path).
        kind: Artifact kind.
        settings: Injected settings.

    Returns:
        Artifact content as JSON.

    Raises:
        HTTPException: If artifact not found.
    """
    layout = StorageLayout(root=settings.storage_root)

    try:
        kind_dir = layout.resolve(kind)  # type: ignore
        artifact_path = kind_dir / artifact_name

        if not artifact_path.exists():
            raise HTTPException(status_code=404, detail=f"Artifact not found: {artifact_name}")

        content = artifact_path.read_text(encoding="utf-8")
        return json.loads(content)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/traces", response_model=TraceViewerResponse)
async def list_traces(
    stage: str | None = Query(None, description="Filter by stage"),
    document_id: str | None = Query(None, description="Filter by document_id"),
    event: str | None = Query(None, description="Filter by event"),
    settings: Settings = Depends(get_settings),
) -> TraceViewerResponse:
    """List parse traces with optional filtering.

    Args:
        stage: Optional stage filter.
        document_id: Optional document_id filter.
        event: Optional event filter.
        settings: Injected settings.

    Returns:
        Filtered trace records.
    """
    layout = StorageLayout(root=settings.storage_root)
    traces = []

    traces_dir = layout.traces_dir
    if not traces_dir.exists():
        return TraceViewerResponse(traces=[], total_count=0)

    for trace_file in traces_dir.glob("*.json"):
        try:
            content = trace_file.read_text(encoding="utf-8")
            data = json.loads(content)

            # Apply filters
            if stage and data.get("stage") != stage:
                continue
            if document_id and data.get("document_id") != document_id:
                continue
            if event and data.get("event") != event:
                continue

            traces.append(
                TraceRecord(
                    trace_id=data.get("trace_id", ""),
                    document_id=data.get("document_id", ""),
                    stage=data.get("stage", ""),
                    event=data.get("event", ""),
                    created_at=data.get("created_at", ""),
                    input_artifacts=data.get("input_artifacts", []),
                    output_artifacts=data.get("output_artifacts", []),
                    details=data.get("details", {}),
                )
            )
        except Exception:
            pass

    return TraceViewerResponse(
        traces=sorted(traces, key=lambda t: t.created_at, reverse=True),
        total_count=len(traces),
        filtered_by={"stage": stage, "document_id": document_id, "event": event},
    )


@router.post("/replay", response_model=ReplayResponse)
async def replay_stage(
    request: ReplayRequest,
    settings: Settings = Depends(get_settings),
) -> ReplayResponse:
    """Replay a pipeline stage from intermediate artifact.

    Args:
        request: Replay request with stage_name and artifact_name.
        settings: Injected settings.

    Returns:
        ReplayResponse with results.
    """
    try:
        session = ReplaySession(
            document_id=request.document_id,
            storage_root=settings.storage_root,
        )

        # Load artifact
        previous_doc = await session.load_artifact(request.stage_name, request.artifact_name)

        # Create pipeline context
        context = PipelineContext(
            run_id=str(uuid4()),
            parser_version=previous_doc.parser_version,
            storage_root=settings.storage_root,
        )

        # Re-run stage
        result_doc = await session.replay_stage(request.stage_name, previous_doc, context)

        # Compute diff
        diff = session.snapshot_diff(previous_doc, result_doc)

        return ReplayResponse(
            success=True,
            stage_name=request.stage_name,
            document_id=request.document_id,
            message=f"Successfully replayed stage: {request.stage_name}",
            diff={
                "added_regions": len(diff.added_regions),
                "removed_regions": len(diff.removed_regions),
                "modified_regions": len(diff.modified_regions),
                "added_unknown_regions": len(diff.added_unknown_regions),
                "removed_unknown_regions": len(diff.removed_unknown_regions),
                "added_traces": len(diff.added_trace_ids),
                "confidence_shifts": [
                    {
                        "region_id": shift["region_id"],
                        "old": shift["old_confidence"],
                        "new": shift["new_confidence"],
                    }
                    for shift in diff.confidence_shifts
                ],
            },
        )
    except FileNotFoundError as e:
        return ReplayResponse(
            success=False,
            stage_name=request.stage_name,
            document_id=request.document_id,
            message=f"Artifact not found: {str(e)}",
        )
    except Exception as e:
        return ReplayResponse(
            success=False,
            stage_name=request.stage_name,
            document_id=request.document_id,
            message=f"Replay failed: {str(e)}",
        )


@router.post("/validate", response_model=ValidationResponse)
async def validate_determinism(
    request: ValidationRequest,
    settings: Settings = Depends(get_settings),
) -> ValidationResponse:
    """Run determinism validation test.

    Args:
        request: Validation request with test_name.
        settings: Injected settings.

    Returns:
        ValidationResponse with results.
    """
    try:
        from backend.core.debugging import DeterministicValidator

        if request.test_name == "deterministic_extraction":
            # This would need a PDF path parameter
            return ValidationResponse(
                test_name=request.test_name,
                passed=False,
                message="PDF path required for extraction validation",
                details={},
            )

        return ValidationResponse(
            test_name=request.test_name,
            passed=False,
            message=f"Unknown test: {request.test_name}",
            details={},
        )
    except Exception as e:
        return ValidationResponse(
            test_name=request.test_name,
            passed=False,
            message=str(e),
            details={},
        )


@router.get("/failures/{document_id}", response_model=FailureAnalysisResponse)
async def analyze_failures(
    document_id: str,
    settings: Settings = Depends(get_settings),
) -> FailureAnalysisResponse:
    """Analyze failures in a document.

    Args:
        document_id: Document ID to analyze.
        settings: Injected settings.

    Returns:
        FailureAnalysisResponse with detected failures.
    """
    try:
        layout = StorageLayout(root=settings.storage_root)
        artifacts = layout.normalized_dir

        # Find document artifact
        doc_artifact = None
        for artifact_file in artifacts.glob(f"*{document_id}*.json"):
            content = artifact_file.read_text(encoding="utf-8")
            data = json.loads(content)
            if data.get("document_id") == document_id:
                doc_artifact = data
                break

        if not doc_artifact:
            raise HTTPException(status_code=404, detail=f"Document not found: {document_id}")

        doc = Document.model_validate(doc_artifact)

        # Analyze failures
        failures = FailureTaxonomy.analyze_document_failures(doc)

        return FailureAnalysisResponse(
            document_id=document_id,
            total_failures=len(failures),
            failures=[
                {
                    "kind": f.kind.value,
                    "page_index": f.page_index,
                    "region_id": f.region_id,
                    "bbox": [f.bbox_x0, f.bbox_y0, f.bbox_x1, f.bbox_y1],
                    "evidence": f.evidence,
                    "remediation": f.remediation,
                }
                for f in failures
            ],
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/entries/{document_id}", response_model=DebugEntriesResponse)
async def debug_entries(
    document_id: str,
    settings: Settings = Depends(get_settings),
) -> DebugEntriesResponse:
    """Run entry role detection and boundary assembly for a document.

    Args:
        document_id: Document ID to analyze.
        settings: Injected settings.

    Returns:
        DebugEntriesResponse with role candidates and entries.
    """
    try:
        from backend.core.entries.pipeline import EntryPipeline
        layout = StorageLayout(root=settings.storage_root)
        artifacts = layout.normalized_dir

        # Find document artifact
        doc_artifact = None
        for artifact_file in artifacts.glob(f"*{document_id}*.json"):
            content = artifact_file.read_text(encoding="utf-8")
            data = json.loads(content)
            if data.get("document_id") == document_id:
                doc_artifact = data
                break

        if not doc_artifact:
            raise HTTPException(status_code=404, detail=f"Document not found: {document_id}")

        doc = Document.model_validate(doc_artifact)

        # Collect blocks
        blocks = []
        for page in doc.pages:
            blocks.extend(page.blocks)

        # Run pipeline
        pipeline = EntryPipeline()
        role_candidates, entries = pipeline.run(blocks)

        # Build response
        return DebugEntriesResponse(
            document_id=document_id,
            role_candidates_count=len(role_candidates),
            role_candidates=[
                {
                    "role_type": r.role_type.value,
                    "text": r.text,
                    "block_id": r.block_id,
                    "confidence": r.confidence,
                    "reasoning_signals": r.reasoning_signals,
                }
                for r in role_candidates
            ],
            entries_count=len(entries),
            entries=[
                DebugEntryInfo(
                    entry_id=e.entry_id,
                    section_id=e.section_id,
                    start_block_index=e.start_block_index,
                    end_block_index=e.end_block_index,
                    role_titles=[r.text for r in e.role_title_roles],
                    organizations=[r.text for r in e.organization_roles],
                    date_ranges=[r.text for r in e.date_range_roles],
                    bullets_count=len(e.bullet_roles),
                    overall_confidence=e.overall_confidence,
                    boundary_confidence=e.boundary_confidence,
                    block_ownership=e.block_ownership,
                    ambiguity_markers=e.ambiguity_markers,
                    extension_trace=e.extension_trace.model_dump() if e.extension_trace else None,
                    coherence_score=e.coherence_score,
                    coherence_signals=e.coherence_signals,
                    interior=e.interior.model_dump() if e.interior else None,
                )
                for e in entries
            ],
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/semantic-replay/{document_id}", response_model=ResumeISR)
async def replay_semantic_isr(
    document_id: str,
    settings: Settings = Depends(get_settings),
) -> ResumeISR:
    """Rebuild and replay semantic ISR on the fly for debugging/inspection.

    Args:
        document_id: Document ID.
        settings: Injected settings.

    Returns:
        ResumeISR payload.
    """
    try:
        layout = StorageLayout(root=settings.storage_root)
        artifacts = layout.normalized_dir

        # Find document artifact
        doc_artifact = None
        for artifact_file in artifacts.glob(f"*{document_id}*.json"):
            content = artifact_file.read_text(encoding="utf-8")
            data = json.loads(content)
            if data.get("document_id") == document_id:
                doc_artifact = data
                break

        if not doc_artifact:
            raise HTTPException(status_code=404, detail=f"Document not found: {document_id}")

        doc = Document.model_validate(doc_artifact)
        return ISRBuilder.build_isr(doc)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Semantic replay failed: {str(e)}")


@router.get("/health")
async def debug_health() -> dict[str, str]:
    """Health check for debugging subsystem.

    Returns:
        Status dict.
    """
    return {"status": "ok", "system": "debugging"}
