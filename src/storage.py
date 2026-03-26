"""Redis-based storage for workflow state."""

import json
from typing import Any

from redis import Redis

from src.config import Settings
from src.models import NodeState, WorkflowDAG, WorkflowStatus


class WorkflowStorage:
    """Redis storage for workflow definitions and execution state."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or Settings()
        self._client: Redis | None = None

    @property
    def client(self) -> Redis:
        if self._client is None:
            self._client = Redis.from_url(
                self._settings.redis_url,
                decode_responses=True,
            )
        return self._client

    def _key(self, execution_id: str, suffix: str) -> str:
        return f"workflow:{execution_id}:{suffix}"

    def save_workflow(self, execution_id: str, workflow_json: dict[str, Any]) -> None:
        """Store workflow definition."""
        self.client.set(
            self._key(execution_id, "definition"),
            json.dumps(workflow_json),
            ex=86400,
        )

    def get_workflow(self, execution_id: str) -> dict[str, Any] | None:
        """Retrieve workflow definition."""
        data = self.client.get(self._key(execution_id, "definition"))
        return json.loads(data) if data else None

    def set_status(self, execution_id: str, status: WorkflowStatus) -> None:
        """Set overall workflow status."""
        self.client.set(
            self._key(execution_id, "status"),
            status.value,
            ex=86400,
        )

    def get_status(self, execution_id: str) -> WorkflowStatus | None:
        """Get overall workflow status."""
        val = self.client.get(self._key(execution_id, "status"))
        return WorkflowStatus(val) if val else None

    def set_node_state(self, execution_id: str, node_id: str, state: NodeState) -> None:
        """Set state of a single node."""
        self.client.hset(
            self._key(execution_id, "nodes"),
            node_id,
            state.value,
        )
        self.client.expire(self._key(execution_id, "nodes"), 86400)

    def get_node_state(self, execution_id: str, node_id: str) -> NodeState | None:
        """Get state of a single node."""
        val = self.client.hget(self._key(execution_id, "nodes"), node_id)
        return NodeState(val) if val else None

    def get_all_node_states(self, execution_id: str) -> dict[str, NodeState]:
        """Get states of all nodes."""
        data = self.client.hgetall(self._key(execution_id, "nodes"))
        return {k: NodeState(v) for k, v in (data or {}).items()}

    def set_node_output(self, execution_id: str, node_id: str, output: dict[str, Any]) -> None:
        """Store output of a completed node."""
        self.client.hset(
            self._key(execution_id, "outputs"),
            node_id,
            json.dumps(output),
        )
        self.client.expire(self._key(execution_id, "outputs"), 86400)

    def get_node_output(self, execution_id: str, node_id: str) -> dict[str, Any] | None:
        """Get output of a node."""
        val = self.client.hget(self._key(execution_id, "outputs"), node_id)
        return json.loads(val) if val else None

    def get_all_outputs(self, execution_id: str) -> dict[str, dict[str, Any]]:
        """Get all node outputs for final results."""
        data = self.client.hgetall(self._key(execution_id, "outputs"))
        if not data:
            return {}
        return {k: json.loads(v) for k, v in data.items()}

    def set_trigger_params(self, execution_id: str, params: dict[str, Any]) -> None:
        """Store optional params from trigger (e.g. for input node)."""
        self.client.set(
            self._key(execution_id, "params"),
            json.dumps(params),
            ex=86400,
        )

    def get_trigger_params(self, execution_id: str) -> dict[str, Any]:
        """Get trigger params."""
        data = self.client.get(self._key(execution_id, "params"))
        return json.loads(data) if data else {}

    def mark_task_dispatched(self, execution_id: str, node_id: str) -> bool:
        """Mark task as dispatched (for idempotency). Returns True if newly set."""
        key = self._key(execution_id, "dispatched")
        return self.client.hsetnx(key, node_id, "1")

    def is_task_dispatched(self, execution_id: str, node_id: str) -> bool:
        """Check if task was already dispatched."""
        return bool(self.client.hget(self._key(execution_id, "dispatched"), node_id))
