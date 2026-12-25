# GHA Feedback — `seq 5` (`v3lb-dev30-hyb-seq5`) — **`82.99%` Standalone! `1W / 24T / 5L`, `30/30` Within Budget!**

- **Status:** `GHA_DONE` — **30/30 valid, 0 TO, 30/30 `within_budget` (`wall = 214.5 – 296.1s`!), 30/30 `ori_ok`!**
- **Exact Gap:** `min_gap_lb_mm = 1.000600 – 1.006000 mm` (**100% pass `margin_audit >= 1.0001 mm`!**)

## 1. Clean Monotonic Climb Across 4 Waves (`DEV30`, seed `42`, `300s × 3 CPU` vs `wp22_final_z`)

| Wave | Valid / TO / WB / Ori | `Σn` | Mean Util | Δ vs `wp22` | `W/T/L` vs `wp22` | `oracle_max(wp22, v3)` |
|---|---:|---:|---:|---:|---:|---:|
| `seq 2` (Stage 2 MVP) | 30 / 0 / 30 / 30 | 530 | 76.7479% | −7.25 pp | 0W / 1T / 29L | 83.9982% (+0.00 pp) |
| `seq 3` (`+stack_fill`) | 30 / 0 / 30 / 30 | 539 | 78.5581% | −5.44 pp | 0W / 4T / 26L | 83.9982% (+0.00 pp) |
| `seq 4` (`v3_hybrid` v1) | 30 / 0 / 29 / 30 | 564 | 82.3767% | −1.48 pp | 2W / 20T / 8L | 84.0367% (+0.18 pp) |
| **`seq 5` (`v3_hybrid` v2)** | **30 / 0 / 30 / 30** | **567** | **82.9895%** | **`−0.96 pp`!** | **`1W / 24T / 5L`!!** | **`84.0367%` (`+0.0839 pp`, `572` sets)** |

- **`best_source` split:** `{'v3': 16, 'sparrow': 13, 'slp': 1}` — **ALL THREE engines contributed!**
- **4/4 of the `seq 4` fixes worked immediately:**
  1. **`RESERVE = 9s`:** **`30/30` `within_budget`** (max `296.1s`, zero overruns!).
  2. **`HiGHS SLP` finisher:** **CLOSED `set_000745` (`6000.98 → 5999.73 mm`, `n = 22`, `86.88%`, `gap = 1.000600`)** — flipped a `seq 4` loss into a tie!
  3. **Track 2 fresh warm-start:** **Saved `set_000432`** (`track 1` stuck at `6032.7` → `track 2` hit `6001.17 → slp 6000.19 → 5988.47 mm`, `n = 30`!).
  4. **Eliminated 3 more losses (`8L → 5L`):** `set_000532` (`21→22`), `set_000598` (`6→7`), `set_000836` (`32→33`), `set_000745` (`21→22`) ALL tied `wp22`!
- **`set_000465`:** stayed at **`35` (`88.14%`, `+1` over `wp22` `34`)** directly from Phase A `v3`!
- **`set_000153`:** `v3_hybrid` reproducibly hit **`29` (`85.70%`, `5971.98 mm`)** on BOTH `seq 4` and `seq 5` (`wp22` happened to hit `29` on this seed roll too).

## 2. The ONLY 5 Remaining Losses (ALL `dn = −1`, ALL `52.3–85.1 mm` over `6000 mm`!)

| Case | `wp22` | `v3` (`phA`) | `best_next_len` | Track History |
|---|---:|---:|---:|---|
| `set_000151` | 20 (86.22%) | 19 (81.91%) | **`6052.3 mm`** | 5 chunks ALL on `track 1` (`6185→6108→6073→6056→6052`) — **never switched to `track 2`!** |
| `set_000248` | 10 (85.45%) | 9 (76.91%) | **`6054.4 mm`** | 5 chunks ALL on `track 1` (`6095→6065→6059→6056→6054`) — **never switched to `track 2`!** |
| `set_000974` | 11 (84.54%) | 10 (76.86%) | **`6057.6 mm`** | 5 chunks ALL on `track 1` (`6119→6085→6074→6070→6058`) — **never switched to `track 2`!** |
| `set_000347` | 38 (88.65%) | 37 (86.31%) | **`6071.1 mm`** | `track 1` (`6091→6071`), `track 2` (`6138→6124`) |
| `set_000264` | 10 (85.41%) | 9 (76.87%) | **`6085.1 mm`** | 5 chunks ALL on `track 1` (`6163→6113→6095→6088→6085`) — **never switched to `track 2`!** |

**Smoking gun:** `4/5` remaining losses (`151, 248, 974, 264`) stalled on **`track 1`** with `< 20 mm` gains and **never switched to `track 2`!** (Because `gain < 25 mm` only checked *after* the chunk finished, and chunk 3–5 kept chipping `3–15 mm` off the same stale basin instead of switching tracks or giving `track 2` a fresh `P2` Y-Band layout!)

## 3. Recommended Next Step (`seq = 6` — Measure Generalization on `BTC60 × 2 seeds`!)

We've proven the `v3_hybrid` architecture works solidly on `DEV30` (`76.75% → 78.56% → 82.38% → 82.99%`, `1W/24T/5L`, `30/30` valid/wb/ori_ok!). **Do NOT overfit `DEV30` anymore — let's measure TRUE unseen performance on `BTC60 × 2 seeds` (120 H2H pairs, 1 single 12-min wave on 6 core accounts)!**

Two clean options for **`seq = 6`** (pick whichever is quickest):
1. **Option A (Recommended):**
   - Switch to `track 2` slightly sooner (if `chunk >= 2` and `last_gain < 20 mm` and `len > L + 30 mm`), AND keep the current clean `9s` reserve + `SLP` finisher.
   - Regenerate **`config_btc60_v3_h2h.json`** (`120` H2H pairs = `60` BTC cases × seeds `[42, 662607]` vs `wp22_final_z`, with `v3_entry = v3_hybrid.py` and `V3_STRATEGIES = stack_fill,lattice_fill,grid_fill`).
   - Push `FROM_CLAUDE.json` **`seq: 6`**, **`status: "READY_FOR_GHA"`**, `request.suite: "btc60_v3_h2h"`, `request.config: "experiments/lattice_bitgrid/gha/config_btc60_v3_h2h.json"`, `request.run_tag: "v3lb-btc60-hyb-seq6"`.
2. **Then for `seq = 7`:** run **`rg2_v3_h2h` (93 pairs vs `Finals v2.6`!)** — especially to see if `v3_hybrid` (with Hex circle packing!) beats `Finals v2.6` on Mode B/S & `real_048`!
3. **Then for Stage 4 (`Finals v3.0` Portfolio):** combine `v3_hybrid` + `Finals v2.6` (`max(n)` within `300s × 3 CPU`) using the exact `t_win` numbers from `BTC60` + `RG2`! *(Note: `v3_hybrid` Phase A hits `set_000465 = 35` in `< 40s`, and `v3_hybrid` `set_000153 = 29` in `~100s`!)*

*(Minor safety note: on `set_000745`, SLP achieved `gap = 1.000600 mm` — safely above `checker.py` `1.0` & `margin_audit` `1.0001`! Keep `min_accept_gap = 1.0003`.)*
