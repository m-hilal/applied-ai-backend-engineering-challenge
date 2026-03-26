# Event-Driven Workflow Orchestration Engine

A production-grade Event-Driven Workflow Engine that accepts JSON-based workflow definitions (DAGs), validates them, and orchestrates task execution across distributed workers using Redis as the message broker and state store.

## Features

- **Workflow Parsing & Validation**: Cycle detection, structure validation, DAG construction
- **Event-Driven Orchestration**: Dependency resolution, parallel execution of independent nodes
- **State Management**: PENDING, RUNNING, COMPLETED, FAILED for each node
- **Data Passing**: Template resolution `{{ node_id.output_key }}` for dynamic data injection
- **Worker Handlers**: `input`, `call_external_service`, `llm_service`, `output` (all mocked)
- **Idempotency**: Workers handle duplicate task messages safely

## Tech Stack

- **Language**: Python 3.10+
- **Framework**: FastAPI
- **Message Broker & State**: Redis
- **Containerization**: Docker & Docker Compose

## Quick Start

### 1. Start All Services

```bash
docker compose up --build
```

This starts:
- **Redis** (port 6379) - Message broker and state persistence
- **API** (port 8000) - FastAPI with orchestrator
- **Worker-1** and **Worker-2** - Task consumers

### 2. Submit a Workflow

```bash
curl -X POST http://localhost:8000/workflows \
  -H "Content-Type: application/json" \
  -d @sample_payload.json
```

Response:
```json
{
  "execution_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "Workflow submitted successfully. Call POST /workflows/trigger/{execution_id} to start."
}
```

### 3. Trigger Execution

```bash
curl -X POST http://localhost:8000/workflows/trigger/{execution_id}
```

Optional: pass params for the input node:
```bash
curl -X POST http://localhost:8000/workflows/trigger/{execution_id} \
  -H "Content-Type: application/json" \
  -d '{"key": "value"}'
```

### 4. Check Status

```bash
curl http://localhost:8000/workflows/{execution_id}
```

### 5. Get Results (when completed)

```bash
curl http://localhost:8000/workflows/{execution_id}/results
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/workflows` | Submit workflow JSON, returns `execution_id` |
| POST | `/workflows/trigger/{execution_id}` | Start execution (async) |
| GET | `/workflows/{execution_id}` | Get workflow status |
| GET | `/workflows/{execution_id}/results` | Get aggregated output (when completed) |
| GET | `/health` | Health check |

## Sample Payload

The `sample_payload.json` defines a "Parallel API Fetcher" workflow:

- **input** → entry point
- **get_user**, **get_posts**, **get_comments** → run in parallel (fan-out)
- **output** → waits for all three, aggregates results (fan-in)

## Running Tests

```bash
# Unit tests (no Redis required for validation/template tests)
pytest tests/test_validation.py tests/test_template_resolver.py -v

# All tests (requires Redis)
pytest tests/ -v

# Exclude integration tests
pytest tests/ -v -m "not integration"
```

## Local Development (without Docker)

1. Start Redis: `redis-server`
2. Install deps: `pip install -r requirements.txt`
3. Run API: `uvicorn src.api.main:app --reload --port 8000`
4. Run workers (separate terminals): `python -m src.workers.runner`

Set `APP_REDIS_HOST=localhost` if Redis is local.

## Architecture

See [DESIGN.md](DESIGN.md) for design decisions, readiness detection, fan-in handling, and trade-offs.
