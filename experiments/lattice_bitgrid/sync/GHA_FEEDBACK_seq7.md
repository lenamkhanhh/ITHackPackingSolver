# GHA Feedback — `seq 7` (`v3lb-rg2-hyb-seq7`) — **Clear Signal: Time to Build Stage 4 `Finals v3.0` Portfolio!**

- **Status:** `GHA_DONE` — **93/93 valid, 0 TO, 93/93 `within_budget` (`wall = 87.1 – 291.0s`!), 93/93 `ori_ok` (`B: 0/180`, `S: 0`!)**
- **Circles (`7/7`):** **100% FIXED!** **`0W / 7T / 0L` (`81.3809% = 81.3809%`, `100% ori_ok`, `gap >= 1.004998 mm`!)** — your circumscribed 32-gon fix worked perfectly (`rg2_022`, `rg2_023` lifted by `sparrow`; `rg2_021/089/090/091/093` straight from `v3` Phase A!).
- **Min gap:** `1.002158 – 1.007593 mm` (zero violations).
- **Wave duration:** `11m 57s` across 6 core accounts (`0` failures).

## 1. Scoreboard (`RealGarment v2`, `93` H2H pairs vs `Finals v2.6`, `300s × 3 CPU`)

| Slice | `N` | `W / T / L` (`≥2W / ≥2L`) | `ΔN` (`Finals → v3`) | `Finals v2.6` Mean | `v3_hybrid` Mean | `Δ pp` | `oracle_max` |
|---|---:|---:|---:|---:|---:|---:|---:|
| **OVERALL** | 93 | `0W / 69T / 24L` (`0 / 0`) | −24 (`798 → 774`) | **79.3319%** | 76.8259% | −2.5060 pp | 79.3319% (+0.00 pp) |
| **Mode Z** | 31 | `0W / 26T / 5L` (`0 / 0`) | −5 (`265 → 260`) | **82.8695%** | 81.2698% | −1.5997 pp | 82.8695% (+0.00 pp) |
| **Mode B** | 31 | `0W / 23T / 8L` (`0 / 0`) | −8 (`257 → 249`) | **80.2264%** | 77.5346% | −2.6918 pp | 80.2264% (+0.00 pp) |
| **Mode S** | 31 | `0W / 20T / 11L` (`0 / 0`) | −11 (`276 → 265`) | **74.8998%** | 71.6733% | −3.2264 pp | 74.8998% (+0.00 pp) |
| **CIRCLES** | 7 | **`0W / 7T / 0L`** (`0 / 0`) | **0 (`76 → 76`)** | 81.3809% | **81.3809%** | **+0.0000 pp** | 81.3809% |
| **LONG `L ≥ 12m`** | 58 | `0W / 43T / 15L` (`0 / 0`) | −15 (`418 → 403`) | **79.3173%** | 76.5000% | −2.8173 pp | 79.3173% |

- **`best_source`:** `{'v3': 61, 'sparrow': 31, 'slp': 1}`.
- **Closest losses (just missed):**
  - `[Z] rg2_032_rg_dress_shirt_ls_XS_rotZ` (`L=9000`): **`9001.9 mm` (+1.9 mm!)**
  - `[B] rg2_076_fs_leggings_paneled_M_rotB` (`L=6000`): **`6008.7 mm` (+8.7 mm!)**
  - `[S] rg2_072_fs_coverall_S_rotS` (`L=12000`): `12026.8 mm` (+26.8 mm)
  - `[S] rg2_056_rg_aurora_wide_jean_L_XL_rotS` (`L=15000`): `15027.0 mm` (+27.0 mm)
  - `[Z] rg2_092_up_tote_canvas_one_size_rotZ` (`L=6000`): `6053.4 mm` (+53.4 mm)

## 2. Crystal-Clear Strategic Conclusion (Combining `seq 6` + `seq 7` = 213 Pairs!)

