import sys
import logging
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

# Configure logging to see Surya OCR logs
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

import fitz
from backend.extraction.text_layer_detector import TextLayerDetector
from backend.core.extraction.pdf import _extract_raw_document

def test_pdf(path_str):
    path = Path(path_str)
    print(f"\n--- Testing PDF: {path.name} ---")
    
    # 1. Check text layer detection
    detector = TextLayerDetector()
    profile = detector.detect_document(str(path))
    for p in profile.pages:
        print(f"Page {p.page_index}: has_text={p.has_text}, char_count={p.char_count}")
        
    # 2. Try raw extraction
    with fitz.open(path) as doc:
        raw_doc, ext_index, traces = _extract_raw_document(doc, path)
        print(f"Extraction complete. Raw Document has {len(raw_doc.pages)} page(s).")
        for page in raw_doc.pages:
            print(f"  Page {page.page_index} blocks count: {len(page.blocks)}")
            for b_idx, block in enumerate(page.blocks[:3]):
                print(f"    Block {b_idx} text snippet: {repr(block.text[:60])}")
            if len(page.blocks) > 3:
                print(f"    ...")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        test_pdf(sys.argv[1])
    else:
        # Default to real-resume.pdf or resume-debug.pdf if they exist
        for p in ["real-resume.pdf", "resume-debug.pdf"]:
            p_path = Path("/home/dheeraj/resume-section-classification") / p
            if p_path.exists():
                test_pdf(p_path)
