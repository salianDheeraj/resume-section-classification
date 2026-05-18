"""Conservative cross-page continuation recovery.

This module implements a highly localized experimental heuristic that tests
whether top-of-page orphan blocks are orphaned due to page transitions.

Recovery is ONLY attempted for:
  - Previous-page tail block → top-of-next-page orphan block
  - Consecutive pages with no intervening content
  - Deterministic conditions only (no scoring, no heuristic aggregation)

This is a precision-first experiment: false negatives are preferred over
false positives. Recovery only occurs when ALL conditions match precisely.
"""

from __future__ import annotations

import logging
from typing import Any

from backend.models import ReadingOrderNode, Block, Document

logger = logging.getLogger(__name__)

# Feature flag - gate all experimental behavior
ENABLE_CROSS_PAGE_CONTINUATION_RECOVERY = True


class ContinuationRecoveryContext:
    """Tracks state for cross-page continuation recovery."""
    
    def __init__(self):
        self.recovered_assignments: list[dict[str, Any]] = []
        self.failed_recovery_candidates: list[dict[str, Any]] = []


def can_recover_cross_page_continuation(
    current_node: ReadingOrderNode,
    previous_node: ReadingOrderNode | None,
    current_block: Block | None,
    previous_block: Block | None,
    document: Document,
    debug_enabled: bool = False,
) -> bool:
    """
    Determine if current node should recover ownership from previous node
    due to cross-page continuation.
    
    Recovery is ONLY attempted when ALL conditions hold:
    1. Current block is orphaned (owner is None)
    2. Previous block has an owner
    3. Previous page and current page are consecutive (current == previous + 1)
    4. Current block is at top of page (y0 < 20% of page height)
    5. X-position alignment within tolerance (same column)
    6. Same block type (both paragraph-like, etc)
    7. No heading between them
    
    Each condition is deterministic and precise:
    - No scoring, no confidence thresholds
    - No weighted combinations
    - All-or-nothing logic
    
    Args:
        current_node: Reading order node for current block
        previous_node: Reading order node for previous block (may be None)
        current_block: Current block entity
        previous_block: Previous block entity (may be None)
        document: Full document for context
        debug_enabled: Whether to log detailed failure reasons
        
    Returns:
        True ONLY if all conditions precisely match for recovery
    """
    
    import sys
    
    # Condition 1: Current block is orphaned
    if current_node.owner is not None:
        if debug_enabled:
            print(f"  [C1] Not orphaned (owner={current_node.owner})", file=sys.stderr)
        return False
    
    # Condition 2: Previous block has an owner
    if previous_node is None or previous_block is None:
        if debug_enabled:
            print(f"  [C2] No previous node/block", file=sys.stderr)
        return False
    if previous_node.owner is None:
        if debug_enabled:
            print(f"  [C2] Previous block has no owner", file=sys.stderr)
        return False
    
    # Condition 3: Pages are consecutive (current = previous + 1)
    if current_node.page_index != previous_node.page_index + 1:
        if debug_enabled:
            print(f"  [C3] Pages not consecutive: {previous_node.page_index} -> {current_node.page_index}", file=sys.stderr)
        return False
    
    # Condition 4: Current block is at top of page (< 20% of page height)
    current_page = next(
        (p for p in document.pages if p.page_index == current_node.page_index),
        None
    )
    if current_page is None or current_page.height is None or current_page.height <= 0:
        if debug_enabled:
            print(f"  [C4] Invalid page reference", file=sys.stderr)
        return False
    
    y0_percent = (current_block.bbox.y0 / current_page.height) * 100
    if y0_percent > 20:
        if debug_enabled:
            print(f"  [C4] Block not at top of page (y0={y0_percent:.1f}%)", file=sys.stderr)
        return False
    
    # Condition 5: X-position alignment within tolerance (< 12 pixels diff)
    x_diff = abs(current_block.bbox.x0 - previous_block.bbox.x0)
    if x_diff > 12:
        if debug_enabled:
            print(f"  [C5] X-position misaligned: diff={x_diff:.1f}px", file=sys.stderr)
        return False
    
    # Condition 6: Same block type (not exact match, but compatible)
    # Both should be "paragraph" or "line", not one heading and one paragraph
    current_type = current_block.block_type or "unknown"
    previous_type = previous_block.block_type or "unknown"
    
    forbidden_type_combos = [
        ("heading", "paragraph"),
        ("heading", "line"),
        ("paragraph", "heading"),
        ("line", "heading"),
    ]
    if (current_type, previous_type) in forbidden_type_combos:
        if debug_enabled:
            print(f"  [C6] Block type mismatch: {previous_type} -> {current_type}", file=sys.stderr)
        return False
    
    # Condition 7: No heading candidate between blocks (no section boundary)
    # Check if any heading exists between previous and current in order
    heading_between = False
    for heading in document.candidate_headings:
        if heading.page_index == previous_node.page_index:
            # Heading on same page as previous block - check position
            heading_block = next(
                (b for p in document.pages if p.page_index == heading.page_index
                 for b in p.blocks if b.block_id == heading.source_node_id),
                None
            )
            if heading_block and heading_block.bbox.y0 > previous_block.bbox.y1:
                # Heading is below previous block, so it's between
                heading_between = True
                break
        elif heading.page_index == current_node.page_index:
            # Heading on current page - check if it's before current block
            heading_block = next(
                (b for p in document.pages if p.page_index == heading.page_index
                 for b in p.blocks if b.block_id == heading.source_node_id),
                None
            )
            if heading_block and heading_block.bbox.y0 < current_block.bbox.y0:
                # Heading is before current block, so no continuation
                heading_between = True
                break
    
    if heading_between:
        if debug_enabled:
            print(f"  [C7] Heading found between blocks", file=sys.stderr)
        return False
    
    # All conditions passed - recovery is valid
    return True


