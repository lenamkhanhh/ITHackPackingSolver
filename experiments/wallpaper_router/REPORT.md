# BOLT-Z-WALLPAPER — Complete Big-Jump Research & 5-Seed Confirmation Report

**Champion:** `wp2_router_optcut_explpin` (`experiments/wallpaper_router/trial_wallpaper.py`)  
**Engine:** Patched `spyrrow v0.10.0` + `sparrow b8ef0331` (`--release --features simd`) adding:
- Exact 3-Copy Translational Periodic-X (`p1`, `experiments/periodic_x/periodic.rs`)
- Exact 3-Copy 180°-Alternating Periodic-X (`p2`, `experiments/bigjump_v3/periodic_p2.rs`)
- Explore-Enabled Pinned-Core End-Cap Flattener with hard `free_x_min` barrier (`0.000 mm` core drift)
- Exact `O(N log N)` Minimax-Overhang Optimal Cut `φ*` for both `p1` (`[0, P)`) and `p2` (`[0, 2P)`)

**Strict Invariants Preserved:**
- Zero modifications to `main`, default solver, `checker/checker.py` (`SHA-256: 532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`), `solver/safety.py` (`margin_audit >= 1.0001 mm`), `jagua-rs`, or `experiments/bolt_z300/*`.
- Zero access to `locked` / `test_locked` data (`bench/data/dev/` ONLY).
- All benchmarks executed on GitHub Actions `ubuntu-24.04` runners (`300s × 3 CPU` affinity, paired 1-to-1 against unchanged `V1-300s`).

---

## 1. Exhaustive Big-Jump Research Matrix

In 2D Euclidean geometry without mirror reflection (`det = +1`), there exist **exactly two** 1D periodic frieze symmetry groups along the strip axis: **`p1` (pure translation)** and **`p2` (180°-alternating half-turns)**. Every structurally distinct Big-Jump direction was implemented, tested independently, and either promoted or cleanly falsified on `DEV30`:

| Direction | Implementation | Independent E2E Verdict (`DEV30`, `300s × 3 CPU`) | Status |
| :--- | :--- | :--- | :---: |
| **Flat-Wall Multi-Scale + Seam-Melt + SLP** | `BOLT-Z Final` (`experiments/bolt_z300/`) | 90 pairs (3 seeds): `5W/80T/5L`, `83.8759%` (`-0.0736 pp` vs V1) | **Kept as Flat fallback** |
| **Big-Jump #1: Periodic-X (`p1`) + Pinned-Cap** | `experiments/periodic_x/` | `v2b/v2d` (seed 42): `3W/26T/1L`, `84.1198%` (`+0.3963 pp`); broke Oracle on `set_000465` (`90.35% -> n=35`) | **PROMOTED** |
| **Big-Jump #2: Pinned-Core End-Cap Flattener + `ExplPin`** | `periodic.rs` + `wallpaper_lib.py` | 100% valid (`0.000 mm` core drift); shaves `-60` to **`-193.1 mm`** (`set_000465`: `6151.75 -> 5958.63 mm`) | **PROMOTED** |
| **Big-Jump #3: Direct Fixed-Box `6000 mm` (`fixed_box.rs`)** | `experiments/bigjump_v3/fixed_box.rs` | **`0 / 33` conversions** (uniform affine contraction creates ~300 simultaneous overlaps, harder for GLS than localized seam compression) | **FALSIFIED & DROPPED** |
| **Big-Jump #4: 180°-Alternating Periodic-X (`p2`) + `OptCut φ*`** | `experiments/bigjump_v3/periodic_p2.rs` + `wallpaper_lib.py` | Beats `p1` on **16/29 families** (`+1.5` to `+3.98 pp`); `OptCut` shaves up to `-104.3 mm` pre-cap; broke Oracle on **`set_000650` (`90.55% -> n=17`, `90.09%` actual coverage!)** and **`set_000384` (`n=19`)** | **PROMOTED** |
| **Tri-Symmetry Router (`Flat + p1 + p2` + `OptCut` + `ExplPin`)** | `experiments/wallpaper_router/trial_wallpaper.py` (`wp2_router_optcut_explpin`) | **150-pair 5-seed confirmation:** **`10W/137T/3L`, `ΔN = +7`, `+0.1841 pp`, Pair 95% CI `[+0.007, +0.385]`, `P(>0) = 98.0%`, `0` invalid, `0` timeout, 3 unique Oracle breaches!** | **FINAL CHAMPION** |

---

## 2. Final 5-Seed Independent Confirmation (`bolt-z-wallpaper-confirm5`, `150` Pairs)

- **Run Tag:** `bolt-z-wallpaper-confirm5` (`manifest_sha256: 0d8cc9a675298af824b039012e7857a7bfca5072b73174bac4c8c51c4c136662`)
- **Seeds:** 3 shared seeds vs `BOLT-Z Final` (`42, 271828, 314159`) + 2 completely unseen seeds (`161803, 141421`) = **`150` pairs** (`450 CPU-hours` total, executed across 10 `geo-sweeps` accounts in `22m48s`, `0` failed jobs).
- **Artifact Report:** `bench/work/wallpaper_router/bolt-z-wallpaper-confirm5/report_confirm5.json`

### Overall & Split Results