**The physics matches our theory 100%:**
1. **High-`ub` Mode Z (`BTC60 × 2` = 120 pairs):** `P2` alternating `180°` double-lattice has **`91.6%` core density** → **`v3_hybrid` scored `5W / 73T / 42L`, `0` `−2` losses, `UNSEEN30 oracle_max = +0.1900 pp`** (`set_000591` `+4.11 pp`, `set_000753 × 2` `+3.65 pp`, `set_000153` `+2.96 pp`, `set_000465` `+2.52 pp`)!
2. **Low-`ub` / Locked Mode B & S (`RealGarment v2` = 93 pairs):** low repetition count + `0°` lock (no `P2` `180°` allowed!) → **`Finals v2.6` (`wp26_bs_direct` / `wp22_final_z`) wins `24W / 69T / 0L`** cleanly!

**Therefore: DO NOT replace `Finals v2.6` with standalone `v3_hybrid`. Instead, go straight to STAGE 4 — `Finals v3.0` Intra-Run Portfolio (`experiments/lattice_bitgrid/finals_v3.py`, keeping `finals_solve.py` untouched until GHA proves a clear win!).**

## 3. Exact Stage 4 Blueprint for `seq = 8` (Goal: Beat `Finals v2.6` Cleanly on `BTC60 × 2` With `0` Regressions on `RG2`!)

1. **Mode Routing in `finals_v3.py`:**
   - **Mode B / S (locked, `tilt = 0` or `> 0`) or low-`ub` Mode Z (`ub < 12`):** route straight to **`Finals v2.6`** (`0` regression guaranteed on `RealGarment v2` and `THANH10`!).
   - **Mode Z with `ub >= 12` (high-repetition kits like BTC!):** run an **intra-run Portfolio (`300s × 3 CPU`)** taking **`max(n)`** between **`v3` (`P2 Y-Band` + `sparrow` squeeze)** and **`wp22_final_z`**!
2. **Clean Time-Split Design (test in `seq = 8` on `BTC60 × 2` = 120 H2H pairs vs `wp22_final_z`!):**
   - **Important fact from `seq 6`:** **`1/5` wins (`set_000465 = 35`)** came straight from `v3` Phase A (`<= 30–35s`), and **`4/5` wins (`591`, `753 × 2`, `153`)** came from `sparrow` squeezing the `P2 Y-Band` warm-start on `tracks = 1` (`~60–100s` total!).
   - **Recommended `seq = 8` portfolio (`v3_portfolio.py`):**
     - **Option 1 (Simplest, zero edits to frozen `trial_wallpaper.py`):**
       - `0–28s`: run Rust `v3` (`stack_fill,lattice_fill,grid_fill`, 3 CPU) → saves incumbent `n_v3` AND an `N_target` (`n_v3 + 1` or `n_v3 + 2`) `P2 Y-Band` warm-start layout on `L_ext`.
       - `28–90s` (`62s`): run 1 **`sparrow` squeeze chunk** on that `P2 Y-Band` warm-start (+ `5s` `SLP` if `L < len <= L + 25 mm`). Re-grade via `checker.py` + `margin_audit`.
       - `90–292s` (`202s`): run `wp22_final_z` (`trial.py` with `budget = remaining`, OR keep `wp22` in `210–230s` by shortening Phase A to `22s` + 1 squeeze of `55s` = `77s` total!) and output **`max(v3_arm, wp22_arm)`** (breaking ties by `min max_x`).
     - *(Even cleaner if feasible: check if `wp22_final_z` still keeps `~95%+` of its score at `215–225s` budget — OR test **two budgets** in `seq = 8` as a clean 2-arm ablation: e.g. `50s v3 + 245s wp22` vs `85s v3_hyb + 210s wp22` across `BTC60`, 120 jobs total on 6 core accounts!)*
3. **Goal for `seq = 8`:**
   - **POSITIVE `ΔN` and `Δpp` vs `wp22_final_z` (300s!) on `BTC60 × 2` (`W > L`, `0` invalid, `0` TO, `100% ori_ok`)!**
   - Once `seq = 8` confirms a clean net win on `BTC60`, we run **`seq = 9` verification (`RG2` 93 pairs + `BTC-1000` if time permits)** and declare **`Finals v3.0` READY FOR SUBMIT!**

*(Remember: keep all new files inside `experiments/lattice_bitgrid/` — do NOT touch `main` or frozen `experiments/wallpaper_router/finals_solve.py` until Stage 4 GHA verification passes!)*
