from __future__ import annotations

from pathlib import Path
from typing import Any

from backend.models import Document
from backend.semantic.heading_detection_v2.block_validator import BlockMetadata, BlockValidator
from backend.semantic.heading_detection_v2.feature_exporter import FeatureExporter
from backend.semantic.heading_detection_v2.feature_extractor import BlockFeatures, FeatureExtractor
from backend.semantic.heading_detection_v2.weak_candidate_filter import PermissiveFilter, WeakCandidate


def instrument_document(document: Document, output_dir: Path | str) -> dict[str, Any]:
    """Export raw blocks, observational features, and filter annotations."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    blocks_csv = output_dir / "blocks.csv"
    features_csv = output_dir / "features.csv"
    summary_json = output_dir / "summary.json"

    block_count = BlockValidator.export_blocks(document, blocks_csv)
    features = FeatureExtractor(document).extract_all_features()
    weak_candidates = PermissiveFilter.filter_batch(features)
    candidate_count = FeatureExporter.export_features_csv(weak_candidates, features_csv)
    FeatureExporter.export_summary_stats(weak_candidates, summary_json)

    return {
        "blocks_exported": block_count,
        "candidates_exported": candidate_count,
        "output_dir": str(output_dir),
        "files": {
            "blocks": str(blocks_csv),
            "features": str(features_csv),
            "summary": str(summary_json),
        },
    }


__all__ = [
    "BlockFeatures",
    "BlockMetadata",
    "BlockValidator",
    "FeatureExporter",
    "FeatureExtractor",
    "PermissiveFilter",
    "WeakCandidate",
    "instrument_document",
]
