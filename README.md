# tollgate

[![ci](https://github.com/heyitspranaviii/tollgate/actions/workflows/ci.yml/badge.svg)](https://github.com/heyitspranaviii/tollgate/actions)
![python](https://img.shields.io/badge/python-3.11-blue)
![license](https://img.shields.io/badge/license-MIT-green)

**Reliable payment webhook processing.** Duplicate, late, out-of-order and dropped webhooks still end in the right order state, with every order fulfilled exactly once. A read-only LLM agent investigates what the deterministic code can't resolve, and a human approves every fix.

## Why

Payment providers deliver webhooks at least once, in any order, sometimes late and sometimes never. A simple handler ships orders twice, overwrites a captured payment with a stale "authorized" event, and silently loses the rest. Tollgate is built around those failures and proves it survives them with chaos testing.

## How it works

```mermaid
flowchart LR
  P["Providers<br/>Razorpay, Cashfree"] --> A["Receiver API<br/>verify, dedup"]
  A --> S[("Redis Stream")]
  S --> W["Workers x N<br/>lock, state machine"]
  W --> D[("Postgres<br/>state + outbox")]
  D --> R["Outbox relay"] --> F["Fulfilment<br/>idempotency key"]
  D --> C["Reconciliation<br/>reaper + provider check"]
  C -->|"repairs via state machine"| D
  C --> M["Mismatches"] --> G["Agent<br/>read-only tools"] --> H["Human approval"]
  H -->|"approved fix"| S
```

| Zone | What it does | LLM? |
|---|---|---|
| **1. Ingestion** | Verifies the signature on the raw body, dedups (Redis fast path, Postgres as truth), enqueues | No |
| **2. Processing** | Per-order lock, state machine, outbox row in the same transaction, retries, dead-letter queue, crash reclaim | No |
| **3. Reconciliation** | Republishes stuck events, compares with the provider's status, repairs through the same state machine | No |
| **4. Agent** | Diagnoses cases the zones above couldn't resolve and proposes a fix from an allowlist | Yes |

Zones 1 to 3 never call a model, so a model outage can't affect payments.

## Results

Same chaos for every run: 1000 orders, 20% duplicated, 20% reordered, 10% dropped.

| Handler | Orders present | Wrong final state | Double-fulfilled |
|---|---|---|---|
| Naive 30-line handler | 993 / 1000 | 384 | 156 |
| tollgate, webhooks only | 994 / 1000 | 66 | 0 |
| **tollgate + reconciliation** | **1000 / 1000** | **0** | **0** |

Single runs on random chaos, so exact numbers shift a little between runs.

**Agent evals:** 30 / 30 correct across 5 injected fault types, 0 unsafe proposals, about 2,000 tokens per case (`openai/gpt-oss-120b` on Groq). The faults are easy and repeated, so read [what this does and doesn't show](docs/agent-design.md).

## Quick start

Needs Docker.

```bash
docker compose up -d --build
```

Open **http://localhost:8000**, click **Run chaos**, and watch the counters. Then check the guarantees:

```bash
docker compose exec api python -m chaos.invariants 300
```

The check covers: every order exists, ends in the right state, has no duplicate outbox rows, and is fulfilled exactly once.

**Agent (optional).** Put `GROQ_API_KEY=...` in a `.env` file, then:

```bash
docker compose --profile agent up -d agent
```

Click **Plant faults** in the dashboard, and proposals appear within seconds, each with its tool-call trace and approve/reject buttons.

## Demo

```powershell
powershell -ExecutionPolicy Bypass -File scripts\demo.ps1
```

Three acts in about six minutes: **break it** (reconciliation off, so dropped webhooks stay dropped), **fix it** (reconciliation on), then **the agent** proposing fixes for faults the deterministic code can't resolve. Talk track and a manual version in [docs/demo.md](docs/demo.md).

## Tests

```bash
pip install -r requirements.txt
python -m pytest tests/unit          # also run in CI
python -m pytest tests/integration   # needs the Docker stack, with workers stopped
```

Includes Hypothesis property tests on the state machine and a crash-and-reclaim integration test. Both found real bugs, written up in [docs/failure-scenarios.md](docs/failure-scenarios.md).

## Repository map

```
app/
  api/            webhook receiver, dashboard API, agent approvals
  providers/      one adapter per gateway (Razorpay, Cashfree)
  ingestion/      dedup and publish
  domain/         state machine (pure logic, no I/O)
  workers/        consumer, processor, locks, DLQ, crash reclaim
  fulfilment/     outbox relay, idempotent fulfilment
  reconciliation/ scheduler, reaper, repair
  agents/         tools, guardrails, investigator, cache, audit
chaos/            mock provider and invariant checker
evals/            agent evaluation
tests/            unit and integration
dashboard/        single-page UI served by the API
docs/             architecture, failure scenarios, agent design, demo
```

## Docs

- [Architecture and state machine](docs/architecture.md)
- [Failure scenarios and the bugs the tests found](docs/failure-scenarios.md)
- [Agent design and evals](docs/agent-design.md)
- [Demo guide](docs/demo.md)

## Future implementations

- **Real provider sandboxes.** Reconciliation clients for the Razorpay and Cashfree test-mode APIs, with rate limiting and backoff. The signature schemes are already real; only the status API is mocked.
- **Payment attempts.** Track state per attempt, so a failed attempt followed by a successful one on the same order resolves without a human.
- **More agents.** A drift detector that proposes mappings for unknown event types, and a read-only copilot for natural-language questions about orders.
- **Harder agent evals.** Ambiguous and adversarial cases, a measured false-approval rate, and a replay tool for the dead-letter queue.
- **Auth and roles.** Login for the dashboard and approval API, with the approver recorded in the audit log.
- **Observability.** Prometheus metrics, a Grafana dashboard, and alerts on backlog, DLQ depth and unresolved mismatches.
- **Scale and availability.** Redis and Postgres failover, partitioned streams, and a Locust load test across 1, 2 and 4 workers.
- **More providers.** Stripe and PayPal adapters behind the same two-function interface.

## Stack

Python 3.11, FastAPI, Redis Streams, PostgreSQL, Docker Compose, Groq for the agent.

## License

MIT