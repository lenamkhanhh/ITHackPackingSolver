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

---

## 4. `BOLT-Z-WALLPAPER v2.1` (`wp21_cleanfix`) — Zero-Failure Upgrade, Unseen BTC Generalization & Mode B/S Validation (`820` Additional Paired Runs)

Log telemetry from the 150-pair `confirm5` run uncovered **218 silent periodic failures** (`97×` `[squeeze_p2] verify failed -> y_bounds`, `97×` cold-start `Initial periodic/p2 solution is infeasible`, `24×` `[build_p2] verify failed -> gap_0.0000` from `m=±2` collisions when `max_piece_width > P`). Fixing all 3 root causes cleanly (`y_mirror = W` centered offset `y_offset = margin_y - HEIGHT_TRIM/2`, cold-start `LBFBuilder` widening + separation recovery in `periodic.rs`/`periodic_p2.rs`, and exact **5-copy `p2`** `m ∈ {-2,-1,0,+1,+2}` + `Mode S` `allow_180_flip` guard) drove silent failures from **`218 → 0` across all `820` new paired runs (`0` invalid, `0` timeout, `0` GHA job failures)**:

| Campaign (11-Account Weighted Fleet, `192` slots/wave) | Pairs | W / T / L (Heavy `≤-2`) | `ΔN` | Baseline → Trial | `Δcov` (Pair 95% CI, `P>0`) | Evidence JSON |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Ablation `wp2.1` (5 variants × `DEV30`, seed 42)** | 150 | Best: `wp21_multistart` `5/24/1` (`+0.6191 pp`, `set_000155` Oracle breach `21→22`); `wp21_cleanfix` `1/29/0` | — | `0/150` silent failures | — | `report_wp21_ablation_dev30.json` |
| **Falsification: `wp21_multistart` (`2×32s` + `rem_tax`, 5-seed `DEV30`)** | 150 | `11 / 130 / 9` (`0`) | `+2` | `83.9083% → 83.9421%` | `+0.0338 pp` (`[-0.205, +0.270]`, `60.7%`) | `report_wp21_confirm5_150pairs.json` |
| **NEW CHAMPION: `wp21_cleanfix` (6-seed `DEV30`)** | **180** | **`15 / 160 / 5` (`0`)** | **`+10`** | **`83.7773% → 84.0732%`** | **`+0.2959 pp` (`[+0.090, +0.534]`, `99.81%`)** | `report_wp21_cleanfix_confirm6_180pairs.json` |
| *— Exact same 5 seeds vs `wp2` (`+0.1841 pp`, `98.0%`)* | *150* | *`11 / 135 / 4` (`0`)* | *`+7`* | *`83.8086% → 84.0630%`* | *`+0.2543 pp` (`[+0.036, +0.503]`, `99.13%`)* | *(same file)* |
| *— Unseen 3 fresh seeds (`161803, 141421, 173205`)* | *90* | *`9 / 78 / 3` (`0`)* | *`+6`* | *`83.6893% → 84.0948%`* | *`+0.4055 pp` (`[+0.063, +0.809]`, `99.28%`)* | *(same file)* |
| **OUT-OF-SAMPLE: `UNSEEN_BTC30` (30 unseen BTC families × 3 seeds)** | **90** | **`14 / 74 / 2` (`0`)** | **`+12`** | **`83.7698% → 84.3196%`** | **`+0.5497 pp` (`[+0.216, +0.917]`, `99.95%`)** | `report_wp21_dev100_160pairs.json` |
| **`BTC60` (all 60 canonical BTC dev families, seed 42)** | 60 | `6 / 52 / 2` (`0`) | `+4` | `84.0217% → 84.2975%` | `+0.2758 pp` (`[-0.073, +0.652]`, `93.4%`) | `report_wp21_dev100_160pairs.json` |
| **Mode B `{0°, 180°}` (3-seed `DEV30`, `wp21_cleanfix` vs `wp21_flat_only`)** | 90 | `7 / 70 / 13` (`0`) | `-6` | `80.5573% → 80.1742%` | `-0.3831 pp` (`ori_ok = 90/90`) -> **Use `wp21_flat_only` for Mode B!** | `report_wp21_mode_bs_180pairs.json` |
| **Mode S `{0°}` (3-seed `DEV30`, `wp21_cleanfix` vs `wp21_flat_only`)** | 90 | `2 / 86 / 2` (`0`) | `+0` | `76.6473% → 76.6447%` | `-0.0026 pp` (`ori_ok = 90/90`) -> **Use `wp21_flat_only` for Mode S!** | `report_wp21_mode_bs_180pairs.json` |

