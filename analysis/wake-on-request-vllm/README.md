# Wake-on-request vLLM: data, recipes and tools

A vLLM server on 2× RTX 5060 Ti 16 GB that suspends to RAM (S3) when idle and is woken by Wake-on-LAN on the next
model request. Plain S3 makes the NVIDIA driver save all allocated VRAM to disk; vLLM's sleep mode (level 1) moves
the weights, the CUDA graphs and the prefix cache to host RAM first, which S3 keeps powered. Measured 2026-12-16 and
2026-12-17; wall power 2026-12-19. The post: [vLLM and suspend: 1-2 GB to disk per sleep instead of 31](https://gshell.dev/blog/wake-on-request-vllm/).

## The question

How does a vLLM server go to sleep whenever it is idle without writing its VRAM to disk each time, and answer the
first request after a wake within seconds, prefix cache included?

## Setup

| | |
|---|---|
| Host | i7-14700, 64 GB DDR5, 2× RTX 5060 Ti 16 GB (PCIe 5.0 x8 each, no P2P), 1 TB NVMe, Ubuntu 26.04.1, kernel 7.0, NVIDIA driver 620 (open kernel modules), `nvidia-suspend` and `nvidia-resume` enabled, Wake-on-LAN `g` on the NIC |
| vLLM | the day-0 image `vllm/vllm-openai:qwen4` by digest `sha256:63a160daa7b2c7eac713d2097c6d84d52d4ccf9a935788acdd610a563d39d286` (vLLM 0.1.dev26393+gf247de72b), tagged locally `local/vllm-openai:qwen4-63a160d`; tensor parallel 2, Rust frontend |
| Model | `RadixArk/Qwen4-35B-A3B-NVFP4` at `7d83fac3` |
| Base configuration | f14 from [parallel-agents-on-qwen4](../parallel-agents-on-qwen4/) (`recipes/mtp1-4seq-262k-disk-kvoff24.args` there): 262K context, 4 sequences, MTP 1, n-gram table on disk, KV offloading to host RAM |
| Sleep | `--enable-sleep-mode --sleep-mode-offload-cudagraph`; sleep level 1, `mode=wait`, `reset_connector=false` (the KV offload, and with it the prefix cache, survives); through dev mode's HTTP (`VLLM_SERVER_DEV_MODE=1`) in the first runs, through the Rust frontend's gRPC `Control` service (`--grpc-port 50051`, no dev mode) in the last ones |
| Waker | another machine on the same LAN: the magic packet as a UDP broadcast to port 9 from Python's standard library |

## How it was measured

`tools/sleep-cycle.py` runs on the node. Each cycle: checks while awake (a 53K-token prompt, a 512-token decode at
temperature 0 hashed, five questions with known answers), `/proc/diskstats`, vLLM sleep, `sudo systemctl suspend`,
the journal's event times, `/proc/diskstats` again, vLLM wake, the same checks. `tools/wake-node.py` runs on the
waker: it waits until the node leaves the network, waits 30 s, sends the magic packet and times when the node's port
answers. `tools/to-csv.py` joins both into `data/cycles.csv`.

- Time to suspend is `systemd-suspend.service`'s own CPU and wall time from the node's journal
  (`data/systemd-suspend.csv`). Kernel lines around S3 are flushed after resume with shifted times, and "Performing
  sleep operation" is logged before the driver saves VRAM, so neither is used.
- Times between the two machines use both clocks (NTP on both).
- GPU draw is `nvidia-smi`. Wall power (2026-12-19) is a TP-Link Tapo P110 plug with only the node on it, read over
  the LAN once a second (`tools/plug-log.py`, python-kasa 0.13.0); consumer grade, not calibrated.

## Files

| Path | What |
|---|---|
| `data/cycles.csv` | one row per cycle of every run: suspend or not, vLLM sleep or not, control path, sleep time, VRAM asleep, the driver's `nvidia-suspend` time, MiB written and read by the cycle, wake time, packet → user space / port / serving / first answer, TTFT of the 53K prompt after, prefix tokens served from the KV offload after, decode before and after, same decode (hash), known answers before and after, Xid lines |
| `data/systemd-suspend.csv` | `systemd-suspend.service`'s CPU time, wall time and memory peak for each S3 cycle (journal times in EET, the runs' in UTC) |
| `data/gpu-memory-samples.csv` | every GPU sample (VRAM used, utilization, temperature, power, P-state) and host memory sample (available, anon, shmem, page cache) the node script took, with the moment (`awake`, `asleep`, `woken`, `idle 60 s`, ...) |
| `data/kv-offload-bench.csv` | the agent-shaped load of the parallel agents post at three KV offload sizes with sleep mode, and f14 without: output t/s, decode, TTFT, preemptions, host RAM available after |
| `data/wake-proxy.log` | the wake-on-connect proxy's own lines (`wake`, `awake after_s=`, `wake failed`), 2026-12-16 and 17, EET |
| `data/v1-models-requests.log` | every `GET /v1/models` vLLM served 2026-12-17 15:26-16:21 UTC, client addresses dropped: batches of 7 every 10 min (x0:03) are the gateway's LiteLLM (7 deployments), batches of 5 (x6:52) a second LiteLLM on the node itself |
| `data/raw/` | the scripts' lines as they ran (`<run>-node.jsonl`, `<run>-waker.jsonl`; one system log excerpt dropped from `s3-1-node.jsonl`) and the benchmark summaries (`bench-*.txt`) |
| `data/wall-power.csv` | wall power per state and load phase (mean, median, min, max, Wh), the GPUs' share, the rest, output t/s and wall joules per output token; made by `tools/wall-summary.py data/raw/wall`, which writes it next to the raw files |
| `data/raw/wall/` | the plug's readings, one JSON line a second (`os-idle-no-model`, `stack-up`, `f15-idle-then-sleep`: idle with the model, the power manager's own sleep and S3; `evening`: the wake, the load phases and S5), `windows.csv` (which seconds make which state), `events.jsonl` and `bench.jsonl` (the load phases), `wall-gpu-*.csv` (nvidia-smi each second during them). Times EET |
| `recipes/<name>.args` | the vLLM arguments as they ran, comments dropped: first line the image, `NAME=value` lines are container environment variables, then one argument per line |
| `examples/power-manager/` | the node's power manager as it runs (names and paths made generic): `node-power.py` (the idle rule, vLLM sleep over gRPC, `systemctl suspend`, wake after resume, the checkpoint and Docker network checks), `power.conf`, `node-power.service`, `install.sh` (`--check` runs the tests and one look without acting), `test_power.py`, `vllm-control.py`. Runs as root; standard library only |
| `examples/wake-proxy/` | the wake-on-connect proxy as it runs: `wake-proxy.py`, an example `wake-proxy.toml` (placeholder node, port and MAC), `wake-proxy.service` (no privileges, `DynamicUser`), `install.sh`, `test_wake_proxy.py`. Standard library only (Python 3.11+) |
| `tools/` | `sleep-cycle.py` (the node), `s3-cycle.sh` (runs it with `--suspend`), `wake-node.py` (the waker), `vllm-control.py` (gRPC client for `Sleep`, `WakeUp`, `IsSleeping`; run inside the vLLM container, which has `grpcio`), `kvoff-bench.sh` (the load), `to-csv.py`, `plug-log.py` (the plug; needs python-kasa), `wall-bench.sh` (the load in phases, with events and GPU draw), `wall-summary.py`. Standard library only, except `vllm-control.py` and `plug-log.py` |

