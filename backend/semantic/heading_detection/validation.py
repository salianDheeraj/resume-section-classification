"""
Heading Detection System - Validation Utilities

Stage 1 Validation: Feature extraction quality inspection.

Exports BlockFeatures to CSV for manual review of real resume data.
Helps answer questions like:
- Do real headings separate from body blocks?
- Do bold body labels resemble headings?
- Are gaps actually discriminative?
"""

from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Optional

from backend.models import Document
from backend.semantic.heading_detection.models import BlockFeatures
from backend.semantic.heading_detection.extractor import FeatureExtractor

LOGGER = logging.getLogger(__name__)


class FeatureValidationExporter:
    """
    Exports extracted features to CSV for manual validation.
    
    Output format:
        block_id, text, page, font_percentile, is_bold, caps_ratio,
        gap_above, gap_below, word_count, line_count, ends_with_colon, ...
    """
    
    def __init__(self, extractor: Optional[FeatureExtractor] = None):
        """Initialize exporter."""
        self.extractor = extractor or FeatureExtractor()
    
    def export_document_features(
        self,
        document: Document,
        output_path: Path | str,
    ) -> int:
        """
        Extract and export features for a document.
        
        Args:
            document: Document to extract from
            output_path: Path to CSV file
        
        Returns:
            Number of blocks exported
        """
        
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Extract features
        all_features = self.extractor.extract_all_blocks(document)
        
        # Write CSV
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=self._get_csv_headers())
            writer.writeheader()
            
            for features in all_features:
                row = self._features_to_csv_row(features)
                writer.writerow(row)
        
        LOGGER.info(
            "Exported %d block features to %s",
            len(all_features),
            output_path,
        )
        
        return len(all_features)
    
    def export_batch_features(
        self,
        documents: list[Document],
        output_path: Path | str,
    ) -> int:
        """
        Export features from multiple documents to single CSV.
        
        Args:
            documents: List of documents
            output_path: Path to CSV file
        
        Returns:
            Total number of blocks exported
        """
        
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        total_blocks = 0
        
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=self._get_csv_headers())
            writer.writeheader()
            
            for doc in documents:
                all_features = self.extractor.extract_all_blocks(doc)
                
                for features in all_features:
                    row = self._features_to_csv_row(features)
                    writer.writerow(row)
                    total_blocks += 1
        
        LOGGER.info(
            "Exported %d block features from %d documents to %s",
            total_blocks,
            len(documents),
            output_path,
        )
        
        return total_blocks
    
    @staticmethod
    def _get_csv_headers() -> list[str]:
        """Define CSV column headers."""
        return [
            # Identity
            "block_id",
            "text",
            "page_index",
            
            # Typography
            "font_size_mean",
            "font_size_max",
            "font_size_percentile",
            "is_bold",
            "is_italic",
            "font_family",
            "caps_ratio",
            "text_color",
            
            # Structural
            "gap_above",
            "gap_below",
            "block_height",
            "line_count",
            "span_count",
            "avg_line_height",
            
            # Positional
            "x0",
            "x1",
            "y0",
            "y1",
            "alignment_bucket",
            
            # Text Shape
            "word_count",
            "character_count",
            "ends_with_colon",
            "contains_email",
            "contains_url",
            "contains_phone",
            "contains_bullet",
            "contains_date_pattern",
            "punctuation_ratio",
            "digit_ratio",
            
            # Neighbor
            "previous_gap",
            "next_gap",
            "previous_font_size",
            "next_font_size",
            "previous_bold",
            "next_bold",
            "previous_alignment",
            "next_alignment",
            
            # Document statistics
            "doc_font_size_mean",
            "doc_font_size_max",
            "doc_gap_mean",
            "doc_gap_max",
        ]
    
    @staticmethod
    def _features_to_csv_row(features: BlockFeatures) -> dict:
        """Convert BlockFeatures to CSV row."""
        
        return {
            # Identity
            "block_id": features.block_id,
            "text": (features.text or "")[:100],  # Truncate for CSV readability
            "page_index": features.page_index,
            
            # Typography
            "font_size_mean": round(features.typography.font_size_mean, 2),
            "font_size_max": round(features.typography.font_size_max, 2),
            "font_size_percentile": round(features.typography.font_size_percentile, 2),
            "is_bold": "Y" if features.typography.is_bold else "N",
            "is_italic": "Y" if features.typography.is_italic else "N",
            "font_family": features.typography.font_family or "",
            "caps_ratio": round(features.typography.caps_ratio, 3),
            "text_color": features.typography.text_color or "",
            
            # Structural
            "gap_above": round(features.structural.gap_above, 2),
            "gap_below": round(features.structural.gap_below, 2),
            "block_height": round(features.structural.block_height, 2),
            "line_count": features.structural.line_count,
            "span_count": features.structural.span_count,
            "avg_line_height": round(features.structural.avg_line_height, 2),
            
            # Positional
            "x0": round(features.positional.x0, 2),
            "x1": round(features.positional.x1, 2),
            "y0": round(features.positional.y0, 2),
            "y1": round(features.positional.y1, 2),
            "alignment_bucket": features.positional.alignment_bucket,
            
            # Text Shape
            "word_count": features.text_shape.word_count,
            "character_count": features.text_shape.character_count,
            "ends_with_colon": "Y" if features.text_shape.ends_with_colon else "N",
            "contains_email": "Y" if features.text_shape.contains_email else "N",
            "contains_url": "Y" if features.text_shape.contains_url else "N",
            "contains_phone": "Y" if features.text_shape.contains_phone else "N",
            "contains_bullet": "Y" if features.text_shape.contains_bullet else "N",
            "contains_date_pattern": "Y" if features.text_shape.contains_date_pattern else "N",
            "punctuation_ratio": round(features.text_shape.punctuation_ratio, 3),
            "digit_ratio": round(features.text_shape.digit_ratio, 3),
            
            # Neighbor
            "previous_gap": round(features.neighbor.previous_gap, 2) if features.neighbor.previous_gap else "",
            "next_gap": round(features.neighbor.next_gap, 2) if features.neighbor.next_gap else "",
            "previous_font_size": round(features.neighbor.previous_font_size, 2) if features.neighbor.previous_font_size else "",
            "next_font_size": round(features.neighbor.next_font_size, 2) if features.neighbor.next_font_size else "",
            "previous_bold": "Y" if features.neighbor.previous_bold else ("N" if features.neighbor.previous_bold is not None else ""),
            "next_bold": "Y" if features.neighbor.next_bold else ("N" if features.neighbor.next_bold is not None else ""),
            "previous_alignment": features.neighbor.previous_alignment or "",
            "next_alignment": features.neighbor.next_alignment or "",
            
            # Document statistics
            "doc_font_size_mean": round(features.doc_font_size_mean, 2),
            "doc_font_size_max": round(features.doc_font_size_max, 2),
            "doc_gap_mean": round(features.doc_gap_mean, 2),
            "doc_gap_max": round(features.doc_gap_max, 2),
        }


# ============================================================================
# Quick Validation Script
# ============================================================================

def validate_feature_extraction(
    documents: list[Document],
    output_dir: Path | str = "debug_heading_features",
) -> None:
    """
    Quick validation script to check feature extraction quality.
    
    Usage:
        validate_feature_extraction(documents, "debug_heading_features")
        # Review generated CSV files
    """
    
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    exporter = FeatureValidationExporter()
    
    # Export all documents to single file
    csv_path = output_dir / "heading_features_validation.csv"
    total = exporter.export_batch_features(documents, csv_path)
    
    print(f"\n✓ Feature extraction validation complete")
    print(f"  Exported {total} blocks to {csv_path}")
    print(f"\nReview the CSV to assess feature quality:")
    print(f"  - Do real headings have high font_size_percentile?")
    print(f"  - Do bold body labels resemble headings?")
    print(f"  - Are gap_above/gap_below discriminative?")
    print(f"  - Do word_count differences separate headings from body?")
