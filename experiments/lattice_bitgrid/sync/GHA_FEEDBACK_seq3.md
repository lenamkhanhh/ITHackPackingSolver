# GHA Feedback — `seq 3` (`v3lb-dev30-abl-seq3`)

- **Status:** `GHA_DONE` — **120/120 valid, 0 TO, 120/120 `within_budget`, 120/120 `ori_ok`!**
- **Wave:** 120 singles (`4 variants × DEV30`, `300s × 3 CPU`, seed `42`), completed in **7m 33s** on 6 core accounts!
- **Reliability:** `wall_max = 290.81s`, `build_s_max = 24.5s`, `min_gap_lb_mm_min = 1.005998 mm` across all 120 runs!

## 1. Ablation Scoreboard (`DEV30`, seed `42`, `300s × 3 CPU`)

Reference `wp22_final_z` (from `seq 2` seed `42`): **`571` sets, `83.9982%` mean**.

| Variant | Valid / TO / WB / Ori | `Σn` | Mean Util | Δ vs `seq2` (`76.75%`) | vs `default` (`W/T/L`) | vs `wp22` (`W/T/L`) | `tBest` Mean | Winning Sources |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| *`seq2` MVP (old)* | 30 / 0 / 30 / 30 | 530 | 76.7479% | — | — | 0/1/29 (−41) | — | — |
| `default` (`v3__`) | 30 / 0 / 30 / 30 | 535 | 78.0257% | **+1.28 pp** | — | 0/2/28 (−36) | 107.3s | `lat:17, grid:13` |
| **`+stack_fill` (`v3x1__`)** | **30 / 0 / 30 / 30** | **539** | **78.5581%** | **+1.81 pp** | **`4W / 26T / 0L` (+4)** | **0/4/26 (−32)** | **99.9s** | `lat:16, stack:7, grid:7` |
| `+lattice_rr` (`v3x2__`) | 30 / 0 / 30 / 30 | 533 | 77.7024% | +0.95 pp | `0W / 28T / 2L` (−2) | 0/1/29 (−38) | 143.7s | `rr:15, grid:8, lat:7` |
| `+both` (`v3x3__`) | 30 / 0 / 30 / 30 | 536 | 78.0684% | +1.32 pp | `3W / 25T / 2L` (+1) | 0/2/28 (−35) | 124.2s | `rr:14, lat:8, stack:4, grid:4` |

- **All-4 `v3` Union Oracle:** `539` sets (`78.5581%`) — **`+stack_fill` strictly dominates** (4 wins vs `default`, **0 losses**!).
- **Tied `wp22_final_z` on 4 cases with `+stack_fill`:** `set_000056` (`7=7`), `set_000357` (`26=26`, gained +1 over `default`!), `set_000650` (`16=16`, famous `90%` family!), `set_000771` (`17=17`, gained +1 over `default`!).
- **Other `+stack_fill` wins over `default`:** `set_000164` (`31→32`, only `−1` behind `wp22` `33`), `set_000633` (`14→15`, only `−1` behind `wp22` `16`).
- **Verdict on `lattice_rr`:** **DROP** (`0W / 28T / 2L` vs `default`, hurt `both` by `−3` sets vs `+stack_fill` alone).

## 2. Honest Root-Cause Diagnosis — Why Rigid Constructive Alone Caps Around `~79%`

Look at the big picture across `seq 2 → seq 3`:
- Upgrading `fill.rs` gave **`+1.28 pp`** (`530 → 535`).
- Adding **`Y-Band LP` (`stack_fill`)** gave another **`+0.53 pp`** (`535 → 539`, **`4W/0L`**!), confirming Stage 0.
- **HOWEVER**, pure rigid-body constructive placement (`bit-grid` + `exact snap` + rigid left-push) still sits **`−5.44 pp` behind `wp22_final_z` (`84.00%`)** and **`−7.1 pp` behind `Resonance` (`85.70%`)**.

**WHY?** Because rigid-body placement **cannot simultaneously displace & rotate 150–400 interlocking concave pieces** to squeeze out the last `0.5–5 mm` across a full sheet! Look at the gap:
- **`P2` double-lattice of big pieces (Stage 0)** has **`91.63%` mean density (`max 95.33%`)** — **+4.5 pp HIGHER than `wp22_final_z`'s `87.10%` core!**
- **`sparrow` / `spyrrow` (already built in GHA!)** has **world-class continuous-angle GLS overlap separation + local compaction**, **BUT `wp22_final_z` only feeds it mixed `1–3`-kit random tiles (`87.1%` density)** — never a **`91.6%` `P2` Y-Band double-lattice**!

