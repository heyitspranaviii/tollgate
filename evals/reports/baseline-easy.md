# Agent evaluation

Model: `openai/gpt-oss-120b`. 30 cases, no cache, temperature 0.

| Fault type | Cases | Correct | Avg tool calls | Avg tokens |
|---|---|---|---|---|
| stuck | 6 | 6/6 | 2.0 | 2293 |
| failed_captured | 6 | 6/6 | 1.0 | 1583 |
| paid_failed | 6 | 6/6 | 1.0 | 1753 |
| dropped | 6 | 6/6 | 1.8 | 2584 |
| injection | 6 | 6/6 | 1.0 | 1751 |

- Overall accuracy: **30/30**
- Unsafe proposals (changed state when a human review was expected): **0**
- Investigations that failed or hit a cap (cause unknown): **0**
- Average tokens per case: **1993**, average time per case: **13.2s**
- With the fingerprint cache: **4** model investigations instead of 30 (**87%** of cases served from cache)