Which recipe each run used:

| Runs | Recipe |
|---|---|
| `cycle1-l1-keep` (sleep without S3), `s3-1`, `s3-c5`, `s3-a2` (plain S3: sleep mode on but not used), `s3-idle`, `load4`, `bench-kvoff12-sleep*` | `sleep-kvoff12-devmode.args` |
| `kvoff16-sleep-cycle`, `bench-kvoff16-sleep` | `sleep-kvoff16-devmode.args` |
| `kvoff24-sleep-cycle`, `bench-kvoff24-sleep` | `sleep-kvoff24-devmode.args` |
| `grpc-cycle`, `s3-g3` | `sleep-kvoff16-grpc.args` (the one in use) |
| `bench-f14-kvoff24` | f14, `../parallel-agents-on-qwen4/recipes/mtp1-4seq-262k-disk-kvoff24.args` |

## Results: plain S3 against vLLM asleep + S3

| | Plain S3 (`s3-a2`, 2 cycles) | vLLM asleep + S3, 12 GiB offload (`s3-1`, `s3-c5`, `s3-idle`: 7) | vLLM asleep + S3, 16 GiB, gRPC (`s3-g3`: 3) |
|---|---|---|---|
| VRAM left for the driver, per GPU | ~15.4 GB | 764 MiB | 768 MiB |
| vLLM sleep | n/a | 1.35-1.37 s | 1.36-1.38 s |
| `systemd-suspend` CPU / wall | 23.2-23.3 / 31.0 s | 3.2-3.3 / 9.0-9.3 s | 3.2-4.8 / 9.0-10.6 s |
| `systemd-suspend` memory peak | 6.9-7.1 GB | 1.5-2 GB | 1.5-2 GB |
| Written / read per cycle | **31.3 GB / 31.3 GB** | 628-735 MiB / 11-15 MiB | 1,060-1,967 MiB / 14-113 MiB |
| Packet → serving | 25.2-25.7 s | 13.9-14.7 s | 14.3-15.1 s |
| TTFT of the 53K prompt after | 0.11 s | 0.12 s, 52,800 tokens from the KV offload | 0.12-0.15 s, from the KV offload |
| Known answers after, same decode | 5/5, yes | 5/5, yes | 5/5, yes |
| Xid lines | 0 | 0 | 0 |

