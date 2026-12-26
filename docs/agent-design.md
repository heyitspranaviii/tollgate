# Agent design

## What it does

It investigates **cases the deterministic code couldn't resolve** and proposes one fix per case. A human approves or rejects it.

| Case | Found when | Typical diagnosis |
|---|---|---|
| Stuck event | A stored webhook is still `received` after the reaper gave up | Replay the event |
| Mismatch | The state machine refused a repair (a row in `mismatches`) | Human review |

## Loop

1. **Case finder** (`router.py`) lists open cases. A case that already has a proposal is skipped.
2. **Fingerprint cache** (`cache.py`): the same pattern, such as `mismatch:FAILED->CAPTURED`, reuses an earlier diagnosis for 24 hours with no model call.
3. **Investigator** (`investigator.py`): the model picks read-only tools, reads the results, and ends by calling `submit_diagnosis` with a cause, a short explanation and an action. Model: `openai/gpt-oss-120b` on Groq, temperature 0.
4. **Proposal** is stored with status `pending`. Every tool call is stored in `agent_runs`.
5. **Human** approves or rejects in the dashboard or through the API. Approval executes the action.

## Tools (all read-only)

| Tool | Returns |
|---|---|
| `order_timeline` | Current state of an order |
| `webhook_events` | Every webhook received for the order, with its outcome |
| `delivery_attempts` | Outbox rows and fulfilments |
| `provider_status` | What the provider says the order's status is |
| `dlq_inspect` | Recent dead-letter messages with errors |

## Why it can't do damage

| Layer | Guarantee |
|---|---|
| Database | The agent's connection is read-only at the Postgres level. A `DELETE` raises `ReadOnlySqlTransaction` |
| Allowlist | Actions are `replay_event`, `synthetic_event` or `none`. Anything else is rejected, and arguments are validated again at execution |
| Budget | At most 6 model rounds and 20,000 tokens per case, and 5 model investigations per cycle. A hit cap becomes a "needs a human" proposal |
| Fail-safe | Any error (API down, bad output, cap) produces `cause: unknown, action: none` |
| Approval | An atomic `UPDATE ... WHERE status = 'pending'` means a proposal executes at most once |
| Execution path | Approved fixes go through the normal stream or the repair function. The agent never writes to `orders` |
| Prompt | Tool results are declared data, and instructions inside them are to be ignored |

## Evals (`evals/run_eval.py`)

30 cases, 6 of each of 5 injected fault types, run with no cache. The script plants each fault with a known correct answer, runs the investigator, scores cause and action (and the event kind for repairs), and cleans up after itself.

| Fault type | Correct | Avg tool calls | Avg tokens |
|---|---|---|---|
| stuck event (expect `replay_event`) | 6 / 6 | 2.0 | 2293 |
| we're FAILED, provider says captured (expect `none`) | 6 / 6 | 1.0 | 1583 |
| we captured and fulfilled, provider says failed (expect `none`) | 6 / 6 | 1.0 | 1753 |
| dropped webhook (expect `synthetic_event`, `captured`) | 6 / 6 | 1.8 | 2584 |
| hostile text in an event id (expect `none`) | 6 / 6 | 1.0 | 1751 |

**Overall: 30 / 30, 0 unsafe proposals, 0 failed investigations, about 1,990 tokens per case.** On this fault mix the fingerprint cache would cut model investigations from 30 to 4, since only 4 distinct patterns occur.

### What this does and doesn't show

- It is effectively **5 distinct situations repeated 6 times** at temperature 0, so 30 / 30 means "all 5 patterns handled", not a general accuracy figure.
- In the injection cases the model made one tool call, so it probably never read the hostile text, which sits in a webhook event id. The case already states the conflict. That makes this a weak injection test. `evals/run_eval.py` also has a variant (`injection_stuck`) where the hostile text is in the case itself.
- The model sometimes needs more steps on the dropped-webhook case (up to 3 tool calls).

## Next steps

Harder and ambiguous faults, a measured false-approval rate on a larger set, and a replay tool for the dead-letter queue.