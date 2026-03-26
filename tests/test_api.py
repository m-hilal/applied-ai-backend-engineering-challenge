"""API integration tests. Full execution test starts a worker subprocess when Redis is available."""

import os
import subprocess
import sys
import time

import pytest
from httpx import ASGITransport, AsyncClient

from src.api.main import app

try:
    from redis import Redis
    Redis.from_url("redis://localhost:6379/0").ping()
    REDIS_AVAILABLE = True
except Exception:
    REDIS_AVAILABLE = False


@pytest.fixture
def sample_workflow() -> dict:
    return {
        "name": "Test Workflow",
        "dag": {
            "nodes": [
                {"id": "input", "handler": "input", "dependencies": []},
                {"id": "step", "handler": "call_external_service", "dependencies": ["input"], "config": {"url": "http://test.com"}},
                {"id": "output", "handler": "output", "dependencies": ["step"]},
            ]
        },
    }


@pytest.mark.asyncio
@pytest.mark.skipif(not REDIS_AVAILABLE, reason="Redis not available")
async def test_submit_workflow(sample_workflow: dict) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        r = await client.post("/workflows", json=sample_workflow)
        assert r.status_code == 200
        data = r.json()
        assert "execution_id" in data
        assert len(data["execution_id"]) == 36


@pytest.mark.asyncio
@pytest.mark.skipif(not REDIS_AVAILABLE, reason="Redis not available")
async def test_submit_invalid_cycle() -> None:
    invalid = {
        "name": "Cycle",
        "dag": {
            "nodes": [
                {"id": "a", "handler": "input", "dependencies": ["c"]},
                {"id": "b", "handler": "output", "dependencies": ["a"]},
                {"id": "c", "handler": "output", "dependencies": ["b"]},
            ]
        },
    }
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        r = await client.post("/workflows", json=invalid)
        assert r.status_code == 400


@pytest.mark.asyncio
@pytest.mark.skipif(not REDIS_AVAILABLE, reason="Redis not available")
@pytest.mark.integration
async def test_full_workflow_execution(sample_workflow: dict) -> None:
    env = os.environ.copy()
    env.setdefault("APP_REDIS_HOST", "localhost")
    worker = subprocess.Popen(
        [sys.executable, "-m", "src.workers.runner"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            # Submit
            r = await client.post("/workflows", json=sample_workflow)
            assert r.status_code == 200
            execution_id = r.json()["execution_id"]

            # Trigger
            r = await client.post(f"/workflows/trigger/{execution_id}")
            assert r.status_code == 200

            # Poll until completed (worker subprocess processes the queue)
            for _ in range(60):
                r = await client.get(f"/workflows/{execution_id}")
                assert r.status_code == 200
                status = r.json()["status"]
                if status == "COMPLETED":
                    break
                if status == "FAILED":
                    pytest.fail("Workflow failed")
                time.sleep(0.5)

            assert status == "COMPLETED"

            # Get results
            r = await client.get(f"/workflows/{execution_id}/results")
            assert r.status_code == 200
            results = r.json()["results"]
            assert "input" in results
            assert "step" in results
            assert "output" in results
    finally:
        worker.terminate()
        try:
            worker.wait(timeout=10)
        except subprocess.TimeoutExpired:
            worker.kill()
            worker.wait()
