import os
import sys
import argparse
import json
import joblib
import pandas as pd
from pathlib import Path
from dataclasses import dataclass
from typing import List, Dict, Any, Optional

import fitz  # PyMuPDF

# Fix python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.labeling.store import LabelStore
from backend.core.extraction.pdf import extract_pdf_document
from backend.labeling.feature_extractor import extract_block_features


@dataclass
class HeadingPrediction:
    block_id: str
    text: str
    bbox: List[float]  # [x0, y0, x1, y1]
    probability: float
    predicted_label: str
    resume_id: str
    page_index: int
    features: Dict[str, Any]
    is_ground_truth: Optional[bool] = None  # None if no labels provided


def calculate_iou(boxA: List[float], boxB: List[float]) -> float:
    # Determine coordinates of the intersection rectangle
    xA = max(boxA[0], boxB[0])
    yA = max(boxA[1], boxB[1])
    xB = min(boxA[2], boxB[2])
    yB = min(boxA[3], boxB[3])

    # Compute area of intersection
    interArea = max(0, xB - xA) * max(0, yB - yA)

    # Compute area of both boxes
    boxAArea = (boxA[2] - boxA[0]) * (boxA[3] - boxA[1])
    boxBArea = (boxB[2] - boxB[0]) * (boxB[3] - boxB[1])

    if float(boxAArea + boxBArea - interArea) == 0:
        return 0.0

    # Compute IoU
    iou = interArea / float(boxAArea + boxBArea - interArea)
    return iou


def draw_predictions(pdf_path: Path, predictions: List[HeadingPrediction], output_path: Path, mode: str, show_features: bool, pages_data: dict):
    doc = fitz.open(pdf_path)

    for page_idx in range(len(doc)):
        page = doc[page_idx]
        surya_page_width = pages_data.get(page_idx, page.rect.width)
        scale_x = page.rect.width / surya_page_width if surya_page_width else 1.0
        scale_y = scale_x # Keep aspect ratio same for scaling

        page_preds = [p for p in predictions if p.page_index == page_idx]

        for pred in page_preds:
            prob = pred.probability
            
            # Determine Color
            color = (0.5, 0.5, 0.5) # Default Gray
            if mode == "ground_truth" and pred.is_ground_truth is not None:
                if prob >= 0.5 and pred.is_ground_truth:
                    color = (0, 1, 0) # Green = Correct Heading
                elif prob >= 0.5 and not pred.is_ground_truth:
                    color = (1, 1, 0) # Yellow = False Positive
                elif prob < 0.5 and pred.is_ground_truth:
                    color = (1, 0, 0) # Red = Missed Heading
                else:
                    color = (0.5, 0.5, 0.5) # Gray = Correct Non-Heading
            elif mode == "heatmap":
                # Color intensity from Blue to Red based on probability
                color = (prob, 0, 1.0 - prob)
            else:
                if prob >= 0.90:
                    color = (0, 0.8, 0) # Green
                elif prob >= 0.70:
                    color = (0.8, 0.8, 0) # Yellow
                elif prob >= 0.50:
                    color = (1.0, 0.5, 0) # Orange
                else:
                    color = (0.5, 0.5, 0.5) # Gray
                    
            if mode == "headings" and prob < 0.5:
                continue

            # Scale Coordinates
            x0 = pred.bbox[0] * scale_x
            y0 = pred.bbox[1] * scale_y
            x1 = pred.bbox[2] * scale_x
            y1 = pred.bbox[3] * scale_y
            rect = fitz.Rect(x0, y0, x1, y1)

            # Draw Rect
            page.draw_rect(rect, color=color, width=1.5)

            # Draw Label
            label_text = f"{prob*100:.0f}%"
            if show_features:
                wc = pred.features.get('word_count', 0)
                cr = pred.features.get('caps_ratio', 0)
                label_text += f" | wc:{wc} cr:{cr:.2f}"
            
            # Draw label above bounding box
            label_rect = fitz.Rect(x0, y0 - 10, x0 + 150, y0)
            page.draw_rect(label_rect, color=color, fill=color)
            page.insert_textbox(label_rect, label_text, fontsize=8, color=(0, 0, 0), align=fitz.TEXT_ALIGN_LEFT)

    doc.save(output_path)
    doc.close()


