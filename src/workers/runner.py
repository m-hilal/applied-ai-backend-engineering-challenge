"""Worker runner: consumes tasks from queue, executes with idempotency."""

import logging
import sys

from src.config import Settings
from src.models import NodeState, TaskMessage
from src.redis_client import TaskQueue
from src.storage import WorkflowStorage
from src.workers.handlers import execute_task

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("worker")


def run_worker(settings: Settings | None = None) -> None:
    """Main worker loop: pop tasks, execute, update storage. Idempotent."""
    settings = settings or Settings()
    storage = WorkflowStorage(settings)
    queue = TaskQueue(settings)

    logger.info("Worker started, listening for tasks...")

    while True:
        task = queue.pop(timeout=2.0)
        if not task:
            continue

        # Idempotency: skip if already completed (duplicate message)
        current = storage.get_node_state(task.execution_id, task.node_id)
        if current == NodeState.COMPLETED:
            logger.info("Task %s:%s already completed, skipping (idempotent)", task.execution_id, task.node_id)
            continue

        try:
            logger.info("Executing %s:%s handler=%s", task.execution_id, task.node_id, task.handler)
            output = execute_task(task)
            storage.set_node_output(task.execution_id, task.node_id, output)
            storage.set_node_state(task.execution_id, task.node_id, NodeState.COMPLETED)
            logger.info("Completed %s:%s", task.execution_id, task.node_id)
        except Exception as e:
            logger.exception("Task %s:%s failed: %s", task.execution_id, task.node_id, e)
            storage.set_node_state(task.execution_id, task.node_id, NodeState.FAILED)


if __name__ == "__main__":
    run_worker()
