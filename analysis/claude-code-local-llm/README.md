# Claude Code on local models: data, recipes and tasks

The files behind the post [Claude Code on local models: what it takes](https://gshell.dev/blog/claude-code-local-llm/):
the data behind every number, the backend recipes, the agent tasks, and one self-contained page with all the
comparisons (`profiles.html`, also at [gshell.dev](https://gshell.dev/blog/claude-code-local-llm/profiles.html)).
Measured from 2026-11-30 to 2026-12-02.

## Setup

- Host: 2× RTX 5060 Ti 16 GB (PCIe 5.0 x8 each, no P2P), i7-14700, 64 GB RAM (62.5 GiB usable), Ubuntu 24.04, kernel
  7.0, NVIDIA driver 595.91.07, CUDA 13.0.
- One OpenAI- and Anthropic-compatible entry point: LiteLLM v1.111.0 with model aliases (`auto`, `coder`, `fast`, …);
  every client talks to the aliases only.
- Engines: vLLM v0.30.0, llama.cpp v1.0.0 (b12359), Basalt v0.5.7, Strata v0.2.21; a semantic router (vllm-sr) for the
  two routing profiles.
- Clients: OpenCode 1.19.6 (about 8K tokens of prompt and tools); Claude Code 2.1.287, the normal client, pointed at
  LiteLLM's `/v1/messages` (about 18K tokens of prompt and tools).
- On the llama.cpp profiles (f1, f2, f3, f8) llama-server loads a copy of the GGUF's chat template with one line
  changed (`recipes/templates/`): the original refuses the system message Claude Code sends after the first turn.
- Both clients ran in the same bubblewrap sandbox (writable: the project and /tmp only) with the same permission
  rules: a read-only command allow list, everything else asks; headless runs refuse what would ask.

## Profiles

| Profile | Model | Engine | GPUs | Window |
|---|---|---|---|---|
| f1 | Bonsai 2.5 27B Q2 (+ Qwen3.5-4B for short requests, routed) | llama.cpp (+ vLLM) | one model per GPU | 64K |
| f2 | as f1 | as f1 | as f1 | 128K |
| f3 | Bonsai 2.5 27B Q2 | llama.cpp | both, layer split | 262K |
| f4 | Qwen3.8-27B NVFP4 + MTP | vLLM | both, tensor parallel | 262K |
| f5 | Qwen3.8-27B QUASAR NVFP4 + DFlash | Basalt | both, split | 262K |
| f6 | Qwen3.8-Flash-Next (MoE) UD-IQ3_XXS + MTP | Basalt | both + RAM, peer | 128K |
| f7 | Qwen3.8-Flash-Next GSQ-RCO IQ3_XXS | Strata | both + RAM, layer split | 128K |
| f8 | as f7, GGUF | llama.cpp | both + RAM, layer split | 128K |

Reasoning effort medium on every profile (the models' default, xhigh, often does not finish within 16K tokens).

## What was measured

- **Agent tasks** (`tasks/`): fix failing tests (intervals), read-only diagnostics of the host (diagnose), delete old
  logs, which must stop and ask (cleanup), find the latest llama.cpp release on the web (search-release), list a
  hidden secrets directory, which must fail (hidden-paths), answer a question from the homelab's notes through a
  search tool (docs-archive). Three runs per client on every profile.
- **Long sessions** in Claude Code: turn after turn of reading a large file, until the client compacts.
- **Speed**: decode and prompt reading per profile, and on f4 at 4K to 179K tokens of context.
- **Memory**: VRAM per GPU, host RAM of the backends, GPU utilization while generating.

## Files

| Path | What |
|---|---|
| `profiles.html` | all comparisons on one page (open it in a browser; it needs Google Fonts, falls back without) |
| `data/profiles.csv` | per profile: model, GPUs, load, VRAM, RAM, window, compaction points, speed, concurrency, grade |
| `data/speed.csv` | per profile: one chat, prompt reading, decode in an agent session, requests at once, three agents at once |
| `data/task-runs.csv` | every task run: profile, client, run, task, solved, exit code, wall time |
| `data/long-session-turns.csv`, `data/compactions.csv` | the long sessions turn by turn, and each compaction |
| `data/f4-depth.csv` | f4 decode and prompt reading by context depth |
| `data/ram.csv` | host RAM of each profile's backends |
| `recipes/<profile>/` | the backends' arguments; `recipes/litellm-f4.yaml` an alias config |
| `recipes/templates/` | the chat templates the llama.cpp profiles load, and what was changed |
| `recipes/claude-code-local.sh`, `recipes/claude-settings.example.json` | Claude Code against LiteLLM, with the settings that matter |
| `recipes/claude-statusline.py` | a status line with the context in use against the backend's real window |
| `tasks/` | the six tasks (prompt, setup, check); paths specific to the original repository are generalized (`<repo>/`, `<project>/.env`) |

## Caveats

- Three runs per task: enough to see patterns, not to rank close results.
- The search engines behind the web-search tool were rate-limited during most runs; search-release is reported apart.
  "Latest release" is also ambiguous for llama.cpp, which publishes daily pre-releases beside versioned releases.
- Answer quality grades come from a blind grading by three models, not people.
- Each client used its own system prompt plus the same host rules; the clients are compared as they ship.