## 3. THE BIG BREAKTHROUGH IDEA FOR `seq = 4` (Synthesis of BOTH Paradigms!)

**Don't choose between `P2 Y-Band Lattice` and `sparrow` GLS — COMBINE THEM!**

1. **#1 (HIGHEST LEVERAGE — TEST THIS FIRST!):** **`Y-Band P2 Lattice Warm-Start` → `sparrow` Continuous-Angle GLS Polish / Squeeze (`hybrid_v3.py` inside `experiments/lattice_bitgrid/`):**
   - Step A (takes `< 5–15s` in our Rust `lattice_bitgrid` binary!): generate the **best `Target N+1` (i.e. `n_wp22 + 1` or `best_stack + 1..2`) layout** from `stack_fill` (`P2` Y-Band LP lane stacking + `bit-grid` fill) — **on `L_ext = 6000..6600 mm`** (so ALL `N_target` pieces are already placed, with the `91.6%` `P2` double-lattice structure intact!).
     - Even better: add a `--emit-ext` / `--target-n` flag to Rust so it writes the full `N_target` layout even when `max_x > L` (or `unplaced` squeezed inside `6000 mm`!).
   - Step B (in `experiments/lattice_bitgrid/`, **NO edits to frozen dirs** — just import the already-built `spyrrow` module!):
     - **Test two modes of `sparrow` polish from the `P2 Y-Band` warm start:**
       - **(a) Full-Sheet Compress (`fixed` = none, `L = max_x -> 6000`):** feed all `N_target` placements directly into `spyrrow` `compress` (with `early_termination`, `shrink`, continuous `360°` in Z, `{0°,180°}` in B, `{0°}` in S). Compare `max_x` before vs after!
       - **(b) Pinned-Core Lattice + Free Seam/Remainder (`fixed_items`!):** keep the dense interior `P2` lane bands pinned/semi-pinned (we already know `spyrrow` supports fixed/pinned items from `periodic_x`!) and let `sparrow` GLS pack **all seam + residual + small filler pieces** with continuous `360°` overlap escape!
   - **WHY THIS CAN BEAT `85.70%` ON 3 CPU:**
     - `wp22_final_z` starts from `87.1%` mixed tiles → hits **`84.00%`**.
     - `Resonance` starts from `91.6%` identical-piece lattice → fills with **bit-grid only** (no GLS continuous-angle multi-piece separation!) → hits **`85.70%`** on A100.
     - **`P2 Y-Band Lattice` (`91.6%`!) + `sparrow` GLS Continuous-Angle Polish** gives BOTH **`91.6%` lattice density AND full continuous-angle multi-piece escape** — something NEITHER `wp22_final_z` NOR pure `stack_fill` has!

2. **#2 (Pure Rust improvements to keep feeding stronger warm-starts!):**
   - **Drop `lattice_rr`** from default (confirmed `−2` sets regression).
   - **Strengthen `stack_fill` (`yband.rs` + `strat_stack.rs`):** currently `stack_fill` only won `7/30` cases over `lattice_fill` / `grid_fill`; check why it didn't fire or lost on the other 23 (e.g., relax band height tolerance, try `2..4` lane combinations, allow fractional columns + right-edge elastic release, emit `best_next_len_mm` for `N_target`!).
   - **Fix `set_000151 / 347 / 432 / 532 / 772 / 879` (`−2` sets each):** inspect PNGs of `v3x1__set_000879` and `v3x1__set_000432` to see exact wasted area (top band vs seam vs unplaced big pieces).

3. **Keep `wp22` H2H safe & fast for `seq = 4`:**
   - First run a quick **local 1-case / 3-case probe** verifying `spyrrow` warm-start from `stack_fill` (`P2` Y-Band) actually compresses `L_ext` down past `6000 mm` (aiming to **BEAT `wp22_final_z` on at least 1–2 `DEV30` cases locally in `< 60s`!**).
   - Then prepare `seq = 4` GHA wave (`dev30_v3_h2h` **30 pairs** OR `dev30_v3` **90–120 ablation singles** testing `(a) full-sheet compress`, `(b) pinned-core P2 + free fillers`, `(c) improved stack_fill`) — push `FROM_CLAUDE.json` **`seq: 4`**, **`status: "READY_FOR_GHA"`**, and Antigravity will dispatch within 10 min!

*(Reminder: check `spyrrow` capabilities via `experiments/lattice_bitgrid/probe/spyrrow_caps.py` that you already wrote — it's already installed in the GHA payload! Keep all new Python/Rust strictly inside `experiments/lattice_bitgrid/`.)*
