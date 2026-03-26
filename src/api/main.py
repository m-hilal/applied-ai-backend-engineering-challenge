"""FastAPI application and workflow endpoints."""

import uuid
from typing import Any

from fastapi import Body, FastAPI, HTTPException

from src.config import Settings
from src.models import (
    NodeState,
    WorkflowStatus,
    WorkflowStatusResponse,
    WorkflowSubmit,
    WorkflowSubmitResponse,
)
from src.orchestrator import Orchestrator
from src.storage import WorkflowStorage
from src.validation import ValidationError, validate_and_build_dag

app = FastAPI(
    title="Workflow Orchestration Engine",
    description="Event-driven workflow engine with DAG execution",
    version="1.0.0",
)


def get_orchestrator() -> Orchestrator:
    return Orchestrator(settings=Settings())


def get_storage() -> WorkflowStorage:
    return WorkflowStorage(settings=Settings())


@app.post("/workflows", response_model=WorkflowSubmitResponse)
def submit_workflow(payload: WorkflowSubmit) -> WorkflowSubmitResponse:
    """
    Submit a new workflow JSON for execution.
    Validates the DAG and stores it. Returns execution_id.
    Does not start execution - use trigger endpoint.
    """
    try:
        validate_and_build_dag(payload.dag)
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))

    execution_id = str(uuid.uuid4())
    storage = get_storage()
    storage.save_workflow(execution_id, payload.model_dump())
    storage.set_status(execution_id, WorkflowStatus.PENDING)

    return WorkflowSubmitResponse(
        execution_id=execution_id,
        message="Workflow submitted successfully. Call POST /workflows/trigger/{execution_id} to start.",
    )


@app.post("/workflows/trigger/{execution_id}")
def trigger_workflow(
    execution_id: str,
    params: dict[str, Any] | None = Body(default=None),
) -> dict[str, str]:
    """
    Trigger workflow execution to start.
    Returns immediately; execution runs asynchronously in background.
    Optional: pass node params (e.g. for input node) in request body.
    """
    storage = get_storage()
    if not storage.get_workflow(execution_id):
        raise HTTPException(status_code=404, detail="Workflow not found")

    if params:
        storage.set_trigger_params(execution_id, params)

    orchestrator = get_orchestrator()
    orchestrator.run_workflow(execution_id)

    return {"message": "Execution triggered", "execution_id": execution_id}


@app.get("/workflows/{execution_id}", response_model=WorkflowStatusResponse)
def get_workflow_status(execution_id: str) -> WorkflowStatusResponse:
    """Retrieve current status of the workflow (Pending, Running, Completed, Failed)."""
    storage = get_storage()
    if not storage.get_workflow(execution_id):
        raise HTTPException(status_code=404, detail="Workflow not found")

    status = storage.get_status(execution_id) or WorkflowStatus.PENDING
    node_states = storage.get_all_node_states(execution_id)

    return WorkflowStatusResponse(
        execution_id=execution_id,
        status=status,
        node_states=node_states,
    )


@app.get("/workflows/{execution_id}/results")
def get_workflow_results(execution_id: str) -> dict:
    """Retrieve the final aggregated output of the workflow."""
    storage = get_storage()
    if not storage.get_workflow(execution_id):
        raise HTTPException(status_code=404, detail="Workflow not found")

    status = storage.get_status(execution_id)
    if status != WorkflowStatus.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail=f"Workflow not completed (status: {status}). Results available only when completed.",
        )

    outputs = storage.get_all_outputs(execution_id)
    return {"execution_id": execution_id, "results": outputs}


@app.get("/health")
def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}
