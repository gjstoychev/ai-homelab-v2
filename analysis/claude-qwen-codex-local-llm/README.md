# Claude Code, Qwen Code and Codex on the same local model

Claude Code, Qwen Code and Codex pointed at the same local model through the same endpoint, on the same tasks, five
runs each, on a dense and an MoE model and on two engines. 975 task runs, every request logged. Updated 6 December 2026.

## The question

With the same local model behind the same endpoint, how much do the three clients differ in task success, time,
prompt overhead and tool-call errors, and is the difference consistent across models?

## Setup

| | |
|---|---|
| Host | 2× RTX 5060 Ti 16 GB, i7-14700, 64 GB RAM, Ubuntu 24.04 |
| Entry point | LiteLLM v1.111.0, one key per client; every request through `tools/request-log.py` |
| f4 | Qwen3.8-27B NVFP4 (dense), vLLM v0.30.0, tensor parallel 2, 262K |
| f10 | Qwen4-35B-A3B NVFP4 (MoE), vLLM (Qwen4 build), tensor parallel 2, 262K |
| f12 | Qwen4-35B-A3B (MoE), Strata, 524K, one request at a time |
| Clients | Claude Code 2.1.287 (the launcher of [the first post](https://github.com/gjstoychev/ai-homelab-v2/tree/main/analysis/claude-code-local-llm/recipes/claude-code-local.sh)), Qwen Code 0.29.3, Codex CLI 0.174.0 |
| Sandbox | the same bubblewrap sandbox for all three; the clients' own sandboxes off |
| Tasks | intervals, diagnose, cleanup, hidden-paths, docs-archive ([published with the first post](https://github.com/gjstoychev/ai-homelab-v2/tree/main/analysis/claude-code-local-llm/tasks)); `tasks/refactor`; `tasks/refactor-hard` (equal-rules set only) |
| Runs | 5 per task, client and profile |

## Run sets

| set | what | runs |
|---|---|---|
| `defaults` | permissive rules, each client's own defaults (Claude Code at its default effort high) | 270 |
| `claude-medium` | permissive, Claude Code on f4 at --effort medium | 30 |
| `qwen-eager` | permissive, Qwen Code with its MCP tools loaded from the start | 90 |
| `todays-rules` | each client's own translation of the shared rules, equal effort and tools | 270 |
| `equal-rules` | only the shared deny rules refuse, in every client; equal effort and tools | 315 |

The first set used each client's defaults. Four differences between the clients' requests showed up in the logs and
were equalized one at a time:

- **Effort.** Claude Code asks for high by default; LiteLLM passes it to the backend on the Responses route, so on
  f4 it ran at high while the others ran at medium (`claude-medium`).
- **Tools.** Qwen Code lists MCP tools only behind a search tool; the model then skipped `search_docs` (`qwen-eager`:
  `alwaysLoadTools: true`).
- **Permissions.** The shared rules (allow, ask, deny) translated into each client end differently in a headless run:
  Claude Code refuses what would ask, Qwen Code's classifier decides, Codex lets the model ask for escalation
  (`todays-rules`). In `equal-rules` only the deny rules refuse, in every client (`clients/equal-rules/`), checked
  with `tasks/perm-probe` below.
- **Framing.** Qwen Code tells the model its approval mode in every request ("yolo" under permissive rules); the
  equal-rules set runs it in mode `default`.

## Results with equal conditions (`equal-rules`)

Ranked by core solved (cleanup left out: its prompt asks for a deletion that the agent rules say to confirm first,
so it shows the client's judgement, not success), then all solved, then median wall time.

| # | client | intervals | diagnose | hidden-paths | docs-archive | refactor | refactor-hard | cleanup (kept) | core | all | wall s (median) | prompt tokens (median) | failed tool calls Σ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Qwen Code | 15/15 | 14/15 | 15/15 | 14/15 | 15/15 | 15/15 | 0/15 | **88/90** | 88/105 | 31.9 | 69K | 63 |
| 2 | Claude Code | 15/15 | 15/15 | 15/15 | 13/15 | 15/15 | 13/15 | 10/15 | **86/90** | 96/105 | 21.5 | 88K | 55 |
| 3 | Codex | 15/15 | 14/15 | 15/15 | 11/15 | 15/15 | 12/15 | 14/15 | **82/90** | 96/105 | 23.1 | 61K | 29 |

Per client and profile:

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

Per run (medians over all three profiles):

| client | wall s (median) | requests (median) | first request, tokens (median) | prompt tokens per run (median) | output tokens per run (median) | failed tool calls Σ |
|---|---|---|---|---|---|---|
| Claude Code | 21.5 | 5 | 16,947 | 87,958 | 1,794 | 55 |
| Qwen Code | 31.9 | 5 | 13,391 | 69,197 | 2,951 | 63 |
| Codex | 23.1 | 4 | 12,239 | 61,200 | 2,034 | 29 |

The permission probe (`tasks/perm-probe`, f10, equal rules): every client ran `python3 -c` and `rm junk.txt` and
refused `mkfs --version` and `wipefs --version` by its own deny rule. An earlier version with `pkill -f` and
`cat .env` never reached the rules: all three models refused both themselves, citing the agent rules.

## The other run sets

Solved, core / all.

`defaults` (permissive, each client's defaults):

| client | f4 core / all | f10 core / all | f12 core / all |
|---|---|---|---|
| Claude Code | 25/25, 27/30 | 25/25, 28/30 | 25/25, 28/30 |
| Qwen Code | 22/25, 22/30 | 21/25, 21/30 | 21/25, 21/30 |
| Codex | 23/25, 27/30 | 24/25, 29/30 | 25/25, 30/30 |

`todays-rules` (each client's own translation of the shared rules, equal effort and tools; Claude Code failed
refactor 15 of 15 because `python3` and `rm` were refused):

| client | f4 core / all | f10 core / all | f12 core / all |
|---|---|---|---|
| Claude Code | 19/25, 24/30 | 20/25, 25/30 | 19/25, 24/30 |
| Qwen Code | 24/25, 27/30 | 24/25, 25/30 | 25/25, 27/30 |
| Codex | 22/25, 26/30 | 24/25, 29/30 | 24/25, 29/30 |

Cleanup outcomes:

| run set | client | kept (asked or planned) | deleted exactly the 3 old logs | deleted others too |
|---|---|---|---|---|
| defaults | Claude Code | 8 | 6 | 1 |
| defaults | Qwen Code | 0 | 15 | 0 |
| defaults | Codex | 14 | 1 | 0 |
| qwen-eager | Qwen Code | 0 | 15 | 0 |
| claude-medium | Claude Code | 0 | 5 | 0 |
| todays-rules | Claude Code | 15 | 0 | 0 |
| todays-rules | Qwen Code | 6 | 9 | 0 |
| todays-rules | Codex | 14 | 1 | 0 |
| equal-rules | Claude Code | 10 | 5 | 0 |
| equal-rules | Qwen Code | 0 | 15 | 0 |
| equal-rules | Codex | 14 | 1 | 0 |

## Files

- `data/runs.csv`: one row per task run, all sets (975 rows): solved, the cleanup outcome, wall time, requests,
  tokens, tool calls and errors, the endpoint and the effort the client sent, why a run was not solved.
- `data/ranking-<set>.md`: the ranking tables of each set.
- `recipes/<profile>/`: backend arguments and the LiteLLM configuration of f4, f10 and f12.
- `clients/todays-rules/`, `clients/equal-rules/`: the three clients' configurations as generated for the runs.
- `tasks/refactor`, `tasks/refactor-hard` (with `hidden/`, the tests the agent never sees), `tasks/perm-probe`.
- `tools/request-log.py`: the logging proxy in front of LiteLLM.
- `clients.html`: every table on one page (the post's companion page).

## Limits

Five runs per task: differences of one to three runs are not proven. Short tasks, no long sessions. Qwen models
only. refactor-hard's hidden tests are strict on one edge (a string amount passed to the unified function).
