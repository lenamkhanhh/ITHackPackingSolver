# Handoff Master Plan — Claude Opus E2E Tonight (Finals Score Maximization)

**Date:** 2026-12-24 (evening, VN time)
**Base repo state:**
- `origin/main` @ `0c4ae9e` (`wp22_final_z` proven champion + `wp23_cc_p33` + teammate PR #8 **`RealGarment-100`**).
- `origin/research/wp23-e2e-tonight` @ `b0458fd` (Opus's `wp23_cc_p33x` = tight relief + Phase 4a tail, `P3_screen` knob sweep, and **`wp23-cc-p33-v1` 54-pair wave ALREADY COMPLETED `success` on all 6 core accounts** under `WP23_ARTIFACT_KEY`).

> **Goal:** Run E2E autonomously tonight to **maximize final packing score** (`N` sets & coverage %) across **Mode Z (`BTC60`) AND real CAD garments across Mode Z / B / S (`RealGarment-100` clean subset)**, then leave a single clean, verified champion + report ready for submission.

---

## 0. Current Ground Truth (Do Not Re-Verify or Re-Run)

### 0.1 Proven Champion on `main` (`wp22_final_z`)
| Benchmark | Result (`wp22_final_z` vs `V1-300s`) | Validity |
|---|---|---|
| **Full `BTC-1000` (`seed=42`, 300s × 3 CPU)** | **`83.9298%` (`19,458` sets, `+79` sets vs V1-300s, `+222` sets vs V1-120s)**; `112W / 855T / 33L`; `+0.3160 pp` (`P>0 = 100.00%`); **positive 4/4 splits** (`dev`, `val`, `test_locked`, `btc_other`); max `90.87%` | `1000/1000` valid, `0` timeout, `0` heavy loss |
| **`BTC60 × 6 seeds` (359 pairs)** | **`84.2079%`** (`+0.4194 pp`, `44W / 305T / 10L`, `ΔN = +34`, `P>0 = 100.00%`, positive 6/6 seeds) | `100%` valid |
| **`Mini Garment v2` Mode B exact `0°/180°`** | **`+0.8075 pp`** (`7W / 46T / 1L`, `P>0 = 98.88%`; Group C `6W / 0L`, `+2.2935 pp`) | `100%` valid |
| **`DEV30` Grainline Tilt `±2°` (`wp22_flat_tilt2`, opt-in only)** | Mode S **`+1.5021 pp` (`27W/63T/0L`)**; Mode B **`+0.6815 pp` (`17W/71T/2L`)** | `100%` valid |

### 0.2 Proven Rust Compactor (`experiments/wp23_opus_rust/continuous_compact.rs`)
- Linux GHA (`wp23-cc-z`, 36 pairs): **`19/20` calls improved**, mean `−11.78 mm`, max `−57.27 mm`, `3` direct `< 6000 mm` wins, `0` invalid, `0` timeout.
- Failed only when placed at Step 3.00 (`max=6` starved Track W/B → `0W/16T/2L`).
- Fixed in **`wp23_cc_p33`** (Step 3.3 after Track W/B, `max=2`, `reach=50 mm`, `smart_track_a=True`) and **`wp23_cc_p33x`** (+ `tight_relief=0.0048` on `≤ L+16 mm` + Phase 4a `p4_cc_final` tail).
- **`wp23-cc-p33-v1` (54 pairs on 6 core accounts, `WP23_ARTIFACT_KEY`) ALREADY FINISHED `success` on all 6 repos at 17:46 VN!** Do **NOT** re-dispatch it — go straight to `collect` + `h2h_report.py` on your machine (which holds `wp23-artifact-20261224.key`).
- Note: a duplicate `wp23-cc-p33-v1b` wave was cancelled immediately, so all 6 core accounts are **100% idle** right now.

### 0.3 Teammate's New `RealGarment-100` Dataset (`origin/main @ 0c4ae9e`) — Audit Findings
- **Quality:** Visually verified (`RealGarment-100/Individual-18/all_18_overlays_proof.png`) + automated audit on all 100 `RealGarment-100/real_*.json` files:
  - **Genuine real-world garment CAD shapes** (jeans, blazer, dress, denim/field jackets, cargo pants, raglan shirt, trousers, shorts, vest, bucket hat).
  - **`0 / 100` invalid polygons**, **`0 / 100` oversize pieces**, balanced **`Z=33 / S=34 / B=33`**.
  - Each JSON includes top-level `"rotation": "Z" | "B" | "S"`.
- **2 Critical Catch / Filter Rules (MUST APPLY):**
  1. **HARD CRASH — EXCLUDE `real_073_denim_jacket_full_S_M_rotS.json`:** crashes official `checker/checker.py` with `Expected 1..30 piece types` (it has `> 30` distinct piece types). **Never edit `checker.py`** — simply exclude `real_073` from runs.
  2. **LOW `ub` QUANTIZATION ON `23 / 100` CASES:** All 100 files use `L = 6000 × 1500 mm`, so multi-size bundles (`S_M_L`, `M_L_XL`) consume 25–56% of the sheet (`2` cases have `ub = 1`, `23` cases have `ub ≤ 3`).
  - **Clean Ready-to-Benchmark Subset (`RG76`):** Exclude `real_073` AND `ub ≤ 3` → **`76` clean, realistic CAD garment cases (`ub ≥ 4`)** spanning Mode Z, Mode B, and Mode S!

### 0.4 Retired NO-GO List (NEVER Waste GHA Time Retrying These)
- `wp23_p3smart` (`+0.02 pp` noise tie)
- `wp24_wall_cont` (continuous 360° inside Phase 1/2 dropped periodic core density `−0.93 pp`)
- `wp24_slide_win` (`1/60` hit, `0` gain)
- `wp22_bigfirst`, `wp22_cavity`, `Fixed-Box`, `SLP 10s`, `univ_pincap`, `flat_multi_k`

---

## 1. Strict Rules (5 Red Laws + Fleet Protection)

1. **NEVER modify:** `checker/checker.py` (SHA-256 `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`), `solver/safety.py` (`margin_audit >= 1.0001 mm`), `jagua-rs` core, `solver/solve.py`, `experiments/hybrid_v1/`, `experiments/bolt_z300/*`, `bench/splits/manifest.jsonl`.
2. **NEVER open, inspect, or tune on:** `bench/data/locked/` (`test_locked`) or `bench/data/val/` (holdout). Only develop/select on `DEV30`, `BTC60` (`bench/data/dev/`), `Mini Garment v2`, and `RealGarment-100` (`RG76`).
3. **NEVER use** retired synthetic datasets (Vinh `lt_*`, BoundStress, NestBench).
4. **NEVER print, log, or commit** `MVP_ARTIFACT_KEY`, `WP23_ARTIFACT_KEY`, or any PAT/token. Keep using `--secret-name WP23_ARTIFACT_KEY --key-filename wp23-artifact-20261224.key` (your machine has that key file) + `GIT_CONFIG` `http.postBuffer=524288000`.
5. **GHA Fleet Safety:**
   - **6 core accounts (`120` slots/wave — default for all waves `≤ 120` jobs):**
     `lenamkhanhh,KenGieth,lenamkhanh070820072-cloud,thegayaic-cpu,user07080403-lab,wibulord2k7`
   - **2 ramp accounts (`+22` slots max = `142` total — ONLY use if a wave genuinely needs `121–142` jobs, capped at `11` each):** `khanhdz36667`, `Nhan-cpp`.
   - **3 DISABLED accounts (NEVER USE):** `huypham1042007-alt`, `KhangCloudOps`, `SkyHappyyy`.
   - **Sequential waves only:** NEVER dispatch a new wave while the previous wave is still running on those accounts.
   - Keep `scripts/test_mini_garment.py:128` literal (`"length < best_e[0] <= length + 45.0"`) intact.

---

## 2. Exact E2E Autonomous Execution Plan (Step-by-Step Decision Tree)

### Stage 0 — Sync `origin/main` & Collect `wp23-cc-p33-v1` (2 min, 0 GHA cost)
1. On branch `research/wp23-e2e-tonight`, merge `origin/main` (`git fetch origin && git merge --no-ff origin/main`) so you have `RealGarment-100/` + this handoff doc locally with zero conflicts.
2. Run `collect` + `h2h_report.py` on the **already-finished** `wp23-cc-p33-v1` (`54` pairs):
   - Produce BOTH `results/wallpaper_router/report_wp23_cc_p33_v1.json` (`wp22_final_z` vs `wp23_cc_p33x`) AND `results/wallpaper_router/report_wp23_cc_p33_v1_p33.json` (`wp22_final_z` vs `wp23_cc_p33`).
3. Inspect `wp23_cc` telemetry in `events.jsonl`:
   - Calls by stage (`Step 3.3` vs `Phase 4a`), mm shrunk, direct `N+1` conversions (`p3_cc_*`, `p4_cc_final`), and whether `wp23_cc_final`'s `8s` Phase-3 reserve caused any regression vs `wp23_cc_p33` or `wp22_final_z`.

### Stage 1 — Decision Gate on `wp23_cc_p33` / `wp23_cc_p33x` (1–2 waves, ~12–24 min)
- **Branch 1A — CLEAR WIN (`ΔN(new − wp22_final_z) ≥ +2` with `≤ 1` loss, OR `ΔN ≥ +1` with `0` losses):**
  - Pick the winning variant (`best_cc` = better of `wp23_cc_p33` vs `wp23_cc_p33x`).
  - Immediately run **Full `BTC60` Confirmation Wave (`120` jobs on 6 core accounts = 1 wave, ~12 min)**:
    - `60` `BTC60` cases × `1` fresh unseen seed (e.g., `271828`) × `{wp22_final_z, best_cc}` = `120` paired jobs (same seed, same hardware, zero confounders!).
    - **Promotion Gate for Mode Z:** `ΔN(best_cc − wp22_final_z) > 0`, `Δcov > 0`, `0` invalid, `0` timeout, `0` heavy losses (no single case losing `≥ 2` sets).
    - If promoted, optionally run a 2nd fresh seed (`314159`, another `120` jobs, ~12 min) ONLY if the 1st seed is borderline (`+1` to `+3` sets) to confirm statistical significance (`P>0 > 95%`).
- **Branch 1B — TIE or LOSS (`ΔN ≤ 0` or `≥ 2` losses):**
  - Read `events.jsonl` of every losing/missed pair. Apply **AT MOST ONE** surgical hypothesis-driven fix (example candidates depending on telemetry):
    - If `Phase 4a` `reserve=8s` hurt Phase 3 → set `reserve = 0s` (use **only genuinely idle tail** `rem_s >= 5s`, strictly zero Phase-3 tax!).
    - If `Step 3.3` wasted time on far strips (`40–50 mm`) → tighten `reach = 32 mm`, `max_calls = 1`, `cc_sec = 14s`.
    - If `Step 3.3` didn't fire enough because `Track W/B` ate all of Phase 3 → reserve `12s` **only** when best `N+1` strip is within `≤ L + 25 mm`!
  - Re-test that single fix on the same 54-pair wave (`wp23-cc-p33-v2`, ~11 min).
  - If still `ΔN ≤ 0`, **STOP tuning `cc` on Mode Z**, lock **`wp22_final_z`** as Mode Z baseline, and move immediately to **Stage 2**!

### Stage 2 — Real-World CAD Garment Benchmark (`RG76` across Mode Z, B, S — ~12 min)
**Why this is the highest-value check left before Finals:**
All prior tuning was heavily Mode-Z BTC-centric, whereas Finals will likely include **real garment CAD patterns** AND **Mode B (`0°/180°`) / Mode S (`0°/90°/180°/270°`)**.

1. **Build `RG76` case list programmatically** from `RealGarment-100/real_*.json`:
   - Exclude `real_073_denim_jacket_full_S_M_rotS.json` (`> 30` piece types crashes `checker.py`).
   - Compute `ub = int(sheet_area // set_area)`; keep only `ub >= 4` (`76` clean cases across Z/B/S).
   - Verify **every case's `"rotation"` field (`Z`/`B`/`S`)** is respected! (Check if `sweep_pair_runner.py` already supports per-case orientation mode; if not, add a clean opt-in `"mode": "AUTO"` or per-job `orientation_mode` field in `plan.json` — strictly backwards-compatible with existing `Z`/`B`/`S` configs and unit-tested!).
2. **Dispatch `rg76-champ-v1` (`76` pairs on 6 core accounts, 1 single wave ~10 min):**
   - Run **`champion` (winner of Stage 1: `best_cc` or `wp22_final_z`) vs `V1-300s`** on all 76 `RG76` cases (`seed=42`, each using its own `Z`/`B`/`S` `"rotation"` mode).
   - Verify `76/76` valid, `0` timeout, `0` margin violations.
3. **Break down results by rotation mode (`Mode Z`, `Mode B`, `Mode S`)** AND inspect the **top 10 worst losses or tight misses (`L < best_N+1 <= L + 60 mm`)**!

### Stage 3 — Targeted High-Impact BigJump Iteration (1–2 waves max, driven by Stage 0 + Stage 2 data)
Pick **ONLY the 1–2 highest-EV ideas** directly supported by Stage 0 + Stage 2 telemetry (do NOT scatter-shot):

1. **Priority A — Rust `continuous_compact.rs` on `Mode B / Mode S` + `RealGarment` (`RG76`):**
   - `continuous_compact.rs` already preserves `AllowedOrientations` (`0°/180°` for B, `0°/90°/180°/270°` for S), performing pure continuous-translation GLS compaction on saturated strips — **completely untested on Mode B/S so far!**
   - Also check if on Mode Z real garments, allowing `continuous_compact.rs` to perturb individual piece angles breaks the rigid periodic-wallpaper symmetry ceiling on curved armholes/trousers.
2. **Priority B — Local Fine Angle Refinement Around `θ*` (Mũi 2 from original brief):**
   - In Mode Z Phase 1/2, the periodic core currently tests a coarse discrete angle grid.
   - Hypothesis: After finding the best `1–2` angles `θ*` in Phase 1/2, running a quick fine sweep `θ* ± {1°, 2°, 3°, 4°}` (cost `< 6s` total) can noticeably tighten periodic pitch on elongated real-garment pieces (trousers, sleeves, blazer panels) before Phase 3 even starts!
   - Quick local probe first (`< 10s` per case on `DEV30` + `RG76` Z cases) to measure pitch reduction in mm before spending a GHA wave!
3. **Priority C — Mode B / Mode S Router Audit on `RG76`:**
   - Check if `wp22_final_z` loses any Mode B/S garment cases to `V1-300s` due to wallpaper-vs-flat budget split, `wall_override=2.0pp`, or `tight_y_rescue` behavior when pieces are locked to `0°/180°` (long vertical sleeves/legs).
   - If `Stage 2` reveals `≥ 3` Mode B/S losses with a common root cause, fix that exact root cause and verify H2H on `RG76` (`76` pairs, ~10 min)!
4. **Priority D — Multi-size Stretched RealGarment Stress Check (local or optional bonus only):**
   - Optional: for the 23 excluded `ub <= 3` multi-size `RealGarment-100` files, note in the report that stretching `L` to `12000 mm` makes them valid `ub >= 6` tests — do NOT modify the teammate's original JSON files in `RealGarment-100/` directly; leave them untouched and note the recommendation for the teammate.

---

## 3. Definition of Done (Before Ending Tonight)

1. **All Red Laws verified:**
   - `checker/checker.py` SHA-256 unchanged (`532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`).
   - Zero edits to `solver/solve.py`, `solver/safety.py`, `experiments/hybrid_v1/`, `experiments/bolt_z300/*`, `bench/splits/manifest.jsonl`.
   - Zero access to `bench/data/locked/` or `bench/data/val/`.
   - Full `pytest` suite **100% green**.
2. **All GHA evidence committed:**
   - Every wave's JSON summary report saved under `results/wallpaper_router/report_*.json`.
   - Updated `experiments/wp23_opus_rust/REPORT.md` AND top-level `README.md` with:
     - Exact final champion variant name + exact CLI/config to run it for Finals (both strict `Z/B/S` and opt-in `±2°` tilt `wp22_flat_tilt2` if rules permit).
     - Full side-by-side scoreboard table (`BTC-1000`, `BTC60`, `Mini Garment v2`, `RG76` broken down by `Z / B / S`).
     - Clear Go/No-Go log of every experiment tried tonight so nothing is ever lost or repeated.
3. **Clean Git Push:**
   - Push final verified commits to `origin/research/wp23-e2e-tonight` (and if **all gates + tests are 100% green** with zero conflicts, merge cleanly into `main` and push `origin/main` — otherwise keep on `research/wp23-e2e-tonight` with a clear PR-ready summary).

---

## 4. Autonomous Research → Critique → Bench Loop & Full BigJump Menu (With Counter-Arguments)

After Stage 0–2, do **NOT** stop at one tweak if real headroom remains. Run the **closed scientific loop** below until either time/budget ends or two consecutive BigJumps yield `≤ +0.02 pp`:

```text
[1. Error Forensics]  Inspect worst losses & near-misses (L < strip <= L + 180 mm) in events.jsonl
        ↓
[2. SOTA Synthesis]   Cross-check failure mode against 2D irregular nesting SOTA (NFP, GLS,
                      periodic tiling, local-minimum escape, multi-start diversity, seam relaxation)
        ↓
[3. Devil's Advocate] Write explicit counter-arguments: WHY could this fail or regress other cases?
                      (time tax? hurts Phase 1/2? only helps 1% of cases? already falsified?)
        ↓
[4. Fast Local Probe] < 2 min local verification on 3–5 target cases (measure exact mm / density lift)
                      → KILL immediately if probe fails; NEVER waste a GHA wave on unproven guesses
        ↓
[5. Paired GHA Wave]  Clean opt-in variant vs current champion (same seeds, 6 core accounts, 1 wave)
        ↓
[6. Strict Gate]      Promote ONLY if ΔN > 0, Δcov > 0, 0 invalid, 0 timeout, 0 heavy losses;
                      log GO/NO-GO in REPORT.md → feed new error logs back to [1]
```

### Full Menu of Remaining BigJump Hypotheses (With Built-in Critique)

Also incorporate & **critically test** the 5 external diagnostic hints received on our `BTC-1000` logs (treat as hypotheses, NOT truth — verify against code & `events.jsonl` first):

| # | BigJump Direction | Core Mechanism / Hypothesis | Sharp Counter-Argument (Check BEFORE Coding!) | Fast Gate / How to Test |
|---|---|---|---|---|
| **BJ-1** | **Rust `continuous_compact.rs` Placement + Tail (`wp23_cc_p33 / p33x`)** | Unlock continuous per-piece angles & GLS translation on saturated `N+1` strips AFTER Track W/B + idle Phase 4a tail. Already proven `−11.8 mm` mean / `−57.3 mm` max on Linux. | Phase 4a `reserve=8s` might steal Phase 3 time from Track W/B; `reach > 45 mm` wastes budget on unreachable strips. | **Stage 0–1:** Read `wp23-cc-p33-v1` telemetry first; zero-tax idle tail (`reserve=0s`) if `8s` regresses. |
| **BJ-2** | **True Multi-Start Diversity in Phase 3 Compaction** *(BTC Hint #3)* | External log audit flagged that 3 initial compaction starts differ by only `~0.6 mm` → all 3 get trapped in the **same local minimum** (`21/116` success on `6–24 cm` over-length). Replace near-duplicate starts with **genuinely diverse warm-starts**: (a) best periodic angle `θ*`, (b) `180°`-flipped / mirrored endcap, (c) 2nd-best distinct core angle `θ₂` (`|θ₂ − θ*| ≥ 15°`), or (d) perturbed-angle Rust `cc` warm-start. | Splitting Phase 3 time across a much worse 2nd start (`+80 mm` longer) could starve the best start. Must gate 2nd start to be within `≤ +35 mm` of best start! | Check `events.jsonl` first to verify whether our current Phase 3 starts really cluster within `~1 mm`; local probe on 5 `60–200 mm` near-misses. |
| **BJ-3** | **Large-Set `N+1` Gate Audit (`> 6%` sheet area)** *(BTC Hint #4)* | ~29% of BTC files have `1 set > 6%` of sheet area; hard length/ratio caps skip trying `N+1` when the initial uncompacted `N+1` strip starts `> 6%` over `L`, even though compaction can pull big-piece strips by `80–200 mm`. | On truly impossible `N+1` cases (`ub` tight), relaxing the cap burns 30–60s in Phase 3 for `0` conversions and hurts cases that needed tighter `N` or alternative tracks. | Inspect exact skip counts in `BTC-1000` / `BTC60` logs (`set_area / sheet_area > 0.06` where `N < ub`); ONLY relax cap when `area_util(N+1) <= 0.90` (physically plausible!). |
| **BJ-4** | **Fine Angle Refinement Around `θ*` (`±1°..4°`)** *(Mũi 2 + BTC Hint #1)* | Mode Z Phase 1/2 searches a coarse angle grid; refining `θ* ± {1°, 2°, 3°, 4°}` on the top-1/2 periodic cores (`< 6s` total) tightens periodic pitch on elongated / asymmetric pieces (especially real garment trousers/sleeves) before tiling. | Costs `5–8s` from Phase 2/3; on nearly isotropic polygon sets, `1°–4°` may change pitch by `< 2 mm` (noise). | Local 10s probe across 10 `DEV30` + 10 `RG76` Z cases: proceed to GHA ONLY if median core pitch drops `≥ 4 mm` (`≥ +0.15 pp` core density). |
| **BJ-5** | **Seam Relaxation Across Block Boundaries** *(BTC Hint #2)* | Periodic blocks leave triangular/jagged voids at block-to-block and block-to-endcap seams; standard translation nudges added only `+72` sets across 880 files. Running Rust `continuous_compact.rs` on the **full `N+1` assembled strip** (or seam-zone unlocked pieces) lets boundary pieces rotate + interpenetrate into adjacent block cavities. | Whole-strip `cc` on large `N` (`> 200` pieces) slows down per GLS iteration; may need seam-band subset locking (fix interior cores, unlock seam ±1 block + endcap) for high-`N` cases! | Check piece-count scaling of `continuous_compact.rs` (`N*pieces > 150`) locally before GHA. |
| **BJ-6** | **Dynamic Core Reallocation (Wallpaper vs Flat 3-Core Split)** *(BTC Hint #5)* | Running Wallpaper and Flat in parallel splits 3 CPUs (`~1–2` threads each), so both run slower than 3-core solo. If Phase 1/2 early-detects that Wallpaper core density is decisively below Flat's early lower bound (or Wallpaper already dominates by `≥ 2` sets), kill the losing branch early and give **all 3 cores** to the winning branch! | Prematurely killing Wallpaper before endcap/rescue finishes could lose rare comeback wins; conversely killing Flat early loses safety-net fallback. | Verify exact current CPU split in `trial_wallpaper.py` first; only trigger early handoff on extreme, zero-risk gap margins (e.g., after Phase 2 when `flat_N >= wall_N + 1` AND `wall_best_strip > L + 250 mm`). |
| **BJ-7** | **Mode B / Mode S Real-Garment Optimization (`RG76` + `Mini Garment v2`)** | Apply `continuous_compact.rs` (continuous translation under strict `0°/180°` or `0°/90°/180°/270°`), plus check `wall_override` / `tight_y_rescue` / `rem_rebuild_quick` specifically for Mode B & Mode S CAD garments (`RG76`). | Must NOT regress Mode Z `BTC60` (`wp22_final_z` champion); keep mode-specific rules strictly scoped to `mode in {"B", "S"}` if they differ from Mode Z. | Directly measured by Stage 2 (`RG76` 76-case wave across Z/B/S). |

> **Golden Rule:** Never stack 3 unproven BigJumps into one unreadable blob. Test **one clean, falsifiable hypothesis per GHA wave**, keep only what wins on paired metrics with zero regressions, and stop cleanly with everything verified and pushed.

