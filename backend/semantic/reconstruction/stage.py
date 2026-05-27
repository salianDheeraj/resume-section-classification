from __future__ import annotations

import uuid
from dataclasses import dataclass
from backend.core.pipeline import PipelineContext
from backend.models import Document
from backend.semantic.builders.evidence_builder import EvidenceBuilder
from backend.semantic.reconstruction.continuation import ContinuationReconstructor
from backend.semantic.runtime.cluster import RuntimeContinuationCluster
from backend.core.entries.roles import assemble_role_candidates

@dataclass(slots=True)
class ContinuationReconstructionStage:
    """
    Pipeline stage that statefully reconstructs continuation groups (clusters)
    using sequential visual and semantic momentum, incorporating containment
    penalties. Stores the resulting RuntimeContinuationCluster list in the
    PipelineContext for down-stream rendering or final ISR builders.
    """
    store: any = None

    async def run(self, document: Document, context: PipelineContext) -> Document:
        # 1. Map Blocks to EvidenceSpans
        evidence_doc = EvidenceBuilder.build_evidence_document(document)
        spans = evidence_doc.spans

        # 2. Gather role candidates
        flat_blocks = []
        for page in document.pages:
            flat_blocks.extend(page.blocks)
        role_candidates = assemble_role_candidates(flat_blocks)

        # 3. Build block_id -> span_id mapping
        block_id_to_span_id = {}
        for span in spans:
            original_block_id = span.provenance.get("original_block_id")
            if original_block_id:
                block_id_to_span_id[original_block_id] = span.id

        roles_by_span_id = {}
        for role in role_candidates:
            span_id = block_id_to_span_id.get(role.block_id)
            if span_id:
                roles_by_span_id.setdefault(span_id, []).append(role)

        # 4. Fetch the precomputed ContainmentRuntimeContext if available
        containment_context = None
        if context and context.metadata:
            containment_context = context.metadata.get("containment_context")

        # 5. Run the Continuation Reconstructor
        groups = ContinuationReconstructor.reconstruct_groups(
            spans=spans,
            roles_by_span_id=roles_by_span_id,
            context=containment_context
        )

        # 6. Map groups to RuntimeContinuationClusters
        runtime_clusters = []
        for g in groups:
            cluster = RuntimeContinuationCluster(
                cluster_id=g.group_id,
                span_ids=list(g.span_ids),
                momentum_score=g.running_confidence,
                continuation_confidence=g.running_confidence,
                runtime_metadata={
                    "page_index": g.page_index,
                    "anchor_span_id": str(g.anchor_span_id),
                    "blocks_attached": g.trace.get("blocks_attached", 1),
                    "termination_reason": g.trace.get("termination_reason", "MOMENTUM_OR_VETO"),
                }
            )
            runtime_clusters.append(cluster)

        # 7. Store the clusters in PipelineContext
        if context.metadata is None:
            context.metadata = {}
        context.metadata["runtime_clusters"] = runtime_clusters

        return document
