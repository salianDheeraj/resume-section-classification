from pathlib import Path

file_path = Path("/home/dheeraj/resume-section-classification/backend/api/routes/processing.py")
content = file_path.read_text(encoding="utf-8")

old_response_model = """class JobStatusResponse(BaseModel):
    \"\"\"Background job status response.\"\"\"

    success: bool
    job_id: str
    status: str
    document_id: str | None = None
    message: str
    error: str | None = None"""

new_response_model = """class JobStatusResponse(BaseModel):
    \"\"\"Background job status response.\"\"\"

    success: bool
    job_id: str
    status: str
    document_id: str | None = None
    message: str
    progress: float = 0.0
    progress_message: str | None = None
    error: str | None = None"""

if old_response_model in content and "progress: float" not in content:
    content = content.replace(old_response_model, new_response_model)

old_endpoint = """@router.get("/status/{job_id}", response_model=JobStatusResponse)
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
        error=job.error,
    )"""

new_endpoint = """@router.get("/status/{job_id}", response_model=JobStatusResponse)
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
    )"""

if old_endpoint in content and "progress=" not in content:
    content = content.replace(old_endpoint, new_endpoint)

file_path.write_text(content, encoding="utf-8")
print("Successfully updated processing.py")
