"""Tests for workflow validation: cycle detection, structure validation."""

import pytest

from src.models import WorkflowDAG, WorkflowNode
from src.validation import ValidationError, validate_and_build_dag


def test_linear_dag_valid() -> None:
    """Linear A -> B -> C is valid."""
    dag = WorkflowDAG(
        nodes=[
            WorkflowNode(id="a", handler="input", dependencies=[]),
            WorkflowNode(id="b", handler="call_external_service", dependencies=["a"]),
            WorkflowNode(id="c", handler="output", dependencies=["b"]),
        ]
    )
    children = validate_and_build_dag(dag)
    assert "a" in children
    assert "b" in children["a"]
    assert "c" in children["b"]


def test_fan_out_fan_in_valid() -> None:
    """Fan-out: A -> B,C. Fan-in: B,C -> D."""
    dag = WorkflowDAG(
        nodes=[
            WorkflowNode(id="a", handler="input", dependencies=[]),
            WorkflowNode(id="b", handler="call_external_service", dependencies=["a"]),
            WorkflowNode(id="c", handler="call_external_service", dependencies=["a"]),
            WorkflowNode(id="d", handler="output", dependencies=["b", "c"]),
        ]
    )
    validate_and_build_dag(dag)


def test_cycle_detection_rejected() -> None:
    """A -> B -> A should be rejected."""
    dag = WorkflowDAG(
        nodes=[
            WorkflowNode(id="a", handler="input", dependencies=["c"]),
            WorkflowNode(id="b", handler="call_external_service", dependencies=["a"]),
            WorkflowNode(id="c", handler="output", dependencies=["b"]),
        ]
    )
    with pytest.raises(ValidationError, match="circular"):
        validate_and_build_dag(dag)


def test_missing_dependency_rejected() -> None:
    """Reference to non-existent node should be rejected."""
    dag = WorkflowDAG(
        nodes=[
            WorkflowNode(id="a", handler="input", dependencies=[]),
            WorkflowNode(id="b", handler="call_external_service", dependencies=["nonexistent"]),
        ]
    )
    with pytest.raises(ValidationError, match="non-existent"):
        validate_and_build_dag(dag)


def test_no_entry_point_rejected() -> None:
    """All nodes have dependencies - no entry point."""
    dag = WorkflowDAG(
        nodes=[
            WorkflowNode(id="a", handler="input", dependencies=["b"]),
            WorkflowNode(id="b", handler="output", dependencies=["a"]),
        ]
    )
    with pytest.raises(ValidationError, match="circular"):
        validate_and_build_dag(dag)


def test_empty_nodes_rejected() -> None:
    """Empty workflow rejected."""
    dag = WorkflowDAG(nodes=[])
    with pytest.raises(ValidationError, match="at least one"):
        validate_and_build_dag(dag)
