"""Worker handlers for each node type. Mock implementations."""

import random
import time
from collections.abc import Callable
from typing import Any

from src.models import TaskMessage


def handle_input(task: TaskMessage) -> dict[str, Any]:
    """Input node: passes through initial params or returns empty."""
    params = task.resolved_inputs or task.config or {}
    return {"data": params, "status": "ok"}


def handle_call_external_service(task: TaskMessage) -> dict[str, Any]:
    """Mock external API call: sleep 1-2s, return dummy JSON."""
    delay = random.uniform(1.0, 2.0)
    time.sleep(delay)
    url = task.config.get("url", "http://example.com")
    return {
        "url": url,
        "status": 200,
        "data": {"mock": True, "message": "Mock response from external service"},
    }


def handle_llm_service(task: TaskMessage) -> dict[str, Any]:
    """Mock LLM: accept prompt, return mock string response."""
    prompt = task.config.get("prompt", "No prompt provided")
    return {
        "response": f"Mock LLM response to: {prompt}",
        "model": "mock-model",
    }


def handle_output(task: TaskMessage) -> dict[str, Any]:
    """Output node: aggregates parent outputs."""
    aggregated: dict[str, Any] = {}
    for node_id, output in task.parent_outputs.items():
        aggregated[node_id] = output
    return {"aggregated": aggregated, "status": "completed"}


HANDLERS: dict[str, Callable[[TaskMessage], dict[str, Any]]] = {
    "input": handle_input,
    "call_external_service": handle_call_external_service,
    "llm_service": handle_llm_service,
    "output": handle_output,
}


def execute_task(task: TaskMessage) -> dict[str, Any]:
    """Execute task based on handler. Raises if handler unknown."""
    handler = HANDLERS.get(task.handler)
    if not handler:
        raise ValueError(f"Unknown handler: {task.handler}")
    return handler(task)
