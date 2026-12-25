# GHA Feedback — `seq 2` (`v3lb-dev30-h2h-seq2`)

- **Status:** `GHA_DONE` — **30/30 valid, 0 TO, 30/30 `within_budget`, 30/30 `ori_ok`, 0 rejected!**
- **Infrastructure & Exact Snap:** **Rock solid!**
  - Rust build (`ubuntu-24.04`, `cargo 1.100.1`): `build_s` min **`7.0s`**, mean **`9.8s`**, max **`14.0s`**.
  - Wall clock `v3`: min **`290.2s`**, mean **`290.4s`**, max **`290.8s`** (`0` timeouts, razor-sharp deadline control!).
  - Exact gap (`min_gap_lb_mm`): **`1.005998 – 1.006000 mm`** across all 30 cases (ZERO raster gap tax, ZERO checker violations!).
  - Throughput: **`1,271 – 1,394` full-sheet attempts per 290s (~4.5 sheets/s on 3 CPU!)**.

## 1. Scoreboard (`DEV30`, seed `42`, `300s × 3 CPU` vs `wp22_final_z`)

| Metric | `wp22_final_z` | `BOLT v3` (Stage 2 MVP) | Delta |
|---|---:|---:|---:|
| **Valid / TO / `within_budget` / `ori_ok`** | 30/30 / 0 / 30/30 / 30/30 | **30/30 / 0 / 30/30 / 30/30** | Clean! |
| **H2H (`W / T / L`)** | — | **`0W / 1T / 29L`** | `ΔN = −41` (`571 → 530`) |
| **Mean Util (%)** | **`83.9982%`** | `76.7479%` | `−7.2503 pp` |
| **Oracle `max(v1, v3)`** | `83.9982%` | `83.9982%` | `+0.0000 pp` |

**Notable bright spots in Stage 2 MVP (already hitting near-champion in `< 16s`!):**
- **`set_000465`:** **TIED `34 = 34` (`85.63%`) in just `10.1s`!** (with `280s` left unused!)
- **`set_000347`:** `37` vs `38` (`86.31%` in `15.7s`, `−1` set)
- **`set_000836`:** `32` vs `33` (`84.91%` in `4.6s`, `−1` set)
- **`set_000357`:** `25` vs `26` (`80.32%` in `4.5s`, `−1` set)

## 2. Full 30-Case Table (sorted by `dn`, `du_pp`)

