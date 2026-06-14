from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from backend.core.config import Settings, get_settings
from backend.core.extraction.pdf import extract_pdf_document
from backend.labeling.store import LabelStore, LabelRecord
from backend.labeling.feature_extractor import extract_block_features, BlockFeatureVector
from backend.models import Document

router = APIRouter(prefix="/api/labeling", tags=["labeling"])

# ---------------------------------------------------------------------------
# Response / request models
# ---------------------------------------------------------------------------

class ResumeInfo(BaseModel):
    resume_id: str
    filename: str
    category: str
    directory: str  # "Resumes_PDF" or "Resumes_PDF_Dataset"
    labeled_count: int
    file_size_bytes: int


class BlockItem(BaseModel):
    block_id: str
    page_index: int
    block_index: int
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    features: BlockFeatureVector


class PageInfo(BaseModel):
    page_index: int
    width: float
    height: float


class LabelData(BaseModel):
    """Per-block annotation returned by the API (matches LabelRecord minus resume_id/block_id)."""
    section_type: Optional[str] = None
    role: Optional[str] = None
    parent_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ResumeBlocksResponse(BaseModel):
    resume_id: str
    pages: List[PageInfo]
    blocks: List[BlockItem]
    labels: Dict[str, LabelData]  # block_id → LabelData


class SaveLabelPayload(BaseModel):
    resume_id: str
    block_id: str
    section_type: Optional[str] = None
    role: Optional[str] = None
    parent_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class BulkLabelUpdate(BaseModel):
    block_id: str
    section_type: Optional[str] = None
    role: Optional[str] = None
    parent_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class BulkSaveLabelsPayload(BaseModel):
    resume_id: str
    updates: List[BulkLabelUpdate]


# ---------------------------------------------------------------------------
# Allowed values (validated server-side to keep future extension easy)
# ---------------------------------------------------------------------------

ALLOWED_SECTION_TYPES = {
    "EDUCATION", "EXPERIENCE", "SKILLS", "PERSONAL_DETAILS", "MISCELLANEOUS", None
}

ALLOWED_ROLES = {"HEADING", "SUB_HEADING", None}


# ---------------------------------------------------------------------------
# Dependency helpers
# ---------------------------------------------------------------------------

def get_label_store() -> LabelStore:
    project_root = get_project_root()
    labels_file = project_root / "backend" / "data" / "labels" / "labels.jsonl"
    return LabelStore(str(labels_file))


def find_all_pdfs(root_dir: Path, dir_name: str) -> List[dict]:
    pdf_files = []
    if not root_dir.exists():
        return pdf_files

    for dirpath, _, filenames in os.walk(root_dir):
        category = Path(dirpath).relative_to(root_dir).name or "General"
        for f in filenames:
            if f.lower().endswith(".pdf"):
                full_path = Path(dirpath) / f
                rel_path = full_path.relative_to(root_dir.parent)
                pdf_files.append({
                    "resume_id": str(rel_path.as_posix()),
                    "filename": f,
                    "category": category,
                    "directory": dir_name,
                    "file_size_bytes": full_path.stat().st_size,
                    "full_path": full_path,
                })
    return pdf_files


def get_project_root() -> Path:
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / "pyproject.toml").exists():
            return parent
    return Path("/home/dheeraj/resume-section-classification").resolve()


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/resumes", response_model=List[ResumeInfo])
async def list_resumes(
    settings: Settings = Depends(get_settings),
    store: LabelStore = Depends(get_label_store),
    only_preprocessed: bool = Query(default=False),
) -> List[ResumeInfo]:
    """List all discoverable PDFs with label status."""
    project_root = get_project_root()
    resumes_pdf_dir = project_root / "Resumes_PDF"
    resumes_dataset_dir = project_root / "Resumes_PDF_Dataset"

    all_files: List[dict] = []
    all_files.extend(find_all_pdfs(resumes_pdf_dir, "Resumes_PDF"))
    all_files.extend(find_all_pdfs(resumes_dataset_dir, "Resumes_PDF_Dataset"))

    if only_preprocessed:
        filtered_files = []
        cache_dir = project_root / "data" / "cache" / "blocks"
        for f in all_files:
            resume_id = f["resume_id"]
            resume_id_hash = hashlib.sha256(resume_id.encode()).hexdigest()
            cache_path = cache_dir / f"{resume_id_hash}.json"
            if cache_path.exists():
                filtered_files.append(f)
        all_files = filtered_files

    all_labels = store.load_all()
    label_counts: Dict[str, int] = {}
    for r in all_labels:
        if not (r.section_type is None and r.role is None and r.parent_id is None):
            label_counts[r.resume_id] = label_counts.get(r.resume_id, 0) + 1

    resumes = [
        ResumeInfo(
            resume_id=f["resume_id"],
            filename=f["filename"],
            category=f["category"],
            directory=f["directory"],
            labeled_count=label_counts.get(f["resume_id"], 0),
            file_size_bytes=f["file_size_bytes"],
        )
        for f in all_files
    ]
    resumes.sort(key=lambda r: (r.directory, r.category, r.filename))
    return resumes


