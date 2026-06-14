#!/usr/bin/env python3
"""
Debug script to find which document causes the NoneType/float error.
Processes documents with verbose logging enabled.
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
        logging.FileHandler('/tmp/localized_projection_debug.log', mode='w')
    ]
)

logger = logging.getLogger(__name__)

def get_document_id(file_path: str) -> str:
    """Extract document ID from file path."""
    filename = Path(file_path).stem
    return filename

def find_problematic_documents(search_path: str = "/home/dheeraj/resume-section-classification/Resumes_PDF") -> list:
    """
    Find all PDF documents in the specified directory.
    Returns list of (doc_id, file_path) tuples.
    """
    docs = []
    
    # Search for PDFs
    for pdf_file in Path(search_path).rglob("*.pdf"):
        doc_id = get_document_id(str(pdf_file))
        docs.append((doc_id, str(pdf_file)))
    
    logger.info(f"Found {len(docs)} documents in {search_path}")
    return docs

def test_document(doc_id: str, file_path: str) -> Optional[str]:
    """
    Test a single document and return error message if one occurs.
    """
    logger.info(f"\n{'='*80}")
    logger.info(f"Testing document: {doc_id} ({file_path})")
    logger.info(f"{'='*80}")
    
    try:
        import fitz
        logger.debug(f"Opening PDF: {file_path}")
        doc = fitz.open(file_path)
        
        logger.info(f"Document has {len(doc)} pages")
        
        # Get first page for testing
        page = doc[0]
        logger.debug(f"Processing page 0...")
        
        # Try to extract drawings (this is where the error often occurs)
        from backend.semantic.containment.vector_extraction import VectorDrawingExtractor
        logger.debug(f"Extracting graphics from page...")
        graphics = VectorDrawingExtractor.extract_page_graphics(page)
        logger.info(f"Successfully extracted {len(graphics)} graphics")
        
        doc.close()
        return None
        
    except Exception as e:
        error_msg = f"{type(e).__name__}: {e}"
        logger.error(f"ERROR in document {doc_id}: {error_msg}", exc_info=True)
        return error_msg

def main():
    print("\n" + "="*80)
    print("LOCALIZED PROJECTION DEBUG TOOL")
    print("Finding documents that cause NoneType/float errors...")
    print("="*80 + "\n")
    
    # Find documents
    docs = find_problematic_documents()
    
    if not docs:
        logger.warning("No documents found. Check search path.")
        return
    
    # Test each document
    problematic_docs = []
    for idx, (doc_id, file_path) in enumerate(docs[:5]):  # Test first 5 for now
        error = test_document(doc_id, file_path)
        if error:
            problematic_docs.append({
                'doc_id': doc_id,
                'file_path': file_path,
                'error': error
            })
    
    # Summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print(f"Total documents tested: {min(5, len(docs))}")
    print(f"Documents with errors: {len(problematic_docs)}")
    
    if problematic_docs:
        print("\nProblematic documents:")
        for doc_info in problematic_docs:
            print(f"\n  ID: {doc_info['doc_id']}")
            print(f"  Path: {doc_info['file_path']}")
            print(f"  Error: {doc_info['error']}")
    else:
        print("\nNo errors found in tested documents!")
    
    print(f"\nDetailed logs written to: /tmp/localized_projection_debug.log")
    print("="*80 + "\n")

if __name__ == "__main__":
    main()
