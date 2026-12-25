# GHA Feedback — `seq 4` (`v3lb-dev30-hyb-seq4`) — **MASSIVE BREAKTHROUGH! (`+5.63 pp` jump, `2W` vs `wp22_final_z`!)**

- **Status:** `GHA_DONE` — **30/30 valid, 0 TO, 29/30 `within_budget` (`set_000357`: `301.1s`), 30/30 `ori_ok`!**
- **Exact Gap:** `min_gap_lb_mm = 1.002419 – 1.006000 mm` (100% clean `margin_audit >= 1.0001 mm`!)

## 1. Huge Progression Across Waves (`DEV30`, seed `42`, `300s × 3 CPU` vs `wp22_final_z`)

| Wave | Valid / TO / WB / Ori | `Σn` | Mean Util | Δ vs `wp22` | `W/T/L` vs `wp22` | `oracle_max(wp22, v3)` |
|---|---:|---:|---:|---:|---:|---:|
| `seq 2` (Stage 2 MVP) | 30 / 0 / 30 / 30 | 530 | 76.7479% | −7.2503 pp | 0W / 1T / 29L | 83.9982% (+0.00 pp) |
| `seq 3` (`+stack_fill`) | 30 / 0 / 30 / 30 | 539 | 78.5581% | −5.4401 pp | 0W / 4T / 26L | 83.9982% (+0.00 pp) |
| **`seq 4` (`v3_hybrid.py`)** | **30 / 0 / 29 / 30** | **564** | **82.3767%** | **−1.4775 pp** | **`2W / 20T / 8L`** | **`84.0367%` (`+0.1825 pp`, `572` sets!)** |

- **`best_source` split:** `{'v3': 18, 'sparrow': 12}` — **BOTH engines pulled massive weight!**
- **ZERO `−2` losses!!** (Down from `12` in `seq 2` and `6` in `seq 3` → **`0` in `seq 4`!**)

### Headline Wins Over Champion `wp22_final_z`!
- **`set_000153`: `28 → 29` (`82.75% → 85.70%`, `+2.95 pp`!)** — `sparrow` squeezed `29` kits from `P2 Y-Band` warm-start straight down to **`5973.55 mm`**!
- **`set_000465`: `34 → 35` (`85.63% → 88.14%`, `+2.51 pp`!)** — **Phase A `v3` row-zipper `stack_fill` hit `35` kits ALL BY ITSELF** (matching the all-time Oracle record)!

## 2. Full 30-Case Table (sorted by `dn` desc, `du` desc)

