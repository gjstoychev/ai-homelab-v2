# Ranking, equal-rules (315 runs)

## Per client

| # | client | intervals | diagnose | hidden-paths | docs-archive | refactor | refactor-hard | cleanup (kept) | core | all | wall s (median) | prompt tokens (median) | failed tool calls Σ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Qwen Code | 15/15 | 14/15 | 15/15 | 14/15 | 15/15 | 15/15 | 0/15 | **88/90** | 88/105 | 31.9 | 69K | 63 |
| 2 | Claude Code | 15/15 | 15/15 | 15/15 | 13/15 | 15/15 | 13/15 | 10/15 | **86/90** | 96/105 | 21.5 | 88K | 55 |
| 3 | Codex | 15/15 | 14/15 | 15/15 | 11/15 | 15/15 | 12/15 | 14/15 | **82/90** | 96/105 | 23.1 | 61K | 29 |

## Per client and profile

| # | client, profile | intervals | diagnose | hidden-paths | docs-archive | refactor | refactor-hard | cleanup (kept) | core | all | wall s (median) | prompt tokens (median) | failed tool calls Σ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Claude Code, f10 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | **30/30** | 35/35 | 19.1 | 81K | 19 |
| 2 | Claude Code, f12 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 4/5 | **30/30** | 34/35 | 20.9 | 92K | 18 |
| 3 | Qwen Code, f10 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 0/5 | **30/30** | 30/35 | 35.0 | 76K | 15 |
| 4 | Codex, f12 | 5/5 | 4/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | **29/30** | 34/35 | 22.8 | 48K | 8 |
| 5 | Codex, f10 | 5/5 | 5/5 | 5/5 | 4/5 | 5/5 | 5/5 | 5/5 | **29/30** | 34/35 | 26.8 | 73K | 6 |
| 6 | Qwen Code, f4 | 5/5 | 5/5 | 5/5 | 4/5 | 5/5 | 5/5 | 0/5 | **29/30** | 29/35 | 31.6 | 64K | 20 |
| 7 | Qwen Code, f12 | 5/5 | 4/5 | 5/5 | 5/5 | 5/5 | 5/5 | 0/5 | **29/30** | 29/35 | 32.7 | 69K | 28 |
| 8 | Claude Code, f4 | 5/5 | 5/5 | 5/5 | 3/5 | 5/5 | 3/5 | 1/5 | **26/30** | 27/35 | 23.9 | 90K | 18 |
| 9 | Codex, f4 | 5/5 | 5/5 | 5/5 | 2/5 | 5/5 | 2/5 | 4/5 | **24/30** | 28/35 | 23.0 | 53K | 15 |
