from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from backend.core.headings.pipeline import is_strong_section_anchor
from backend.core.ownership.reset_strategy import is_aggressive_section_boundary
from backend.core.ownership.cross_page_continuation import (
    attempt_cross_page_continuation_recovery,
    save_cross_page_recovery_debug_artifacts,
)
from backend.core.pipeline import PipelineContext
from backend.core.ownership.artifacts import save_stage6_ownership_artifact, save_stage6_ownership_transitions_artifact
from backend.models import Document, ParseTrace, ReadingOrderNode
from backend.storage.artifacts import ArtifactStore
from backend.core.validation import ValidationMode, FailureTaxonomy, assert_invariant


import warnings


@dataclass(slots=True)
class OwnershipPropagationStage:
    """
    .. deprecated:: 2.0.0
       Use the new entry-centric semantic ISR pipeline instead.
    """
    store: ArtifactStore | None = None
    name: str = "ownership-propagation"

    def __post_init__(self):
        warnings.warn(
            "OwnershipPropagationStage is deprecated in favor of Entry-Centric Semantic ISR Reconstruction.",
            DeprecationWarning,
            stacklevel=2
        )

    async def run(self, document: Document, context: PipelineContext) -> Document:
        propagated, index, recovery_context = propagate_ownership(document, context)
        result = document.model_copy(deep=True)
        result.reading_order_nodes = propagated
        result.metadata = dict(result.metadata)
        result.metadata["ownership"] = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "node_count": len(propagated),
        }
        # expose assignments for downstream stages and overlays
        result.metadata["ownership"]["assignments"] = index.get("assignments", [])
        
        # Record recovery metrics if any
        if recovery_context and recovery_context.recovered_assignments:
            result.metadata["ownership"]["cross_page_recoveries"] = {
                "recovered_count": len(recovery_context.recovered_assignments),
                "rejected_count": len(recovery_context.failed_recovery_candidates),
            }
        
        result.traces.append(
            ParseTrace(
                document_id=result.document_id,
                stage="ownership",
                event="ownership_propagated",
                created_at=datetime.now(timezone.utc),
                details={"node_count": len(propagated)},
            )
        )
        if self.store is not None:
            save_stage6_ownership_artifact(self.store, result, index)
            save_stage6_ownership_transitions_artifact(self.store, result, index)
            
            # Save cross-page recovery artifacts if any
            if recovery_context and recovery_context.recovered_assignments:
                output_dir = self.store.layout.root if hasattr(self.store, 'layout') else None
                if output_dir:
                    save_cross_page_recovery_debug_artifacts(recovery_context, result, str(output_dir))
        
        return result