| Split | Pairs | W / T / L (Heavy `<= -2`) | `ΔN` | Mean V1 | Mean Trial | `Δcov` | Pair 95% CI (`P>0`) | Family-Clustered 95% CI (`fP>0`) | Invalid / Timeout | `min_gap_lb` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **ALL 5 SEEDS** | **150** | **`10 / 137 / 3` (`0`)** | **`+7`** | `83.9765%` | **`84.1606%`** | **`+0.1841 pp`** | **`[+0.007, +0.385]` (`98.0%`)** | `[-0.039, +0.446]` (`94.1%`) | **`0 / 0`** | `1.004636 mm` |
| **Shared 3 Seeds** *(vs `BOLT-Z Final`)* | 90 | `7 / 81 / 2` (`0`) | `+5` | `83.9554%` | `84.1868%` | `+0.2315 pp` | `[-0.026, +0.535]` (`95.8%`) | `[-0.056, +0.559]` (`94.0%`) | `0 / 0` | `1.004636 mm` |
| *`BOLT-Z Final` (same 90 pairs)* | *90* | *`5 / 80 / 5` (`0`)* | *`+0`* | *`83.9494%`* | *`83.8759%`* | *`-0.0736 pp`* | — | — | *`0 / 0`* | *`1.006547 mm`* |
| **Unseen 2 Fresh Seeds** (`161803, 141421`) | 60 | `3 / 56 / 1` (`0`) | `+2` | `84.0082%` | `84.1213%` | `+0.1130 pp` | `[-0.074, +0.340]` (`83.1%`) | `[-0.099, +0.378]` (`79.1%`) | `0 / 0` | `1.006587 mm` |

- **Direct Gain Over `BOLT-Z Final` (exact same 90 pairs):** **`+0.3109 pp` higher absolute coverage** (`84.1868%` vs `83.8759%`) and **`+0.3051 pp` higher paired delta**, cutting losses from `5` down to `2` while increasing wins from `5` to `7` (`ΔN: 0 -> +5`).

### Per-Seed Consistency (Positive on 4/5 Seeds, Zero Losses on 3/5 Seeds)

| Seed | W / T / L | `ΔN` | Mean V1 | Mean Trial | `Δcov` | `min_gap_lb` |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `42` | `2 / 28 / 0` | `+2` | `84.0082%` | `84.2228%` | `+0.2146 pp` | `1.007907 mm` |
| `271828` | `3 / 27 / 0` | `+3` | `83.8497%` | `84.3995%` | `+0.5498 pp` | `1.004636 mm` |
| `314159` | `2 / 26 / 2` | `+0` | `84.0082%` | `83.9382%` | `-0.0700 pp` | `1.007978 mm` |
| `161803` *(unseen)* | `2 / 27 / 1` | `+1` | `84.0082%` | `84.1459%` | `+0.1376 pp` | `1.007254 mm` |
| `141421` *(unseen)* | `1 / 29 / 0` | `+1` | `84.0082%` | `84.0967%` | `+0.0885 pp` | `1.006587 mm` |

### Per-Group Breakdown (Positive on 4/5 Difficulty Groups)

| Group | Pairs | W / T / L | `ΔN` | Mean V1 | Mean Trial | `Δcov` |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **G0** | 30 | `6 / 22 / 2` | `+4` | `83.9347%` | `84.3276%` | **`+0.3929 pp`** |
| **G1** | 30 | `2 / 28 / 0` | `+2` | `84.6146%` | `84.8246%` | **`+0.2101 pp`** |
| **G2** | 30 | `0 / 29 / 1` | `-1` | `84.2885%` | `84.1445%` | `-0.1439 pp` |
| **G3** | 30 | `1 / 29 / 0` | `+1` | `82.0484%` | `82.3331%` | **`+0.2847 pp`** |
| **G4** | 30 | `1 / 29 / 0` | `+1` | `84.9965%` | `85.1732%` | **`+0.1767 pp`** |

---

## 3. Three Distinct Families Shattered the 660-Run All-Time Oracle Ceiling

Verified by unchanged `checker/checker.py` (`532d81a2...`) and `safety.margin_audit >= 1.0001 mm`:

1. **`set_000650` (Group G4, seed `271828`) — FIRST-EVER >90% ACTUAL CONTEST UTILIZATION (`90.0919%`)!**
   - `V1 = 16`, 660-run Oracle = `16` -> **`BOLT-Z-WALLPAPER = 17` (`+5.300 pp`, `gap_lb = 1.007898 mm`)**
   - Mechanism: Router selected **`p2` (`k = 1`)** at **`90.55%`** periodic density (`+3.29 pp` over Flat `87.26%`), `OptCut` unrolled to `6025.68 mm`, `ExplPin` flattened to **`5990.66 mm`** (`p3_track_p2_1`).
2. **`set_000384` (Group G0, unseen seed `161803`)**
   - `V1 = 18`, 660-run Oracle = `18` -> **`BOLT-Z-WALLPAPER = 19` (`+4.431 pp`, `gap_lb = 1.007254 mm`)**
   - Mechanism: Router selected **`p2` (`k = 1`)** at **`84.86%`** periodic density (`+3.24 pp` over Flat `81.62%`), `ExplPin` flattened `6060.18 -> 6006.62 mm`, Track B closed `<= 6000 mm`.
3. **`set_000465` (Group G1, seed `314159`)**
   - `V1 = 34`, 660-run Oracle = `34` -> **`BOLT-Z-WALLPAPER = 35` (`+2.518 pp`, `gap_lb = 1.008446 mm`)**
   - Mechanism: Router selected **`p1` (`k = 2`)** at **`90.26%`** periodic density (`+3.19 pp` over Flat `87.07%`), `ExplPin` shaved **`-193.12 mm`** (`6151.75 -> 5958.63 mm`, `p3_track_p1_1`).

**Plus 5/5 unanimous sweep on `set_000836` (G0):** `V1 = [32, 32, 32, 32, 32]` vs **`WALLPAPER = [33, 33, 33, 33, 33]`** (`+2.654 pp` on every single seed, driven by `p2` reaching `89.43%` vs Flat `85.90%` and `p1` `85.45%`).