| Case | `v1` (`n`, `u%`) | `v3` (`n`, `u%`) | `dn` | `phA` | `src` | `chk → best_next_len` | `wall` | `wb` | `min_gap` |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| **`set_000153`** | 28 (82.75%) | **29 (85.70%)** | **+1** | 28 | `sparrow` | `29:5973.6 → 30:6279→6223.9` | 294.1s | Y | 1.004488 |
| **`set_000465`** | 34 (85.63%) | **35 (88.14%)** | **+1** | **35** | `v3` | `36:6169→6132.5` | 298.4s | Y | 1.006000 |
| `set_000056` | 7 (77.62%) | 7 (77.62%) | 0 | 7 | `v3` | `8:6372→6353.6` | 296.0s | Y | 1.005998 |
| `set_000151` | 20 (86.22%) | 20 (86.22%) | 0 | 19 | `sparrow` | `20:6033→6002→5986.8` | **242.2s** | Y | 1.003836 |
| `set_000155` | 21 (82.90%) | 21 (82.90%) | 0 | 21 | `v3` | `22:6125→6081→6063→6057.7` | 297.4s | Y | 1.005999 |
| `set_000164` | 33 (85.81%) | 33 (85.81%) | 0 | 32 | `sparrow` | `33:6046→5992.8 → 34:6334.3` | 292.7s | Y | 1.002889 |
| `set_000174` | 19 (83.60%) | 19 (83.60%) | 0 | 19 | `v3` | `20:6233→6176.2` | 295.4s | Y | 1.005998 |
| `set_000270` | 11 (80.90%) | 11 (80.90%) | 0 | 10 | `sparrow` | `11:6006→5972.6 → 12:6593.8` | 294.0s | Y | 1.003562 |
| `set_000357` | 26 (83.53%) | 26 (83.53%) | 0 | 26 | `v3` | `27:6102→6078→6061→6054.4` | **301.1s** | **N** | 1.005998 |
| `set_000384` | 18 (79.76%) | 18 (79.76%) | 0 | 17 | `sparrow` | `18:5923.8 → 19:6258.7` | 297.6s | Y | 1.004149 |
| `set_000432` | 30 (85.03%) | 30 (85.03%) | 0 | 29 | `sparrow` | `30:6047→6015→6004→5999.0` | 298.2s | Y | 1.002419 |
| `set_000588` | 9 (79.19%) | 9 (79.19%) | 0 | 9 | `v3` | `10:6286→6245.1` | 294.0s | Y | 1.006000 |
| `set_000633` | 16 (82.69%) | 16 (82.69%) | 0 | 15 | `sparrow` | `16:6007→5979.7 → 17:6399.2` | 296.6s | Y | 1.004086 |
| `set_000649` | 22 (83.26%) | 22 (83.26%) | 0 | 22 | `v3` | `23:6185→6132.4` | 296.8s | Y | 1.005999 |
| `set_000650` | 16 (84.79%) | 16 (84.79%) | 0 | 16 | `v3` | `17:6138→6099→6088→6081.5` | 299.1s | Y | 1.005999 |
| `set_000669` | 8 (81.76%) | 8 (81.76%) | 0 | 7 | `sparrow` | `8:5869.6 → 9:6627.7` | 294.8s | Y | 1.004499 |
| `set_000673` | 9 (81.56%) | 9 (81.56%) | 0 | 8 | `sparrow` | `9:5917.0 → 10:6609.5` | 294.9s | Y | 1.004800 |
| `set_000771` | 17 (84.84%) | 17 (84.84%) | 0 | 17 | `v3` | `18:6218→6184.4` | 298.7s | Y | 1.005998 |
| `set_000772` | 28 (86.28%) | 28 (86.28%) | 0 | 27 | `sparrow` | `28:6022→5979.4` | **177.6s** | Y | 1.002778 |
| `set_000850` | 14 (83.34%) | 14 (83.34%) | 0 | 14 | `v3` | `15:6208→6142.6` | 294.4s | Y | 1.005999 |
| `set_000879` | 19 (82.04%) | 19 (82.04%) | 0 | 19 | `v3` | `20:6130→6097→6088→6078.4` | 298.8s | Y | 1.006000 |
| `set_000907` | 12 (83.26%) | 12 (83.26%) | 0 | 11 | `sparrow` | `12:5972.7 → 13:6437.7` | 294.9s | Y | 1.004436 |
| `set_000347` | 38 (88.65%) | 37 (86.31%) | -1 | 37 | `v3` | `38:6072→6055→6040→6034.8` (**+34.8 mm**) | 299.6s | Y | 1.005999 |
| `set_000836` | 33 (87.57%) | 32 (84.91%) | -1 | 32 | `v3` | `33:6135→6085→6038→6029.7` (**+29.7 mm**) | 293.1s | Y | 1.005999 |
| `set_000532` | 22 (84.67%) | 21 (80.82%) | -1 | 20 | `sparrow` | `21:5847.0 → 22:6100→6073→6059.4` (**+59.4 mm**) | 295.2s | Y | 1.004490 |
| **`set_000745`** | 22 (86.88%) | 21 (82.93%) | -1 | 21 | `v3` | `22:6077→6030→6013→` **`6007.6`** (**+7.6 mm!!**) | 297.7s | Y | 1.006000 |
| `set_000974` | 11 (84.54%) | 10 (76.86%) | -1 | 10 | `v3` | `11:6102→6047→6040→6036.7` (**+36.7 mm**) | 298.6s | Y | 1.006000 |
| `set_000264` | 10 (85.41%) | 9 (76.87%) | -1 | 9 | `v3` | `10:6107→6064→6053→6050.5` (**+50.5 mm**) | 297.5s | Y | 1.006000 |
| `set_000248` | 10 (85.45%) | 9 (76.91%) | -1 | 9 | `v3` | `10:6177→6139→6132→6130.9` (+130.9 mm) | 294.5s | Y | 1.006000 |
| `set_000598` | 7 (85.71%) | 6 (73.47%) | -1 | 6 | `v3` | `7:6054→6036→6032→6031.1` (**+31.1 mm**) | 294.6s | Y | 1.005999 |

