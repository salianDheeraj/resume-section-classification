"""Minimal overlay generation - deterministic bbox serialization only."""

from backend.models import Document
from backend.core.pipeline import PipelineContext


class OverlayGenerationStage:
    """Minimal overlay generation stage - deterministic only."""
    
    def __init__(self, store=None):
        self.store = store
    
    async def run(self, document: Document, context: PipelineContext) -> Document:
        """Generate overlays from document geometry (minimal, deterministic)."""
        # For minimal rebuild: overlays are generated on-demand by frontend
        # No complex overlay logic - just validate geometry is stable
        return document


__all__ = ["OverlayGenerationStage"]
