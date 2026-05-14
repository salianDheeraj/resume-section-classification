from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from backend.core.extraction.pipeline import PdfExtractionPipeline
from backend.core.fragmentation.pipeline import FragmentationStage
from backend.core.normalization.pipeline import GeometryNormalizationStage
from backend.storage import ArtifactStore, StorageLayout


@pytest.mark.parametrize("pdf_name", ["real-resume.pdf"])
def test_fragmentation_splits_real_resume_transport_blocks(tmp_path: Path, pdf_name: str) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    pdf_path = repo_root / pdf_name
    assert pdf_path.exists(), f"Expected {pdf_name} at {pdf_path}"

    store = ArtifactStore(layout=StorageLayout(root=tmp_path / "artifacts"))

    extracted = PdfExtractionPipeline(store=store, render_page_images_enabled=False).extract(pdf_path)
    normalized = asyncio.run(GeometryNormalizationStage().run(extracted.raw_document, None))
    fragmented = asyncio.run(FragmentationStage(store=store).run(normalized, None))

    raw_block_count = sum(len(page.blocks) for page in normalized.pages)
    fragmented_block_count = sum(len(page.blocks) for page in fragmented.pages)

    assert fragmented_block_count > raw_block_count
    assert fragmented.metadata.get("fragmentation", {}).get("source_block_count") == raw_block_count
    assert fragmented.metadata.get("fragmentation", {}).get("fragment_count") == fragmented_block_count

    all_source_span_ids = [span.span_id for page in normalized.pages for block in page.blocks for line in block.lines for span in line.spans]
    fragmented_source_span_ids = [
        span_id
        for page in fragmented.pages
        for block in page.blocks
        for span_id in block.source_span_ids
    ]

    assert fragmented_source_span_ids
    assert set(fragmented_source_span_ids) == set(all_source_span_ids)

    split_debug = [
        split
        for page in fragmented.pages
        for split in page.metadata.get("fragmentation", {}).get("splits", [])
    ]
    assert split_debug, "Expected at least one fragmentation split on the real resume"

    for split in split_debug:
        assert split.get("split_after_line") is not None
        assert split.get("source_block_id")
        assert split.get("events")
        assert all(event.startswith("BOUNDARY_") for event in split.get("events", []))
