from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel

from backend.core.config import Settings, get_settings
from backend.core.debugging.geometry import DocumentBundle, build_geometry_debug_payload
from backend.models import Document
from backend.services.orchestration import PipelineExecution, ResumeMvpPipelineService
from backend.storage.artifacts import ArtifactStore
from backend.workers import BackgroundJobManager, JobStatus


class UploadResumeResponse(BaseModel):
    """Upload response with processing summary."""

    success: bool
    job_id: str
    status: str
    filename: str
    message: str


class JobStatusResponse(BaseModel):
    """Background job status response."""

    success: bool
    job_id: str
    status: str
    document_id: str | None = None
    message: str
    progress: float = 0.0
    progress_message: str | None = None
    error: str | None = None


class ResumeResultResponse(BaseModel):
    """Final reconstructed resume response."""

    success: bool
    document_id: str
    parser_version: str
    page_count: int
    region_count: int
    heading_count: int
    section_count: int
    unknown_region_count: int
    overlay_count: int
    document: Document
    artifacts: dict[str, str | None]
    message: str


router = APIRouter(prefix="/api/resume", tags=["resume"])


@router.post("/upload", response_model=UploadResumeResponse)
async def upload_resume(
    request: Request,
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
) -> UploadResumeResponse:
    """Upload a resume PDF and queue the full reconstruction pipeline."""
    filename = Path(file.filename or "resume.pdf").name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF uploads are supported")

    storage_layout = settings.storage_layout()
    storage_layout.ensure()

    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    upload_name = f"upload_{Path(filename).stem}_{Path(filename).suffix.lstrip('.') or 'pdf'}"
    upload_path = storage_layout.raw_dir / f"{upload_name}_{Path(filename).name}"
    upload_path.write_bytes(payload)

    job_manager = _job_manager(request)
    job = await job_manager.submit(
        "resume_pipeline",
        _run_pipeline_job,
        upload_path,
        settings,
    )
    return UploadResumeResponse(
        success=True,
        job_id=job.job_id,
        status=job.status.value,
        filename=filename,
        message="Resume upload accepted and queued for processing",
    )


@router.get("/status/{job_id}", response_model=JobStatusResponse)
async def resume_status(request: Request, job_id: str) -> JobStatusResponse:
    job = _job_manager(request).get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")

    document_id = _job_document_id(job.result)
    return JobStatusResponse(
        success=job.status == JobStatus.succeeded,
        job_id=job.job_id,
        status=job.status.value,
        document_id=document_id,
        message=_job_message(job.status),
        progress=getattr(job, "progress", 0.0),
        progress_message=getattr(job, "progress_message", ""),
        error=job.error,
    )


@router.get("/result/{document_id}", response_model=ResumeResultResponse)
async def resume_result(document_id: str, settings: Settings = Depends(get_settings)) -> ResumeResultResponse:
    layout = settings.storage_layout()
    document = _load_final_document(layout, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail=f"Reconstructed document not found: {document_id}")

    payload = build_geometry_debug_payload(DocumentBundle(grouped=document))
    overlay_count = sum(len(page.get("overlays", [])) for page in payload.get("pages", []))
    final_artifact = _document_artifact_path(layout, document.document_id, ["final", "stage6_sections", "stage5_headings", "stage4_regions", "stage3_ordered", "stage2_normalized", "stage1_raw"])
    overlay_artifact = layout.overlays_dir / f"{document.document_id}_stage7_overlays.json"
    return ResumeResultResponse(
        success=True,
        document_id=document.document_id,
        parser_version=document.parser_version,
        page_count=document.page_count,
        region_count=len(document.regions),
        heading_count=len(document.candidate_headings),
        section_count=len(document.sections),
        unknown_region_count=len(document.unknown_regions),
        overlay_count=overlay_count,
        document=document,
        artifacts={
            "final_document": str(final_artifact) if final_artifact else None,
            "overlay_artifact": str(overlay_artifact) if overlay_artifact.exists() else None,
        },
        message="Resume reconstruction result loaded successfully",
    )


async def _run_pipeline_job(source_path: Path, settings: Settings) -> PipelineExecution:
    store = ArtifactStore(layout=settings.storage_layout())
    service = ResumeMvpPipelineService(store=store)
    return await service.run(source_path)


def _job_manager(request: Request) -> BackgroundJobManager:
    manager = getattr(request.app.state, "job_manager", None)
    if manager is None:
        raise HTTPException(status_code=500, detail="Background job manager is not available")
    return manager


def _job_document_id(result: Any) -> str | None:
    if isinstance(result, PipelineExecution):
        return result.document.document_id
    if isinstance(result, dict):
        document = result.get("document")
        if isinstance(document, Document):
            return document.document_id
        if isinstance(document, dict):
            return document.get("document_id")
    return None


def _job_message(status: JobStatus) -> str:
    messages = {
        JobStatus.pending: "Job is queued",
        JobStatus.running: "Job is running",
        JobStatus.succeeded: "Job completed successfully",
        JobStatus.failed: "Job failed",
        JobStatus.cancelled: "Job was cancelled",
    }
    return messages[status]


def _load_final_document(layout, document_id: str) -> Document | None:
    paths = [
        layout.normalized_dir / f"{document_id}_final.json",
        layout.normalized_dir / f"{document_id}_stage6_sections.json",
        layout.normalized_dir / f"{document_id}_stage5_headings.json",
        layout.normalized_dir / f"{document_id}_stage4_regions.json",
        layout.normalized_dir / f"{document_id}_stage3_ordered.json",
        layout.normalized_dir / f"{document_id}_stage2_normalized.json",
        layout.raw_dir / f"{document_id}_stage1_raw.json",
    ]
    for path in paths:
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        document_data = data.get("document", data)
        return Document.model_validate(document_data)
    return None


def _document_artifact_path(layout, document_id: str, candidates: list[str]) -> Path | None:
    for suffix in candidates:
        path = layout.normalized_dir / f"{document_id}_{suffix}.json"
        if path.exists():
            return path
    return None