def attempt_cross_page_continuation_recovery(
    nodes: list[ReadingOrderNode],
    document: Document,
    debug_enabled: bool = False,
) -> tuple[list[ReadingOrderNode], ContinuationRecoveryContext]:
    """
    Attempt to recover orphaned blocks at page boundaries.
    
    Post-processes ownership assignments to find orphaned blocks at the top
    of pages and attempt to attach them to their continuation source on
    the previous page.
    
    Only modifies assignments that pass ALL recovery conditions.
    Maintains deterministic, reversible behavior.
    
    Args:
        nodes: Reading order nodes with ownership already assigned
        document: Full document
        debug_enabled: Whether to log recovery attempts
        
    Returns:
        Tuple of (modified nodes, recovery context with details)
    """
    
    if not ENABLE_CROSS_PAGE_CONTINUATION_RECOVERY:
        return nodes, ContinuationRecoveryContext()
    
    import sys
    context = ContinuationRecoveryContext()
    block_lookup = {b.block_id: b for p in document.pages for b in p.blocks}
    
    # Build node lookup by order index for fast access
    nodes_by_order = {n.order_index: n for n in nodes}
    
    orphan_count = 0
    if debug_enabled:
        orphan_count = sum(1 for n in nodes if n.owner is None)
        print(f"[CROSS_PAGE] Attempting recovery for {len(nodes)} nodes ({orphan_count} orphaned)", file=sys.stderr)
        sys.stderr.flush()
    
    # For each node, track previous node
    for i, node in enumerate(nodes):
        if node.owner is not None:
            # Not orphaned, skip
            continue
        
        if debug_enabled:
            print(f"[CROSS_PAGE] Evaluating orphan at order_index={node.order_index}, page={node.page_index}", file=sys.stderr)
        
        # Find previous node in reading order
        previous_node = None
        if i > 0:
            previous_node = nodes[i - 1]
        
        current_block = block_lookup.get(node.block_id)
        previous_block = block_lookup.get(previous_node.block_id) if previous_node else None
        
        if not current_block:
            if debug_enabled:
                print(f"  [SKIP] No current block", file=sys.stderr)
            continue
        
        # Check if recovery is possible
        if not can_recover_cross_page_continuation(
            node, previous_node, current_block, previous_block, document, debug_enabled
        ):
            context.failed_recovery_candidates.append({
                "node_id": node.node_id,
                "block_id": node.block_id,
                "page_index": node.page_index,
                "reason": "conditions_not_met",
            })
            continue
        
        # All conditions passed - perform recovery
        old_owner = node.owner
        node.owner = previous_node.owner
        node.ownership_confidence = previous_node.ownership_confidence
        node.ownership_reason = list(previous_node.ownership_reason or [])
        node.ownership_reason.append("CROSS_PAGE_CONTINUATION")
        
        if debug_enabled:
            print(f"[CROSS_PAGE_RECOVERY] Block recovered at top of page "
                  f"page_index={node.page_index}, order_index={node.order_index}, "
                  f"block_id={node.block_id[:8]}... "
                  f"from_owner={old_owner}, to_owner={node.owner}", file=sys.stderr)
            sys.stderr.flush()
        
        context.recovered_assignments.append({
            "node_id": node.node_id,
            "block_id": node.block_id,
            "page_index": node.page_index,
            "order_index": node.order_index,
            "previous_block_id": previous_node.block_id if previous_node else None,
            "previous_owner": previous_node.owner if previous_node else None,
            "recovered_owner": node.owner,
            "x_alignment_pixels": abs(current_block.bbox.x0 - previous_block.bbox.x0) if previous_block else None,
            "y0_percent": (current_block.bbox.y0 / document.pages[node.page_index].height * 100) if node.page_index < len(document.pages) else None,
        })
    
    if debug_enabled and (context.recovered_assignments or context.failed_recovery_candidates):
        print(f"[CROSS_PAGE] Recovery summary: {len(context.recovered_assignments)} recovered, "
              f"{len(context.failed_recovery_candidates)} rejected", file=sys.stderr)
        sys.stderr.flush()
    
    return nodes, context


