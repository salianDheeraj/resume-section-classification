from __future__ import annotations

import csv
import json
from pathlib import Path

from backend.models import Block, BoundingBox, Document, Line, Page, Span
from backend.core.debugging.geometry import DocumentBundle, build_geometry_debug_payload
from backend.semantic.heading_detection_v2 import FeatureExtractor, PermissiveFilter, instrument_document
from backend.semantic.heading_detection_v2.scripts.analyze_features import analyze_features


def _block(index: int, text: str, y0: float, *, font_name: str = "Arial", font_size: float = 11.0) -> Block:
    bbox = BoundingBox(x0=50, y0=y0, x1=250, y1=y0 + 20)
    span = Span(text=text, bbox=bbox, font_name=font_name, font_size=font_size)
    line = Line(line_index=0, text=text, bbox=bbox, spans=[span])
    return Block(block_id=f"block-{index}", block_index=index, text=text, bbox=bbox, lines=[line])


def _document() -> Document:
    return Document(
        document_id="document-1",
        source_path=Path("resume.pdf"),
        pages=[
            Page(
                page_index=0,
                width=600,
                height=800,
                blocks=[
                    _block(0, "EXPERIENCE", 40, font_name="Arial-Bold", font_size=16),
                    _block(1, "Built APIs", 80),
                    _block(2, "jane@example.com", 120),
                ],
            )
        ],
    )


def test_extracts_span_typography_and_page_local_neighbors() -> None:
    features = FeatureExtractor(_document()).extract_all_features()

    assert len(features) == 3
    assert features[0].font_size == 16
    assert features[0].is_bold is True
    assert features[0].caps_ratio == 1.0
    assert features[0].gap_above is None
    assert features[1].gap_above == 20
    assert features[2].next_font_size is None


def test_filter_only_annotates_contact_information() -> None:
    candidates = PermissiveFilter.filter_batch(FeatureExtractor(_document()).extract_all_features())

    assert [candidate.excluded_reason for candidate in candidates] == [None, None, "email"]


def test_instrument_document_exports_all_artifacts(tmp_path: Path) -> None:
    result = instrument_document(_document(), tmp_path)

    assert result["blocks_exported"] == 3
    assert result["candidates_exported"] == 3
    with (tmp_path / "features.csv").open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    assert len(rows) == 3
    assert rows[0]["is_heading"] == ""
    assert rows[2]["excluded_reason"] == "email"

    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["excluded_count"] == 1


def test_analyze_features_writes_ranked_results(tmp_path: Path) -> None:
    labeled_csv = tmp_path / "labeled.csv"
    with labeled_csv.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=["block_id", "font_size", "alignment", "is_heading"])
        writer.writeheader()
        writer.writerows(
            [
                {"block_id": "1", "font_size": "16", "alignment": "left", "is_heading": "true"},
                {"block_id": "2", "font_size": "15", "alignment": "left", "is_heading": "true"},
                {"block_id": "3", "font_size": "10", "alignment": "center", "is_heading": "false"},
                {"block_id": "4", "font_size": "11", "alignment": "center", "is_heading": "false"},
            ]
        )

    results = analyze_features(labeled_csv)

    assert results[0]["feature"] == "font_size"
    assert (tmp_path / "feature_correlations.csv").is_file()


def test_geometry_debug_payload_includes_heading_feature_overlays() -> None:
    payload = build_geometry_debug_payload(DocumentBundle(raw=_document()))
    overlays = payload["pages"][0]["overlays"]
    feature_overlays = [overlay for overlay in overlays if overlay["kind"] == "heading-feature"]

    assert len(feature_overlays) == 3
    assert feature_overlays[0]["metadata"]["font_size"] == 16
    assert feature_overlays[0]["metadata"]["is_bold"] is True
    assert feature_overlays[2]["metadata"]["excluded_reason"] == "email"