def propagate_ownership(document: Document, context: PipelineContext) -> tuple[list[ReadingOrderNode], dict[str, Any], Any]:
    """
    Stream-based ownership propagation with cross-page continuation recovery.

    For each reading-order node in order, if the node corresponds to a
    strong section anchor, update current_owner. Every node after that
    inherits the current_owner until the next strong anchor.
    
    After main propagation, attempts cross-page continuation recovery for
    orphaned blocks at page boundaries (experimental, feature-flagged).
    
    Returns:
        Tuple of (nodes, ownership_index, recovery_context)
    """
    block_lookup = {b.block_id: b for p in document.pages for b in p.blocks}
    node_lookup = {n.node_id: n for n in document.reading_order_nodes}
    # sort nodes by order_index
    nodes = sorted(document.reading_order_nodes, key=lambda n: n.order_index)

    # identify strong anchors mapped to node order indices
    anchors_by_order: dict[int, dict[str, Any]] = {}
    import os
    import sys
    enable_debug = os.getenv("SEMFUSION_DEBUG_TRANSITIONS") == "1"
    
    for heading in sorted(document.candidate_headings, key=lambda h: (h.page_index, h.source_node_id or "")):
        block = block_lookup.get(heading.source_node_id or "")
        page = next((p for p in document.pages if p.page_index == heading.page_index), None)
        if not block or not page:
            if enable_debug:
                msg = f"[OWNERSHIP] {heading.text}: Skipped - no block/page context"
                print(msg, file=sys.stderr)
                sys.stderr.flush()
            continue
        is_strong = is_strong_section_anchor(heading, block, page, debug=enable_debug)
        if not is_strong:
            # Fallback: check if this looks like a weak but valid section boundary
            is_aggressive_boundary = is_aggressive_section_boundary(heading, block, page)
            if not is_aggressive_boundary:
                if enable_debug:
                    msg = f"[OWNERSHIP] {heading.text}: Rejected (not strong, not aggressive boundary)"
                    print(msg, file=sys.stderr)
                    sys.stderr.flush()
                continue
            if enable_debug:
                msg = f"[OWNERSHIP] {heading.text}: Weak boundary QUALIFIED (aggressive reset) at order_index=?"
                print(msg, file=sys.stderr)
                sys.stderr.flush()
        elif enable_debug:
            msg = f"[OWNERSHIP] {heading.text}: Strong anchor QUALIFIED"
            print(msg, file=sys.stderr)
            sys.stderr.flush()
        # find node for this block
        node = next((n for n in nodes if n.block_id == block.block_id), None)
        if node is None:
            if enable_debug:
                msg = f"[OWNERSHIP] {heading.text}: Skipped - no reading order node"
                print(msg, file=sys.stderr)
                sys.stderr.flush()
            continue
        if enable_debug:
            msg = f"[OWNERSHIP] {heading.text}: QUALIFIED as section anchor at order_index={node.order_index}"
            print(msg, file=sys.stderr)
            sys.stderr.flush()
        anchors_by_order[node.order_index] = {"heading": heading, "node": node}

    current_owner: str | None = None
    current_confidence: float | None = None
    current_reason: list[str] = []

    ownership_index: dict[str, Any] = {"anchors": [], "assignments": [], "transitions": []}
    previous_owner: str | None = None
    previous_order_index: int | None = None

    for node in nodes:
        if node.order_index in anchors_by_order:
            entry = anchors_by_order[node.order_index]
            heading = entry["heading"]
            # canonical owner name
            previous_owner = current_owner
            current_owner = heading.text
            current_confidence = float(getattr(heading, "score", 0.0))
            current_reason = list(heading.reason_codes or [])
            if enable_debug:
                msg = f"\n▶ OWNERSHIP TRANSITION at order={node.order_index}"
                print(msg, file=sys.stderr)
                print(f"  From: {previous_owner or '(none)'}", file=sys.stderr)
                print(f"  To:   {current_owner}", file=sys.stderr)
                print(f"  Score: {current_confidence:.2f}", file=sys.stderr)
                sys.stderr.flush()
            ownership_index["anchors"].append({
                "order_index": node.order_index,
                "heading_id": heading.heading_id,
                "title": heading.text,
                "score": heading.score,
            })
            ownership_index["transitions"].append({
                "order_index": node.order_index,
                "node_id": node.node_id,
                "block_id": node.block_id,
                "page_index": node.page_index,
                "from_owner": previous_owner,
                "to_owner": current_owner,
                "heading_id": heading.heading_id,
                "heading_text": heading.text,
                "heading_score": heading.score,
                "reason_codes": list(heading.reason_codes or []),
            })

        # Check READING_ORDER_DISCONTINUITY
        if previous_order_index is not None:
            assert_invariant(
                node.order_index >= previous_order_index,
                context.validation_mode,
                FailureTaxonomy.READING_ORDER_DISCONTINUITY,
                "ownership",
                f"Reading order discontinuity detected at node {node.node_id}.",
                affected_ids=[node.node_id],
                violations_record=context.violations,
            )
        previous_order_index = node.order_index

        # assign ownership to node
        # MULTI_OWNER_CONFLICT implies only one owner. Since node.owner is a single string, it's structurally true, 
        # but we can assert that if it already had an owner, we don't accidentally overwrite it outside of a transition.
        node.owner = current_owner
        node.ownership_confidence = current_confidence
        node.ownership_reason = list(current_reason)
        ownership_index["assignments"].append({
            "node_id": node.node_id,
            "block_id": node.block_id,
            "page_index": node.page_index,
            "order_index": node.order_index,
            "owner": node.owner,
            "confidence": node.ownership_confidence,
            "reason": node.ownership_reason,
        })

    # Post-processing: attempt cross-page continuation recovery for orphaned top-of-page blocks
    nodes, recovery_context = attempt_cross_page_continuation_recovery(
        nodes, document, debug_enabled=enable_debug
    )
    
    # Record recovery metrics
    if recovery_context.recovered_assignments:
        ownership_index["cross_page_recoveries"] = {
            "recovered_count": len(recovery_context.recovered_assignments),
            "rejected_count": len(recovery_context.failed_recovery_candidates),
            "recoveries": recovery_context.recovered_assignments[:10],  # Sample first 10
        }
        if enable_debug:
            import sys
            msg = f"\n[CROSS_PAGE_RECOVERY] Recovered {len(recovery_context.recovered_assignments)} blocks"
            print(msg, file=sys.stderr)
            sys.stderr.flush()

    return nodes, ownership_index, recovery_context
