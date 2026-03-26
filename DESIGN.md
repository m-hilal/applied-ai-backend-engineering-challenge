# Design Document: Event-Driven Workflow Orchestration Engine

## Overview

The system orchestrates DAG-based workflows using an event-driven architecture. The API accepts workflow definitions, validates them, and triggers asynchronous execution. Workers consume tasks from a Redis queue and update state upon completion. The orchestrator (running in the API process) polls for completion and dispatches the next ready nodes.

## Key Design Decisions

### 1. Orchestrator Location

**Decision**: The orchestrator runs inside the API process as a background thread when `trigger` is called.

**Rationale**: Keeps the deployment simple—no separate orchestrator service. The orchestrator is stateless; all state lives in Redis. A single API instance can manage many workflows. For high scale, we could extract the orchestrator into a dedicated service.

### 2. Readiness Detection

**Decision**: A node is *ready* when:
- Its state is `PENDING`
- All its dependencies have state `COMPLETED`

**Implementation**: Each poll cycle, the orchestrator fetches `node_states` and `outputs` from Redis. It computes `ready = {n : n is PENDING and all deps of n are COMPLETED}`. Only ready nodes are dispatched. We use `mark_task_dispatched` (Redis HSETNX) to ensure each node is dispatched exactly once, even under races.

### 3. Fan-In Handling (D waits for B and C)

**Decision**: Node D has `dependencies: ["b", "c"]`. D is ready only when both B and C are `COMPLETED`.

**Race condition (Scenario C)**: If B and C complete at the same millisecond, two workers might write to Redis nearly simultaneously. The orchestrator’s next poll will see both as COMPLETED. D will be in `ready` exactly once. We dispatch D once; `mark_task_dispatched` prevents a second dispatch if the loop runs again before D is marked RUNNING.

### 4. Message Broker: Redis vs Kafka

**Decision**: Redis (list as queue) for tasks.

**Rationale**: Simpler setup, sufficient for the assignment. Redis provides:
- Task queue via `RPUSH`/`BLPOP`
- State storage (workflow definition, node states, outputs)
- `HSETNX` for idempotent dispatch tracking

Kafka would be preferable for very high throughput, durability, and replay, but adds operational complexity.

### 5. Polling vs Pub/Sub

**Decision**: Orchestrator polls Redis every 200ms for state changes.

**Rationale**: Straightforward and reliable. Workers update Redis on completion; the next poll sees the change. In production, Redis Pub/Sub could notify the orchestrator on completion to reduce latency and polling load.

### 6. Idempotency

**Decision**: Workers check `node_state == COMPLETED` before executing. If already completed, they skip (treat as duplicate message).

**Rationale**: Handles duplicate task messages (e.g., retries, double-push) without re-executing. No distributed lock needed for this use case.

### 7. Template Resolution

**Decision**: `{{ node_id.key }}` and `{{ node_id.nested.key }}` resolved recursively in config/inputs before dispatching.

**Rationale**: Supports dynamic data passing between nodes. Resolution runs in the orchestrator using `parent_outputs` from completed dependencies.

### 8. Worker Handlers

| Handler | Mock Behavior |
|---------|---------------|
| `input` | Returns trigger params or empty object |
| `call_external_service` | Sleep 1–2s, return dummy JSON |
| `llm_service` | Accept prompt, return mock string |
| `output` | Aggregate `parent_outputs` |

All handlers are mocked; no real external calls.

## Data Flow

1. **Submit**: Client POSTs workflow → validate DAG → store in Redis → return `execution_id`
2. **Trigger**: Client POSTs trigger → orchestrator thread starts → init states → poll loop
3. **Dispatch**: For each ready node → resolve templates → push `TaskMessage` to Redis queue
4. **Worker**: Pop task → execute handler → write output and set `COMPLETED` in Redis
5. **Next**: Orchestrator’s next poll sees completion → dispatches downstream nodes
6. **Done**: When all nodes `COMPLETED` → set workflow status `COMPLETED`

## Trade-offs

| Aspect | Choice | Trade-off |
|--------|--------|-----------|
| State store | Redis | Fast, simple; not durable across Redis loss |
| Orchestrator | In-process thread | Simple; single point of failure for orchestration |
| Task queue | Redis list | Easy; no consumer groups or partitioning |
| Completion | Polling | Predictable; higher latency than pub/sub |

## Scenarios Covered

- **Scenario A (Linear)**: A → B → C. C receives data from B via `parent_outputs`.
- **Scenario B (Fan-Out/Fan-In)**: A → B,C in parallel; D waits for both and aggregates.
- **Scenario C (Race)**: B and C finish together; D is dispatched exactly once via `mark_task_dispatched`.
