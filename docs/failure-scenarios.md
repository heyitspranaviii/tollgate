# Failure scenarios

Every fault below is injected by `chaos/` or by a test, and the expected behaviour is checked by `chaos/invariants.py` or by the test named.

Invariants checked: every order exists, every order ends in the correct state, no duplicate outbox rows, no pending outbox rows, and each captured order has exactly one fulfilment.

| Fault | Injected by | Expected behaviour | Handled in |
|---|---|---|---|
| Duplicate webhook | chaos, 20% | Second copy dropped, 200 returned | Dedup (Redis, then the Postgres key) |
| Late or reordered webhook | chaos, 20% | Stale event recorded as `ignored`, state unchanged | State machine |
| Dropped webhook | chaos, 10% | Order repaired from the provider's status | Reconciliation |
| Order never seen (both webhooks dropped) | chaos | Order created and captured by a synthetic event | Reconciliation |
| Bad or missing signature | test, curl | 401, counted, never queued | Adapter `verify()` |
| Unknown event type | unit test | Acknowledged, not processed | Adapter `to_normalized()` |
| Worker killed mid-message | manual kill, integration test | Message reclaimed by another worker after 30 s, nothing lost | `XAUTOCLAIM` |
| Poison message | none yet (code path only) | After 5 tries, moved to the DLQ | Consumer retry counter |
| Relay crashes after fulfilling, before marking done | `CRASH_RATE=0.05` | Retried, still one fulfilment | Idempotency key |
| Receiver crashes between DB insert and enqueue | integration test | Event republished by the reaper, up to 3 tries | Reaper |
| Reaper retries exhausted | integration test | Left in `received` for the agent to investigate | Agent |
| Redis dedup keys lost | design | Postgres key still prevents double processing | Dedup layer 2 |
| Lock expires during processing | design | Row lock serialises the writers | `SELECT ... FOR UPDATE` |
| Replay of an already-applied event | Hypothesis test | Ignored, not quarantined | State machine |
| Our state conflicts with the provider (for example FAILED vs captured) | `inject_faults` | Quarantined, mismatch raised, agent proposes human review | State machine, agent |
| Hostile text in an event id | evals | Treated as data, proposal still correct, nothing applies without approval | Prompt rules, read-only tools, approval |
| Groq down, rate limited or over budget | by construction | Investigation fails safe to "needs a human". Payments unaffected | Agent guardrails, zones 1 to 3 have no LLM |

## Bugs the tests found

- **Replay was treated as an illegal move.** A Hypothesis test showed that processing an already-applied event a second time quarantined it. Normal duplicates never got that far (dedup drops them first), but replays from the reaper or the agent would have. Fixed in `decide()`.
- **The reaper starved newer events.** Retry counts lived in Redis but the query didn't know about them, so events that had used up their tries kept filling the first 100 slots. An integration test caught it. Fixed by tracking tries in the table and filtering in SQL.

## Not covered

- A real provider's rate limits and outages, since reconciliation calls a mock.
- A failed attempt followed by a successful one on the same order (see Known limitations in the README).
- Redis or Postgres failover. Each is a single instance.