from __future__ import annotations

from backend.core.normalization.geometry import normalize_document_geometry
from backend.core.pipeline import PipelineContext
from backend.core.normalization.base import NormalizationStage
from backend.models import Document


class GeometryNormalizationStage(NormalizationStage):
    name = "geometry_normalization"

    async def run(self, document: Document, context: PipelineContext) -> Document:
        normalized = normalize_document_geometry(document)
        normalized.traces.extend(document.traces)
        return normalized
