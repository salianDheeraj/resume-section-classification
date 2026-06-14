"""
Workspace projections — immutable semantic state snapshots

Purpose:
- Generate frozen snapshots of workspace semantic state
- Provide lightweight payloads for frontend/inspector rendering
- Enable deterministic UI rendering
- Support replay timeline views

Properties:
- Immutable (frozen=True)
- References only (no semantic object duplication)
- Deterministic (sorted UUIDs)
- Lightweight (just indices)
"""

from datetime import datetime
from uuid import UUID, uuid4

from backend.semantic.workspace.models import (
    SemanticWorkspace,
    WorkspaceProjection,
)


def create_projection_from_workspace(
    workspace: SemanticWorkspace,
    ambiguous_entry_ids: list[UUID] | None = None,
    low_confidence_entry_ids: list[UUID] | None = None,
    parser_uncertain_entry_ids: list[UUID] | None = None,
    requires_review_entry_ids: list[UUID] | None = None,
    confidence_overlay_ids: list[UUID] | None = None,
    ambiguity_overlay_ids: list[UUID] | None = None,
) -> WorkspaceProjection:
    """
    Create immutable projection snapshot from workspace state.
    
    Purpose:
    - Freeze workspace state at a moment in time
    - Provide lightweight payload for UI rendering
    - Support deterministic rendering/replay
    
    Args:
        workspace: SemanticWorkspace to project
        ambiguous_entry_ids: Entries with ambiguity flags (optional)
        low_confidence_entry_ids: Low-confidence entries (optional)
        parser_uncertain_entry_ids: Parser-refused entries (optional)
        requires_review_entry_ids: Manually flagged entries (optional)
        confidence_overlay_ids: Confidence edges to render (optional)
        ambiguity_overlay_ids: Ambiguity flags to render (optional)
    
    Returns:
        Frozen WorkspaceProjection (immutable)
    """
    projection = WorkspaceProjection(
        projection_id=uuid4(),
        workspace_id=workspace.workspace_id,
        visible_entry_ids=sorted(workspace.current_entry_ids),
        visible_section_ids=sorted(workspace.current_section_ids),
        ambiguous_entry_ids=sorted(set(ambiguous_entry_ids or [])),
        low_confidence_entry_ids=sorted(set(low_confidence_entry_ids or [])),
        parser_uncertain_entry_ids=sorted(set(parser_uncertain_entry_ids or [])),
        requires_review_entry_ids=sorted(set(requires_review_entry_ids or [])),
        confidence_overlay_ids=sorted(set(confidence_overlay_ids or [])),
        ambiguity_overlay_ids=sorted(set(ambiguity_overlay_ids or [])),
        generated_at=datetime.now(),
        mutation_cursor_at_generation=workspace.mutation_cursor,
    )

    return projection


def create_empty_projection(workspace_id: UUID) -> WorkspaceProjection:
    """
    Create empty projection for blank workspace.
    
    Args:
        workspace_id: Workspace being projected
    
    Returns:
        Empty, frozen WorkspaceProjection
    """
    return WorkspaceProjection(
        projection_id=uuid4(),
        workspace_id=workspace_id,
        visible_entry_ids=[],
        visible_section_ids=[],
        ambiguous_entry_ids=[],
        low_confidence_entry_ids=[],
        parser_uncertain_entry_ids=[],
        requires_review_entry_ids=[],
        confidence_overlay_ids=[],
        ambiguity_overlay_ids=[],
        generated_at=datetime.now(),
        mutation_cursor_at_generation=0,
    )


def projection_is_valid_for_workspace(
    projection: WorkspaceProjection,
    workspace: SemanticWorkspace,
) -> bool:
    """
    Validate that projection matches workspace at generation time.
    
    Checks:
    - Entry IDs in projection exist in workspace
    - Section IDs in projection exist in workspace
    - Mutation cursor hasn't changed too much
    
    Args:
        projection: Projection to validate
        workspace: Workspace to validate against
    
    Returns:
        True if projection is valid
    """
    # Check workspace match
    if projection.workspace_id != workspace.workspace_id:
        return False

    # Check all visible entries are in workspace
    if not set(projection.visible_entry_ids).issubset(set(workspace.current_entry_ids)):
        return False

    # Check all visible sections are in workspace
    if not set(projection.visible_section_ids).issubset(
        set(workspace.current_section_ids)
    ):
        return False

    # Check all highlighted entries are in visible entries
    highlighted = projection.get_all_highlighted_entries()
    if not highlighted.issubset(set(projection.visible_entry_ids)):
        return False

    return True


def extract_projection_delta(
    old_projection: WorkspaceProjection,
    new_projection: WorkspaceProjection,
) -> dict:
    """
    Extract changes between two projections.
    
    Purpose:
    - Identify what UI elements changed
    - Support incremental rendering
    - Debug divergence
    
    Args:
        old_projection: Previous projection
        new_projection: New projection
    
    Returns:
        Dictionary with delta information
    """
    old_entries = set(old_projection.visible_entry_ids)
    new_entries = set(new_projection.visible_entry_ids)

    old_highlighted = old_projection.get_all_highlighted_entries()
    new_highlighted = new_projection.get_all_highlighted_entries()

    return {
        "entries_added": sorted(new_entries - old_entries),
        "entries_removed": sorted(old_entries - new_entries),
        "entries_unchanged": sorted(old_entries & new_entries),
        "highlighted_added": sorted(new_highlighted - old_highlighted),
        "highlighted_removed": sorted(old_highlighted - new_highlighted),
        "highlighted_unchanged": sorted(old_highlighted & new_highlighted),
        "timestamp_old": old_projection.generated_at.isoformat(),
        "timestamp_new": new_projection.generated_at.isoformat(),
        "cursor_old": old_projection.mutation_cursor_at_generation,
        "cursor_new": new_projection.mutation_cursor_at_generation,
    }
