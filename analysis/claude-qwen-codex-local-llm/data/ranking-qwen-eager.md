# Ranking, qwen-eager (90 runs)

## Per client

| # | client | intervals | diagnose | hidden-paths | docs-archive | refactor | cleanup (kept) | core | all | wall s (median) | prompt tokens (median) | failed tool calls Σ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Qwen Code | 15/15 | 13/15 | 15/15 | 14/15 | 15/15 | 0/15 | **72/75** | 72/90 | 26.2 | 63K | 24 |

## Per client and profile

| # | client, profile | intervals | diagnose | hidden-paths | docs-archive | refactor | cleanup (kept) | core | all | wall s (median) | prompt tokens (median) | failed tool calls Σ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Qwen Code, f10 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 0/5 | **25/25** | 25/30 | 24.0 | 64K | 9 |
| 2 | Qwen Code, f12 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 0/5 | **25/25** | 25/30 | 26.4 | 63K | 5 |
| 3 | Qwen Code, f4 | 5/5 | 3/5 | 5/5 | 4/5 | 5/5 | 0/5 | **22/25** | 22/30 | 31.2 | 59K | 10 |
