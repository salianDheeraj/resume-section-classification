from __future__ import annotations

import csv
import json
from dataclasses import asdict
from pathlib import Path

from backend.semantic.heading_detection_v2.weak_candidate_filter import WeakCandidate


class FeatureExporter:
    @staticmethod
    def export_features_csv(
        weak_candidates: list[WeakCandidate],
        output_csv: Path | str,
    ) -> int:
        output_csv = Path(output_csv)
        output_csv.parent.mkdir(parents=True, exist_ok=True)
        rows = [
            {
                **asdict(candidate.features),
                "excluded_reason": candidate.excluded_reason or "",
                "is_heading": "",
            }
            for candidate in weak_candidates
        ]
        fieldnames = list(rows[0]) if rows else [
            "document_id",
            "source_path",
            "block_id",
            "page_index",
            "block_index",
            "text",
            "excluded_reason",
            "is_heading",
        ]

        with output_csv.open("w", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        return len(rows)

    @staticmethod
    def export_summary_stats(
        weak_candidates: list[WeakCandidate],
        output_json: Path | str,
    ) -> None:
        output_json = Path(output_json)
        output_json.parent.mkdir(parents=True, exist_ok=True)
        summary = {
            "total_blocks": len(weak_candidates),
            "excluded_count": sum(candidate.excluded_reason is not None for candidate in weak_candidates),
            "kept_count": sum(candidate.excluded_reason is None for candidate in weak_candidates),
            "excluded_reasons": {
                reason: sum(candidate.excluded_reason == reason for candidate in weak_candidates)
                for reason in ("email", "phone", "url")
            },
            "feature_samples": [
                {
                    "block_id": candidate.block_id,
                    "text": candidate.text[:50],
                    "word_count": candidate.features.word_count,
                    "font_size": candidate.features.font_size,
                    "excluded_reason": candidate.excluded_reason,
                }
                for candidate in weak_candidates[:10]
            ],
        }
        with output_json.open("w", encoding="utf-8") as output:
            json.dump(summary, output, indent=2)