- The 53K prompt with nothing cached: TTFT 12.2 s (`cycle1-l1-keep`, `long-cold`).
- VRAM per GPU awake: 15,422-15,636 MiB; asleep 764-776 MiB (`gpu-memory-samples.csv`).
- vLLM's first sleep takes longer (3.3 s at 12 GiB, 3.9 s at 16, 8.8 s at 24): the host copy of the weights is
  allocated once and kept after waking.
- `load4`: sleep (`mode=wait`) sent while four 1,500-token generations ran returned after 14.8 s, when all four had
  finished (none cut), then slept as usual.
- `s3-idle`: five idle minutes before the cycle change nothing.
- The answer to the long prompt varies at temperature 0 before as well as after a cycle (two records are close); the
  five short questions and the decode hash are the correctness check.

## Results: KV offload size with sleep mode

| KV offload | Sleep mode | 1 session, output t/s | 4 sessions | 4 long sessions (two runs) | Host RAM available after |
|---|---|---|---|---|---|
| 24 GiB (f14) | no | 109.7 | 184.3 | 128.7 / 129.5 | 26.3 GiB |
| 12 GiB | yes | 109.5 | 185.3 | 130.4 / 130.8 | 11.5 GiB |
| 16 GiB | yes | 104.1 | 184.5 | 128.7 / 131.1 | 8.3 GiB |
| 24 GiB | yes | 104.9 | 181.2 | 129.0 / 127.5 | 6.2 GiB |

- Measured after one sleep, so with the weights' host copy (~27 GB, page-locked) in RAM, as the server runs from then
  on. With 24 GiB the host also had ~7 of 8 GB swap in use (read by hand from `/proc/meminfo`, not in a file).
- Single-session output varies ~104-111 t/s from run to run (`bench-kvoff12-sleep-recheck.txt`): no difference
  between the sizes.
- With 16 GiB, S3 pushes some anon pages to swap (more written per cycle than at 12 GiB, `s3-g3`).

## Results: GPU draw

