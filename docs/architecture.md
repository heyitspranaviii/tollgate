# Architecture

## Request lifecycle

```mermaid
sequenceDiagram
  participant P as Provider
  participant A as Receiver
  participant R as Redis
  participant PG as Postgres
  participant W as Worker
  participant X as Relay

  P->>A: POST /webhooks/{provider}
  A->>A: verify signature on the raw body
  A->>R: SET seen:key NX (fast path)
  A->>PG: INSERT webhook_events ON CONFLICT DO NOTHING (truth)
  A->>R: XADD webhooks
  A-->>P: 200
  W->>R: XREADGROUP
  W->>R: per-order lock
  W->>PG: BEGIN, SELECT order FOR UPDATE
  W->>W: decide(state, event) -> apply, ignore or quarantine
  W->>PG: update state + insert outbox row, COMMIT
  W->>R: XACK
  X->>PG: poll outbox (FOR UPDATE SKIP LOCKED)
  X->>PG: INSERT fulfilments ON CONFLICT DO NOTHING
  X->>PG: mark outbox row done
```

## Zone 1: Ingestion (`app/api`, `app/providers`, `app/ingestion`)

- One adapter per provider with the same two functions, `verify()` and `to_normalized()`. Everything after the adapter sees one event shape.
- The signature is checked on the **raw bytes** before parsing. Razorpay signs the body (hex HMAC-SHA256). Cashfree signs timestamp plus body (base64 HMAC-SHA256).
- **Dedup is two layers.** Redis `SET NX` is the fast path. The Postgres primary key `(provider, event_id)` is the truth, so a Redis flush can't cause double processing.
- Duplicates get a 200, so the provider stops retrying. Unknown event types are acknowledged and ignored.

## Zone 2: Processing (`app/workers`, `app/fulfilment`)

- Workers share a Redis **consumer group**, so throughput scales with the number of workers.
- A per-order Redis lock (owner token, released by a Lua script) keeps workers from queuing on one order. `SELECT ... FOR UPDATE` is the backstop if a lock expires.
- The state change and the **outbox row** are written in one Postgres transaction. A message is acknowledged only after that commit.
- **Retries:** a failure leaves the message pending and increments a counter. After 5 tries it moves to the dead-letter stream `webhooks:dlq`.
- **Crash recovery:** every 10 seconds a worker runs `XAUTOCLAIM` for messages idle more than 30 seconds, so a killed worker loses nothing.
- **Exactly-once effects:** the relay reads the outbox and calls fulfilment, which inserts into `fulfilments` with the idempotency key `fulfil:{order_id}`. The relay can crash and retry, and the effect still happens once.

## Zone 3: Reconciliation (`app/reconciliation`)

A scheduler runs every 10 seconds:

1. **Reaper:** republishes events stuck in `received` for over 30 seconds, up to 3 tries each (counted in the table, so exhausted events don't crowd out newer ones). This closes the gap where the receiver crashes between the database insert and the enqueue.
2. **Provider check:** compares the provider's status for each order older than a 15-second grace period with ours. A difference becomes a synthetic event applied **under the same lock and state machine** as a real webhook.
3. If the state machine refuses the repair (an illegal transition), it goes to the `mismatches` table for the agent and a human.

## Zone 4: Agent

See [agent-design.md](agent-design.md).

## State machine (`app/domain/state_machine.py`)

| From | Allowed events |
|---|---|
| CREATED | authorized, captured, failed |
| AUTHORIZED | captured, failed |
| CAPTURED | refunded |
| FAILED, REFUNDED | none (terminal) |

For any other event the machine returns:

- **ignore** if the target state equals the current state or is earlier (a late `authorized` after `captured`, or a replay)
- **quarantine** otherwise (an illegal move such as `captured` after `FAILED`) or for an unknown event kind

**Why not timestamps?** Provider clocks, network delays and retries make arrival time unreliable. Deciding from the current state and the event kind gives the same final state for any ordering of the same events, which a Hypothesis property test checks.

## Data stores

| Store | Holds | If lost |
|---|---|---|
| Postgres | orders, events, outbox, fulfilments, mismatches, proposals, agent audit log | Source of truth |
| Redis | the stream, dedup fast path, locks, retry counters, agent cache | Rebuilt from Postgres, and the reaper republishes unprocessed events |