from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from backend.core.headings.pipeline import is_strong_section_anchor
from backend.core.pipeline import PipelineContext
from backend.core.ownership.artifacts import save_stage6_ownership_artifact, save_stage6_ownership_transitions_artifact
from backend.models import Document, ParseTrace, ReadingOrderNode
from backend.storage.artifacts import ArtifactStore


@dataclass(slots=True)
class OwnershipPropagationStage:
    store: ArtifactStore | None = None
    name: str = "ownership-propagation"

    async def run(self, document: Document, context: PipelineContext) -> Document:
        propagated, index = propagate_ownership(document)
        result = document.model_copy(deep=True)
        result.reading_order_nodes = propagated
        result.metadata = dict(result.metadata)
        result.metadata["ownership"] = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "node_count": len(propagated),
        }
        # expose assignments for downstream stages and overlays
        result.metadata["ownership"]["assignments"] = index.get("assignments", [])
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
        return result


def propagate_ownership(document: Document) -> tuple[list[ReadingOrderNode], dict[str, Any]]:
    """
    Stream-based ownership propagation.

    For each reading-order node in order, if the node corresponds to a
    strong section anchor, update current_owner. Every node after that
    inherits the current_owner until the next strong anchor.
    """
    block_lookup = {b.block_id: b for p in document.pages for b in p.blocks}
    node_lookup = {n.node_id: n for n in document.reading_order_nodes}
    # sort nodes by order_index
    nodes = sorted(document.reading_order_nodes, key=lambda n: n.order_index)

    # identify strong anchors mapped to node order indices
    anchors_by_order: dict[int, dict[str, Any]] = {}
    for heading in sorted(document.candidate_headings, key=lambda h: (h.page_index, h.source_node_id or "")):
        block = block_lookup.get(heading.source_node_id or "")
        page = next((p for p in document.pages if p.page_index == heading.page_index), None)
        if not block or not page:
            continue
        if not is_strong_section_anchor(heading, block, page):
            continue
        # find node for this block
        node = next((n for n in nodes if n.block_id == block.block_id), None)
        if node is None:
            continue
        anchors_by_order[node.order_index] = {"heading": heading, "node": node}

    current_owner: str | None = None
    current_confidence: float | None = None
    current_reason: list[str] = []

    ownership_index: dict[str, Any] = {"anchors": [], "assignments": [], "transitions": []}
    previous_owner: str | None = None

    for node in nodes:
        if node.order_index in anchors_by_order:
            entry = anchors_by_order[node.order_index]
            heading = entry["heading"]
            # canonical owner name
            previous_owner = current_owner
            current_owner = heading.text
            current_confidence = float(getattr(heading, "score", 0.0))
            current_reason = list(heading.reason_codes or [])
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

        # assign ownership to node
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

    return nodes, ownership_index