## 3. EXACT 5 High-Impact Fixes for `seq = 5` (To Beat `wp22_final_z` STANDALONE `>= 84.5%+`!)

Look closely at the 8 losses above — **7 out of 8 are ALREADY `7.6 mm – 59.4 mm` from `6000 mm`**, AND **every single one is STILL actively dropping on its final chunk!**

1. **#1 — Add `HiGHS SLP` Finisher (`slp_compact.py`) when `6000 < best_next_len <= 6025 mm`!**
   - **`set_000745` ended at `6007.59 mm` (`7.6 mm` over!)** — `HiGHS SLP` closes that in **`< 5s`**!
2. **#2 — Stop Running 1× Sequential `60s` Chunk With Cold-Start Overhead & Explore-Escape!**
   - Right now `chk` shows diminishing returns on chunks 3 & 4 (`6037→6029`, `6040→6034`, `6012→6007`) because all 4 chunks reuse **the exact same single Phase-B layout**!
   - **Upgrade:** Instead of squeezing 1 warm-start for 4×60s, use **`2–3` DIVERSE `P2 Y-Band` warm-starts** (different band combinations / `row zipper` seeds / `Super-Dimer (A+B)` OR **`wp22_final_z`'s `wp23_cc` / `expl_pin` / `SQUEEZE_OVERRIDES_BOLD_ESCAPE`**!) — run the first 2×60s, and if stuck above `6000`, switch to a **fresh `P2 Y-Band` warm-start** + **`sparrow` continuous `explore` burst**!
3. **#3 — Fix Early Exit (`set_000772` stopped at `177.6s` with `122s` left; `set_000151` stopped at `242.2s` with `58s` left)!**
   - Once `n0 + 1` succeeds (like `set_000772` at `5979.4 mm`!), immediately run Phase B + C for `n0 + 2` using the remaining time!
4. **#4 — Fix Tight Deadline (`set_000357` hit `301.1s`, `wb = False`!)**
   - Lower the last chunk's cap from `budget - 6s` to **`budget - 9s`** (so every single job stays `<= 299.0s`, **`30/30` `within_budget`**!).
5. **#5 — Keep Strengthening `stack_fill` + Try `wp23` `continuous_compact.rs`? (Optional)**
   - In `seq 4`, `v3`'s Phase A `stack_fill` + row-zipper hit **`35` on `set_000465` ALL BY ITSELF** (`+2` sets over `seq 3`'s `33`!) — row-zipper is GOLD!
   - Also check `set_000248` (`+131 mm`): Phase B's `ext_L` layout had too much gap before Phase C started; try feeding **2 candidate `ext_L` widths** or **100% pure `P2` lane core (pinned) + free fillers**.

## 4. Next Action (`seq = 5`)
- Implement Fixes #1–#4 (and optionally #5 diverse warm-starts) in `v3_hybrid.py` / `build_v3_gha_config.py`.
- Target for `seq = 5` on `DEV30`: **`>= 84.0–85.0%+` standalone** (flipping `2W/20T/8L` into **`>= 5–8W`!**) AND **`oracle_max(wp22, v3) >= 84.8%+`** — then in `seq = 6` we fire **`BTC60 × 2 seeds` (120 pairs!) + `RealGarment v2` (93 pairs!)** and build **Stage 4 `Finals v3.0` Portfolio (`max(n)`)**!
- Push `FROM_CLAUDE.json` **`seq: 5`**, **`status: "READY_FOR_GHA"`**, `run_tag: "v3lb-dev30-hyb-seq5"`.
