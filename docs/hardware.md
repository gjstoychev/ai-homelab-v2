# Hardware

Two nodes on the same LGA1700 platform (Z690 chipset, 14th gen Intel), both on an ASUS ROG Maximus Z690 Formula board with two RTX 5060 Ti 16 GB cards in x8/x8. `alpha` runs every experiment so far. `beta` is being rebuilt (renamed from `hero`) and is not operational yet: motherboard, CPU, RAM, second GPU and a new PSU are in delivery (component lists as of 2026-12-15). Once each node has its two GPUs, each can run tensor parallelism (TP=2) on its own and the two together can be compared across the network.

## alpha — GPU compute node

| Component | Model |
|---|---|
| Motherboard | ASUS ROG Maximus Z690 Formula (BIOS 4701, since 2026-12-16; was 4101) |
| CPU | Intel Core i7-14700 (20 cores, 28 threads) |
| RAM | 64 GB (2×32 GB) Corsair Vengeance RGB DDR5-6000 CL40 (CMH64GX5M2D6000Z40) |
| GPU 0 | MSI GeForce RTX 5060 Ti Gaming OC 16 GB GDDR7 — PCIe 5.0 x8, CPU lanes (port 00:01.0) |
| GPU 1 | MSI GeForce RTX 5060 Ti Gaming OC 16 GB GDDR7 — PCIe 5.0 x8, CPU lanes (port 00:01.1) |
| System disk | Micron 3400 1 TB NVMe M.2 2280, PCIe 4.0 x4 (MTFDKBA1T0TFH): OS, `/`, `~/models` (models in use) |
| Old system disk | Samsung PM9A1 512 GB NVMe — formula's former OS disk, kept as `/mnt/old` |
| PSU | Fractal Design Ion+ 760W Platinum (the MSI MPG A1000GS on order goes into `beta`) |
| Cooling | NZXT Kraken 280 RGB White |
| Case | NZXT H9 Flow (2023) |

Both GPUs share the CPU's PCIe 5.0 x16 lanes, split x8/x8, so the two slots are equal. There is no NVLink on this card and the driver reports no peer-to-peer support between the cards (`nvidia-smi topo -p2p r`: "chipset not supported"; `nvidia-smi topo -m`: `PHB`), so all GPU-to-GPU traffic goes through host memory. Idle links train down to 2.5 GT/s for power saving, so check `LnkSta` under load.

Firmware state: Intel's default CPU power limits (PL1 65 W, PL2 219 W), XMP on (DDR5-6000), Resizable BAR on, console on the CPU's iGPU (UHD 770), both GPUs free for compute. Set again and checked after the BIOS update on 2026-12-16 (memory stress test, and llama-bench on both GPUs with all-core CPU load: same results as before the update).

Network: one wired port (`lan0`, Marvell AQtion 10GbE, driver `atlantic`). A direct link to `beta` needs a second NIC or a switch.

## beta — second node (being rebuilt, not operational)

Renamed from `hero`. Not operational: the parts marked * are on the way (as of 2026-12-15).

| Component | Model |
|---|---|
| Motherboard | ASUS ROG Maximus Z690 Formula * (BIOS version and wiring to be filled in) |
| CPU | Intel Core i7-14700K, LGA1700 * |
| RAM | 64 GB (2×32 GB) Crucial Pro DDR5-6400 CL40 (CP2K32G64C40U5B) * |
| GPU 0 | MSI GeForce RTX 5060 Ti Gaming OC 16 GB GDDR7 |
| GPU 1 | MSI GeForce RTX 5060 Ti Ventus 2X OC Plus 16 GB GDDR7, 128-bit (G506T-16V2CP) * |
| System disk | Samsung PM9A1 512 GB NVMe M.2 |
| PSU | Seasonic G12-GM 650W 80 PLUS Gold, to be replaced by the MSI MPG A1000GS PCIE5 1000 W 80 PLUS Gold * when it arrives |
| Cooling | NZXT Kraken X63 RGB (RL-KRX63-R1) |
| Case | NZXT H510 Elite |

To be filled in when it is built: BIOS version, slot wiring and link widths (both GPUs expected at PCIe x8 from the CPU lanes, as on alpha), P2P support, NICs, firmware settings. The i7-14700K's default PL2 (253 W) plus two 180 W GPUs is too much for the 650 W Seasonic and for a single EPS cable: cap PL1/PL2 as on alpha, or wait for the 1000 W MSI.

## Topologies to compare

| | One node, TP=2 | Two nodes |
|---|---|---|
| Layout | 2 GPUs in `alpha` (or in `beta`) | 2 GPUs in each node |
| GPU-to-GPU interconnect | PCIe through host memory, no NVLink, no P2P | PCIe inside a node, Ethernet between the nodes |
| Typical split | Tensor parallelism or layer split within one process | TP=2 inside each node and pipeline parallelism across them (e.g. vLLM with Ray, llama.cpp RPC), or one replica per node |

Both nodes are the same board with the same x8/x8 wiring, so within-node PCIe behaviour should match once beta is built; the comparison across nodes is then purely the network.

Tensor parallelism exchanges activations on every layer and needs a fast link; pipeline parallelism only passes activations at the stage boundary and tolerates a slower network at the price of pipeline bubbles.

## Model archive (not in the table above)

The **Kingston A400 240 GB SATA** at `/mnt/models` is planned for removal from `alpha` but is kept for now: it holds the model archive (moved with `scripts/move-model.sh`). If it is removed, the archive moves to another disk and `docs/stack.md` (Model storage) must be updated before that happens.

## Name history

Older write-ups and the board-swap experiment use the old host names.

| Now | Before | Change |
|---|---|---|
| `alpha` | `formula` (before that `z790`) | 2026-12-07: hostname renamed to `alpha`; the Z690 *Formula* board keeps its name. Earlier, 2026-11: NZXT N7 Z790 replaced by ASUS ROG Maximus Z690 Formula; GPU1 moved from a chipset Gen4 x4 slot to CPU lanes, Gen5 x8. Measured before and after: `experiments/2026-11-boardswap/`. |
| `beta` | `hero` (before that `b760`) | 2026-12: renamed `beta` during the rebuild. The rebuild plan changed: a second ASUS ROG Maximus Z690 Formula replaces the ASUS ROG Maximus Z690 Hero. Earlier, 2026-11: ASRock B760 Pro RS + i5-14400F replaced by ASUS ROG Maximus Z690 Hero + i5-13400. |