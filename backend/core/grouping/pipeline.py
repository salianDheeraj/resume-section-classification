from __future__ import annotations

from dataclasses import dataclass

from backend.core.grouping.regions import form_regions
from backend.core.pipeline import PipelineContext
from backend.models import Document
from backend.storage.artifacts import ArtifactStore


import warnings

@dataclass(slots=True)
class RegionGroupingStage:
    """
    .. deprecated:: 2.0.0
       Use the new entry-centric semantic ISR pipeline instead.
    """
    store: ArtifactStore | None = None

    def __post_init__(self):
        warnings.warn(
            "RegionGroupingStage is deprecated in favor of Entry-Centric Semantic ISR Reconstruction.",
            DeprecationWarning,
            stacklevel=2
        )

    async def run(self, document: Document, context: PipelineContext) -> Document:
        return form_regions(document, store=self.store)
