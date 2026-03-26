"""Pytest fixtures."""

import os

import pytest

# Use localhost for Redis when running tests (not Docker hostname)
os.environ.setdefault("APP_REDIS_HOST", "localhost")
from redis import Redis

from src.config import Settings
from src.redis_client import TaskQueue
from src.storage import WorkflowStorage


@pytest.fixture
def redis_url() -> str:
    return "redis://localhost:6379/1"


@pytest.fixture
def settings(redis_url: str) -> Settings:
    return Settings(redis_url=redis_url)


@pytest.fixture
def storage(settings: Settings) -> WorkflowStorage:
    return WorkflowStorage(settings)


@pytest.fixture
def queue(settings: Settings) -> TaskQueue:
    return TaskQueue(settings)


@pytest.fixture(autouse=True)
def cleanup_redis(redis_url: str) -> None:
    """Clean Redis before each test (skips if Redis unavailable)."""
    try:
        client = Redis.from_url(redis_url, decode_responses=True)
        for key in client.keys("workflow:*"):
            client.delete(key)
        client.delete("workflow:tasks")
        client.close()
    except Exception:
        pass
