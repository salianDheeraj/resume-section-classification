from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.core.extraction.pipeline import PdfExtractionPipeline
from backend.core.fragmentation.pipeline import FragmentationStage
from backend.core.grouping.pipeline import RegionGroupingStage
from backend.core.grouping.consolidation_stage import SectionLocalGroupingStage
from backend.core.headings.pipeline import HeadingDetectionStage
from backend.core.ownership.pipeline import OwnershipPropagationStage
from backend.core.normalization.pipeline import GeometryNormalizationStage
from backend.core.overlays.pipeline import OverlayGenerationStage
from backend.core.pipeline import PipelineContext
from backend.core.reading_graph.pipeline import ReadingGraphStage
from backend.core.sections.pipeline import SectionReconstructionStage
from backend.models import Document
from backend.services.pipeline import PipelineResult, ResumePipelineService
from backend.storage.artifacts import ArtifactStore


@dataclass(slots=True)
class PipelineExecution:
    document: Document
    source_path: Path
    artifacts: dict[str, Path | None]
    page_image_count: int = 0


@dataclass(slots=True)
class ResumeMvpPipelineService:
    store: ArtifactStore
    render_page_images_enabled: bool = True
    image_scale: float = 1.0

    async def run(self, source_path: Path, *, context: PipelineContext | None = None) -> PipelineExecution:
        extraction = PdfExtractionPipeline(
            store=self.store,
            render_page_images_enabled=self.render_page_images_enabled,
            image_scale=self.image_scale,
        )
        extraction_result = await extraction.run(source_path)
        runtime_context = context or PipelineContext(
            run_id=extraction_result.raw_document.document_id,
            parser_version=extraction_result.raw_document.parser_version,
            storage_root=self.store.layout.root,
        )
        pipeline = ResumePipelineService(
            store=self.store,
            stages=[
                GeometryNormalizationStage(),
                FragmentationStage(store=self.store),
                ReadingGraphStage(store=self.store),
                RegionGroupingStage(store=self.store),
                HeadingDetectionStage(store=self.store),
                OwnershipPropagationStage(store=self.store),
                SectionReconstructionStage(store=self.store),
                SectionLocalGroupingStage(store=self.store),
                OverlayGenerationStage(store=self.store),
            ],
        )
        result: PipelineResult = await pipeline.run(extraction_result.raw_document, runtime_context)
        final_document = result.document
        self.store.save_document_snapshot(f"{final_document.document_id}_final", final_document)
        return PipelineExecution(
            document=final_document,
            source_path=source_path,
            artifacts={
                "stage1_raw_json": extraction_result.artifacts.stage1_raw_json,
                "stage2_normalized_json": extraction_result.artifacts.stage2_normalized_json,
                "trace_json": extraction_result.artifacts.trace_json,
            },
            page_image_count=len(extraction_result.artifacts.page_images),
        )