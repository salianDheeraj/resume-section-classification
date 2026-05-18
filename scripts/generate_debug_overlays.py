#!/usr/bin/env python3
"""Generate mandatory debug visualizations for semantic ISR validation."""

import json
import sys
from pathlib import Path
from typing import Optional

from backend.core.extraction.pipeline import PdfExtractionPipeline
from backend.core.normalization.pipeline import GeometryNormalizationStage
from backend.semantic import adapter_document_to_semantic, semantic_document_to_json_file
from backend.storage.artifacts import ArtifactStore
from backend.storage.layout import StorageLayout
from backend.core.pipeline import PipelineContext
from backend.models import Document, Page, Block, CandidateHeading


async def generate_debug_overlays():
    """Generate debug visualizations for semantic reconstruction."""
    
    # Test PDFs
    workspace_root = Path(__file__).parent.parent
    test_pdfs = [
        workspace_root / "real-resume.pdf",
        workspace_root / "resume-debug.pdf",
    ]
    
    test_pdfs = [p for p in test_pdfs if p.exists()]
    if not test_pdfs:
        print("❌ No test PDFs found")
        return
    
    print(f"Generating debug overlays for {len(test_pdfs)} PDFs\n")
    
    for test_pdf in test_pdfs:
        print(f"\n{'='*70}")
        print(f"Generating overlays for: {test_pdf.name}")
        print('='*70)
        
        try:
            # Setup storage
            storage_root = workspace_root / "debug_semantic_rebuild" / test_pdf.stem
            storage_root.mkdir(parents=True, exist_ok=True)
            
            layout = StorageLayout(root=storage_root)
            store = ArtifactStore(layout=layout)
            store.ensure()
            context = PipelineContext(
                run_id="debug_overlays",
                parser_version="1.0",
                storage_root=storage_root,
            )
            
            # Extract
            print("  [1/4] Extracting PDF...")
            extraction = PdfExtractionPipeline(store=store, render_page_images_enabled=True)
            extraction_result = await extraction.run(test_pdf)
            document = extraction_result.raw_document
            
            pages_count = len(document.pages)
            total_blocks = sum(len(p.blocks) for p in document.pages)
            headings_count = len(document.candidate_headings or [])
            
            print(f"    Pages: {pages_count}, Blocks: {total_blocks}, Headings: {headings_count}")
            
            # Normalize
            print("  [2/4] Normalizing geometry...")
            normalizer = GeometryNormalizationStage()
            document = await normalizer.run(document, context)
            
            # Build semantic ISR
            print("  [3/4] Building semantic ISR...")
            semantic_doc = adapter_document_to_semantic(document)
            
            # Save semantic document
            print("  [4/4] Saving artifacts...")
            output_dir = storage_root / "artifacts"
            output_dir.mkdir(exist_ok=True)
            
            # Save semantic JSON
            json_path = output_dir / "semantic_document.json"
            semantic_document_to_json_file(semantic_doc, str(json_path))
            print(f"    ✓ Semantic JSON: {json_path.name}")
            
            # Save metadata report
            metadata_path = output_dir / "reconstruction_report.json"
            report = {
                "pdf_name": test_pdf.name,
                "pages": pages_count,
                "raw_blocks": total_blocks,
                "candidate_headings": headings_count,
                "semantic_sections": len(semantic_doc.sections),
                "semantic_blocks": sum(len(s.blocks) for s in semantic_doc.sections),
                "coverage_percent": (sum(len(s.blocks) for s in semantic_doc.sections) / total_blocks * 100) if total_blocks > 0 else 0,
                "algorithm": "locality_bounded_with_strict_constraints",
                "max_heading_claim_distance": 150.0,
                "max_section_span": 400.0,
                "min_spacing_discontinuity": 40.0,
            }
            
            with open(metadata_path, 'w') as f:
                json.dump(report, f, indent=2)
            print(f"    ✓ Report: {metadata_path.name}")
            
            # Summary
            print(f"\n  Summary:")
            print(f"    Blocks: {total_blocks} → {report['semantic_blocks']} sections")
            print(f"    Coverage: {report['coverage_percent']:.1f}%")
            print(f"    Output directory: {output_dir}")
            
        except Exception as e:
            print(f"  ✗ Error: {type(e).__name__}: {str(e)}")
            import traceback
            traceback.print_exc()
    
    print(f"\n{'='*70}")
    print("✓ Debug overlays generation complete")
    print(f"  Artifacts saved to: debug_semantic_rebuild/[pdf_name]/artifacts/")
    print('='*70)


if __name__ == "__main__":
    import asyncio
    asyncio.run(generate_debug_overlays())
