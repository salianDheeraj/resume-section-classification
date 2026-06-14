"""
Dependency graph — bounded entry/section dependency tracking

Purpose:
- Track shallow, local-only dependencies
- Compute neighborhood scopes efficiently
- Prevent global semantic graph traversal

CRITICAL: This is NOT a global semantic graph.
This tracks ONLY local structural dependencies (entry→section,
section→entry boundaries), NOT semantic similarity or inference.
"""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DependencyNode(BaseModel):
    """Node in local dependency graph"""

    model_config = ConfigDict(frozen=True)

    node_id: UUID = Field(description="Entry or section ID")
    node_type: str = Field(description="'entry' or 'section'")

    # Direct dependencies only (shallow)
    depends_on: list[UUID] = Field(
        default_factory=list, description="Direct dependencies (sorted)"
    )
    depended_on_by: list[UUID] = Field(
        default_factory=list, description="Reverse dependencies (sorted)"
    )

    # Structural neighbors (local only)
    next_entry_id: UUID | None = Field(default=None, description="Next entry")
    prev_entry_id: UUID | None = Field(default=None, description="Previous entry")
    section_id: UUID | None = Field(default=None, description="Parent section ID")


class BoundedDependencyGraph(BaseModel):
    """
    Shallow, local-only dependency graph.
    
    Purpose:
    - Track structural dependencies within bounded scope
    - Enable efficient neighborhood expansion
    - Prevent global semantic traversal
    
    IMPORTANT: This graph is intentionally shallow.
    - Only direct structural relationships stored
    - No transitive closure computed
    - No semantic similarity edges
    - Bounded to neighborhood region
    """

    model_config = ConfigDict(frozen=True)

    # Dependency nodes (scoped)
    nodes: dict[UUID, DependencyNode] = Field(
        default_factory=dict, description="Nodes in graph (keyed by ID)"
    )

    # Scope bounds
    max_nodes: int = Field(default=150, description="Maximum nodes in graph")


class DependencyError(ValueError):
    """Raised when dependency operation fails"""

    pass


def create_dependency_graph_from_workspace(
    entry_ids: list[UUID],
    section_ids: list[UUID],
    entry_adjacency: dict[UUID, tuple[UUID | None, UUID | None]] | None = None,
    section_entries: dict[UUID, list[UUID]] | None = None,
) -> BoundedDependencyGraph:
    """
    Create bounded dependency graph from workspace structure.
    
    Args:
        entry_ids: Entries in scope (sorted)
        section_ids: Sections in scope (sorted)
        entry_adjacency: Map entry_id → (prev_entry_id, next_entry_id)
        section_entries: Map section_id → [entry_ids]
    
    Returns:
        Immutable BoundedDependencyGraph
    
    Raises:
        DependencyError: If graph exceeds bounds
    """
    nodes = {}

    # Create entry nodes
    entry_adjacency = entry_adjacency or {}
    for entry_id in entry_ids:
        prev_id, next_id = entry_adjacency.get(entry_id, (None, None))

        node = DependencyNode(
            node_id=entry_id,
            node_type="entry",
            depends_on=[],  # Will populate from section containment
            depended_on_by=[],
            next_entry_id=next_id,
            prev_entry_id=prev_id,
            section_id=None,  # Will populate below
        )
        nodes[entry_id] = node

    # Create section nodes
    section_entries = section_entries or {}
    for section_id in section_ids:
        entries_in_section = section_entries.get(section_id, [])

        # Section depends on its entries
        node = DependencyNode(
            node_id=section_id,
            node_type="section",
            depends_on=sorted(entries_in_section),
            depended_on_by=[],
            next_entry_id=None,
            prev_entry_id=None,
            section_id=None,
        )
        nodes[section_id] = node

        # Update entry nodes to reference section
        for entry_id in entries_in_section:
            if entry_id in nodes:
                # Create updated entry node with section reference
                old_node = nodes[entry_id]
                nodes[entry_id] = DependencyNode(
                    node_id=entry_id,
                    node_type="entry",
                    depends_on=[section_id],  # Entry depends on its section
                    depended_on_by=[],
                    next_entry_id=old_node.next_entry_id,
                    prev_entry_id=old_node.prev_entry_id,
                    section_id=section_id,
                )

    if len(nodes) > 150:
        raise DependencyError(
            f"Graph exceeds maximum nodes: {len(nodes)} > 150"
        )

    return BoundedDependencyGraph(nodes=nodes)


def get_neighborhood_from_graph(
    graph: BoundedDependencyGraph,
    core_node_ids: list[UUID],
    radius: int = 2,
) -> tuple[list[UUID], list[UUID]]:
    """
    Compute bounded neighborhood from dependency graph.
    
    Purpose:
    - Expand core nodes by dependency radius
    - Prevent runaway traversal
    - Return only local neighbors
    
    Args:
        graph: Bounded dependency graph
        core_node_ids: Core nodes to expand from
        radius: Expansion radius (1-5)
    
    Returns:
        Tuple of (neighbor_entry_ids, neighbor_section_ids)
    """
    visited = set(core_node_ids)
    frontier = set(core_node_ids)

    for _ in range(min(radius, 5)):  # Limit radius
        next_frontier = set()

        for node_id in frontier:
            if node_id not in graph.nodes:
                continue

            node = graph.nodes[node_id]

            # Add adjacent entries
            if node.next_entry_id and node.next_entry_id not in visited:
                next_frontier.add(node.next_entry_id)
                visited.add(node.next_entry_id)

            if node.prev_entry_id and node.prev_entry_id not in visited:
                next_frontier.add(node.prev_entry_id)
                visited.add(node.prev_entry_id)

            # Add section neighbors
            for dep_id in node.depends_on:
                if dep_id not in visited:
                    next_frontier.add(dep_id)
                    visited.add(dep_id)

            for dep_id in node.depended_on_by:
                if dep_id not in visited:
                    next_frontier.add(dep_id)
                    visited.add(dep_id)

        frontier = next_frontier

    # Separate entries and sections
    neighbor_entries = [
        nid
        for nid in visited - set(core_node_ids)
        if nid in graph.nodes and graph.nodes[nid].node_type == "entry"
    ]
    neighbor_sections = [
        nid
        for nid in visited - set(core_node_ids)
        if nid in graph.nodes and graph.nodes[nid].node_type == "section"
    ]

    return sorted(neighbor_entries), sorted(neighbor_sections)
