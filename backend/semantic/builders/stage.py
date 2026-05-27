from __future__ import annotations

import json
from dataclasses import dataclass
from backend.core.pipeline import PipelineContext
from backend.models import Document
from backend.semantic.builders.isr_builder import ISRBuilder

@dataclass(slots=True)
class SemanticISRStage:
    """
    Final extraction stage of the Hybrid Deterministic Reconstruction Engine.
    Processes the document structures using entry-centric algorithms, assembling the final
    canonical detached ResumeISR object and serializing it as a stable artifact.
    Does NOT perform layout visual overrides.
    """
    store: any = None

    async def run(self, document: Document, context: PipelineContext) -> Document:
        # 1. Run the canonical detached ResumeISR build
        isr = ISRBuilder.build_isr(document)

        # 2. Serialize and save to document_id_isr.json
        if self.store is not None:
            isr_path = self.store.layout.artifacts_dir / f"{document.document_id}_isr.json"
            isr_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Using model_dump_json for Pydantic v2 serialization compatibility
            with open(isr_path, "w", encoding="utf-8") as f:
                f.write(isr.model_dump_json(indent=2))

        return document