**Key Takeaways:**
1. **`wp21_cleanfix` is the new Mode Z Champion:** Across **`270` paired BTC runs on `60` distinct families** (`DEV30 × 6` + `UNSEEN_BTC30 × 3`), it scores **`29W / 234T / 7L` (`0` heavy losses), `ΔN = +22`**, with **zero losses on 29/30 `DEV30` families** (`174` non-`set_000153` pairs: `15W/159T/0L`, `set_000465` broke Oracle on `2/6` seeds) and **`+0.5497 pp` (`P>0 = 99.95%`) on 30 completely unseen BTC families**.
2. **4th Unique Oracle Breach Discovered (`set_000155`, Group G2):** `V1 = 21`, 660-run Oracle = `21` -> **`22` (`+3.948 pp`, `gap_lb = 1.007532 mm` in ablation, `1.004603 mm` in confirm5)**, unlocked by eliminating `p2` `m=±2` and `y_bounds` discards.
3. **Per-Seed & Per-Group Detail (`wp21_cleanfix`, 6-seed `DEV30`, `manifest_sha256: c3223023...`):**
   - Seeds: `42` (`3/26/1`, `+0.4008 pp`), `271828` (`1/28/1`, `-0.0146 pp`), `314159` (`2/28/0`, `+0.1724 pp`), `161803` (`3/26/1`, `+0.4008 pp`), `141421` (`2/27/1`, `+0.3123 pp`), `173205` (`4/25/1`, `+0.5035 pp`).
   - Groups: `G0` (`4/27/5`, `-0.1156 pp` — all 5 losses on `set_000153`), `G1` (`6/30/0`, `+0.5604 pp`), `G2` (`1/35/0`, `+0.0856 pp`), `G3` (`4/32/0`, `+0.9490 pp`), `G4` (`0/36/0`, `+0.0000 pp`).
4. **Falsified Directions Added to Red List:** (a) Splitting Phase 1A `p1/p2` to `2 × 32s` multi-start degrades periodic density by `-0.31` to `-0.47 pp`; (b) penalizing `rem_tax` inside the Phase 2 gate misroutes `rem=1` families (`set_000153`) to Flat; (c) enabling periodic `p1/p2` under locked **Mode B `{0°, 180°}`** loses `-0.3831 pp` to 3-size `wp21_flat_only` (`7W/70T/13L`, `80.5573% → 80.1742%`) because `ExplPin` lacks continuous 360° rotation to flatten periodic overhangs.
5. **Active Evaluation Policy (BTC-Only + Mini Real-Garment Suite):** Legacy synthetic stress sets (NestBench / artificial polygon/disk generators) are retired as out-of-meta (`60/60` canonical BTC dev sets contain `0%` circles and real sewing-pattern polygons). Going forward, all solver benchmarking uses strictly **`BTC60` (`DEV30` + `UNSEEN_BTC30`, holding `val` BTC 30 untouched)** and the upcoming **Mini Real-Garment Suite** (`15–18` validated industrial garment cases) — see [`docs/CLAUDE_OPUS_RESEARCH_BRIEF.md`](../../docs/CLAUDE_OPUS_RESEARCH_BRIEF.md).
6. **Verified Production Mode Selection Matrix (superseded by Section 5 `v2.2` below):** Mode Z → `wp22_final_z`; Mode B/S exact-lock → `wp22_final_z` on real garments (Mode B) / `wp21_flat_only` on BTC & Mode S; Mode B/S with `±2°` grain tilt → `wp22_flat_tilt2`.

---

## 5. `BOLT-Z-WALLPAPER v2.2` (`wp22_final_z`) — 6-Seed `BTC60` Proof, Real GarmentCode Suite v2 & Round-2 Prototype Verdicts (`1,600+` Additional Paired Runs)

Integrating GHA log forensics with Claude Opus Round-2 research produced **`wp22_final_z`**, combining 4 surgical, non-invasive fixes inside `experiments/wallpaper_router/`:
1. **`tight_y_rescue`** (`wallpaper_lib.py`): Fixes the `tile_v2.py` `width - HEIGHT_TRIM` ceiling mismatch for `p2` strips, reducing silent `phase3_deep_rescue` failures from **`30/30 → 0/359`** and unlocking `Track B` on `p2`.
2. **`clean_flat_guard` + `wall_override_pp = 0.020`**: Prevents `p1_unr`/`p2_unr` from contaminating `flat_next_len` and accidentally shutting its own Phase 2 Wallpaper gate.
3. **`rem_rebuild_quick`** (Opus `need_rem_tile`): Rebuilds the remainder tile in Wall Phase 2 when the best existing tile is only the 2-second `quick1` tile — cutting `set_000153` losses in half (`3T/3L` across 6 seeds, `0` losses on `42/271828/314159`).
4. **`safe_deadline`** (`extra_dl = 5.0s`, `min_res_rem = 15.0s`, `r_pad = 4.5s`): Completely eliminates late `300.01s–300.08s` Step 3.3 timeouts across both 500-piece Mode Z strips and 10-angle Mode B tilt (`0/665` timeouts after fix!).

