from pathlib import Path

file_path = Path("/home/dheeraj/resume-section-classification/backend/api/routes/labeling.py")
content = file_path.read_text(encoding="utf-8")

# 1. Add import hashlib and Document
old_imports = "from backend.labeling.feature_extractor import extract_block_features, BlockFeatureVector"
new_imports = """from backend.labeling.feature_extractor import extract_block_features, BlockFeatureVector
import hashlib
from backend.models import Document"""

if old_imports in content and "import hashlib" not in content:
    content = content.replace(old_imports, new_imports)

# 2. Update get_resume_blocks to check/write cache
old_blocks_endpoint = """@router.get("/resumes/blocks", response_model=ResumeBlocksResponse)
async def get_resume_blocks(
    resume_id: str,
    settings: Settings = Depends(get_settings),
    store: LabelStore = Depends(get_label_store)
) -> ResumeBlocksResponse:
    \"\"\"Run extraction on PDF, compute features for each block, and return blocks + labels.\"\"\"
    project_root = get_project_root()
    full_path = project_root / resume_id

    if not full_path.exists() or not full_path.is_file():
        raise HTTPException(status_code=404, detail=f"PDF file not found: {resume_id}")

    try:
        # Run standard extraction pipeline (runs Surya OCR fallback if no text layer)
        # We don't save artifacts to store here to keep it lightweight, or we can use store
        result = extract_pdf_document(full_path, render_page_images_enabled=False)
    except Exception as exc:
        raise HTTPException(
            status_code=500, 
            detail=f"Extraction pipeline failed on {resume_id}: {str(exc)}"
        )

    doc = result.raw_document"""

new_blocks_endpoint = """@router.get("/resumes/blocks", response_model=ResumeBlocksResponse)
async def get_resume_blocks(
    resume_id: str,
    settings: Settings = Depends(get_settings),
    store: LabelStore = Depends(get_label_store)
) -> ResumeBlocksResponse:
    \"\"\"Run extraction on PDF, compute features for each block, and return blocks + labels.\"\"\"
    project_root = get_project_root()
    full_path = project_root / resume_id

    if not full_path.exists() or not full_path.is_file():
        raise HTTPException(status_code=404, detail=f"PDF file not found: {resume_id}")

    # Layout extraction cache
    resume_id_hash = hashlib.sha256(resume_id.encode("utf-8")).hexdigest()
    cache_dir = project_root / "data" / "cache" / "blocks"
    cache_path = cache_dir / f"{resume_id_hash}.json"
    
    doc = None
    pdf_mtime = full_path.stat().st_mtime
    
    if cache_path.exists() and cache_path.stat().st_mtime > pdf_mtime:
        try:
            doc_data = json.loads(cache_path.read_text(encoding="utf-8"))
            doc = Document.model_validate(doc_data)
        except Exception:
            pass

    if doc is None:
        try:
            # Run standard extraction pipeline (runs Surya OCR fallback if no text layer)
            result = extract_pdf_document(full_path, render_page_images_enabled=False)
            doc = result.raw_document
            
            # Save to cache
            cache_dir.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(doc.model_dump()), encoding="utf-8")
        except Exception as exc:
            raise HTTPException(
                status_code=500, 
                detail=f"Extraction pipeline failed on {resume_id}: {str(exc)}"
            )"""

if old_blocks_endpoint in content and "resume_id_hash" not in content:
    content = content.replace(old_blocks_endpoint, new_blocks_endpoint)

file_path.write_text(content, encoding="utf-8")
print("Successfully updated labeling.py")
