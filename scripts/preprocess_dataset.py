#!/usr/bin/env python3
"""
Preprocess the resume PDF dataset by extracting and caching layout blocks.
This speeds up the labeling workstation by performing the time-consuming OCR and layout extraction upfront.
"""

from __future__ import annotations

import hashlib
import os
import sys
import time
from pathlib import Path

# Add project root to path to ensure backend imports work
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from backend.core.extraction.pdf import extract_pdf_document

def find_all_pdfs(root_dir: Path, dir_name: str) -> list[dict]:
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
                    "full_path": full_path,
                })
    return pdf_files

def main():
    print("=" * 70)
    print("        RESUME DATASET PREPROCESSING & OCR CACHING ENGINE        ")
    print("=" * 70)

    resumes_pdf_dir = project_root / "Resumes_PDF"
    resumes_dataset_dir = project_root / "Resumes_PDF_Dataset"

    print(f"Scanning for PDF files in:")
    print(f" - {resumes_pdf_dir}")
    print(f" - {resumes_dataset_dir}")

    all_files = []
    all_files.extend(find_all_pdfs(resumes_pdf_dir, "Resumes_PDF"))
    all_files.extend(find_all_pdfs(resumes_dataset_dir, "Resumes_PDF_Dataset"))

    total_files = len(all_files)
    print(f"\nFound {total_files} PDF files to process.")

    cache_dir = project_root / "data" / "cache" / "blocks"
    cache_dir.mkdir(parents=True, exist_ok=True)
    print(f"Cache directory: {cache_dir}\n")

    processed_count = 0
    cached_count = 0
    failed_count = 0

    start_time = time.time()

    for idx, f in enumerate(all_files, 1):
        resume_id = f["resume_id"]
        full_path = f["full_path"]
        filename = f["filename"]
        category = f["category"]
        directory = f["directory"]

        resume_id_hash = hashlib.sha256(resume_id.encode()).hexdigest()
        cache_path = cache_dir / f"{resume_id_hash}.json"

        # Check if cache exists and is newer than the PDF
        if cache_path.exists() and cache_path.stat().st_mtime > full_path.stat().st_mtime:
            print(f"[{idx}/{total_files}] ⚡ Cached: {directory}/{category}/{filename}")
            cached_count += 1
            continue

        print(f"[{idx}/{total_files}] 🔍 Extracting: {directory}/{category}/{filename}...", end="", flush=True)
        
        file_start = time.time()
        try:
            # Extract document (disabling rendering page images to optimize speed & disk space)
            result = extract_pdf_document(full_path, render_page_images_enabled=False)
            doc = result.raw_document
            
            # Save to cache
            cache_path.write_text(doc.model_dump_json(), encoding="utf-8")
            elapsed = time.time() - file_start
            print(f" OK ({elapsed:.2f}s)")
            processed_count += 1
        except Exception as exc:
            print(f" FAILED")
            print(f"    Error: {exc}", file=sys.stderr)
            failed_count += 1

    total_time = time.time() - start_time
    print("=" * 70)
    print("                          PROCESSING SUMMARY                          ")
    print("=" * 70)
    print(f"Total files:      {total_files}")
    print(f"Already cached:   {cached_count}")
    print(f"Newly processed:  {processed_count}")
    print(f"Failed:           {failed_count}")
    print(f"Total time taken: {total_time:.2f} seconds")
    print("=" * 70)

if __name__ == "__main__":
    main()
