from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from backend.core.fragmentation.pipeline import FragmentationStage
from backend.core.headings.pipeline import HeadingDetectionStage
from backend.core.grouping.pipeline import RegionGroupingStage
from backend.core.reading_graph.pipeline import ReadingGraphStage
from backend.core.sections.pipeline import SectionReconstructionStage
from backend.models import Document
from backend.storage.artifacts import ArtifactStore


@dataclass(slots=True)
class ReconstructionPipeline:
    store: ArtifactStore | None = None

    def reconstruct(self, document: Document) -> Document:
        fragment = FragmentationStage(store=self.store)
        ordered = ReadingGraphStage(store=self.store)
        grouped = RegionGroupingStage(store=self.store)
        headings = HeadingDetectionStage(store=self.store)
        sections = SectionReconstructionStage(store=self.store)
        # The stages are async in the shared pipeline interface, but the concrete
        # reconstruction flow stays synchronous and deterministic here.
        fragmented_document = _run_sync_stage(fragment, document)
        ordered_document = _run_sync_stage(ordered, fragmented_document)
        grouped_document = _run_sync_stage(grouped, ordered_document)
        headed_document = _run_sync_stage(headings, grouped_document)
        return _run_sync_stage(sections, headed_document)


def _run_sync_stage(stage, document: Document) -> Document:
    import asyncio

    return asyncio.run(stage.run(document, context=_build_context(document)))


def _build_context(document: Document):
    from backend.core.pipeline import PipelineContext
    from backend.core.config import get_settings

    return PipelineContext(
        run_id=document.document_id,
        parser_version=document.parser_version,
        storage_root=get_settings().storage_root,
    )
