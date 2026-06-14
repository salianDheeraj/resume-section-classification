from pathlib import Path

file_path = Path("/home/dheeraj/resume-section-classification/backend/api/routes/labeling.py")
content = file_path.read_text(encoding="utf-8")

old_cache_logic = """    if cache_path.exists() and cache_path.stat().st_mtime > pdf_mtime:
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
            cache_path.write_text(json.dumps(doc.model_dump()), encoding="utf-8")"""

new_cache_logic = """    if cache_path.exists() and cache_path.stat().st_mtime > pdf_mtime:
        try:
            doc = Document.model_validate_json(cache_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    if doc is None:
        try:
            # Run standard extraction pipeline (runs Surya OCR fallback if no text layer)
            result = extract_pdf_document(full_path, render_page_images_enabled=False)
            doc = result.raw_document
            
            # Save to cache
            cache_dir.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(doc.model_dump_json(), encoding="utf-8")"""

if old_cache_logic in content:
    content = content.replace(old_cache_logic, new_cache_logic)
    file_path.write_text(content, encoding="utf-8")
    print("Successfully updated labeling.py serialization")
else:
    print("Target block not found in labeling.py")
