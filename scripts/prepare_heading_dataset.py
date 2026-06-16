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
    print(f"Total labeled resumes found: {len(labeled_resumes)}")
    
    # Create mapping of (resume_id, block_id) -> LabelRecord
    label_map = {(r.resume_id, r.block_id): r for r in all_labels}
    
    dataset_records = []
    
    for resume_id in labeled_resumes:
        resume_hash = hashlib.sha256(resume_id.encode()).hexdigest()
        cache_path = cache_dir / f"{resume_hash}.json"
        
        if not cache_path.exists():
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
                
                # Strict Binary Target
                feat_dict["is_heading"] = 1 if (label_rec and label_rec.role == "HEADING") else 0
                feat_dict["text"] = block.text.strip().replace('\n', ' ')
                
                dataset_records.append(feat_dict)
                
    if not dataset_records:
        print("No records extracted.")
        return
        
    df = pd.DataFrame(dataset_records)
    out_dir = project_root / "backend" / "data" / "ml"
    out_dir.mkdir(parents=True, exist_ok=True)
    
    # Summary required by user
    print("-" * 30)
    print("DATASET SUMMARY")
    print(f"Total resumes:      {len(labeled_resumes)}")
    print(f"Total blocks:       {len(df)}")
    headings_count = df['is_heading'].sum()
    non_headings_count = len(df) - headings_count
    print(f"Total headings:     {headings_count}")
    print(f"Total non-headings: {non_headings_count}")
    print(f"Heading ratio:      {headings_count / len(df):.2%}")
    print("-" * 30)
    
    out_csv = out_dir / "dataset.csv"
    df.to_csv(out_csv, index=False)
    print(f"Saved dataset to {out_csv}")
    
    try:
        import pyarrow
        out_parquet = out_dir / "dataset.parquet"
        df.to_parquet(out_parquet, engine='pyarrow', index=False)
        print(f"Saved dataset to {out_parquet}")
    except ImportError:
        print("Warning: 'pyarrow' is not installed. Parquet export skipped.")

if __name__ == "__main__":
    prepare_dataset()
