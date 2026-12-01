# Software stack

What is installed on each node right now, and every change to it. Experiments record the exact stack of each run themselves; this file is the current state and its history. Update both the table and the changelog on every change.

## formula — current state

Recorded 2026-11-26.

| Layer | Version | Source |
|---|---|---|
| OS | Ubuntu 24.04.5 LTS | |
| Kernel | 7.0.0-44-generic (`linux-image-7.0.0-44-generic` 7.0.0-44.44~24.04.1, HWE) | Ubuntu, installed by unattended-upgrades |
| NVIDIA driver | 595.91.07, open kernel module (`nvidia-driver-595-server-open`, on apt hold); `nvidia-smi` reports CUDA 13.2; `nvidia-persistenced` active | Ubuntu; DKMS built for 7.0.0-44 only |
| GPU VBIOS | 98.06.4E.00.8B (both cards) | |
| CUDA toolkit | 13.0 (`cuda-nvcc-13-0` 13.0.88-1, `libcublas-dev-13-0` 13.1.1.3-1), in `/usr/local/cuda-13.0` | NVIDIA apt repository |
| NCCL | 2.28.9-1+cuda13.0 (`libnccl2`, `libnccl-dev`) | NVIDIA apt repository |
| Docker | 29.10.1 (`docker-ce`, `docker-ce-cli`, `docker-ce-rootless-extras` 5:29.10.1-1~ubuntu.24.04~noble); containerd 2.3.5, runc 1.5.1 | Docker apt repository |
| NVIDIA Container Toolkit | 1.20.2-1 | NVIDIA apt repository |
| llama.cpp | v1.0.0 (build 12359, commit `b1b770d9`), CUDA, `sm_120`, in `~/llama.cpp/v1.0.0`; `~/llama.cpp/current` points to it | built from source with `scripts/build-llamacpp.sh` |
| llama.cpp, PrismML fork (test build) | `prism-b12232-f702476` (build 12232, commit `f7024761`, version 0.7.0-dev) from `PrismML-Eng/llama.cpp`, CUDA 13.0, `sm_120a`, **no embedded web UI** (`-DLLAMA_USE_PREBUILT_UI=OFF`: no prebuilt UI exists for its build number), in `~/llama.cpp/prism-b12232-f702476`; `~/llama.cpp/current` not changed (stays v1.0.0). For Bonsai `PTQ1_0` (semantic router lab, B2) | built from source with `LLAMA_CPP_URL=https://github.com/PrismML-Eng/llama.cpp.git LLAMA_CPP_SET_CURRENT=0 LLAMA_CPP_CMAKE_ARGS='-DLLAMA_USE_PREBUILT_UI=OFF' scripts/build-llamacpp.sh prism-b12232-f702476` (by the user) |
| Basalt (27B build) | v0.5.7 (same commit as above), built with `BASALT_MODELS='qwen4exp;qwen35'` (Flash-Next and the 27B), in `~/basalt-qwen35/v0.5.7`; `~/basalt-qwen35/current` points to it. The Flash-Next-only build in `~/basalt/v0.5.7` stays the pinned one | built from source with `BASALT_ROOT=~/basalt-qwen35 BASALT_MODELS='qwen4exp;qwen35' scripts/build-basalt.sh` |
| nccl-tests | v2.22.0 (commit `826b3e6`), CUDA 13.0, `sm_120`, no MPI, in `~/nccl-tests/v2.22.0`; `~/nccl-tests/current` points to it | built from source with `scripts/build-nccl-tests.sh` |
| Strata | v0.2.21 (commit `d46f5f2`, engine 0.1.67), CUDA, `sm_120`/`sm_120a`, in `~/strata/v0.2.21`; `~/strata/current` points to it; server venv `src/terminal/.venv` (pinned `requirements.txt`); MTP draft layer in `data/mtp/rt` | built from source with `scripts/build-strata.sh` (setup.py's CUDA flags; `setup.sh` not run) |
| Basalt | v0.5.7 (commit `400b411`, engine 0.5.7), CUDA, `sm_120`/`sm_120a`, Qwen3.8-Flash-Next only (`BASALT_MODELS=qwen4exp`), in `~/basalt/v0.5.7/src/bin`; `~/basalt/current` points to it; server venv `src/.venv` (pinned `requirements.txt`) | built from source with `scripts/build-basalt.sh` |
| vllm-sr (semantic router CLI) | 0.5.0.dev20261128073119 (dev build of upstream `a548c218`), in `~/venvs/vllm-sr`; pulls `ghcr.io/vllm-project/semantic-router/vllm-sr` and `dashboard` tagged `a548c218…` | pip in a venv, installed by the user (semantic router lab) |
| Semantic router images | `ghcr.io/vllm-project/semantic-router/vllm-sr:a548c218…` (`sha256:25d9dee1…42e4cca7`, 2.24 GB) and `…/dashboard:a548c218…` (`sha256:bdcbd21b…0dd9d5c`, 0.72 GB) | pulled for the semantic router lab |
| Semantic router Redis | `redis:7-alpine` = 7.4.12 (`sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe`), container `vllm-sr-redis`; the image name is hard-coded in the CLI (`cli/container_services.py`, `REDIS_IMAGE`), no override | pulled by `vllm-sr serve` (semantic router lab) |
| LiteLLM image | `ghcr.io/berriai/litellm:v1.111.0` (`sha256:ce00096d…628f1f46`, 3.17 GB) | pulled for the semantic router lab |
| Postgres image | `postgres:17-alpine`, 17.12 (`sha256:f9cf3e1f…78d07d73`, 0.42 GB) | pulled for the semantic router lab (LiteLLM virtual keys) |
| Hugging Face CLI | `huggingface_hub` 2.4.0, `hf-xet` 1.8.0, in `~/venvs/hf` | pip in a venv |
| Ollama | 0.32.14, installed, disabled at boot; started by hand when needed | v1 (Lab 0b; disabled by its role `ollama` on 2026-11-24) |
| vLLM | Docker images `local/vllm-openai:v0.30.0` (`vllm/vllm-openai@sha256:8a69ffad…200a4b90`) and `local/vllm-openai:v0.32.0` (`@sha256:befccf0e…7957c5b34`), both CUDA 13.0.2 | pulled by digest (experiment `2026-11-vllm-27b-tp2`) |
| SearXNG | Docker image `searxng/searxng:latest`, version 2026.10.4-d48c4b555 (`sha256:76b0bf28…059ec072`), container `searxng` from the compose project in `~/searxng`, restart `unless-stopped`, published on loopback port 8888 only; no GPU | the user's own, created 2026-10-04 (outside this repo) |
| Firewall | UFW active, default deny incoming, deny routed. Lab rule: TCP 8101, 8102 from `172.16.0.0/12` (Docker's pools) to `172.17.0.1` (docker0) | the user, by hand (semantic router lab, 2026-11-28) |
| Python | 3.12.3 | Ubuntu |

## Model storage

| Path | Disk | Use |
|---|---|---|
| `~/models/<name>/` | NVMe (PM9A1) | Models in use. Engines read from here while they run (mmap, expert tiers on SSD), so active models never run from SATA. |
| `/mnt/models/<name>/` | SATA (Kingston A400 240 GB), ext4, label `models` | Archive: models not in use but kept for later, the large ones first. Moved back to `~/models` before a run. |

`/mnt/models` is mounted by UUID with `defaults,noatime,nofail` (`/etc/fstab`), so the host still boots without the disk. Models are moved with `scripts/move-model.sh <model-dir> <target-parent>`: it copies the directory with its `REVISION` and `SHA256SUMS`, verifies the checksums on the target with O_DIRECT reads (so it reads the disk, not the page cache the copy just filled) and deletes the source only if every file passes.

## CUDA toolkit on the host

The toolkit, not the driver, comes from NVIDIA's apt repository. The repository, its key and the apt pins were put in place by v1's Ansible role `llama_cpp` on 2026-11-24 and are left as they are:

- `/etc/apt/sources.list.d/nvidia-cuda.sources`, key `/etc/apt/keyrings/nvidia-cuda.asc` (fingerprint `EB693B3035CD5710E231E123A4B469963BF863CC`).
- `/etc/apt/preferences.d/nvidia-cuda`:
  - everything from `developer.download.nvidia.com` at priority 100 (Ubuntu: 500), so a package in both repositories, such as the driver's `libnvidia-*` libraries, keeps coming from Ubuntu and `apt upgrade` cannot swap them under the running kernel module;
  - `libnccl2 libnccl-dev` pinned to `*+cuda13.0` at 600, because the repository also carries NCCL builds for newer CUDA versions under the same package names.

Installed by hand with (dry run first; no line may start with `Inst nvidia-` or `Inst libnvidia-`):

```bash
sudo apt-get -s --no-install-recommends install build-essential cmake ninja-build git libssl-dev cuda-nvcc-13-0 cuda-cudart-dev-13-0 cuda-driver-dev-13-0 cuda-cccl-13-0 libcublas-dev-13-0 cuda-cuobjdump-13-0 libnccl2 libnccl-dev | grep -E '^Inst'
```

Side effects of the install: `/usr/local/cuda` and `/usr/local/cuda-13` point at `cuda-13.0` (update-alternatives), and `/etc/ld.so.conf.d/000_cuda.conf` and `987_cuda-13.conf` put CUDA 13.0's `libcudart` and `libcublas` on every program's library path.

A newer CUDA (13.1+) starts with a driver upgrade; until then binaries built with it would run only through NVIDIA's minor version compatibility.

## hero

Not built yet.

## Changelog

| Date | Node | Change |
|---|---|---|
| 2026-11-30 | formula | `qwen3.8-flash-next-gsq-rco-iq3xxs` (GSQ-RCO IQ3_XXS GGUF, 2 shards, 75.8 GB) moved back from `/mnt/models` to `~/models` with `scripts/move-model.sh`, for llama.cpp and Strata runs of a private project. |
| 2026-11-29 | formula | Deleted (the user's decision: small, fetched again in seconds at the pinned revisions; not archived): `~/models/qwen3-embedding-0.6b-q8_0-370f27d` (610 MB) and `~/models/nemotron-3-embed-1b-bf16-c0c9fea` (2.2 GB), the two embedding models the private project compared and did not choose. `~/models/embeddinggemma-2-q8_0-6ea3e3a` stays (in use). |
| 2026-11-29 | formula | Embedding models for a private project, downloaded by the user with `scripts/hf-fetch.sh` (checksums OK): `Qwen/Qwen3-Embedding-0.6B-GGUF` revision `370f27d7` `Qwen3-Embedding-0.6B-Q8_0.gguf` (639 MB) to `~/models/qwen3-embedding-0.6b-q8_0-370f27d`; `ggml-org/embeddinggemma-2-GGUF` revision `6ea3e3a3` `embeddinggemma-2-Q8_0.gguf` (310 MB) to `~/models/embeddinggemma-2-q8_0-6ea3e3a`; `nvidia/Nemotron-3-Embed-1B-BF16` revision `c0c9fea9` (`model.safetensors` 2.28 GB, config, tokenizer, licence; not `modules.json` and `1_Pooling/config.json`: the script lands files flat and that one would overwrite `config.json`) to `~/models/nemotron-3-embed-1b-bf16-c0c9fea`. The third command first broke at a line wrap when pasted (only two files fetched) and was rerun with the full list. NVMe free: 145 GB. |
| 2026-11-29 | formula | The semantic router lab moved out of this repository into a private project (it was never pushed here). References to `labs/semantic-router/` in this file point to that project; the lab's live stack (LiteLLM, the router, both backends) now starts from there, with the same images, models, ports, compose project and volume. No host change. |
| 2026-11-29 | formula | Semantic router lab, phase 2 (vision): downloaded with `scripts/hf-fetch.sh` (checksums OK) `prism-ml/Ternary-Bonsai-2.5-27B-GGUF` revision `28a7093c` `Ternary-Bonsai-2.5-27B-mmproj-BF16.gguf` (0.93 GB) and `-mmproj-Q8_0.gguf` (0.63 GB) to `~/models/qwen3.8-27b-bonsai25-mmproj-28a7093`. B1 on GPU 1 now serves images with the Q8_0 `mmproj` and q8_0 KV. NVMe free: 146 GB. Recorded late, at the move above. |
| 2026-11-29 | formula | Semantic router lab, step 11 (B2): PrismML's llama.cpp fork `prism-b12232-f702476` (commit `f7024761`) built from source by the user into `~/llama.cpp/prism-b12232-f702476` (CUDA 13.0, 183 `sm_120a` kernels, no web UI; `~/llama.cpp/current` still v1.0.0). First try stopped on the web UI assets (no prebuilt UI for build 12232; the `latest` fallback fails the fork's asset check); `scripts/build-llamacpp.sh` gained `LLAMA_CPP_URL`, `LLAMA_CPP_SET_CURRENT`, `LLAMA_CPP_CMAKE_ARGS`, and its `build-info.txt` now queries `nvidia-driver-*-open` (it listed the 580 package name). Downloaded with `scripts/hf-fetch.sh` (checksum OK): `prism-ml/Ternary-Bonsai-2.5-27B-GGUF` revision `28a7093c` `Ternary-Bonsai-2.5-27B-PTQ1_0-mtp.gguf` (6.23 GB) to `~/models/qwen3.8-27b-bonsai25-ptq1_0-mtp-28a7093`. NVMe free: 147 GB. Host shut down 2026-11-28 22:20 and booted 2026-11-29 07:45 (same kernel and driver); F2's backends and router did not restart on their own, LiteLLM and Postgres did. |
| 2026-11-28 | formula | Semantic router lab, step 11: downloaded with `scripts/hf-fetch.sh` (checksums OK) `unsloth/Qwen3.8-27B-GGUF` revision `4af51b35` (`Qwen3.8-27B-UD-IQ2_XS.gguf` 7.63 GB, `mtp-Qwen3.8-27B-Q4_0.gguf` 1.37 GB) to `~/models/qwen3.8-27b-unsloth-ud-iq2xs-4af51b3`, and `prism-ml/Ternary-Bonsai-2.5-27B-GGUF` revision `28a7093c` (`Ternary-Bonsai-2.5-27B-Q2_0-mtp.gguf` 7.91 GB) to `~/models/qwen3.8-27b-bonsai25-q2_0-mtp-28a7093`. NVMe free: 153 GB. |
| 2026-11-28 | formula | Semantic router lab, step 10: F2 now runs the 4B with `--max-model-len 131072` (util 0.80) and the 14B with `-c 40960` (its trained context); both backends started detached from the session (`DETACH=1` → `docker run -d`; llama.cpp under `setsid nohup`) after a 2-hour session limit stopped them; router config: windows less a 4,096-token output budget, family `qwen3`, long-input decisions with thinking off, decision model Vela-2.0-0.3B. Measured VRAM in `labs/semantic-router/docs/hardware.md`. |
| 2026-11-28 | formula | UFW lab rule narrowed by the user to `allow proto tcp from 172.16.0.0/12 to 172.17.0.1 port 8101,8102` (comment 'semantic-router lab: containers to lab backends'); the earlier rule with port 4000 deleted (LiteLLM and the router now talk on the Docker network `vllm-sr-network`). Way back: `sudo ufw delete allow proto tcp from 172.16.0.0/12 to 172.17.0.1 port 8101,8102`. |
| 2026-11-28 | formula | Semantic router lab, step 5: profile F2 running (vLLM 4B on GPU 0, llama.cpp 14B on GPU 1, both also on 172.17.0.1), LiteLLM v1.111.0 + Postgres 17.12 (compose project `semantic-router-lab`, volume `semantic-router-lab_litellm-db`), and the router (`vllm-sr serve --platform cpu --minimal`, containers `vllm-sr-router-container` and `vllm-sr-redis`, network `vllm-sr-network`; `redis:7-alpine` pulled by the CLI, not pinned). Router models (vela3-fast `7cbefd4b`, Qwen tokenizers, 5.7 GB) in `~/models/vllm-sr`. All published ports on 127.0.0.1, except the backends also on 172.17.0.1. |
| 2026-11-28 | formula | Docker 29.8.0 → 29.10.1 (`docker-ce`, `-cli`, `-rootless-extras`), installed by the user with `apt-get install` after a dry run; dockerd restarted at 13:21. Fixes [moby/moby#54099](https://github.com/moby/moby/issues/54099): on Ubuntu kernels from 7.0.0-41 with `kernel.apparmor_restrict_unprivileged_unconfined=1` (set on purpose in v1 Lab 0a, kept), container processes run as `docker-default//&unconfined` and the old `docker-default` profile denied signals between them (Postgres never started, gosu spun, vLLM hung on shutdown). Verified: `kill` and `gosu` work in containers, no AppArmor denials since the restart. containerd.io stays 2.3.5. Way back: `apt-get install docker-ce=5:29.8.0-1~ubuntu.24.04~noble …` (brings the bug back). Semantic router lab, step 5f.5. |
| 2026-11-28 | formula | UFW rule added by the user for the semantic router lab: `allow proto tcp from 172.16.0.0/12 to 172.17.0.1 port 4000,8101,8102` (comment 'semantic-router lab: containers to host services'), so containers reach the lab's LiteLLM and backends on the docker0 gateway; without it UFW's default input DROP timed them out. Way back: `sudo ufw delete allow proto tcp from 172.16.0.0/12 to 172.17.0.1 port 4000,8101,8102`. |
| 2026-11-28 | formula | Docker images pulled for the semantic router lab (step 5c): `vllm-sr` and `dashboard` at `a548c218`, `litellm:v1.111.0`, `postgres:17-alpine` (17.12); digests in the table and in `labs/semantic-router/results/runs/step05/images-inspect.txt`. |
| 2026-11-28 | formula | `vllm-sr` 0.5.0.dev20261128073119 installed by the user into `~/venvs/vllm-sr` (`python3 -m venv`, `pip install 'vllm-sr==0.5.0.dev20261128073119'`); built from upstream commit `a548c218`. Semantic router lab, step 5b. |
| 2026-11-28 | formula | Semantic router lab (`labs/semantic-router/`, step 4): `RedHatAI/Qwen3.5-4B-quantized.w4a16` revision `7a613872` (5.54 GB) downloaded to `~/models/qwen3.5-4b-w4a16-7a61387`, and `Qwen/Qwen3-14B-GGUF` `Qwen3-14B-Q4_K_M.gguf` revision `530227a7` (9.0 GB) to `~/models/qwen3-14b-q4km-530227a`, both with `scripts/hf-fetch.sh` (checksums OK). The Ollama `qwen3:14b` blob is a different build (sha256 `a8cc1361…`) and was left in place. |
| 2026-11-28 | formula | Recorded, not changed: the user's SearXNG container (`searxng/searxng` 2026.10.4-d48c4b555, compose in `~/searxng`, loopback port 8888), running since 2026-10-04 but missing from this file; found by `docker ps` in step 1 of the semantic router lab (`labs/semantic-router/`). Also found: three Ollama models still on disk (`qwen3:14b`, `qwen3.8:27b`, `translategemma:4b`, 29 GB in `/usr/share/ollama/.ollama/models`). |
| 2026-11-26 | formula | Basalt v0.5.7 built a second time with the 27B included (`~/basalt-qwen35`, step 10 of `2026-11-vllm-27b-tp2`); pack `jesdga/Qwen3.8-27B-Basalt` revision `10c9a90e` (21.1 GB) downloaded to `~/models/qwen3.8-27b-basalt-quasar-nvfp4`. `alpine` pulled again for a root-owned cleanup (it had been removed). |
| 2026-11-26 | formula | nccl-tests v2.22.0 built from source against the host's NCCL 2.28.9 and CUDA 13.0 (`scripts/build-nccl-tests.sh`; experiment `2026-11-vllm-27b-tp2`, step 9f). |
| 2026-11-26 | formula | NVIDIA driver 580.178.04 → 595.91.07 (`nvidia-driver-595-server-open`, installed by hand with `apt-get install`, package on `apt-mark hold`), rebooted on kernel 7.0.0-44. Verified: both RTX 5060 Ti at 595.91.07, power limit 180 W, both cards visible inside `local/vllm-openai:v0.32.0`, `nvidia-persistenced` active. Way back: `nvidia-driver-580-server-open`. |
| 2026-11-26 | formula | Docker: removed `local/llama.cpp:b12464-nccl`, `local/nvbandwidth:cuda13.0.0`, `ghcr.io/ggml-org/llama.cpp:full-cuda`, `ollama/ollama:0.32.14`, `nvidia/cuda:13.0.0-base-ubuntu24.04`, hello-world, and the build cache (15.8 GB); images 97.4 → 65.9 GB. vLLM v0.30.0 and v0.32.0 images pulled by digest (experiment `2026-11-vllm-27b-tp2`). |
| 2026-11-26 | formula | Kernel 7.0.0-43 → 7.0.0-44 (HWE), installed by unattended-upgrades at 08:28 and running since the reboot at 12:50; the NVIDIA 580.178.04 open module loads on it. |
| 2026-11-26 | formula | Basalt v0.5.7 built from source (experiment `2026-11-basalt`); Basalt packs GSQ-RCO IQ3_XXS (79.9 GB) and UD-IQ3_XXS (87.6 GB) downloaded to `~/models`. |
| 2026-11-25 | formula | Strata v0.2.21 built from source (experiment `2026-11-strata`); Hugging Face CLI in `~/venvs/hf`; models: GSQ-RCO IQ3_XXS downloaded to `~/models`, batiai IQ3_XXS archived to `/mnt/models`. |
| 2026-11-25 | formula | DeepSeek-V4-Flash-0731 UD-IQ1_M (81 GB) moved to `/mnt/models` with `scripts/move-model.sh`: copy 351 s (about 250 MB/s), direct-read verification 269 s, all three checksums OK. |
| 2026-11-25 | formula | Model archive: Samsung 850 120 GB (old Linux install, unused) replaced by a Kingston A400 240 GB SATA SSD, ext4, at `/mnt/models`; Samsung 860 (Windows) moved from the ASMedia controller to an Intel SATA port. Unused Ollama models removed. |
| 2026-11-25 | formula | Claude Code sandbox turned off (`/etc/claude-code/managed-settings.json`; previous version kept as `managed-settings.json.v1-sandbox`). This repo started. |
| 2026-11-24 | formula | CUDA 13.0 toolkit and NCCL 2.28.9+cuda13.0 installed by hand; llama.cpp v1.0.0 built; Ollama disabled at boot (experiment `2026-11-llamacpp-flags`). |
| 2026-11 | formula | Board swap to ASUS ROG Maximus Z690 Formula, both GPUs on CPU lanes (experiment `2026-11-boardswap`). Docker and the NVIDIA Container Toolkit installed by hand for it. |