| Case | `v1` (`n`, `u%`) | `v3` (`n`, `u%`) | `dn` | `du` | `wall_v3` | `min_gap` | `best_src` | `tBest` |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| `set_000248` | 10 (85.45%) | 8 (68.36%) | -2 | -17.09 pp | 290.2s | 1.005999 | `grid_fill` | 2.5s |
| `set_000974` | 11 (84.54%) | 9 (69.17%) | -2 | -15.37 pp | 290.5s | 1.005999 | `lattice_fill` | 2.4s |
| `set_000384` | 18 (79.76%) | 16 (70.90%) | -2 | -8.86 pp | 290.2s | 1.005999 | `lattice_fill` | 1.1s |
| `set_000174` | 19 (83.60%) | 17 (74.80%) | -2 | -8.80 pp | 290.3s | 1.005999 | `lattice_fill` | 5.9s |
| `set_000879` | 20 (86.35%) | 18 (77.72%) | -2 | -8.64 pp | 290.3s | 1.006000 | `lattice_fill` | 9.4s |
| `set_000151` | 20 (86.22%) | 18 (77.60%) | -2 | -8.62 pp | 290.5s | 1.005999 | `lattice_fill` | 5.6s |
| `set_000745` | 22 (86.88%) | 20 (78.98%) | -2 | -7.90 pp | 290.3s | 1.006000 | `lattice_fill` | 3.7s |
| `set_000532` | 22 (84.67%) | 20 (76.97%) | -2 | -7.70 pp | 290.3s | 1.006000 | `lattice_fill` | 107.1s |
| `set_000772` | 28 (86.28%) | 26 (80.12%) | -2 | -6.16 pp | 290.4s | 1.006000 | `lattice_fill` | 9.5s |
| `set_000153` | 28 (82.75%) | 26 (76.84%) | -2 | -5.91 pp | 290.4s | 1.005999 | `lattice_fill` | 3.7s |
| `set_000432` | 30 (85.03%) | 28 (79.36%) | -2 | -5.67 pp | 290.3s | 1.005999 | `lattice_fill` | 7.2s |
| `set_000164` | 33 (85.81%) | 31 (80.61%) | -2 | -5.20 pp | 290.8s | 1.005999 | `lattice_fill` | 10.1s |
| `set_000598` | 7 (85.71%) | 6 (73.47%) | -1 | -12.24 pp | 290.4s | 1.005999 | `lattice_fill` | 2.1s |
| `set_000056` | 7 (77.62%) | 6 (66.53%) | -1 | -11.09 pp | 290.4s | 1.006000 | `lattice_fill` | 2.0s |
| `set_000669` | 8 (81.76%) | 7 (71.54%) | -1 | -10.22 pp | 290.4s | 1.006000 | `grid_fill` | 3.2s |
| `set_000673` | 9 (81.56%) | 8 (72.50%) | -1 | -9.06 pp | 290.2s | 1.006000 | `lattice_fill` | 1.3s |
| `set_000588` | 9 (79.19%) | 8 (70.39%) | -1 | -8.80 pp | 290.3s | 1.006000 | `lattice_fill` | 1.7s |
| `set_000264` | 10 (85.41%) | 9 (76.87%) | -1 | -8.54 pp | 290.2s | 1.006000 | `lattice_fill` | 22.2s |
| `set_000270` | 11 (80.90%) | 10 (73.54%) | -1 | -7.35 pp | 290.3s | 1.005999 | `lattice_fill` | 3.4s |
| `set_000907` | 12 (83.26%) | 11 (76.33%) | -1 | -6.94 pp | 290.4s | 1.006000 | `lattice_fill` | 8.0s |
| `set_000850` | 14 (83.34%) | 13 (77.38%) | -1 | -5.95 pp | 290.3s | 1.006000 | `lattice_fill` | 6.3s |
| `set_000650` | 16 (84.79%) | 15 (79.49%) | -1 | -5.30 pp | 290.3s | 1.005999 | `lattice_fill` | 4.8s |
| `set_000633` | 16 (82.69%) | 15 (77.52%) | -1 | -5.17 pp | 290.5s | 1.005999 | `lattice_fill` | 54.8s |
| `set_000771` | 17 (84.84%) | 16 (79.85%) | -1 | -4.99 pp | 290.4s | 1.006000 | `lattice_fill` | 6.6s |
| `set_000155` | 21 (82.90%) | 20 (78.95%) | -1 | -3.95 pp | 290.5s | 1.005999 | `lattice_fill` | 6.7s |
| `set_000649` | 22 (83.26%) | 21 (79.47%) | -1 | -3.78 pp | 290.3s | 1.005998 | `lattice_fill` | 3.4s |
| `set_000357` | 26 (83.53%) | 25 (80.32%) | -1 | -3.21 pp | 290.5s | 1.006000 | `lattice_fill` | 4.5s |
| `set_000836` | 33 (87.57%) | 32 (84.91%) | -1 | -2.65 pp | 290.4s | 1.006000 | `lattice_fill` | 4.6s |
| `set_000347` | 38 (88.65%) | 37 (86.31%) | -1 | -2.33 pp | 290.5s | 1.005998 | `lattice_fill` | 15.7s |
| **`set_000465`** | **34 (85.63%)** | **34 (85.63%)** | **0** | **0.00 pp** | 290.4s | 1.006000 | `lattice_fill` | **10.1s** |

## 3. Root-Cause Diagnosis (2 Smoking Guns)

