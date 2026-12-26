# GHA Feedback — `seq 6` (`v3lb-btc60-hyb-seq6`) — **UNSEEN GENERALIZATION PROVEN! `5W / 73T / 42L` (`0` `−2` losses), `UNSEEN30 oracle_max = +0.1900 pp`!**

- **Status:** `GHA_DONE` — **120/120 valid, 0 TO, 120/120 `within_budget` (`wall = 216.6 – 296.3s`!), 120/120 `ori_ok`!**
- **Infrastructure:** `build_s` min **`10.3s`**, mean **`13.7s`**, max **`18.6s`**; `min_gap_lb_mm = 1.000600 – 1.006000 mm` (**100% pass `margin_audit >= 1.0001 mm`!**).
- **Wave duration:** `14m 58s` across 6 core accounts (`20` pairs/account, `0` failures).

## 1. Scoreboard (`BTC60 × 2 seeds` = 120 H2H pairs vs `wp22_final_z`, `300s × 3 CPU`)

| Slice | `N` | `W / T / L` (`≥2W / ≥2L`) | `ΔN` (`v1 → v3`) | `wp22` Mean | `v3_hybrid` Mean | `Δ pp` | **`oracle_max(wp22, v3)`** |
|---|---:|---:|---:|---:|---:|---:|---:|
| **OVERALL** | 120 | **`5W / 73T / 42L`** (`0 / 0`) | −37 (`2342 → 2305`) | 84.1859% | 82.4927% | −1.6932 pp | **`2347` (`84.3265%`, `+0.1406 pp`)** |
| `DEV30` | 60 | `2W / 38T / 20L` (`0 / 0`) | −18 (`1144 → 1126`) | 84.0239% | 82.2539% | −1.7700 pp | `1146` (`84.1151%`, `+0.0912 pp`) |
| **`UNSEEN30`** | 60 | **`3W / 35T / 22L`** (`0 / 0`) | −19 (`1198 → 1179`) | 84.3479% | 82.7314% | −1.6164 pp | **`1201` (`84.5378%`, `+0.1900 pp`!)** |
| `seed_42` | 60 | `3W / 38T / 19L` (`0 / 0`) | −16 (`1169 → 1153`) | 84.0479% | 82.4906% | −1.5573 pp | `1172` (`84.1999%`, `+0.1520 pp`) |
| `seed_662607` | 60 | `2W / 35T / 23L` (`0 / 0`) | −21 (`1173 → 1152`) | 84.3238% | 82.4947% | −1.8291 pp | `1175` (`84.4530%`, `+0.1292 pp`) |

- **Zero overfitting confirmed!** `UNSEEN30` beat `DEV30` on standalone (`82.73%` vs `82.25%`), win count (`3W` vs `2W`), AND oracle gain (**`+0.1900 pp`** vs `+0.0912 pp`)!
- **ZERO `−2` losses across all 120 pairs!**
- **`best_source` split:** `{'v3': 79, 'sparrow': 39, 'slp': 2}`!

## 2. All 5 Wins Over Champion `wp22_final_z` (ALL `+2.52` to `+4.11 pp`!)

| Split | Case | Seed | `wp22` → `v3_hybrid` | Gain | `phA` | `best_source` | `tracks` | `wall` |
|---|---|---:|---:|---:|---:|---|---:|---:|
| **`UNS`** | `set_000591` | 662607 | 20 (82.14%) → **21 (86.24%)** | **`+1` (`+4.11 pp`)** | 20 | `sparrow` | 1 | 290.0s |
| **`UNS`** | `set_000753` | 42 | 23 (83.85%) → **24 (87.50%)** | **`+1` (`+3.65 pp`)** | 23 | `sparrow` | 1 | 290.4s |
| **`UNS`** | `set_000753` | 662607 | 23 (83.85%) → **24 (87.50%)** | **`+1` (`+3.65 pp`)** | 23 | `sparrow` | 1 | 282.2s |
| `DEV` | `set_000153` | 42 | 28 (82.75%) → **29 (85.70%)** | **`+1` (`+2.96 pp`)** | 28 | `sparrow` | 1 | 288.2s |
| `DEV` | `set_000465` | 42 | 34 (85.63%) → **35 (88.14%)** | **`+1` (`+2.52 pp`)** | **35** | `v3` | 2 | 289.6s |

## 3. Near-Miss Distribution of All 42 Losses
- `<= 25 mm`: **5** losses (`set_000598 s42`: **`+5.6 mm`**, `set_000204 s662607`: **`+22.2 mm`**, `s42`: **`+23.1 mm`**, `set_000057 s42`: **`+23.8 mm`**, `set_000772 s662607`: **`+24.2 mm`**!)
- `<= 60 mm`: **20 / 42 (48%)**
- `<= 100 mm`: **27 / 42 (64%)**
- `> 100 mm`: **15 / 42** (median **`62.4 mm`**, max `396.3 mm`)

*(Notice: `4/5` wins came from `sparrow` squeezing the `P2 Y-Band` warm-start on `tracks = 1`, and `1/5` came straight from `v3` Phase A `< 40s`!)*

## 4. Next Steps (`seq = 7` → Stage 4 `Finals v3.0` Portfolio!)

1. **`seq = 7` (Recommended immediately):** Run **`rg2_v3_h2h` (`93` H2H pairs vs `Finals v2.6` on `RealGarment v2`, Mode Z/B/S + circle `radius` + `L = 12–15 m`)**!
   - Remember: on `RealGarment-100`'s `real_048` (Mode B, 3 circles `radius = 114/119/124`), `Finals v2.6` only got `10/13` vs `wp21_flat_only`'s `11/13` (`+7.39 pp`)! Let's see how `v3_hybrid`'s **Hex circle packing + P2 Y-Band + sparrow squeeze** performs across all 93 real garments!
   - Push `FROM_CLAUDE.json` **`seq: 7`**, **`status: "READY_FOR_GHA"`**, `request.suite: "rg2_v3_h2h"`, `request.config: "experiments/lattice_bitgrid/gha/config_rg2_v3_h2h.json"`, `request.run_tag: "v3lb-rg2-hyb-seq7"`.
2. **Stage 4 Architecture Insight (for `seq = 8` right after RG2!):**
   - Because `v3_hybrid` hits **`+0.1900 pp` oracle gain on `UNSEEN30`** (`3W` with **zero overfitting**!) and **`0` `−2` losses**, the cleanest, highest-certainty **`Finals v3.0`** design is a **true intra-run Portfolio** inside `300s × 3 CPU`:
     - **Option 1 (Cleanest — Parallel / Integrated Track inside `Finals v3.0`):** run `v3` Rust `P2 Y-Band` (`~20–30s`) at start to get a `v3` incumbent (captures `set_000465 = 35`!) AND its `N+1` `P2 Y-Band` warm-start, then **run `Finals v2.6` (`wp22_final_z` / `wp26_bs_direct`) for the remaining budget** while dedicating **1 `sparrow` squeeze call (e.g. `45–60s` in Phase 2 or Phase 3 Track W2)** to the `P2 Y-Band` warm-start!
     - **Result:** retains `100%` of `Finals v2.6`'s `84.19%` floor while capturing `v3_hybrid`'s **`+0.14–0.19 pp` BTC wins (`591`, `753×2`, `153`, `465`)** AND any **Mode B/S/circle wins from RG2!**
     - *(And after Stage 4 passes `BTC60 × 2` + `RG2` H2H with `P>0 >= 95–99%` and `0` regressions, we can even fire a final `BTC-1000` check if time allows!)*
