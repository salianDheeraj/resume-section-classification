import base64
import os
import shutil
import tempfile
from pathlib import Path
from typing import Dict, Any, List

import fitz  # PyMuPDF
import joblib
import pandas as pd
from fastapi import APIRouter, File, UploadFile, HTTPException

from backend.core.extraction.pdf import extract_pdf_document
from backend.labeling.feature_extractor import extract_block_features
from scripts.visualize_headings import HeadingPrediction, draw_predictions, calculate_iou

router = APIRouter(prefix="/api/visualizer", tags=["visualizer"])

@router.post("/upload")
async def visualize_pdf(pdf_file: UploadFile = File(...)):
    """
    Accepts a PDF file, runs the heading detection pipeline,
    and returns a base64 encoded annotated PDF along with summary metrics.
    """
    if not pdf_file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="File must be a PDF")

    project_root = Path(__file__).resolve().parent.parent.parent.parent
    model_path = project_root / "backend" / "data" / "models" / "heading_model.joblib"
    
    if not model_path.exists():
        raise HTTPException(status_code=500, detail="CatBoost model not found. Please train the model first.")

    # Load Model
    saved_data = joblib.load(model_path)
    model = saved_data['model']
    feature_cols = saved_data['features']

    # Create temporary directory for processing
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_dir_path = Path(temp_dir)
        temp_pdf_path = temp_dir_path / "input.pdf"
        output_pdf_path = temp_dir_path / "tagged.pdf"

        with open(temp_pdf_path, "wb") as f:
            shutil.copyfileobj(pdf_file.file, f)

        try:
            result = extract_pdf_document(temp_pdf_path, render_page_images_enabled=False)
            doc = result.raw_document
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"PDF Extraction failed: {str(e)}")

        try:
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
                    
                    pred = HeadingPrediction(
                        block_id=block.block_id,
                        text=block.text.strip().replace('\n', ' '),
                        bbox=[block.bbox.x0, block.bbox.y0, block.bbox.x1, block.bbox.y1],
                        probability=prob,
                        predicted_label=predicted_label,
                        resume_id=pdf_file.filename,
                        page_index=page.page_index,
                        features=feat_dict,
                        is_ground_truth=None
                    )
                    predictions.append(pred)

            # Draw annotations to the output PDF
            draw_predictions(temp_pdf_path, predictions, output_pdf_path, mode="headings", show_features=True, pages_data=pages_data)

            # Read the annotated PDF into base64
            with open(output_pdf_path, "rb") as f:
                pdf_bytes = f.read()
            pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')

            # Generate metrics
            total_blocks = len(predictions)
            pred_headings = len([p for p in predictions if p.predicted_label == "HEADING"])
            avg_conf = sum(p.probability for p in predictions) / total_blocks if total_blocks else 0
            
            high_conf = [p for p in predictions if p.probability >= 0.8]
            high_conf = sorted(high_conf, key=lambda x: x.probability, reverse=True)
            
            uncert = [p for p in predictions if 0.4 <= p.probability <= 0.6]
            uncert = sorted(uncert, key=lambda x: abs(0.5 - x.probability))
            
            low_conf = sorted([p for p in predictions if p.probability < 0.5], key=lambda x: x.probability, reverse=True)

            return {
                "pdf_base64": pdf_base64,
                "metrics": {
                    "total_blocks": total_blocks,
                    "predicted_headings": pred_headings,
                    "average_confidence": round(avg_conf, 3)
                },
                "high_confidence": [
                    {"text": p.text, "probability": round(p.probability, 3)} for p in high_conf[:20]
                ],
                "uncertain_candidates": [
                    {"text": p.text, "probability": round(p.probability, 3)} for p in uncert[:20]
                ],
                "low_confidence": [
                    {"text": p.text, "probability": round(p.probability, 3)} for p in low_conf[:10]
                ]
            }
        except Exception as e:
            import traceback
            error_details = f"Inference Error: {str(e)}\n{traceback.format_exc()}"
            raise HTTPException(status_code=500, detail=error_details)