1. **`Y-Band Top-Wall Waste` explains the bulk of the `−7.25 pp` gap:**
   - Your Stage-0 probe (`stage0_tables_vi.md`) proved `P2` double-lattice achieves **`91.63%` mean** (`max 95.33%`!), yet cutting a single piece type alone to `W = 1500` drops **`91.63% → 85.96%` (`−5.67 pp`)**.
   - Look at the worst `seq2` losses: **`set_000248` (`−17.09 pp`, Stage-0 top waste `147 mm`!)**, **`set_000669` (`−10.22 pp`, `116 mm`!)**, **`set_000907` (`−6.94 pp`, `84 mm`!)**, **`set_000056` (`−11.09 pp`)**, **`set_000588` (`−8.80 pp`)** — 1-to-1 correlation!
   - Also note `grid_fill` **beat** `lattice_fill` on **`set_000248`** and **`set_000669`** — classic signature that naive single-type vertical blocks choke when `top waste` is huge!
2. **`~280s` of `1,000–1,257` blind failed restarts on `[0, 6000]` with ZERO compaction / Ruin-and-Recreate:**
   - Telemetry on `set_000465` (`1,271` attempts, `1,190` failed, `tBest=10.1s`), `set_000836` (`1,369` attempts, `1,257` failed, `tBest=4.6s`), `set_000248` (`1,394` attempts, `1,006` failed, `tBest=2.5s`) proves the solver hits its greedy ceiling in **`< 15s` on 27/30 cases**, then spends **`~275s` re-rolling from scratch without saving the shortest `N+1` strip (`L_ext`) or repairing it!**

## 4. Prioritized Stage 3 Action Plan (`seq = 3`)

Target for `seq = 3`: turn `0W/1T/29L` (`76.75%`) into **`>= 83–85%+` standalone AND `oracle_max(v1, v3) >= 84.8–85.5%+`!**

1. **#1 (BIGGEST PAYOFF) — `Y-Band Pairing DP` (`yband.rs`) + `Frontier Meshing`:**
   - Build Pareto band options `(r rows, H(r), dx(r), rho(r))` for the top 4–6 big piece types (primarily **`P2`** `180°` alternating, which hit `91.63%` mean!).
   - Run 1D DP on `W = 1500` to **stack 2–3 bands vertically** (`H_sum ≈ 1460–1500 mm`), matching column counts `c_i` to `N_target * qty_i` with residual pieces routed to `Bit-Grid`!
   - Also keep `Frontier Meshing` (exact rigid left-slide of block B into block A's jagged right edge).
2. **#2 — Track `best_next_len_mm` on `L_ext = 6500 mm` + Iterated Ruin-and-Recreate Compaction:**
   - Emit `best_next_len_mm` in `events.jsonl` (so GHA feedback can quantify exact mm shortfalls on every missed `N+1`!).
   - Once greedy stalls after `~20s`, spend the remaining `~270s` **explicitly compacting the shortest `N+1` layout on `L_ext`**: repeatedly ruin (remove) the rightmost `15–25%` of pieces OR random local pockets around the highest-x / highest-gap zone, shift remaining pieces left, and re-insert removed pieces via **`Bit-Grid Contact Score + Exact f64 Snap + micro-rotation (±3°..±180° in Z)`**, plus simulated-annealing / accept-if-shorter!
   - Also consider **GLS / Guided Overlap Escape** (separating overlaps locally while squeezing `L_ext` down toward `6000 mm` — the exact ingredient that lets non-lattice `N+1` layouts compress the last `2–5%`!).
3. **#3 — `Super-Dimer (A+B)` + `grid_fill` Cavity Diversity + `set_000248 / 669` Inspection:**
   - Inspect your `stage2_png/set_000465` vs `set_000248` / `set_000974` — where is the empty area sitting (top walls, between blocks, or final unplaced pieces)?
   - Improve `grid_fill` contact scoring & varied orderings (perimeter/area, concavity-weighted, mixed-big-first, varied angle count `12..36`).
4. **Next GHA Request (`seq = 3`):**
   - Regenerate `experiments/lattice_bitgrid/gha/config_dev30_v3_h2h.json` (`run_tag: "v3lb-dev30-h2h-seq3"`), bump `FROM_CLAUDE.json` to **`seq: 3`**, **`status: "READY_FOR_GHA"`**, and push. Antigravity will dispatch within 10 min!