`gpu-memory-samples.csv`, per card: generating (P1) 96-115 W; right after any activity (P1) 26-41 W; idle with the
model loaded, from 60 s on (P8, `s3-idle`) 9.25-9.88 W. vLLM asleep without S3 for 2 minutes (P8) read 9.2-9.8 W by
hand (not in a file). Sleep mode by itself does not lower the cards' draw (they reach P8 either way); S3 turns them
off. The whole machine's draw: next section.

## Results: wall power

`data/wall-power.csv`, 2026-12-19, the configuration in use (`sleep-kvoff16-grpc.args`) with the power manager
sleeping and waking the node by itself; the load is `kvoff-bench.sh`'s, each phase twice (`tools/wall-bench.sh`).

| State | Wall, mean | Wall, max | GPUs, both | Output | Wall J per output token |
|---|---|---|---|---|---|
| Off (S5, Wake-on-LAN armed), 123 s | 5.7 W | 6.2 W | | | |
| S3, vLLM asleep, 197 s | 8.7 W | 9.2 W | off | | |
| Idle, stack down, 119 s | 75.4 W | 89.5 W | 18.5 W (one reading) | | |
| Idle, model loaded, settled, 350 s | 85.0 W | 91.4 W | 19.0 W (one reading) | | |
| Idle in the 20 s pauses right after load | 132.7 W | 139.8 W | 55.2 W | | |
| Loading the model (vLLM start to ready), 142 s | 193.3 W | 378.1 W | | | |
| Going to sleep (vLLM sleep + suspend), 11 s | 130.1 W | 217.5 W | | | |
| Waking (packet to idle again), 34 s | 130.5 W | 231.2 W | | | |
| 1 session (two runs) | 363.6 / 350.5 W | 424.1 W | 212.9 / 199.8 W | 103.0 / 110.0 t/s | 3.53 / 3.19 |
| 4 sessions (two runs) | 379.3 / 378.2 W | 435.1 W | 226.5 / 225.6 W | 227.5 / 233.5 t/s | 1.67 / 1.62 |
| 4 long sessions (two runs) | 391.9 / 391.5 W | 440.1 W | 237.0 / 237.1 W | 123.7 / 124.4 t/s | 3.17 / 3.15 |

- Load rows are means over the run, prefill and the pauses between turns included. Per card under the 4-session
  and long phases: 100.6 and 107.1 W on average, 135.5 W at most (P1).
- A sleep-and-wake round trip uses 0.57 Wh more than the same 45 s idle at 85 W; at 76 W saved in S3 that is 27 s
  of sleep.
- Idle with the model loaded draws ~10 W more than with the stack down, with both GPUs in P8 at the same draw;
  where the 10 W go was not traced.
- The plug refreshes its reading every ~1-1.5 s: consecutive lines often repeat, and short peaks are caught roughly.

## Results: the wake-on-connect proxy

`wake-proxy.log`: a TCP proxy on the always-on machine between the gateway and vLLM holds a connection while the
node sleeps, sends the magic packet every 10 s and passes the bytes on once `/metrics` reports
`vllm:engine_sleep_state{sleep_state="awake"} 1`.

- Woken by a chat message: `awake after_s=15.2` (2026-12-16 23:44) and `15.0` (2026-12-17 18:28).
- Woken by the gateway's own `/v1/models` polling (LiteLLM's `refresh_model_info`, at start and every 10 min):
  2026-12-17 16:50-17:25 every 5 min while the node's vLLM was down (`wake failed` after 180 s, then retried), and
  18:20, 1.5 min after the node had gone to sleep (`awake after_s=15.4`). `v1-models-requests.log` shows the
  10-minute period once vLLM answered. Off with LiteLLM's `general_settings: disable_model_info_refresh: true`.

## Caveats

- One model, one pair of 16 GB cards, one day-0 vLLM build. The gRPC `Control` service is in this build's Rust
  frontend; other vLLM builds may only have dev mode's HTTP routes.
- Plain S3 ran twice, vLLM asleep + S3 ten times; the KV offload benchmark once per size (the 16 GiB single-session
  run three times).
- Wall power from one uncalibrated consumer plug, one evening; the idle rows with the GPUs' draw from a single
  `nvidia-smi` reading each.