def save_cross_page_recovery_debug_artifacts(
    context: ContinuationRecoveryContext,
    document: Document,
    output_dir: str,
) -> None:
    """
    Save debug artifacts for recovered blocks.
    
    Creates a debug report showing which blocks were recovered,
    from which source, and under what conditions.
    
    Args:
        context: Recovery context with details
        document: Full document
        output_dir: Directory to save artifacts to
    """
    import json
    from pathlib import Path
    
    if not context.recovered_assignments:
        # No recoveries, nothing to save
        return
    
    debug_dir = Path(output_dir) / "debug_cross_page_recovery"
    debug_dir.mkdir(parents=True, exist_ok=True)
    
    block_lookup = {b.block_id: b for p in document.pages for b in p.blocks}
    
    # Build detailed report for each recovery
    recovery_details = []
    for assignment in context.recovered_assignments:
        current_block = block_lookup.get(assignment["block_id"])
        previous_block = block_lookup.get(assignment["previous_block_id"]) if assignment.get("previous_block_id") else None
        
        recovery_details.append({
            "recovery_id": assignment["node_id"],
            "block_id": assignment["block_id"],
            "page_index": assignment["page_index"],
            "order_index": assignment["order_index"],
            "current_block_text_preview": (current_block.text[:50] if current_block else "")[:50],
            "previous_block_text_preview": (previous_block.text[:50] if previous_block else "")[:50],
            "recovered_to_owner": assignment["recovered_owner"],
            "x_alignment_pixels": assignment["x_alignment_pixels"],
            "y0_percent": assignment["y0_percent"],
        })
    
    # Save summary report
    summary_path = debug_dir / "recovery_summary.json"
    with open(summary_path, "w") as f:
        json.dump({
            "total_recovered": len(context.recovered_assignments),
            "total_candidates_rejected": len(context.failed_recovery_candidates),
            "recoveries": recovery_details,
        }, f, indent=2)
    
    logger.debug(f"Saved cross-page recovery artifacts to {summary_path}")
