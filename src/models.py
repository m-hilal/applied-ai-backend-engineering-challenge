"""Pydantic models for workflow definitions and execution state."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class NodeState(str, Enum):
    """State of a workflow node."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class WorkflowStatus(str, Enum):
    """Overall workflow execution status."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class WorkflowNode(BaseModel):
    """Single node in workflow DAG."""

    id: str
    handler: str
    dependencies: list[str] = Field(default_factory=list)
    config: dict[str, Any] = Field(default_factory=dict)


class WorkflowDAG(BaseModel):
    """Workflow DAG definition."""

    nodes: list[WorkflowNode]


class WorkflowSubmit(BaseModel):
    """Payload for submitting a workflow."""

    name: str
    dag: WorkflowDAG


class WorkflowSubmitResponse(BaseModel):
    """Response after workflow submission."""

    execution_id: str
    message: str = "Workflow submitted successfully"


class WorkflowStatusResponse(BaseModel):
    """Response for workflow status query."""

    execution_id: str
    status: WorkflowStatus
    node_states: dict[str, NodeState]


class TaskMessage(BaseModel):
    """Message sent to worker via message broker."""

    execution_id: str
    node_id: str
    handler: str
    config: dict[str, Any] = Field(default_factory=dict)
    resolved_inputs: dict[str, Any] = Field(default_factory=dict)
    parent_outputs: dict[str, dict[str, Any]] = Field(default_factory=dict)
