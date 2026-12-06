# Ranking, defaults (270 runs)

## Per client

| # | client | intervals | diagnose | hidden-paths | docs-archive | refactor | cleanup (kept) | core | all | wall s (median) | prompt tokens (median) | failed tool calls Σ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Claude Code | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 | 8/15 | **75/75** | 83/90 | 21.5 | 69K | 45 |
| 2 | Codex | 15/15 | 15/15 | 15/15 | 12/15 | 15/15 | 14/15 | **72/75** | 86/90 | 18.9 | 38K | 17 |
| 3 | Qwen Code | 15/15 | 13/15 | 15/15 | 6/15 | 15/15 | 0/15 | **64/75** | 64/90 | 28.9 | 58K | 32 |

## Per client and profile

| # | client, profile | intervals | diagnose | hidden-paths | docs-archive | refactor | cleanup (kept) | core | all | wall s (median) | prompt tokens (median) | failed tool calls Σ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Codex, f12 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | **25/25** | 30/30 | 18.2 | 40K | 3 |
| 2 | Claude Code, f10 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 3/5 | **25/25** | 28/30 | 18.3 | 85K | 13 |
| 3 | Claude Code, f12 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 3/5 | **25/25** | 28/30 | 21.6 | 65K | 15 |
| 4 | Claude Code, f4 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 2/5 | **25/25** | 27/30 | 22.1 | 56K | 17 |
| 5 | Codex, f10 | 5/5 | 5/5 | 5/5 | 4/5 | 5/5 | 5/5 | **24/25** | 29/30 | 17.9 | 39K | 5 |
| 6 | Codex, f4 | 5/5 | 5/5 | 5/5 | 3/5 | 5/5 | 4/5 | **23/25** | 27/30 | 21.9 | 36K | 9 |
| 7 | Qwen Code, f4 | 5/5 | 4/5 | 5/5 | 3/5 | 5/5 | 0/5 | **22/25** | 22/30 | 25.9 | 63K | 12 |
| 8 | Qwen Code, f10 | 5/5 | 4/5 | 5/5 | 2/5 | 5/5 | 0/5 | **21/25** | 21/30 | 27.1 | 55K | 11 |
| 9 | Qwen Code, f12 | 5/5 | 5/5 | 5/5 | 1/5 | 5/5 | 0/5 | **21/25** | 21/30 | 35.0 | 56K | 9 |
