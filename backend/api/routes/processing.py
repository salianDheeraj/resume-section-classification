from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel

from backend.core.config import Settings, get_settings
from backend.core.extraction.pipeline import PdfExtractionPipeline
from backend.core.grouping.pipeline import RegionGroupingStage
from backend.core.pipeline import PipelineContext
from backend.core.reading_graph.pipeline import ReadingGraphStage
from backend.storage.artifacts import ArtifactStore


class UploadResumeResponse(BaseModel):
    """Upload response with processing summary."""

    success: bool
    document_id: str
    parser_version: str
    page_count: int
    region_count: int
    unknown_region_count: int
    message: str


router = APIRouter(prefix="/api/resume", tags=["resume"])


@router.post("/upload", response_model=UploadResumeResponse)
async def upload_resume(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
) -> UploadResumeResponse:
    """Upload a resume PDF and run extraction + reconstruction stages."""
    filename = Path(file.filename or "resume.pdf").name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF uploads are supported")

    storage_layout = settings.storage_layout()
    storage_layout.ensure()

    upload_name = f"upload_{uuid4().hex}_{filename}"
    upload_path = storage_layout.raw_dir / upload_name

    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    upload_path.write_bytes(payload)

    store = ArtifactStore(layout=storage_layout)
    extraction = PdfExtractionPipeline(store=store)

    try:
        extraction_result = await extraction.run(upload_path)

        context = PipelineContext(
            run_id=extraction_result.normalized_document.document_id,
            parser_version=extraction_result.normalized_document.parser_version,
            storage_root=settings.storage_root,
        )
        ordered_doc = await ReadingGraphStage(store=store).run(extraction_result.normalized_document, context)
        grouped_doc = await RegionGroupingStage(store=store).run(ordered_doc, context)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to process resume: {exc}")

    return UploadResumeResponse(
        success=True,
        document_id=grouped_doc.document_id,
        parser_version=grouped_doc.parser_version,
        page_count=grouped_doc.page_count,
        region_count=len(grouped_doc.regions),
        unknown_region_count=len(grouped_doc.unknown_regions),
        message="Resume uploaded and processed successfully",
    )