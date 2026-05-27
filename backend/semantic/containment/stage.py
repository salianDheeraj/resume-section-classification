from __future__ import annotations

from dataclasses import dataclass
from backend.core.pipeline import PipelineContext
from backend.models import Document
from backend.semantic.builders.evidence_builder import EvidenceBuilder
from backend.semantic.containment.containment_runtime import ContainmentRuntimeContext

@dataclass(slots=True)
class VisualContainmentStage:
    """
    Pipeline stage that runs horizontal and vertical text projection profiles and vertical
    alignment clustering. Stores the resulting ContainmentRuntimeContext in the
    PipelineContext for downstream stages to consume ephemerally.
    """
    store: any = None

    async def run(self, document: Document, context: PipelineContext) -> Document:
        # 1. Map Blocks to EvidenceSpans
        evidence_doc = EvidenceBuilder.build_evidence_document(document)
        spans = evidence_doc.spans

        # 2. Build ephemeral ContainmentRuntimeContext
        containment_context = ContainmentRuntimeContext(spans, document)

        # 3. Store in the pipeline context's metadata map
        if context.metadata is None:
            context.metadata = {}
        context.metadata["containment_context"] = containment_context

        return document
