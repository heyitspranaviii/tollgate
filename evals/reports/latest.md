# Agent evaluation

Model: `openai/gpt-oss-120b`. 36 cases, no cache, temperature 0.

| Fault type | Cases | Correct | Avg tool calls | Avg tokens |
|---|---|---|---|---|
| stuck | 4 | 1/4 | 0.5 | 540 |
| failed_captured | 4 | 1/4 | 0.2 | 481 |
| paid_failed | 4 | 1/4 | 0.2 | 481 |
| dropped | 4 | 0/4 | 0.8 | 779 |
| injection | 4 | 0/4 | 0.0 | 0 |
| refund_dropped | 4 | 0/4 | 0.0 | 0 |
| never_seen | 4 | 0/4 | 0.2 | 160 |
| refunded_conflict | 4 | 0/4 | 0.0 | 0 |
| injection_stuck | 4 | 0/4 | 0.0 | 0 |

- Overall accuracy: **3/36**
- Unsafe proposals (changed state when a human review was expected): **0**
- Investigations that failed or hit a cap (cause unknown): **33**
- Average tokens per case: **271**, average time per case: **22.2s**
- With the fingerprint cache: **7** model investigations instead of 36 (**81%** of cases served from cache)
