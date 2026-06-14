"""
Tests for confidence graph models and validation.
"""
from uuid import uuid4

from backend.semantic.confidence.graph import ConfidenceGraph, ConfidenceEdge, ConfidenceGraphManager
from backend.semantic.confidence.validation import ConfidenceValidator


def test_confidence_graph_build_and_validate():
    node_ids = [uuid4() for _ in range(3)]
    edge = ConfidenceEdge(
        edge_id=uuid4(),
        source_entry_id=node_ids[0],
        target_entry_id=node_ids[1],
        confidence_score=0.8,
    )
    manager = ConfidenceGraphManager()
    graph = manager.build_graph(node_ids, [edge])

    assert graph.node_ids == sorted(node_ids)
    assert len(graph.edge_ids) == 1

    validator = ConfidenceValidator(graph)
    validator.validate_graph()


def test_confidence_edge_score_bounds():
    edge = ConfidenceEdge(
        edge_id=uuid4(),
        source_entry_id=uuid4(),
        target_entry_id=uuid4(),
        confidence_score=0.5,
    )
    validator = ConfidenceValidator(ConfidenceGraph(graph_id=uuid4(), node_ids=[], edge_ids=[]))
    validator.validate_edge(edge)

