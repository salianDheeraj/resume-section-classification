import fitz
from pathlib import Path

def inspect_real_resume():
    pdf_path = Path("/home/dheeraj/resume-section-classification/real-resume.pdf")
    if not pdf_path.exists():
        print(f"Error: {pdf_path} does not exist.")
        return
        
    try:
        with fitz.open(pdf_path) as doc:
            print(f"File: {pdf_path}")
            print(f"Page count: {len(doc)}")
            for idx, page in enumerate(doc):
                print(f"\n--- Page {idx} ---")
                text = page.get_text()
                print(f"Text snippet: {text[:200]}...")
                
                # Check for Rohan/Anurag in page text
                if "Rohan" in text:
                    print("Contains 'Rohan'")
                if "Anurag" in text:
                    print("Contains 'Anurag'")
                    
                # Inspect page drawings
                drawings = page.get_drawings()
                print(f"get_drawings() count: {len(drawings)}")
                if drawings:
                    print(f"Sample drawing 0: {drawings[0]}")
                else:
                    print("WARNING: get_drawings() returned nothing!")
                    
                    # Inspect block structure for underscores or image blocks
                    blocks = page.get_text("dict")["blocks"]
                    underscore_spans = []
                    image_blocks = []
                    for b in blocks:
                        if b.get("type") == 0:
                            for line in b.get("lines", []):
                                for span in line.get("spans", []):
                                    txt = span.get("text", "")
                                    if any(char in txt for char in ("_", "-", "—", "•")):
                                        underscore_spans.append((span.get("bbox"), txt))
                        elif b.get("type") == 1:
                            image_blocks.append(b.get("bbox"))
                            
                    print(f"Underscore/dash-like text spans count: {len(underscore_spans)}")
                    if underscore_spans:
                        print(f"Sample: {underscore_spans[:10]}")
                    print(f"Image blocks count: {len(image_blocks)}")
                    if image_blocks:
                        print(f"Sample images: {image_blocks[:5]}")
    except Exception as e:
        print(f"Exception: {e}")

if __name__ == "__main__":
    inspect_real_resume()
