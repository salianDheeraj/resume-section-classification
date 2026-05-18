"""Minimal local grouping - deterministic local structure only."""

from backend.models import Document
from backend.core.pipeline import PipelineContext


class LocalStructureReconstructionStage:
    """Minimal local grouping stage - pass-through for minimal rebuild."""
    
    def __init__(self, store=None):
        self.store = store
    
    async def run(self, document: Document, context: PipelineContext) -> Document:
        """Reconstruct local structure (minimal: preserve existing structure)."""
        return document


__all__ = ["LocalStructureReconstructionStage"]
