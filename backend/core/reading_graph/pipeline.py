from __future__ import annotations

from dataclasses import dataclass

from backend.core.pipeline import PipelineContext
from backend.core.reading_graph.ordering import build_reading_graph
from backend.models import Document
from backend.storage.artifacts import ArtifactStore


@dataclass(slots=True)
class ReadingGraphStage:
    store: ArtifactStore | None = None

    async def run(self, document: Document, context: PipelineContext) -> Document:
        return build_reading_graph(document, store=self.store)
