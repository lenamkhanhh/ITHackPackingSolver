# Finals round 3: time concentration + warm starts

Branch `finals/v1-cop-nesting`. Code: `finals_core/` only. Commits: `fc1ab7ff` (R3), `7a41f1ad` (R3 sweep),
`26e998dc` (review fixes, not swept yet).

## What was wrong in V2

Phase audit of the 33 V2 `demo_fast` runs (`finals_core/tools/probes/phase_audit.py`):

| item | V2 |
|---|---|
| scout | 15 columns x 1 s each (conc 3 x 5 s), 2-24 columns skipped |
| polish | started at 8-12 s, 2-4 s per race branch, from scratch |
| heaviest marker (~2/3 of the fabric) | 1 s scout + 2 s race |
| polish gain | 204.7 m in 111.8 s |
| SLP gain | 37.8 m in 90.7 s |

The same 6-set marker of 54304 free_180 reached 82.4 % in the pipeline and 86.3 % in one isolated 8 s nest.

## What R3 changes

1. Warm start. PyPI spyrrow 0.10.0 `solve(config, progress, initial_solution)` continues from an earlier solution
   of the same items. `NestRequest.warm_from` (an earlier `NestResult`); `NestResult.raw` keeps the engine solution
   with its signature (strip height, separation, item ids / demands / angles). A mismatch or a refusal
   (ValueError / RuntimeError) falls back to a cold solve at the same separation.
2. `polish.polish_slots` (option `polish_impl="slots"`, default; `"race"` = the R2 path). Every marker of the
   leading plan above `polish_min_share` (1 %) is polished at once in `conc` (3) slots until the end of the nest
   window. `plan_slots` (pure): a marker whose demand (share x conc) is >= `polish_own_frac` (0.5 slot) gets slots of
   its own (one long nest per slot, different seeds), the lighter ones share the remaining slot(s) in turn, time
   proportional to weight; a pool holding >= `polish_pool_min_share` (8 %) gets one slot from the most-served marker.
   Every nest is warm-started from the best layout of its marker so far and strict-checked in the target mode.
   bundle_one_way: warm on the incumbent split, every second job a cold start on the next split.
3. Budget: scout 30 -> 25 %, feedback nest window 15 % -> max(5 %, 1.2 s), SLP 8 -> 5 % and only markers with
   >= 10 % of the fabric, reserve 10 -> 6 %, polish allowance 1.5 -> 0.8 s.

## Results (`demo_fast`, 20 s, same 33 cases, seed 0, this machine)

| version | eta_all % | one_way | bundle | free_180 | W/T/L vs V2 | fabric saved vs V2 |
|---|---:|---:|---:|---:|---|---:|
| V1 `54755a01` | 80.6653 | 79.30 | 80.97 | 81.77 | | |
| V2 `5c968d3c` | 81.3641 | 79.71 | 81.79 | 82.64 | | |
| R3 `fc1ab7ff` | **83.1447** | 81.32 | 83.32 | 84.87 | 29 / 2 / 2 | 480.7 m |

R3 vs V1: +2.48 pp, 33 W / 0 T / 0 L, 676.7 m saved. 33/33 strictly valid. Polish now saves 700.7 m per sweep
(V2: 204.7 m); SLP 12.4 m in 14.6 s. Worst regression vs V2: 44720 bundle_one_way +17.1 m (the leading plan at
polish time was not the V2 winner's plan: plan choice, not nesting). Files: `finals_core/results/bench_demo_fast_r3.*`,
`compare_v2_r3.*`, `compare_v1_r3.*`.

## Measured and rejected in R3

| idea | result |
|---|---|
| spyrrow knobs (early_termination, decay, separator limits, concavity closing, sampler mix) | no gain, `finals_core/results/knobs_r3.md` |
| more spyrrow workers per nest (6, 12) instead of 3 x 4 | not better at 8 s |

## Round 3.1 / 3.2 (same 33 cases, `demo_fast`)

| version / option | eta_all % | vs R3.1 | W / T / L vs R3.1 | verdict |
|---|---:|---:|---|---|
| R3.1 `26e998dc` (review fixes: pool slot >= 8 %, warm bundle split from the current best, ...) | **83.3454** | - | - | kept (+0.20 pp vs R3, 19W/3T/11L, ~2 sigma) |
| P1 `polish_dual` (polish the top-2 plans, then the winner) | 83.0975 | -0.25 | 6 / 2 / 25 | off (used in 25 runs, switched plan in 15) |
| P2 `lead_rank="projected"` (rank plans by surrogate-projected post-polish fabric) | 83.1383 | -0.21 | 11 / 3 / 19 | off |
| bundle polish warm-only (no cold split jobs), bundle runs only | 83.4737 (bundle) | +0.01 (bundle) | - | kept: simpler, cold split jobs won 0 of 3 |
| `max_sets_cap` 6 (instead of the adaptive 6-8) | 83.2526 | -0.09 | - | not better: adaptive K stays |

`deep` profile (90 s per case), R3.2 `8ba0b8d2`, 33/33 strictly valid: **eta_all 85.2713 %** (one_way 83.38,
bundle 85.69, free_180 86.81), +1.93 pp vs `demo_fast` R3.1, better in 33 of 33 runs, 494.7 m less fabric,
2752 s in total (83.4 s per run). Files: `finals_core/results/bench_deep_r32.*`, `compare_fast_deep_r32.*`.

Stress limits (max_plies 50, max_sets 6, max_table_len 8000 mm), `demo_fast`, R3.2: 33/33 strictly valid (every limit
respected), eta_all 83.4047 %. File: `finals_core/results/bench_demo_fast_r32__stress.*`.

Run-to-run noise: std of a 30-run sum ~0.10 pp, so single-sweep effects below ~0.2 pp are not resolved.
Loss analysis of R3.1 (`docs/R3_LOSS_ANALYSIS.md`): the heaviest marker is 64 % of the fabric at 83.8 %, within 0.2 %
of the best length ever seen for its ratio; polish gain saturates beyond ~10 nest-seconds per marker; bigger markers do
not pay after polish (-0.09 pp per set); tail markers (<= 5 plies) are 1.5 % of the fabric; 1.58 s of the 20 s is
unused; SLP 0.9 m/s vs ~0.3 m/s for a marginal polish second.

## Open directions (not done)

1. Plan choice robustness: the polish commits to the leading plan after a 1-2 s scout (44720 bundle lost 2 pp).
   Options: polish the top-2 plans for the first part of the window, then keep the winner (warm); or rank plans by
   projected fabric (surrogate learning curve) instead of 1-2 s lengths.
2. Scout share ablation (15 / 25 / 35 %) now that polish continues the scout.
3. K (sets per marker) with longer nests: larger markers may pay off now.
4. sep 0.005 on R3; deep profile (90 s) sweep; review fixes `26e998dc` (pool slot) not swept yet.