def main():
    parser = argparse.ArgumentParser(description="Visualize Heading Predictions on a PDF")
    parser.add_argument("--pdf", type=str, required=True, help="Path to input PDF")
    parser.add_argument("--model", type=str, default=None, help="Path to CatBoost model")
    parser.add_argument("--output", type=str, default="output", help="Output directory")
    parser.add_argument("--labels", type=str, default=None, help="Path to labels.jsonl for ground truth")
    parser.add_argument("--mode", type=str, choices=["all", "headings", "heatmap", "ground_truth"], default=None, help="Visualization mode")
    parser.add_argument("--show-features", action="store_true", help="Show compact feature hints on overlay")
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent.parent
    pdf_path = Path(args.pdf)
    
    if args.model is None:
        model_path = project_root / "backend" / "data" / "models" / "heading_model.joblib"
    else:
        model_path = Path(args.model)
        
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    mode = args.mode
    if mode is None:
        mode = "ground_truth" if args.labels else "headings"

    if not model_path.exists():
        print(f"Error: Model not found at {model_path}")
        return

    # Load Model
    saved_data = joblib.load(model_path)
    model = saved_data['model']
    feature_cols = saved_data['features']
    
    # Load Ground Truth if provided
    gt_headings = []
    if args.labels:
        store = LabelStore(args.labels)
        all_labels = store.load_all()
        # Find labels for this specific resume
        # Note: resume_id in labels might be a relative path like Resumes_PDF/.../file.pdf
        # We need a robust matcher
        pdf_name = pdf_path.name
        for rec in all_labels:
            if pdf_name in rec.resume_id and rec.role == "HEADING":
                gt_headings.append(rec)
    
    # Extract PDF
    print(f"Extracting {pdf_path.name}...")
    result = extract_pdf_document(pdf_path, render_page_images_enabled=False)
    doc = result.raw_document
    
    predictions = []
    pages_data = {}
    
    for page in doc.pages:
        pages_data[page.page_index] = page.width
        sorted_blocks = sorted(page.blocks, key=lambda b: b.bbox.y0)
        for i, block in enumerate(sorted_blocks):
            features = extract_block_features(sorted_blocks, i, page.page_index, "test")
            feat_dict = features.model_dump()
            
            row = pd.DataFrame([feat_dict])[feature_cols].fillna(0)
            prob = model.predict_proba(row)[0][1]
            predicted_label = "HEADING" if prob >= 0.5 else "TEXT"
            
            is_gt = None
            if args.labels:
                is_gt = False
                for gt in gt_headings:
                    if "box_x0" in gt.metadata:
                        gt_box = [
                            gt.metadata["box_x0"],
                            gt.metadata["box_y0"],
                            gt.metadata["box_x1"],
                            gt.metadata["box_y1"]
                        ]
                        bbox = [block.bbox.x0, block.bbox.y0, block.bbox.x1, block.bbox.y1]
                        if calculate_iou(bbox, gt_box) > 0.5:
                            is_gt = True
                            break
                            
            pred = HeadingPrediction(
                block_id=block.block_id,
                text=block.text.strip().replace('\n', ' '),
                bbox=[block.bbox.x0, block.bbox.y0, block.bbox.x1, block.bbox.y1],
                probability=prob,
                predicted_label=predicted_label,
                resume_id=pdf_path.name,
                page_index=page.page_index,
                features=feat_dict,
                is_ground_truth=is_gt
            )
            predictions.append(pred)

    # 1. Output tagged PDF
    tagged_pdf_path = out_dir / "tagged.pdf"
    draw_predictions(pdf_path, predictions, tagged_pdf_path, mode, args.show_features, pages_data)
    print(f"Saved tagged PDF to {tagged_pdf_path}")

    # 2. Output predictions.json
    preds_json_path = out_dir / "predictions.json"
    with open(preds_json_path, "w") as f:
        json_preds = []
        for p in predictions:
            d = p.__dict__.copy()
            json_preds.append(d)
        json.dump(json_preds, f, indent=2)
    print(f"Saved predictions to {preds_json_path}")

    # 3. Output Forensic Files
    high_conf = [p for p in predictions if p.probability >= 0.8]
    high_conf = sorted(high_conf, key=lambda x: x.probability, reverse=True)
    
    uncert = [p for p in predictions if 0.4 <= p.probability <= 0.6]
    uncert = sorted(uncert, key=lambda x: abs(0.5 - x.probability))

    # highest_confidence.md
    with open(out_dir / "highest_confidence.md", "w") as f:
        f.write("# Highest Confidence Headings\n\n")
        for p in high_conf:
            f.write(f"- **{p.text}** ({p.probability*100:.1f}%)\n")
            
    # uncertain_predictions.md
    with open(out_dir / "uncertain_predictions.md", "w") as f:
        f.write("# Uncertain Predictions (40% - 60%)\n\n")
        for p in uncert:
            f.write(f"- **{p.text}** ({p.probability*100:.1f}%)\n")

    # summary.md
    total_blocks = len(predictions)
    pred_headings = len([p for p in predictions if p.predicted_label == "HEADING"])
    avg_conf = sum(p.probability for p in predictions) / total_blocks if total_blocks else 0
    
    with open(out_dir / "summary.md", "w") as f:
        f.write("# Heading Detection Summary\n\n")
        f.write(f"**Total Blocks**: {total_blocks}\n\n")
        f.write(f"**Predicted Headings**: {pred_headings}\n\n")
        f.write(f"**Average Confidence**: {avg_conf*100:.1f}%\n\n")
        
        f.write("## High Confidence (>80%)\n")
        for p in high_conf[:10]:
            f.write(f"- {p.text} ({p.probability*100:.1f}%)\n")
            
        f.write("\n## Low Confidence Candidates (<50%)\n")
        low_conf = sorted([p for p in predictions if p.probability < 0.5], key=lambda x: x.probability, reverse=True)
        for p in low_conf[:10]:
            f.write(f"- {p.text} ({p.probability*100:.1f}%)\n")
            
    print(f"Saved forensic reports to {out_dir}/")

if __name__ == "__main__":
    main()