@router.get("/resumes/download")
async def download_resume(
    resume_id: str,
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    """Download the original PDF for client-side rendering."""
    project_root = get_project_root()
    full_path = project_root / resume_id

    if not full_path.exists() or not full_path.is_file():
        raise HTTPException(status_code=404, detail=f"PDF not found: {resume_id}")

    return FileResponse(
        path=full_path,
        media_type="application/pdf",
        filename=full_path.name,
    )


@router.get("/resumes/blocks", response_model=ResumeBlocksResponse)
async def get_resume_blocks(
    resume_id: str,
    settings: Settings = Depends(get_settings),
    store: LabelStore = Depends(get_label_store),
) -> ResumeBlocksResponse:
    """Extract / cache PDF layout blocks and return them with current annotations."""
    project_root = get_project_root()
    full_path = project_root / resume_id

    if not full_path.exists() or not full_path.is_file():
        raise HTTPException(status_code=404, detail=f"PDF not found: {resume_id}")

    # ---- Cache logic -------------------------------------------------------
    resume_id_hash = hashlib.sha256(resume_id.encode()).hexdigest()
    cache_dir = project_root / "data" / "cache" / "blocks"
    cache_path = cache_dir / f"{resume_id_hash}.json"

    doc: Optional[Document] = None
    pdf_mtime = full_path.stat().st_mtime

    if cache_path.exists() and cache_path.stat().st_mtime > pdf_mtime:
        try:
            doc = Document.model_validate_json(cache_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    if doc is None:
        try:
            result = extract_pdf_document(full_path, render_page_images_enabled=False)
            doc = result.raw_document
            cache_dir.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(doc.model_dump_json(), encoding="utf-8")
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=f"Extraction pipeline failed on {resume_id}: {exc}",
            )
    # ---- Build response ----------------------------------------------------
    pages_info: List[PageInfo] = []
    blocks_items: List[BlockItem] = []

    for page in doc.pages:
        pages_info.append(
            PageInfo(
                page_index=page.page_index,
                width=page.width,
                height=page.height,
            )
        )

        sorted_page_blocks = sorted(page.blocks, key=lambda b: b.bbox.y0)

        for block_idx, block in enumerate(sorted_page_blocks):
            features = extract_block_features(
                blocks=sorted_page_blocks,
                block_index=block_idx,
                page_index=page.page_index,
                resume_id=resume_id,
            )
            blocks_items.append(
                BlockItem(
                    block_id=block.block_id,
                    page_index=page.page_index,
                    block_index=block_idx,
                    text=block.text or "",
                    x0=block.bbox.x0,
                    y0=block.bbox.y0,
                    x1=block.bbox.x1,
                    y1=block.bbox.y1,
                    features=features,
                )
            )

    # ---- Labels ------------------------------------------------------------
    raw_labels = store.get_by_resume(resume_id)  # Dict[str, LabelRecord]
    labels: Dict[str, LabelData] = {
        block_id: LabelData(
            section_type=rec.section_type,
            role=rec.role,
            parent_id=rec.parent_id,
            metadata=rec.metadata,
        )
        for block_id, rec in raw_labels.items()
    }

    return ResumeBlocksResponse(
        resume_id=resume_id,
        pages=pages_info,
        blocks=blocks_items,
        labels=labels,
    )


@router.post("/labels")
async def save_label(
    payload: SaveLabelPayload,
    store: LabelStore = Depends(get_label_store),
) -> dict:
    # Allow any section_type string for custom headings
    if payload.role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid role '{payload.role}'. Allowed: {ALLOWED_ROLES}",
        )

    record = LabelRecord(
        resume_id=payload.resume_id,
        block_id=payload.block_id,
        section_type=payload.section_type,
        role=payload.role,
        parent_id=payload.parent_id,
        metadata=payload.metadata,
    )
    store.save(record)
    return {"status": "success", "message": f"Label saved for block {payload.block_id}"}


@router.post("/labels/bulk")
async def save_labels_bulk(
    payload: BulkSaveLabelsPayload,
    store: LabelStore = Depends(get_label_store),
) -> dict:
    """Bulk-upsert annotations. Used by the section-box drawing tool."""
    records = [
        LabelRecord(
            resume_id=payload.resume_id,
            block_id=u.block_id,
            section_type=u.section_type,
            role=u.role,
            parent_id=u.parent_id,
            metadata=u.metadata,
        )
        for u in payload.updates
    ]
    store.save_bulk(records)
    return {
        "status": "success",
        "message": f"Saved {len(records)} annotations for resume {payload.resume_id}",
    }


@router.delete("/labels")
async def delete_label(
    resume_id: str = Query(...),
    block_id: str = Query(...),
    store: LabelStore = Depends(get_label_store),
) -> dict:
    """Delete a label for a specific block."""
    deleted = store.delete(resume_id, block_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Label not found")
    return {"status": "success", "message": f"Label deleted for block {block_id}"}


@router.delete("/labels/resume")
async def delete_resume_labels(
    resume_id: str = Query(...),
    store: LabelStore = Depends(get_label_store),
) -> dict:
    """Delete ALL labels for a specific resume (clear all annotations)."""
    deleted_count = store.delete_by_resume(resume_id)
    return {
        "status": "success",
        "deleted_count": deleted_count,
        "message": f"Cleared {deleted_count} labels for resume {resume_id}",
    }
