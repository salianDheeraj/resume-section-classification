#!/usr/bin/env python3
"""
Debug script to test ContainmentRuntimeContext initialization which triggers the error.
"""

import sys
import os
import logging
import json
from pathlib import Path
from typing import Optional

# Configure logging to show all debug messages
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s | %(name)s | %(levelname)s | %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('/tmp/containment_runtime_debug.log', mode='w')
    ]
)

logger = logging.getLogger(__name__)

def get_document_id(file_path: str) -> str:
    """Extract document ID from file path."""
    filename = Path(file_path).stem
    return filename

def test_document_containment(doc_id: str, file_path: str) -> Optional[str]:
    """
    Test a single document's containment runtime context creation.
    This is where the error likely occurs.
    """
    logger.info(f"\n{'='*80}")
    logger.info(f"Testing document containment: {doc_id}")
    logger.info(f"File: {file_path}")
    logger.info(f"{'='*80}")
    
    try:
        # Build minimal document object
        from backend.models import Document
        from backend.core.extraction import TextExtractionPipeline
        
        # Extract text spans from the document
        logger.debug(f"Extracting text spans from PDF...")
        text_pipeline = TextExtractionPipeline()
        spans = text_pipeline.extract_from_pdf(file_path)
        logger.info(f"Extracted {len(spans)} spans")
        
        # Create document object
        doc = Document(
            id=doc_id,
            source_path=file_path,
            raw_text="",  # Not needed for this test
        )
        
        # Now try to create containment runtime context - this is where error occurs
        logger.debug(f"Creating ContainmentRuntimeContext...")
        from backend.semantic.containment.containment_runtime import ContainmentRuntimeContext
        context = ContainmentRuntimeContext(spans, doc)
        
        logger.info(f"✅ SUCCESS: ContainmentRuntimeContext created")
        logger.info(f"   - Profiles: {len(context.profiles)} pages")
        logger.info(f"   - Clusters: {len(context.clusters)} pages")
        logger.info(f"   - Localized valleys: {len(context.localized_valleys)} pages")
        logger.info(f"   - Graphics: {len(context.containment_graphics)} items")
        
        return None
        
    except Exception as e:
        error_msg = f"{type(e).__name__}: {e}"
        logger.error(f"❌ ERROR in document {doc_id}: {error_msg}", exc_info=True)
        return error_msg

def main():
    print("\n" + "="*80)
    print("CONTAINMENT RUNTIME DEBUG TOOL")
    print("Testing ContainmentRuntimeContext initialization...")
    print("="*80 + "\n")
    
    # Find documents
    search_path = "/home/dheeraj/resume-section-classification/Resumes_PDF"
    pdf_files = list(Path(search_path).rglob("*.pdf"))[:10]  # Test first 10
    
    logger.info(f"Found {len(pdf_files)} documents to test")
    
    if not pdf_files:
        logger.warning("No documents found.")
        return
    
    # Test each document
    problematic_docs = []
    for idx, file_path in enumerate(pdf_files):
        doc_id = get_document_id(str(file_path))
        logger.info(f"\n[{idx+1}/{len(pdf_files)}] Processing {doc_id}...")
        
        error = test_document_containment(doc_id, str(file_path))
        if error:
            problematic_docs.append({
                'doc_id': doc_id,
                'file_path': str(file_path),
                'error': error
            })
    
    # Summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print(f"Total documents tested: {len(pdf_files)}")
    print(f"Documents with errors: {len(problematic_docs)}")
    
    if problematic_docs:
        print("\n❌ Problematic documents:")
        for doc_info in problematic_docs:
            print(f"\n  ID: {doc_info['doc_id']}")
            print(f"  Path: {doc_info['file_path']}")
            print(f"  Error: {doc_info['error']}")
    else:
        print("\n✅ No errors found in tested documents!")
    
    print(f"\nDetailed logs written to: /tmp/containment_runtime_debug.log")
    print("="*80 + "\n")

if __name__ == "__main__":
    main()
