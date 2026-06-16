import json
import hashlib
import os
import pandas as pd
from pathlib import Path

# Fix python path so we can import from backend
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.labeling.store import LabelStore
from backend.labeling.feature_extractor import extract_block_features
from backend.models import Document

def prepare_dataset():
    project_root = Path(__file__).resolve().parent.parent
    labels_file = project_root / "backend" / "data" / "labels" / "labels.jsonl"
    cache_dir = project_root / "data" / "cache" / "blocks"
    
    if not labels_file.exists():
        print(f"Error: Labels file not found at {labels_file}")
        return
        
    store = LabelStore(str(labels_file))
    all_labels = store.load_all()
    
    # Identify which resumes have been labeled
    labeled_resumes = set(r.resume_id for r in all_labels)
    print(f"Found {len(labeled_resumes)} labeled resumes.")
    
    # Create mapping of (resume_id, block_id) -> LabelRecord
    label_map = {(r.resume_id, r.block_id): r for r in all_labels}
    
    dataset_records = []
    
    for resume_id in labeled_resumes:
        resume_hash = hashlib.sha256(resume_id.encode()).hexdigest()
        cache_path = cache_dir / f"{resume_hash}.json"
        
        if not cache_path.exists():
            print(f"Warning: Cache missing for labeled resume {resume_id}")
            continue
            
        doc = Document.model_validate_json(cache_path.read_text(encoding="utf-8"))
        
        for page in doc.pages:
            sorted_blocks = sorted(page.blocks, key=lambda b: b.bbox.y0)
            for i, block in enumerate(sorted_blocks):
                # Extract features
                features = extract_block_features(sorted_blocks, i, page.page_index, resume_id)
                feat_dict = features.model_dump()
                
                # Attach labels
                label_rec = label_map.get((resume_id, block.block_id))
                
                feat_dict["is_heading"] = 1 if (label_rec and label_rec.role == "HEADING") else 0
                feat_dict["section_type"] = label_rec.section_type if label_rec else None
                
                dataset_records.append(feat_dict)
                
    if not dataset_records:
        print("No records extracted.")
        return
        
    df = pd.DataFrame(dataset_records)
    out_dir = project_root / "backend" / "data" / "ml"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "dataset.csv"
    
    df.to_csv(out_path, index=False)
    print(f"Successfully generated dataset with {len(df)} blocks at {out_path}")
    print(f"Total positive headings: {df['is_heading'].sum()}")
    print(f"Total labeled section types: {df['section_type'].notna().sum()}")

if __name__ == "__main__":
    prepare_dataset()
