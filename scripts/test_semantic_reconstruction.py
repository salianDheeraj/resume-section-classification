#!/usr/bin/env python3
"""Test semantic ISR reconstruction on sample resume."""

import sys
from pathlib import Path
import json
import asyncio

from backend.core.extraction.pipeline import PdfExtractionPipeline
from backend.core.normalization.pipeline import GeometryNormalizationStage
from backend.semantic import adapter_document_to_semantic, semantic_document_to_json_file
from backend.storage.artifacts import ArtifactStore
from backend.storage.layout import StorageLayout
from backend.core.pipeline import PipelineContext


def test_semantic_reconstruction():
    """Load resumes, extract, normalize, build semantic ISR."""
    
    # Test on known good resumes
    workspace_root = Path(__file__).parent.parent
    test_pdfs = [
        workspace_root / "real-resume.pdf",
        workspace_root / "resume-debug.pdf",
    ]
    
    # Filter to existing files
    test_pdfs = [p for p in test_pdfs if p.exists()]
    
    if not test_pdfs:
        print("❌ No test PDFs found")
        return
    
    print(f"Testing semantic reconstruction on {len(test_pdfs)} PDFs\n")
    
    all_results = []
    
    for test_pdf in test_pdfs:
        print(f"\n{'='*70}")
        print(f"Testing: {test_pdf.name}")
        print('='*70)

        try:
            # Setup storage
            storage_root = workspace_root / "debug_semantic_rebuild"
            storage_root.mkdir(exist_ok=True)
            
            layout = StorageLayout(root=storage_root)
            store = ArtifactStore(layout=layout)
            store.ensure()
            context = PipelineContext(
                run_id="test_semantic",
                parser_version="1.0",
                storage_root=storage_root,
            )
            
            # Extract
            print("  [1/3] Extracting PDF...")
            extraction = PdfExtractionPipeline(store=store, render_page_images_enabled=False)
            extraction_result = asyncio.run(extraction.run(test_pdf))
            document = extraction_result.raw_document
            
            pages_count = len(document.pages)
            total_blocks = sum(len(p.blocks) for p in document.pages)
            headings_count = len(document.candidate_headings or [])
            
            print(f"    Pages: {pages_count}, Blocks: {total_blocks}, Headings: {headings_count}")
            
            # Normalize
            print("  [2/3] Normalizing geometry...")
            normalizer = GeometryNormalizationStage()
            document = asyncio.run(normalizer.run(document, context))
            
            # Build semantic ISR
            print("  [3/3] Building semantic ISR with locality constraints...")
            semantic_doc = adapter_document_to_semantic(document)
            
            semantic_sections = len(semantic_doc.sections)
            print(f"    Semantic sections: {semantic_sections}")
            for idx, section in enumerate(semantic_doc.sections[:5]):  # Show first 5
                blocks_count = len(section.blocks)
                pages = section.metadata.get('pages', [])
                print(f"      [{idx}] {section.label}: {blocks_count} blocks, pages {pages}")
            if semantic_sections > 5:
                print(f"      ... and {semantic_sections - 5} more sections")
            
            # Save
            output_file = storage_root / f"{document.document_id}_semantic_test.json"
            semantic_document_to_json_file(semantic_doc, str(output_file))
            print(f"    ✓ Saved to: {output_file.name}")
            
            # Summary
            total_semantic_blocks = sum(len(s.blocks) for s in semantic_doc.sections)
            coverage = (total_semantic_blocks / total_blocks * 100) if total_blocks > 0 else 0
            print(f"  Coverage: {total_semantic_blocks}/{total_blocks} blocks ({coverage:.1f}%)")
            
            all_results.append({
                "pdf": test_pdf.name,
                "pages": pages_count,
                "raw_blocks": total_blocks,
                "semantic_blocks": total_semantic_blocks,
                "coverage": coverage,
                "semantic_sections": semantic_sections,
                "status": "✓",
            })
        
        except Exception as e:
            print(f"  ✗ Error: {type(e).__name__}: {str(e)[:100]}")
            import traceback
            traceback.print_exc()
            all_results.append({
                "pdf": test_pdf.name,
                "status": "✗",
                "error": str(e)[:100],
            })
    
    # Summary report
    print(f"\n{'='*70}")
    print("Summary Report")
    print('='*70)
    for result in all_results:
        if result["status"] == "✓":
            print(f"  ✓ {result['pdf']}")
            print(f"    Pages: {result['pages']}, Blocks: {result['raw_blocks']} → {result['semantic_blocks']}, "
                  f"Coverage: {result['coverage']:.1f}%, Sections: {result['semantic_sections']}")
        else:
            print(f"  ✗ {result['pdf']}: {result.get('error', 'Unknown error')}")
    
    print('='*70)
    print("✓ Test complete")
    
    # Return results only if not running inside pytest
    if "pytest" not in sys.modules:
        return all_results



if __name__ == "__main__":
    result = test_semantic_reconstruction()
    if result:
        print("✓ Test complete")
    else:
        print("❌ Test failed")
        sys.exit(1)
