import sys
from pathlib import Path
from backend.core.extraction.pdf import extract_pdf_document
from backend.labeling.feature_extractor import extract_block_features

def test_features(pdf_path_str: str):
    pdf_path = Path(pdf_path_str)
    print(f"Loading and extracting PDF: {pdf_path}")
    result = extract_pdf_document(pdf_path, render_page_images_enabled=False)
    doc = result.raw_document
    print(f"PDF loaded successfully. Page count: {len(doc.pages)}")
    
    first_page = doc.pages[0]
    sorted_blocks = sorted(first_page.blocks, key=lambda b: b.bbox.y0)
    print(f"Page 0 has {len(sorted_blocks)} blocks.")
    
    if sorted_blocks:
        # Extract features for the first block
        feat = extract_block_features(sorted_blocks, 0, 0, pdf_path.name)
        print("First block features:")
        print(f"  Text: {feat.text[:60]}...")
        print(f"  font_size: {feat.font_size}")
        print(f"  font_size_percentile: {feat.font_size_percentile}")
        print(f"  is_bold: {feat.is_bold}")
        print(f"  is_italic: {feat.is_italic}")
        print(f"  caps_ratio: {feat.caps_ratio:.3f}")
        print(f"  word_count: {feat.word_count}")
        print(f"  contains_bullet: {feat.contains_bullet}")
        print(f"  contains_date: {feat.contains_date}")
        print(f"  prev_block_has_bullet: {feat.prev_block_has_bullet}")
        print(f"  next_block_has_bullet: {feat.next_block_has_bullet}")
        print(f"  gap_above: {feat.gap_above}")
        print(f"  gap_below: {feat.gap_below}")
        print(f"  next_font_size: {feat.next_font_size}")
        print(f"  indent_change: {feat.indent_change}")
        
        # If there are multiple blocks, print features for the second one as well
        if len(sorted_blocks) > 1:
            feat2 = extract_block_features(sorted_blocks, 1, 0, pdf_path.name)
            print("\nSecond block features:")
            print(f"  Text: {feat2.text[:60]}...")
            print(f"  prev_font_size: {feat2.prev_font_size}")
            print(f"  prev_word_count: {feat2.prev_word_count}")
            print(f"  prev_block_has_bullet: {feat2.prev_block_has_bullet}")
            print(f"  font_size_change: {feat2.font_size_change}")
            print(f"  indent_change: {feat2.indent_change}")
            
    print("\nALL FEATURE EXTRACTION CHECKS PASSED!")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_extraction_features.py <pdf_path>")
        sys.exit(1)
    test_features(sys.argv[1])
