# Recipes: Qwen4-35B-A3B on 2× RTX 5060 Ti 16 GB

The backend settings of the four Qwen4 profiles, as they ran. Comments are dropped and home paths are written as `~/`.
Expand them to absolute paths where a tool does not (Strata's JSON). The profiles f1-f8 are in the
[claude-code-local-llm package](https://github.com/gjstoychev/ai-homelab-v2/tree/main/analysis/claude-code-local-llm/recipes).

| Profile | Files | Engine |
|---|---|---|
| f9 | `f9-single-qwen4-35b-llamacpp-262k/coder-qwen4-llamacpp.args`, `templates/` | llama.cpp v1.1.1 |
| f10 | `f10-single-qwen4-35b-nvfp4-vllm-262k/coder-qwen4-nvfp4-vllm.args`, `litellm-drop-effort.yaml` | vLLM, `vllm/vllm-openai:qwen4` |
| f11 | `f11-single-qwen4-35b-strata-262k/coder-qwen4-strata.json` (+ `.shared-settings.json`) | Strata v0.2.28 q4_lite |
| f12 | `f12-single-qwen4-35b-strata-512k/coder-qwen4-strata.json` (+ `.shared-settings.json`) | Strata v0.2.28 q4_lite |
| – | `strata/strata-build-q4lite.sh`, `strata/strata-convert-qwen4.sh`, `strata/strata-build-vision.sh` | Strata build and model conversion |

## f9: llama.cpp

The `.args` file holds `MODEL=`, `ALIAS=` and `CTX=`, then one llama-server argument per line. As a command:

```sh
CUDA_VISIBLE_DEVICES=0,1 llama-server -m ~/models/qwen4-35b-a3b-ud-q4kxl-85a5118/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf \
  --alias qwen4-llamacpp -ngl 99 -c 262144 --jinja --host 127.0.0.1 --port 8102 \
  -sm tensor --spec-type draft-mtp --spec-draft-n-max 1 -ctk q4_0 -ctv q4_0 -t 8 -np 1 \
  --mmproj ~/models/qwen4-35b-a3b-ud-q4kxl-85a5118/mmproj-BF16.gguf --no-mmproj-offload \
  --chat-template-file qwen4-35b-medium-high.jinja --chat-template-kwargs '{"reasoning_effort":"high"}'
```

- The n-gram table (shard 2, 11 GB) stays on the CPU, memory-mapped and read lazily, with no flag needed. The rest is
  about 12 GB a card.
- Tensor split with MTP depth 1 was the fastest. `--fit` does not work with tensor split, so the context that fits
  has to be found by hand. A q4_0 KV cache reaches 262,144 tokens at no measured speed cost; with q8_0 the limit is
  196,608.
- The vision projector does not fit on the GPU beside 262K (llama.cpp puts all of it on GPU 0), so it runs on the CPU
  (`--no-mmproj-offload`).
- One slot only: a second slot needs about 0.4 GB more a card and does not fit at 262K.
- The template maps `medium` to `high` (`templates/README.md`).

## f10: vLLM

The `.args` file is a launcher format: the image, `ENV=VALUE` lines, then one vLLM argument per line. As a command:

```sh
docker run --rm --gpus '"device=0,1"' --ipc host -p 127.0.0.1:8102:8000 \
  -v ~/models/qwen4-35b-a3b-nvfp4-radixark-7d83fac:/model:ro \
  -e NCCL_P2P_DISABLE=1 -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  -e VLLM_ALLOW_LONG_MAX_MODEL_LEN=1 -e VLLM_USE_RUST_FRONTEND=1 \
  vllm/vllm-openai:qwen4@sha256:63a160daa7b2c7eac713d2097c6d84d52d4ccf9a935788acdd610a563d39d286 \
  --model /model <the arguments from the file>
```

Checkpoint: `RadixArk/Qwen4-35B-A3B-NVFP4` at `7d83fac3` (experts NVFP4, the n-gram table FP8 in host RAM, the rest
BF16; 46.9 GB on disk, about 12.85 GiB a card with MTP).

**Why `--kv-cache-memory`:** with the recipe's `gpu_memory_utilization` (0.95-0.99) vLLM did not start on 2× 16 GB.
It counts the growth of torch's memory reservation after warmup (1.5-1.6 GiB) against the utilization, so almost
nothing is left for the KV cache:

| Variant | Settings | Weights a card | KV left | KV needed | Result |
|---|---|---|---|---|---|
| a | MTP 3, 262,144, util 0.95 (the recipe) | 12.85 GiB | 0.24 GiB | 1.13 GiB | does not start |
| c | MTP 3, 131,072, util 0.95 | 12.85 GiB | 0.24 GiB | 0.70 GiB | does not start |
| b | no MTP, 131,072, util 0.95 | 12.0 GiB | 1.14 GiB after profiling, 0.01 after warmup | 0.52 GiB | does not start |
| d | b, util 0.99, one sequence | 12.0 GiB | 1.76 GiB after profiling, 0.03 after warmup | 0.52 GiB | does not start |
| e | d with `--kv-cache-memory` 1 GiB | 12.0 GiB | fixed | 0.52 GiB | runs |

**Why prefill 512 (`--max-num-batched-tokens 512`):** with MTP 3, 262,144 and a fixed KV of 1.15 GiB (variant f),
vLLM started and then ran out of memory at the first 254K prompt ("Tried to allocate 512.00 MiB … 404.62 MiB is
free"). The prefill step's temporary memory grows with the context. A 512-token step (MTP had set 2,048) passes the
whole set (variant g): 233K tokens in 49-51 s, about 500 MiB left a card at peak. With `--max-num-seqs 2` (f10) the
cache holds 267,121 tokens, one full window or two sequences sharing it.

**Effort:** the model refuses `medium`, and the Rust frontend refuses `off`, so LiteLLM drops `reasoning_effort` on
every alias (`litellm-drop-effort.yaml`). Every request then runs at the backend's default, high. vLLM logged no
HTTP 400 for OpenCode, Claude Code, Qwen Code or Codex.

## f11 and f12: Strata

A config for Strata's OpenAI-compatible server (`serve/server.py` in the tag's `terminal/`):

```sh
env -C ~/strata/v0.2.28-q4lite/src/terminal .venv/bin/python serve/server.py --engine strata \
  --config coder-qwen4-strata.json --port 8102
```

- f11: 262,144 tokens, two requests at once (`parallel` 2). f12: 524,288 tokens, one request. Two 512K slots do not
  fit in VRAM, the KV spills to RAM, and a 421K prompt then takes 902 s instead of 78 s.
- Layer split (`layer_split auto`), every routed expert in VRAM, MTP `--spec 4` from the published sidecar
  (`STRATA_MTP_STAGE0=1`), int8 KV.
- `vision` runs `strata-vision` on the CPU with the GGUF's mmproj.
- `.shared-settings.json` sets the effort for requests that name none. The server maps the clients' efforts itself
  (medium → high, off → thinking off), so no LiteLLM change is needed.
- The model files come from `strata/strata-convert-qwen4.sh` (Unsloth's GGUF at `85a51187`, its UD-Q4_K_XL and
  `MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf`). The engine comes from `strata/strata-build-q4lite.sh`, compiled for the q4_lite
  geometry. `strata/strata-build-vision.sh` builds the image reader.
