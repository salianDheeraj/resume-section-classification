from __future__ import annotations

from dataclasses import dataclass

from backend.core.grouping.regions import form_regions
from backend.core.pipeline import PipelineContext
from backend.models import Document
from backend.storage.artifacts import ArtifactStore


@dataclass(slots=True)
class RegionGroupingStage:
    store: ArtifactStore | None = None

    async def run(self, document: Document, context: PipelineContext) -> Document:
        return form_regions(document, store=self.store)
