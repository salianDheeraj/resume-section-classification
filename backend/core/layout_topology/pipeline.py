"""Minimal layout topology - deterministic spatial analysis only."""

from backend.models import Document
from backend.core.pipeline import PipelineContext


import warnings


class LayoutTopologyReconstructionStage:
    """
    .. deprecated:: 2.0.0
       Use the new entry-centric semantic ISR pipeline instead.
    """
    
    def __init__(self, store=None):
        warnings.warn(
            "LayoutTopologyReconstructionStage is deprecated in favor of Entry-Centric Semantic ISR Reconstruction.",
            DeprecationWarning,
            stacklevel=2
        )
        self.store = store
    
    async def run(self, document: Document, context: PipelineContext) -> Document:
        """Reconstruct layout topology (minimal: just validate document structure)."""
        return document


__all__ = ["LayoutTopologyReconstructionStage"]
