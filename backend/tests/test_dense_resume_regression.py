from __future__ import annotations

import asyncio
from pathlib import Path

from backend.storage.artifacts import ArtifactStore
from backend.storage.layout import StorageLayout
from importlib.machinery import SourceFileLoader
from backend.models import SectionType


def test_dense_resume_regression(tmp_path: Path) -> None:
    # Locate the provided dense resume PDF in the repository root
    repo_root = Path(__file__).resolve().parents[2]
    resume_path = repo_root / "resume-debug.pdf"
    assert resume_path.exists(), f"Expected resume-debug.pdf at {resume_path}"

    store = ArtifactStore(layout=StorageLayout(root=tmp_path / "artifacts"))
    # Run only the extraction + normalization + grouping + headings + sections
    # pipeline stages to avoid importing overlay/debugging modules.
    from backend.core.extraction.pipeline import PdfExtractionPipeline
    from backend.core.normalization.pipeline import GeometryNormalizationStage
    from backend.core.reading_graph.pipeline import ReadingGraphStage
    from backend.core.grouping.pipeline import RegionGroupingStage
    from backend.core.headings.pipeline import HeadingDetectionStage
    from backend.core.sections.pipeline import SectionReconstructionStage

    extraction = PdfExtractionPipeline(store=store, render_page_images_enabled=False).extract(resume_path)
    normalized = GeometryNormalizationStage().run(extraction.raw_document, None)
    # run stages synchronously (they are async in pipeline but simple here)
    normalized = asyncio.run(normalized)
    reading = ReadingGraphStage(store=store).run(normalized, None)
    reading = asyncio.run(reading)
    grouped = RegionGroupingStage(store=store).run(reading, None)
    grouped = asyncio.run(grouped)
    headed = HeadingDetectionStage(store=store).run(grouped, None)
    headed = asyncio.run(headed)
    sections = SectionReconstructionStage(store=store).run(headed, None)
    result_doc = asyncio.run(sections)
    final_doc = result_doc

    # Basic sanity checks
    assert final_doc.sections, "No sections produced for dense resume"
    types = {s.section_type for s in final_doc.sections}

    # Ensure key resume sections are present
    assert (
        SectionType.PROJECT in types
        or any("project" in s.title.lower() or "intern" in s.title.lower() or "experience" in s.title.lower() for s in final_doc.sections)
    )
    assert SectionType.TECHNICAL_SKILLS in types or any("skill" in s.title.lower() for s in final_doc.sections)
    assert SectionType.PERSONAL_DETAILS in types or any("personal" in s.title.lower() or "contact" in s.title.lower() for s in final_doc.sections)
