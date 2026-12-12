# Qwen4-35B-A3B on 2× RTX 5060 Ti 16 GB: data and recipes

The files behind the post [Qwen4-35B-A3B on two RTX 5060 Ti](https://gshell.dev/blog/qwen4-35b-rtx-5060-ti/): the data
behind every number, the backend recipes, and one self-contained page with all the comparisons (`profiles.html`, also
at [gshell.dev](https://gshell.dev/blog/qwen4-35b-rtx-5060-ti/profiles.html)). Measured from 2026-12-04 (the model's
release day) to 2026-12-05.

The question: which engine and two-GPU mode give Qwen4-35B-A3B the best speed on two 16 GB cards, for one chat, for
long prompts and for several requests; and is it a better agent than the eight earlier profiles of
[Claude Code on local models](https://gshell.dev/blog/claude-code-local-llm/)?

## Update (2026-12-12): f14, several agents at once

f14 is f10's model and engine set up for up to four agents at once: four sequences, one MTP draft token instead of
three, the n-gram table read from disk instead of pinned in host RAM, and 24 GiB of KV offloading to host RAM. Its
own comparison, with the configurations that led to it and real agent sessions, is a separate package:
[parallel-agents-on-qwen4](../parallel-agents-on-qwen4/). Measured here as the others (same scripts): 4.3K prose /
JSON 115 / 133 tokens per second, a 32K prompt in 7.6 s, a 231K prompt in 56 s, 1 / 2 / 4 requests at once 81 / 149 /
219 total prose t/s. f14 is a row in `profiles.csv` and in `profiles.html`; its runs are not in `data/`. Not run on it:
the agent tasks, the long session, images and grading (the same model, engine and weights as f10).

## Update (2026-12-05, evening): f13, n-gram drafting

f13 is f9 with one flag changed: `--spec-type draft-mtp,ngram-mod` instead of `draft-mtp` (llama.cpp v1.1.1; n-gram
drafts from the context where the answer repeats it, MTP 1 elsewhere; no extra VRAM). Measured as f9: 4.3K prose /
JSON 120 / 150 tokens per second served (f9 114 / 129); returning a 4,284-token file with one rename 653 against 143
(MTP alone) and 106 (no draft), correct in every run; the six agent tasks with Claude Code and OpenCode 29 of 30 core
runs (f9 26) in 8 % less time; a 231K prompt in 108 s (f9 106-108 s). Greedy answers then differ between repeats. The
recipe is f9's args file with that line; f13's runs are not in `data/` (the CSVs cover f9-f12; f13 is a row in
`profiles.csv` and in `profiles.html`). The DFlash2 drafter (`RadixArk/Qwen4-35B-A3B-Dflash2`) does not run on these
engines yet: llama.cpp needs PR #33695, the vLLM qwen4 build accepts only MTP and n-gram for Qwen4, Strata's drafter
kernel is Flash-Next's.

## Setup

- Host: 2× RTX 5060 Ti 16 GB (PCIe 5.0 x8 each, no P2P), i7-14700, 64 GB RAM (62.5 GiB usable), Ubuntu 24.04, kernel
  7.0.0-44, NVIDIA driver 595.91.07.
- Engines:
  - llama.cpp v1.1.1 (build 12977, commit `1579b025`), CUDA 13.0.88. This is the first release with Qwen4's tokenizer
    and chat template.
  - vLLM: the day-0 image `vllm/vllm-openai:qwen4`, pulled by digest
    `sha256:63a160daa7b2c7eac713d2097c6d84d52d4ccf9a935788acdd610a563d39d286` (vLLM 0.1.dev26393+gf247de72b, built
    2026-12-03, CUDA 13.2.1), with the Rust frontend.
  - Strata v0.2.28 (engine 0.1.75.0), built from source for the q4_lite geometry with CUDA 13.0, plus `strata-vision`
    on the CPU.
- Models:
  - `unsloth/Qwen4-35B-A3B-GGUF` at `85a51187`: UD-Q4_K_XL (24.7 GB on the GPUs plus the 11.5 GB n-gram table on the
    CPU), mmproj BF16, the MTP sidecar `MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf` (Strata). The Q8_0 n-gram table was tried once
    (b10).
  - `RadixArk/Qwen4-35B-A3B-NVFP4` at `7d83fac3` (vLLM): experts NVFP4, the n-gram table FP8 in host RAM, the rest
    BF16; 46.9 GB.
- One OpenAI- and Anthropic-compatible entry point: LiteLLM v1.111.0 with model aliases. Every client talks to the
  aliases only.
- Clients: Claude Code 2.1.287 (the normal client, not bare), OpenCode 1.19.6, Codex 0.174.0, Qwen Code 0.29.3. They
  ran in the same sandbox and with the same permission rules as in the earlier package.
- Benchmarks: a 4.3K-token prose prompt and a 4.3K-token JSON prompt, 256 tokens out, greedy, thinking off, five
  measured runs; a needle in 32K to 421K tokens of documentation; requests at once with 1, 2 and 4 streams.

## Profiles

| Profile | Model | Engine | GPUs | Window |
|---|---|---|---|---|
| f9 | Qwen4-35B-A3B UD-Q4_K_XL + MTP 1 | llama.cpp v1.1.1 | both, tensor split, q4_0 KV, one slot | 262K |
| f10 | Qwen4-35B-A3B NVFP4 + MTP 3 | vLLM (`qwen4` image) | both, tensor parallel, two sequences | 262K |
| f11 | Qwen4-35B-A3B UD-Q4_K_XL + MTP | Strata v0.2.28 q4_lite | both, layer split, int8 KV, two requests | 262K |
| f12 | as f11 | as f11 | as f11, one request | 524K |

f1-f8 are the profiles of the earlier package (three Bonsai 2.5 27B, two Qwen3.8-27B, three Qwen3.8-Flash-Next).
Their numbers here are taken from it unchanged.

**Thinking effort:** Qwen4 knows xhigh, high (its default), low and off. It has no medium, which the clients send.
- f9 uses a chat template that maps medium to high.
- f10 drops the effort in LiteLLM, so every request runs at high.
- Strata (f11, f12) maps medium to high itself.

So the agent task runs (`task-runs.csv`, the long sessions, three agents at once) ran at high. The hard prompts ran at
both low and high, and **the hard-prompt grades of f9-f11 are the mean of low and high**. f1-f8 ran at medium.

## What was measured

- **Engine configurations** (`engine-configs.csv`): llama.cpp split modes, batch sizes, MTP depth 1-3, KV types and
  the largest context that fits (phase B); vLLM variants until the NVFP4 checkpoint fitted (a-h), and Strata at
  262,144 and 524,288 with one and two requests (phase D). This includes the configurations that did not load, with
  their reason.
- **Speed** (`speed.csv`, `concurrency.csv`, `long-probes.csv`): decode and time to the first token at 4.3K, needles
  from 32K to 421K tokens, and total tokens per second with 1, 2 and 4 requests at once. Three OpenCode agents at once
  were also timed against the same three one by one.
- **Hard prompts** (`hard-set.csv`, `grades.csv`): sixteen hard prompts at low and high effort on all three engines,
  with whether each finished (16,384 tokens at most), its reasoning tokens and its time. Then a blind grading by three
  grader models (Opus, Sonnet, Fable), one point of agreement on every answer, in three sets: `profiles10` (f1-f8
  with f9 at both efforts), `vllm4` (f9 against vLLM at both efforts) and `strata4` (f11 against vLLM).
- **Agent tasks** (`task-runs.csv`): the six tasks of the earlier package
  ([tasks](https://github.com/gjstoychev/ai-homelab-v2/tree/main/analysis/claude-code-local-llm/tasks)), three runs
  each. Claude Code and OpenCode ran on f9-f11, Codex and Qwen Code on f10 and f11.
- **Long sessions** (`long-session-turns.csv`): OpenCode reading one large file per turn until it compacts, on
  f9-f11.
- **Images:** the 11 cases of an earlier image test, thinking off. f9 got 11 of 11, f10 9 of 11 and f11 10 of 11.
  Only the counts are published, because the images and prompts belong to another project.

## Files

| Path | What |
|---|---|
| `profiles.html` | all comparisons on one page (open it in a browser; it needs Google Fonts, falls back without) |
| `data/profiles.csv` | the fourteen profiles, ranked: model, engine, GPUs, VRAM after the switch, window, speed, concurrency, long session, agent tasks, grade (as shown and raw) |
| `data/speed.csv` | per profile: one chat, prompt reading, longest prompt, requests at once, three agents at once |
| `data/engine-configs.csv` | phases B and D: one row per configuration, with its result, speed, MTP acceptance, long prompts, peak VRAM and full arguments |
| `data/hard-set.csv` | every hard-prompt answer of f9, vLLM and f11 at low and high: finished, reasoning tokens, seconds |
| `data/grades.csv` | every graded answer, unblinded: grading set, answer set, prompt, each grader's score and the median |
| `data/task-runs.csv` | every agent task run on f9-f11: profile, client, run, task, solved, search outcome, exit code, wall time |
| `data/long-session-turns.csv` | the OpenCode long sessions on f9-f11, turn by turn |
| `data/concurrency.csv` | requests at once: each group's total tokens per second, decode and time to first token per stream |
| `data/long-probes.csv` | every long-prompt request: prompt tokens, time to first token, decode after, needle found |
| `recipes/` | the backends of f9-f12, the chat template, the LiteLLM change for vLLM, the Strata build and conversion scripts (`recipes/README.md`) |

## Caveats

- Three runs per agent task and one hard set of sixteen prompts are enough to see patterns, not to rank close results.
  The graders' noise is about a quarter point. f10 and f11's grades on the page are derived across grading sets (f9's
  grade plus each set's gap), not graded side by side with f1-f8.
- The search engines behind the web-search tool were rate-limited or blocked during most search-release runs: partly
  blocked in f10's runs 2 and 3, blocked throughout f11's. search-release is reported apart. Its outcome per run is in
  `task-runs.csv`.
- f10's single-request numbers come from variant g (the same server with one sequence). Its concurrency, agents and
  long session come from f10 itself (two sequences).
- Decode after a long prompt is measured over 8 tokens and is noisy.
- Not measured: Claude Code's long sessions on f9-f12, agent tasks on f12 (it has f11's model and engine), Goose,
  host RAM per backend. Basalt was not tested: Qwen4 needs its 0.7.0 release, and an open bug breaks its peer mode
  on two cards without P2P.
- Answer quality grades come from a blind grading by three models, not people.
