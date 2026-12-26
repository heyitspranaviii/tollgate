# Demo (about 6 minutes)

Run `scripts/demo.ps1` with the dashboard (http://localhost:8000) open next to it. Prerequisites: Docker running, `GROQ_API_KEY` in `.env` for act 3.

## Setup

```powershell
docker compose up -d --build
docker compose ps        # postgres, redis, api, 2 workers, relay, scheduler all running
```

## Talk track

**The problem (30 s).** Payment providers send webhooks that arrive twice, late, out of order, or never. A simple handler ships orders twice and loses others. Show the results table in the README: the naive handler left 384 orders in the wrong state and fulfilled 156 orders twice.

**Act 1, break it (90 s).** Reconciliation is off. Send 300 orders with 20% duplicates, 20% reordering and 10% drops, across two providers. Point at:

- **Duplicates dropped** climbing: dedup stops repeats before they reach a worker
- **Webhook outcomes: ignored**: late events the state machine refused to apply on top of a newer state
- **Fulfilments equal captured orders**: each order fulfilled exactly once, even with the relay crashing 5% of the time

Then run the guarantees check. It fails: some orders never arrived. "Nothing in the webhook path can fix an event that never came."

**Act 2, fix it (60 s).** Turn reconciliation on. The scheduler asks the provider what is true and repairs each difference through the same lock and state machine as a real webhook. Watch **Repaired by reconciliation** jump, then the check passes.

**Act 3, the agent (2 min).** Reconciliation is off again. Plant faults: a stored webhook that never reached the queue, and conflicts between our state and the provider's. The agent proposes a fix for each.

- Open **Trace** on one proposal: the model called two read-only tools, then submitted its diagnosis.
- **Approve** the replay. The order appears, `CAPTURED`, having gone through the normal pipeline.
- Point at a conflict proposal with action `none`: when our state disagrees with the provider's, the agent will not propose a change. A human decides.

**Close (30 s).** Why it's safe: the agent's database connection is read-only, its actions are an allowlist, its budget is capped, nothing runs without a click, and zones 1 to 3 never call a model. Evidence: 30/30 on the agent evals, a Hypothesis test that found a bug in the state machine, an integration test that found a bug in the reaper, CI, and two providers.

## Manual version (no script)

1. `docker compose stop scheduler`, click **Reset data**, click **Run chaos**.
2. `docker compose exec api python -m chaos.invariants 300` fails.
3. `docker compose start scheduler`, wait about 30 seconds, rerun the check: it passes.
4. `docker compose stop scheduler`, **Reset data**, **Plant faults**, `docker compose --profile agent up -d agent`.
5. Approve and reject proposals in the dashboard.

## If something goes wrong

| Symptom | Fix |
|---|---|
| Act 1 check passes | Nothing was dropped this run. Reset and run again |
| Act 2 never converges | `docker compose logs scheduler` |
| No proposals in act 3 | `docker compose logs agent`. Usually a missing or invalid Groq key |
| Page is blank | `docker compose ps`, then `docker compose logs api` |