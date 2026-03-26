"""Redis client and task queue utilities."""

import json

from redis import Redis

from src.config import Settings
from src.models import TaskMessage


class TaskQueue:
    """Redis-based task queue for workflow tasks."""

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

    def push(self, task: TaskMessage) -> None:
        """Push task to queue."""
        self.client.rpush(
            self._settings.task_queue_name,
            task.model_dump_json(),
        )

    def pop(self, timeout: float = 1.0) -> TaskMessage | None:
        """Blocking pop from queue. Returns None on timeout."""
        result = self.client.blpop(
            self._settings.task_queue_name,
            timeout=int(timeout),
        )
        if result:
            _, data = result
            return TaskMessage.model_validate_json(data)
        return None
