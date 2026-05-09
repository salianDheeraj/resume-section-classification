from __future__ import annotations

from abc import ABC

from backend.core.pipeline import PipelineStage
from backend.models import Document


class NormalizationStage(PipelineStage[Document], ABC):
    name = "normalization"
