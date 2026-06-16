import os
import sys
import json
import joblib
import pandas as pd
from pathlib import Path

# Fix python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.labeling.store import LabelStore
from backend.core.extraction.pdf import extract_pdf_document
from backend.labeling.feature_extractor import extract_block_features

def test_sample():
    project_root = Path(__file__).resolve().parent.parent
    
    # Load Model
    model_path = project_root / "backend" / "data" / "models" / "heading_model.joblib"
    if not model_path.exists():
        print(f"Error: Model not found at {model_path}")
        return
        
    saved_data = joblib.load(model_path)
    model = saved_data['model']
    feature_cols = saved_data['features']
    print(f"Loaded {saved_data.get('model_name', 'CatBoost')} model.")
    
    # Identify labeled resumes to exclude them
    labels_file = project_root / "backend" / "data" / "labels" / "labels.jsonl"
    store = LabelStore(str(labels_file))
    labeled_resumes = set(r.resume_id for r in store.load_all())
    
    # Find unlabeled resumes
    pdf_dir = project_root / "Resumes_PDF_Dataset"
    all_pdfs = list(pdf_dir.glob("**/*.pdf"))
    
    unlabeled = []
    for p in all_pdfs:
        rel_path = p.relative_to(project_root.parent)
        if str(rel_path.as_posix()) not in labeled_resumes:
            unlabeled.append(p)
            
    import random
    random.seed(42)
    sample_pdfs = random.sample(unlabeled, min(5, len(unlabeled)))
    
    results = []
    
    for pdf_path in sample_pdfs:
        print(f"Processing {pdf_path.name}...")
        try:
            result = extract_pdf_document(pdf_path, render_page_images_enabled=False)
            doc = result.raw_document
        except Exception as e:
            print(f"Failed to process {pdf_path.name}: {e}")
            continue
            
        resume_preds = {
            "resume": pdf_path.name,
            "headings_found": []
        }
        
        for page in doc.pages:
            sorted_blocks = sorted(page.blocks, key=lambda b: b.bbox.y0)
            
            for i, block in enumerate(sorted_blocks):
                features = extract_block_features(sorted_blocks, i, page.page_index, "test")
                feat_dict = features.model_dump()
                
                # Prepare row
                row = pd.DataFrame([feat_dict])[feature_cols].fillna(0)
                
                # Predict
                prob = model.predict_proba(row)[0][1]
                
                if prob > 0.5:
                    resume_preds["headings_found"].append({
                        "text": block.text.strip().replace('\n', ' '),
                        "probability": round(prob, 3),
                        "page": page.page_index,
                        "font_size": round(features.font_size, 1),
                        "is_bold": bool(features.is_bold)
                    })
        
        results.append(resume_preds)
        
    out_dir = project_root / "backend" / "data" / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "inference_sample.json"
    
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
        
    print(f"\nInference complete! Saved predictions to {out_path}")

if __name__ == "__main__":
    test_sample()
