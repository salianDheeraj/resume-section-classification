"""
Validation for confidence graph invariants.

FAIL HARD: No autocorrection.
"""
from uuid import UUID

from .graph import ConfidenceGraph, ConfidenceEdge


class ConfidenceValidationError(Exception):
    pass


class ConfidenceValidator:
    def __init__(self, graph: ConfidenceGraph):
        self.graph = graph

    def validate_graph(self) -> None:
        errors = []

        if self.graph.node_ids != sorted(self.graph.node_ids):
            errors.append("Node IDs must be sorted for determinism")

        # Edge IDs must match edges list length
        if len(self.graph.edge_ids) != len(set(self.graph.edge_ids)):
            errors.append("Duplicate edge IDs detected")

        if errors:
            raise ConfidenceValidationError("; ".join(errors))

    def validate_edge(self, edge: ConfidenceEdge) -> None:
        if edge.confidence_score < 0.0 or edge.confidence_score > 1.0:
            raise ConfidenceValidationError("Confidence score out of bounds")


__all__ = ["ConfidenceValidator", "ConfidenceValidationError"]
