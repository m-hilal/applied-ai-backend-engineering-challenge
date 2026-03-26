"""Orchestrator: manages workflow lifecycle, dependency resolution, task dispatch."""

import threading
import time
from typing import Any

from src.config import Settings
from src.models import NodeState, TaskMessage, WorkflowDAG, WorkflowNode, WorkflowStatus
from src.redis_client import TaskQueue
from src.storage import WorkflowStorage
from src.template_resolver import resolve_templates
from src.validation import get_node_by_id, validate_and_build_dag


class Orchestrator:
    """Orchestrates workflow execution: validates, dispatches tasks, processes completions."""

    def __init__(
        self,
        storage: WorkflowStorage | None = None,
        queue: TaskQueue | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._settings = settings or Settings()
        self._storage = storage or WorkflowStorage(self._settings)
        self._queue = queue or TaskQueue(self._settings)

    def run_workflow(self, execution_id: str) -> None:
        """
        Start workflow execution. Runs in background thread.
        Initializes states, validates, and dispatches ready nodes.
        """
        def _run() -> None:
            try:
                self._execute(execution_id)
            except Exception as e:
                self._storage.set_status(execution_id, WorkflowStatus.FAILED)
                raise

        thread = threading.Thread(target=_run, daemon=True)
        thread.start()

    def _execute(self, execution_id: str) -> None:
        """Main execution loop: dispatch ready nodes, then poll for completions."""
        workflow_data = self._storage.get_workflow(execution_id)
        if not workflow_data:
            raise ValueError(f"Workflow {execution_id} not found")

        dag_data = workflow_data.get("dag", {})
        dag = WorkflowDAG.model_validate(dag_data)
        validate_and_build_dag(dag)

        self._storage.set_status(execution_id, WorkflowStatus.RUNNING)

        # Initialize all nodes as PENDING
        for node in dag.nodes:
            self._storage.set_node_state(execution_id, node.id, NodeState.PENDING)

        # Poll for completions and dispatch ready nodes
        # Use a simple polling loop - in production you'd use Redis pub/sub
        max_iterations = 1000
        poll_interval = 0.2

        for _ in range(max_iterations):
            status = self._storage.get_status(execution_id)
            if status in (WorkflowStatus.COMPLETED, WorkflowStatus.FAILED):
                return

            all_outputs = self._storage.get_all_outputs(execution_id)
            node_states = self._storage.get_all_node_states(execution_id)

            ready = self._get_ready_nodes(dag, node_states)
            if ready:
                for node_id in ready:
                    node = get_node_by_id(dag, node_id)
                    if node:
                        deps = node.dependencies
                        parent_outputs_for_node = {d: all_outputs.get(d, {}) for d in deps}
                        self._dispatch_node(execution_id, node, parent_outputs_for_node)

            # Check if all done
            if all(node_states.get(n.id) == NodeState.COMPLETED for n in dag.nodes):
                self._storage.set_status(execution_id, WorkflowStatus.COMPLETED)
                return

            if any(node_states.get(n.id) == NodeState.FAILED for n in dag.nodes):
                self._storage.set_status(execution_id, WorkflowStatus.FAILED)
                return

            time.sleep(poll_interval)

    def _get_ready_nodes(
        self,
        dag: WorkflowDAG,
        node_states: dict[str, NodeState],
    ) -> list[str]:
        """Nodes that are PENDING and have all dependencies COMPLETED."""
        ready: list[str] = []
        for node in dag.nodes:
            if node_states.get(node.id) != NodeState.PENDING:
                continue
            deps_done = all(
                node_states.get(d) == NodeState.COMPLETED
                for d in node.dependencies
            )
            if deps_done:
                ready.append(node.id)
        return ready

    def _dispatch_node(
        self,
        execution_id: str,
        node: WorkflowNode,
        parent_outputs: dict[str, dict[str, Any]],
    ) -> None:
        """Dispatch single node to worker (idempotent)."""
        if self._storage.mark_task_dispatched(execution_id, node.id):
            self._storage.set_node_state(execution_id, node.id, NodeState.RUNNING)
            resolved_config = resolve_templates(dict(node.config), parent_outputs)
            # For input node, merge trigger params
            if node.handler == "input":
                trigger_params = self._storage.get_trigger_params(execution_id)
                resolved_config = {**resolved_config, **trigger_params}
            task = TaskMessage(
                execution_id=execution_id,
                node_id=node.id,
                handler=node.handler,
                config=resolved_config,
                parent_outputs=parent_outputs,
            )
            self._queue.push(task)
