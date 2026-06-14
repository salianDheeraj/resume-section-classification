"""
Confidence graph models and utilities.

Purpose:
- explicit structural confidence representation
- inspectable continuation evidence
- explainable semantic reconstruction
"""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ConfidenceGraph(BaseModel):
    model_config = ConfigDict(frozen=True)

    graph_id: UUID = Field(..., description="Unique graph ID")
    node_ids: list[UUID] = Field(default_factory=list, description="Node entry IDs")
    edge_ids: list[UUID] = Field(default_factory=list, description="Confidence edge IDs")
    created_at: datetime = Field(default_factory=datetime.now)
    graph_version: str = Field(default="v1", description="Graph version")


class ConfidenceEdge(BaseModel):
    model_config = ConfigDict(frozen=True)

    edge_id: UUID = Field(...)
    source_entry_id: UUID = Field(...)
    target_entry_id: UUID = Field(...)
    confidence_score: float = Field(...)
    positive_signals: list[str] = Field(default_factory=list)
    negative_signals: list[str] = Field(default_factory=list)
    supporting_evidence_ids: list[UUID] = Field(default_factory=list)
    ambiguity_flags: list[str] = Field(default_factory=list)


class ConfidenceGraphManager:
    def __init__(self, graph: ConfidenceGraph | None = None):
        self.graph = graph

    def build_graph(self, node_ids: list[UUID], edges: list[ConfidenceEdge]):
        graph_id = graph_id = UUID(int=0) if self.graph is None else self.graph.graph_id
        node_ids_sorted = sorted(node_ids)
        edge_ids = [e.edge_id for e in edges]
        self.graph = ConfidenceGraph(
            graph_id=graph_id,
            node_ids=node_ids_sorted,
            edge_ids=edge_ids,
            graph_version="v1",
        )
        return self.graph

    def add_edge(self, edge: ConfidenceEdge):
        if self.graph is None:
            raise ValueError("Graph not initialized")
        self.graph.edge_ids.append(edge.edge_id)
        return edge

    def get_edge(self, edge_id: UUID) -> ConfidenceEdge | None:
        # Retrieval would use an index in a production system
        return None
