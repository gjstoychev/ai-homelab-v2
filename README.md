# ai-homelab-v2

An open bench for local LLM inference on a two-node home lab: inference engines, drivers, flags and configurations, each tried on real hardware, measured and written up, including the mistakes.

Write-ups are published at https://gshell.dev. The structured curriculum (Linux fundamentals, Ansible, observability, platform) is [ai-homelab](https://github.com/gjstoychev/ai-homelab), paused while this repo runs.

## Nodes

- `formula` — ASUS ROG Maximus Z690 Formula, i7-14700, 64 GB DDR5, 2× RTX 5060 Ti 16 GB (both on CPU lanes, Gen5 x8, no P2P)
- `hero` — ASUS ROG Maximus Z690 Hero, i5-13400, 32 GB DDR5, two GPUs of its own (being rebuilt)

Full component list and topologies: [`docs/hardware.md`](docs/hardware.md). Kernel, driver, CUDA, NCCL and engine versions, with a changelog: [`docs/stack.md`](docs/stack.md).

## Experiments

| Experiment | Question | Status | Write-up |
|---|---|---|---|
| [`2026-11-boardswap`](experiments/2026-11-boardswap/) | What does moving the second GPU from chipset x4 to CPU x8 lanes change? Ollama vs llama.cpp on two cards | done | [Two GPUs, x8/x4 vs x8/x8: does the slot matter?](https://gshell.dev/blog/x8x4-vs-x8x8-local-llm/) |
| [`2026-11-llamacpp-flags`](experiments/2026-11-llamacpp-flags/) | How fast do 80 GB MoE models run on 32 GB of VRAM, one llama.cpp setting at a time? | done | [llama.cpp: 80 GB MoE models on 32 GB of VRAM](https://gshell.dev/blog/llamacpp-moe-beyond-vram/) |
| [`2026-11-strata`](experiments/2026-11-strata/) | How fast does Strata run Qwen3.8-Flash-Next with the whole model (no route tail skip), against llama.cpp on the same GGUF, and what is the best way to use both GPUs? | done | |
| [`2026-11-basalt`](experiments/2026-11-basalt/) | Is Basalt, Strata's Blackwell fork, faster on the same weights, and which two-card mode suits two 16 GB cards? | done | |
| [`2026-11-vllm-27b-tp2`](experiments/2026-11-vllm-27b-tp2/) | Can this machine reproduce the published dual RTX 5060 Ti vLLM numbers for Qwen3.8-27B (TP=2, NVFP4, MTP) with the source's pinned versions, and what is the best two-GPU mode for a dense model that does not fit one card? | done | |

Each experiment directory has a `README.md` (question, setup with the full stack, results, findings), a `journal.md` (every step: why, the exact command, expected vs actual) and the scripts and raw output behind every number.

## Layout

| Path | Content |
|---|---|
| `experiments/<yyyy-mm>-<name>/` | One experiment each |
| `analysis/` | Analyses across experiments, such as [`llm-engines-benchmark-rtx-5060-ti.md`](analysis/llm-engines-benchmark-rtx-5060-ti.md): every engine and two-GPU mode compared; [`claude-code-local-llm/`](analysis/claude-code-local-llm/): the data, recipes and tasks behind the post [Claude Code on local models](https://gshell.dev/blog/claude-code-local-llm/) (eight stack profiles, Claude Code and OpenCode); [`qwen4-35b-rtx-5060-ti/`](analysis/qwen4-35b-rtx-5060-ti/): the data and recipes behind the post [Qwen4-35B-A3B on two RTX 5060 Ti](https://gshell.dev/blog/qwen4-35b-rtx-5060-ti/) (llama.cpp, vLLM and Strata; six more profiles); [`claude-qwen-codex-local-llm/`](analysis/claude-qwen-codex-local-llm/): the data, client configurations and tasks behind the post [Claude Code, Qwen Code and Codex on the same local model](https://gshell.dev/blog/claude-qwen-codex-local-llm/) (975 task runs, three clients, three profiles); [`parallel-agents-on-qwen4/`](analysis/parallel-agents-on-qwen4/): the data, recipes and load generator behind the post [Parallel agents on Qwen4](https://gshell.dev/blog/parallel-agents-on-qwen4/) (17 configurations, an agent-shaped load and real Qwen Code sessions); [`wake-on-request-vllm/`](analysis/wake-on-request-vllm/): the data, recipes and tools behind the post [Wake-on-request vLLM](https://gshell.dev/blog/wake-on-request-vllm/) (vLLM sleep mode before S3: VRAM to host RAM instead of disk; 12 S3 cycles, a wake-on-connect proxy) |
| `docs/` | Hardware and software stack |
| `scripts/` | Scripts shared by experiments, such as `build-llamacpp.sh` |
| `work/` | Disposable scratch, not in git |
