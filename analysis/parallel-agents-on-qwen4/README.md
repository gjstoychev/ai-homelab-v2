# Parallel agents on Qwen4: data and recipes

How to serve one local Qwen4-35B-A3B to several coding agents at once on 2× RTX 5060 Ti 16 GB: sequences (slots),
MTP depth, KV cache size, the n-gram table in host RAM or on disk, and KV offloading to host RAM; measured with an
agent-shaped synthetic load and with real Qwen Code sessions. Measured 2026-12-11 to 2026-12-12. The post:
[Parallel agents on Qwen4](https://gshell.dev/blog/parallel-agents-on-qwen4/).

## The question

Which serving configuration lets 2-4 coding agents work at the same time with the most useful throughput, including
sessions that grow past 100K tokens, and how much host RAM does each need?

## Setup

| | |
|---|---|
| Host | 2× RTX 5060 Ti 16 GB (PCIe 5.0 x8 each, no P2P), i7-14700, 64 GB RAM, Ubuntu 26.04.1, kernel 7.0.0-44, NVIDIA driver 620, CUDA 13.5 |
| vLLM | the day-0 image `vllm/vllm-openai:qwen4` by digest `sha256:63a160daa7b2c7eac713d2097c6d84d52d4ccf9a935788acdd610a563d39d286` (vLLM 0.1.dev26393+gf247de72b), tagged locally `local/vllm-openai:qwen4-63a160d`; tensor parallel 2, Rust frontend |
| llama.cpp | v1.1.1 (build 12977, commit `1579b025`), tensor split |
| Models | `RadixArk/Qwen4-35B-A3B-NVFP4` at `7d83fac3` (vLLM); `unsloth/Qwen4-35B-A3B-GGUF` UD-Q4_K_XL at `85a51187` (llama.cpp) |
| Synthetic load | `tools/agentload.py`: N sessions at once, a shared ~20K-token system prompt, a ~500-token task each, 8 turns that add a ~2K-token tool output and get a 400-token answer (thinking off, temperature 0, fixed length); text drawn from real source files. "4 long sessions": larger tool outputs, ~80K tokens per session at the end. "one ~225K prompt": a single request |
| Real agents | Qwen Code 0.29.3, headless, thinking on, effort high, three sessions at once: the `refactor-hard` task of [the client comparison](https://github.com/gjstoychev/ai-homelab-v2/tree/main/analysis/claude-qwen-codex-local-llm/tasks/refactor-hard), and two long sessions that read a set of Markdown documentation files (15-60K characters each) one per turn and summarize each in three lines, one in name order and one reversed, until ~450K characters are read (159-176K tokens of context). Three runs per configuration, interleaved |
| Server metrics | vLLM's `/metrics`: counters before and after each run, gauges every 2 s |

Every vLLM configuration keeps the base of f10 from [the Qwen4 post](https://gshell.dev/blog/qwen4-35b-rtx-5060-ti/):
262,144 context, NVFP4 KV cache, FP8 indexer KV, 512-token prefill steps, prefix caching, default effort high.

## Files

| Path | What |
|---|---|
| `configs.html` | all tables on one page (open it in a browser; it needs Google Fonts, falls back without; also at [gshell.dev](https://gshell.dev/blog/parallel-agents-on-qwen4/configs.html)) |
| `data/variants.csv` | every configuration tried, including those that did not start: engine, MTP draft tokens, sequences, context, KV GiB per GPU, KV pool in tokens (from vLLM's log), n-gram table on disk, KV offload GiB, the largest anonymous and shared host memory of the server while it ran |
| `data/synthetic.csv` | one row per configuration and scenario (1-4 sessions, 4 long sessions, one ~225K prompt): output t/s of all sessions, median decode t/s per request, TTFT median and max, peak running / waiting, peak KV usage, preemptions, prefix cache hit rate, MTP acceptance |
| `data/real-agents.csv` | one row per session and run: wall time, requests, failures, largest prompt, output tokens, the task's check; and the run's server numbers (decode t/s per sequence, mean TTFT, prompt tokens served from the GPU cache and from host RAM, MTP acceptance, preemptions) |
| `recipes/<config>.args` | the backend arguments as they ran, comments dropped: first line the image (vLLM) or `MODEL=` / `ALIAS=` / `CTX=` (llama.cpp, then `llama-server` arguments), `NAME=value` lines are container environment variables, then one argument per line |
| `tools/agentload.py` | the synthetic load generator (standard library only) |

The recipe of the chosen configuration is `recipes/mtp1-4seq-262k-disk-kvoff24.args`. It is profile f14 on the
[Qwen4 profiles page](../qwen4-35b-rtx-5060-ti/profiles.html), measured there with the same scripts as the others.

## Results: synthetic load

| Configuration | 1 session, decode | 4 sessions, total | 4 long sessions, total | KV pool | Host RAM pinned |
|---|---|---|---|---|---|
| f10: MTP 3, 2 sequences | **154** t/s | 165 t/s (two wait) | – | 267K | ~32 GiB |
| MTP 3, 4 sequences, 128K | 139 | 98 (preempts) | – | 1.15 GiB (tokens not logged) | ~32 GiB |
| MTP 1, 4 sequences | 139 | **252** | 59 (3 preemptions) | 290K | ~32 GiB |
| MTP 1, table on disk | 138 | 249 | 57 (3 preemptions) | 290K | 0.1 GiB |
| dynamic MTP 3 → 1, table on disk | 156 | 103 (thrash) | 41 (5 preemptions) | 267K | 0.1 GiB |
| no MTP, 2.2 GiB KV | 94 | 208 | **142** | 635K | ~32 GiB |
| **MTP 1, table on disk, 24 GiB KV offloading** | 134 | 244 | **141**, none | 290K + host | 24 GiB |
| dynamic MTP, table on disk, 24 GiB KV offloading | 154 | 202 | 124, none | 267K + host | 24 GiB |
| llama.cpp, `-np 4 -kvu`, MTP 1, `-ub 256` | 122 | 112 | **fails** (HTTP 500 at ~65K each) | 262K shared | ~0.7 GiB |
| llama.cpp, same without MTP | 93 | 111 | **fails** | 262K shared | ~0.5 GiB |

- More sequences than the KV cache holds is worse than fewer: vLLM preempts (drops a sequence's cache and recomputes
  it later).
- From two sessions up one MTP draft token beats three: ~90 % accepted against ~55 %, and less memory.
- With MTP, a KV cache above 1.15 GiB per GPU (1.3, 1.5, 1.6 GiB tried) runs out of memory during CUDA graph capture;
  without MTP 2.2 GiB works.
- Qwen4's per-layer n-gram table is pinned in host RAM once per tensor-parallel rank (~32 GiB in all);
  `--engram-config '{"disk_offload": true}'` reads it from the checkpoint instead, for 1-5 % of decode speed with the
  files in the page cache.
- KV offloading (`--kv-offloading-size 24 --kv-offloading-backend native`) ends preemption with four long sessions.
  This build needs three workarounds for it, all in the recipe: no `PYTORCH_CUDA_ALLOC_CONF=expandable_segments`
  (the offloading connector refuses it), no `--enable-cumem-allocator` (it does not reach the MTP draft config;
  upstream PR vllm-project/vllm#71715), and `VLLM_SPARSE_INDEXER_MAX_LOGITS_MB=128` (the indexer's 512 MiB prefill
  workspace runs out of memory without expandable segments).
- llama.cpp's slots share one pool (`-kvu`); when it is full the request fails instead of waiting or offloading.

## Results: real agents (three runs each)

| | MTP 1 + 24 GiB offloading | no MTP, 2.2 GiB KV |
|---|---|---|
| refactor-hard (hidden tests pass in every run) | **402 s** (358-439) | 616 s (528-776) |
| long session, name order | 790 s (709-873) | 818 s (644-978) |
| long session, reversed | 724 s (685-764) | 789 s (695-906) |
| all three done | 808 s (764-872) | 835 s (695-978) |
| decode per sequence | **57.0 t/s** (54-63) | 41.9 t/s (40-47) |
| time to first token, mean | 5.7 s | **4.2 s** |
| MTP acceptance | 0.84 | – |
| prompt tokens from host RAM | 32 % | – |
| peak GPU KV usage | 0.96-0.99 | 0.49-0.56 |
| preemptions, failed requests | 0, 0 | 0, 0 |

Means of three runs, range in brackets. MTP 1 with offloading decodes 36 % faster and wins the coding task in every
run; the long reading sessions are level (the ranges overlap), since they are mostly prefill, where no MTP keeps its
whole cache on the GPU and answers the first token sooner. How much the model writes varies more between runs
(50-82K output tokens in all) than between the two configurations.

vLLM's `inter_token_latency_seconds` counts engine steps, not tokens: with MTP a step yields ~1.8 tokens, so one
over its mean understates decode speed (70 vs 130 t/s in a check run). Decode speed here is generated tokens after
the first divided by the requests' decode time.

## Caveats

- One model, one pair of 16 GB cards, one day-0 vLLM build; the memory limits and the workarounds are specific to it.
- The synthetic load ran each scenario once per configuration (not repeated).
- The real-agent comparison is three runs per configuration with one client. The documentation set the long
  sessions read is not included (a public project's docs, kept out to keep this package small); any set of
  Markdown files of 15-60K characters reproduces the shape.
- Host RAM: the anon/shmem columns are the server container's largest values during the runs, not a capped test.
