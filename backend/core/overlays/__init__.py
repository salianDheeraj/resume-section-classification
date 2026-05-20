"""Overlay generation stage - integrates semantic visual debugging overlays."""

from backend.models import Document
from backend.core.pipeline import PipelineContext
from backend.core.debugging.overlays import SemanticOverlayGenerator


class OverlayGenerationStage:
    """Generates visual debugging overlay data for the document."""
    
    def __init__(self, store=None):
        self.store = store
    
    async def run(self, document: Document, context: PipelineContext) -> Document:
        """Generate overlays and store in the document's metadata."""
        generator = SemanticOverlayGenerator()
        overlay = generator.generate(document)
        
        # Safe copy and update of metadata
        document.metadata = dict(document.metadata or {})
        document.metadata["semantic_overlay"] = {
            "confidence_heatmap": overlay.confidence_heatmap,
            "ambiguity_markers": overlay.ambiguity_markers,
            "diagnostics": overlay.diagnostics
        }
        
        return document


__all__ = ["OverlayGenerationStage"]
