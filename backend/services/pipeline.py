from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from backend.core.pipeline import PipelineContext, PipelineStage
from backend.core.versioning import PARSER_VERSION
from backend.models import Document, ParseTrace
from backend.storage.artifacts import ArtifactStore
from backend.storage.layout import StorageLayout


@dataclass(slots=True)
class PipelineResult:
    document: Document
    traces: list[ParseTrace] = field(default_factory=list)


class ResumePipelineService:
    def __init__(
        self,
        *,
        store: ArtifactStore | None = None,
        stages: Sequence[PipelineStage[Document]] | None = None,
    ) -> None:
        self.store = store
        self.stages = list(stages or [])

    def register_stage(self, stage: PipelineStage[Document]) -> None:
        self.stages.append(stage)

    async def run(self, document: Document, context: PipelineContext | None = None) -> PipelineResult:
        runtime_context = context or PipelineContext(
            run_id=document.document_id,
            parser_version=document.parser_version or PARSER_VERSION,
            storage_root=self._storage_root(),
        )
        current = document
        for stage in self.stages:
            current = await stage.run(current, runtime_context)
        if self.store is not None:
            self.store.save_document_snapshot(current.document_id, current)
        return PipelineResult(document=current, traces=list(current.traces))

    def _storage_root(self) -> Path:
        if self.store is not None:
            return self.store.layout.root
        return StorageLayout().root
