"""
Inspectors for confidence graph and edges.
"""
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from .graph import ConfidenceGraph, ConfidenceEdge


class ConfidenceEdgeInspector:
    def __init__(self, graph: ConfidenceGraph | None = None):
        self.graph = graph

    def inspect_edge(self, edge_id: UUID) -> dict:
        # For Phase 1, return lightweight placeholder
        return {"edge_id": str(edge_id), "evidence": [], "penalties": []}


class ConfidenceGraphInspector:
    def __init__(self, graph: ConfidenceGraph | None = None):
        self.graph = graph

    def inspect_graph(self) -> dict:
        if self.graph is None:
            return {"node_count": 0, "edge_count": 0}
        return {"node_count": len(self.graph.node_ids), "edge_count": len(self.graph.edge_ids)}


class AmbiguityHotspotInspector:
    def __init__(self, graph: ConfidenceGraph | None = None):
        self.graph = graph

    def get_hotspots(self) -> list[dict]:
        return []


__all__ = [
    "ConfidenceEdgeInspector",
    "ConfidenceGraphInspector",
    "AmbiguityHotspotInspector",
]