| Campaign (`300s × 3 CPU`, 11-Account Fleet, **`BTC60` + `Mini Garment v2` Only**) | Pairs | W / T / L (Heavy `≤-2`) | `ΔN` | Base → Trial | `Δcov` (Pair 95% CI, `P>0`, `fP>0`) | Evidence JSON |
| :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| **NEW ALL-TIME CHAMPION: `wp22_final_z` — Full `BTC60` × 6 seeds** *(3 orig + 3 fresh)* | **359** | **`44 / 305 / 10` (`0`)** | **`+34`** | **`83.7885% → 84.2079%`** | **`+0.4194 pp`** (`[+0.242, +0.604]`, **`P>0=100.00%`**, **`fP>0=99.96%`**) · `0` inv · `0` TO · **positive 6/6 seeds** | `report_wp22_final_z_btc60_6seed.json` |
| *— Fresh 3 unseen seeds (`577215, 662607, 173205`), all 60 BTC60* | *180* | *`23 / 152 / 5` (`0`)* | *`+18`* | *`83.7915% → 84.1927%`* | *`+0.4012 pp` (`[+0.180, +0.638]`, `P>0=100.00%`, `fP>0=99.84%`)* | *(same file)* |
| *— `DEV30` (6 seeds) / `UNSEEN_BTC30` (6 seeds)* | *179 / 180* | *`21/152/6` / `23/153/4`* | *`+15` / `+19`* | *`84.1560%` / `84.2595%`* | *`+0.4126 pp` (`99.97%`) / **`+0.4261 pp` (`100.00%`, `fP>0=99.89%`)*** | *(same file)* |
| **Real Garments `Mini Garment v2` · Mode Z (`wp22_final_z` vs `wp21_flat_only`)** | **54** | **`3 / 51 / 0` (`0`)** | **`+3`** | **`83.1777% → 83.5558%`** | **`+0.3780 pp`** (`P>0=95.48%`) · `0` losses · `0` TO · `54/54 ori_ok` · tied `-61.85 mm` | `report_mg18_v2_suite.json` |
| **Real Garments `Mini Garment v2` · Mode B exact `0°` (`wp22_final_z` vs `wp21_flat_only`)** | **54** | **`7 / 46 / 1` (`0`)** | **`+6`** | **`80.9092% → 81.7166%`** | **`+0.8075 pp`** (`[+0.119, +1.574]`, **`P>0=98.88%`**) · Group C **`6W/12T/0L (+2.2935 pp)`** | `report_mg18_v2_suite.json` |
| **Grainline Tilt `±2°` (`wp22_flat_tilt2`, `safe_deadline`) · `DEV30` Mode S** | **90** | **`27 / 63 / 0` (`0`)** | **`+27`** | **`76.5240% → 78.0261%`** | **`+1.5021 pp`** (`[+0.977, +2.098]`, **`P>0=100.00%`**, `fP>0=100.00%`) · `0` TO · `90/90 ori_ok` | `report_wp22_tilt_bs_dev30.json` |
| **Grainline Tilt `±2°` (`wp22_flat_tilt2`, `safe_deadline`) · `DEV30` Mode B** | **90** | **`17 / 71 / 2` (`0`)** | **`+15`** | **`80.3864% → 81.0680%`** | **`+0.6815 pp`** (`[+0.311, +1.082]`, **`P>0=99.98%`**, `fP>0=99.97%`) · `0` TO · `90/90 ori_ok` | `report_wp22_tilt_bs_dev30.json` |
| **Grainline Tilt `±2°` (`safe_deadline`) · `Mini Garment v2` Mode B** | 54 | `6 / 45 / 3` (`0`) | `+3` | `80.9778% → 81.5855%` | `+0.6077 pp` (`P>0=89.58%`) · `0` TO · `54/54 ori_ok` | `report_mg18_v2_suite.json` |
| **Falsified: Opus `wp22_bigfirst` (Group C `Mini Garment v2`, 3 fresh seeds)** | 36 | `1 / 33 / 2` (`0`) | `-1` | `79.8771% → 79.7110%` | `-0.1662 pp` (`P>0=34.72%`), tied `+32.86 mm` worse → **NO-GO** | `report_wp22_opus_r2_and_ablations.json` |
| **Falsified: Opus `wp22_cavity` vs `wp21_cleanfix` (4 DEV30 × 3 fresh seeds)** | 24 | H2H: `0 / 12 / 0` | `+0` | `83.8634% = 83.8634%` | `0/11` cavity repairs (`-110.8` to `-574.4 mm` longer) → **NO-GO** | `report_wp22_opus_r2_and_ablations.json` |

**Final Round-2 Conclusions:**
- **`wp22_final_z` dominates both `BTC60` (`+0.4194 pp`, `P>0=100.00%`, `fP>0=99.96%`, `0` losses on `55/60` families) and `Mini Real-Garment Suite v2` (`+0.3780 pp` `0L` in Mode Z; `+0.8075 pp` `7W/1L` in exact-lock Mode B — beating even `±2°` tilt on real garments!).**
- **Both `wp22_bigfirst` (two-stage big-first) and `wp22_cavity` (interior cavity ruin-and-recreate) are decisively falsified on GHA (`NO-GO`)**, kept strictly opt-in for reproducibility only.
- **If the finals permits `±1°`–`±2°` grainline tolerance under Mode B/S, `wp22_flat_tilt2` (with `safe_deadline`) unlocks `+0.68 pp` to `+1.50 pp` with `0` timeouts and `100%` orientation compliance.**
