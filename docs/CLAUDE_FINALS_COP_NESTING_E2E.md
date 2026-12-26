# Finals E2E: Cutting Order Planning (COP) + Marker Nesting core (`finals_core/`)

Branch `finals/v1-cop-nesting` (from `origin/main` 34acd8a2). This wave builds ONLY the algorithm core, the strict
checker and the E2E benchmark in `finals_core/`. No web app yet.

## 1. Red laws

- Never modify `main`, `research/v3-lattice-bitgrid`, `checker/`, `solver/`, `experiments/`, `bench/`. New code goes
  only in `finals_core/`, docs in `docs/`, data in `finals_data/`. `experiments/` may be imported read-only
  (e.g. `experiments/bolt_z300/slp_compact.py`).
- `finals_data/` = the 11 official files + README (from github.com/miqua2308/dataset-FinalHackathon). Read `W` from
  each file (`9968.json` has W = 1390). Pieces ending in `-DX` are separate mirrored pieces: never flip or merge.
- Results are always computed from the input (nothing precomputed or hard-coded per dataset).

## 2. Problem (official statement, final round)

Input: `{"W": mm, "order": {"S": int, ...}, "pieces": [{"id", "size", "quantity", "vertices": [[x, y], ...]}]}`.
A set (bộ) of size s = every piece of size s, `quantity` copies each. Sizes missing from `order` are not cut.

Output (exactly 2 root keys):
`{"markers": [{"marker_id": 1, "spreads": [80, 20]}], "placements": [{"marker_id", "set_id", "size", "piece_id",
"vertices"}]}`. `spreads` = plies of each spread (bàn trải) using that marker. Within a marker every set has its own
`set_id`; all pieces of one set share it.

Validity (one violation = the whole dataset fails):
- inside `[0, L_m] x [0, W]`; pieces may touch, never overlap; tolerance 0.01 mm (vertices, overlaps, edges);
- `Q = T + Rot(theta) P`, theta in {0, 180} only, no mirror, same vertex count and order;
- orientation mode: `one_way` (all 0), `bundle_one_way` (all pieces of one (marker_id, set_id) share 0 or 180),
  `free_180` (each piece 0 or 180; optional `custom_piece_angles` fixes chosen pieces);
- complete sets; exact order: `sum_m H_m * c_ms == D_s` for every size (no surplus, no shortage);
- user limits, when given: every spread <= `max_plies`, sets per marker <= `max_sets`, `L_m <= max_table_len`.
  Not given: the software proposes values (best efficiency found) and shows them.

Objective (lexicographic): (1) 0 invalid datasets; (2) max order efficiency
`eta = sum_s D_s A_s / (W * sum_m H_m L_m)` = min fabric `F = sum_m H_m L_m`; over several datasets
`eta_all = sum_d A_order(d) / sum_d W(d) F(d)`; (3) tie (|dF| <= 10 mm): shorter total processing time wins.

Product requirements inside the engine: >= 3 feasible plans (aim 4-5 diverse strategies) and pick the best;
`nest_single_marker()` (statement 1.3: user ratio or suggested ratio -> length, efficiency);
`renest_with_locks()` + `check_bundle_completeness()` (manual edit, 1.2); the 8 KPIs (3.2): (1) markers, (2) spreads,
(3) length per marker (m), (4) efficiency per marker (%), (5) total fabric (m), (6) average consumption and per-size
consumption `DM_s = (1/D_s) sum_m H_m (L_m/1000) c_ms A_s / sum_s' c_ms' A_s'`, (7) waste in metres
`F/1000 - A_order/(1000 W)`, (8) processing time (min).

## 3. Data facts (11 files)

| file | W | pieces/set | order S/M/L/XL | gcd | set area m2 (S..XL) | max vertices |
|---|---:|---:|---|---:|---|---:|
| 228 | 1500 | 22 | 245/245/190/130 | 5 | 1.00-1.31 | 68 |
| 232161 | 1500 | 18 | 485/385/265/195 | 5 | 0.61-0.80 | 89 |
| 282626 | 1500 | 22 | 190/190/150/105 | 5 | 1.31-1.60 | 77 |
| 44720 | 1500 | 19 | 160/160/125/85 | 5 | 1.57-1.93 | 98 |
| 54304 | 1500 | 21 | 340/300/215/150 | 5 | 0.84-0.99 | 78 |
| 9968 | **1390** | 20 | 190/240/240/190 | 10 | 0.94-1.19 | 94 |
| IN51 | 1500 | 23 | 170/170/135/95 | 5 | 1.43-1.83 | 119 |
| PPJ-QJM-002-100CT | 1500 | 14 | 240/290/240/195 | 5 | 0.87-1.00 | 64 |
| V3207-BLUE | 1500 | 18 | 200/280/320/280 | 40 | 0.76-0.90 | 75 |
| Z80252 | 1500 | 23 | 370/370/290/200 | 10 | 0.65-0.83 | 69 |
| dev3-105-pcs | 1500 | 4 | M only: 105 | 105 | 0.54 | 23 |

Each of the 10 real orders is ~900 m2 of pieces (~600 m of fabric at 100 %); 0 circles, 0 holes, all CCW, piece
area ratio up to 452x. dev3 pieces are up to 1435 mm wide (W = 1500).

Calibration (PyPI spyrrow 0.10.0, this laptop, 3 workers, sep 0.02 mm, free_180, strict checker OK):
228 ratio S1-M1-L1-XL1 (88 pieces) 8 s -> L 3662 mm, 82.8 %; S2-M2-L2-XL2 (176 pieces) 15 s -> 7361 mm, 82.4 %.
`total_computation_time` is an integer number of seconds. Rotations come back as 0.0 / -180.0.

## 4. Architecture

1. `cop/` plans: GCD-aware columns (ratios with n_sets <= max_sets) -> surrogate `L_m` -> exact HiGHS MILP
   (`scipy.optimize.milp`) `min sum H_m L_m + marker_cost * y_m` s.t. `sum H_m c_ms = D_s`, for >= 5 strategies
   (`min_markers`, `max_synergy_long`, `high_eff_ratio`, `balanced_factory`, `single_size_baseline`).
2. `nesting/` nests each chosen ratio with spyrrow, shared cache by (ratio, mode, sep, budget bucket), time per
   marker proportional to `w_m = H_m A_m / A_order`; `bundle_one_way` by the exact 0/180 split of sets.
3. Feedback re-MILP with the real lengths (columns longer than `max_table_len` removed or shrunk), nest new
   columns while time remains; optional SLP compaction; strict checker on everything; best plan wins.
4. Fallback that is always valid (`nesting/fallback.py`) when spyrrow fails, so a dataset never fails.

Profiles: `demo_fast` ~15-25 s per dataset (web demo), `deep` ~60-120 s (max eta). Engine separation
`sep_mm = 0.02` (ablation 0.005). spyrrow auto-detect: PyPI build by default; the patched build (`set_tuning`,
`pin_first_n` overrides) when importable (env `FINALS_SPYRROW_DIR`).

## 5. Contracts (the scaffold stubs are binding)

The scaffold commit defines every cross-module name with its signature and dataclass fields:
`schema.py` (Instance, Piece, Limits, Placement, Marker, Solution, transform, load_instance, write_json, ...),
`checker.py` (check_solution, compute_metrics, check_bundle_completeness, rigid_match),
`cop/*` (Surrogate, Column, generate_columns, PlanMarker, CutPlan, solve_cop_milp, split_spreads, STRATEGY_NAMES,
propose_limits, build_plans, replan_with_real, suggest_ratio), `nesting/*` (NestRequest, NestResult, NestError,
NestCache, engine_info, nest_marker, default_k, phase_variants, renest_with_locks, compact_marker_slp, shelf_nest),
`pipeline.py` (PROFILES, PlanResult, SolveResult, solve_order, nest_single_marker, main), `transparency.py`,
`benchmark.py`. Owners may add helpers, optional parameters and dataclass fields with defaults; never rename or
remove a contract name, never change a required parameter.

## 6. Ownership (each file has exactly one owner)

| SA | files |
|---|---|
| SA-1 schema & strict checker | `finals_core/__init__.py`, `schema.py`, `checker.py`, `tests/test_checker.py` |
| SA-2 COP planner | `finals_core/cop/*`, `tests/test_cop.py` |
| SA-3 nesting core | `finals_core/nesting/{__init__.py,spyrrow_engine.py,bundle_split.py}`, `tests/test_nesting.py` |
| SA-4 lock / re-nest / SLP / fallback | `finals_core/nesting/{lock_renest.py,compact_finisher.py,fallback.py}`, `tests/test_lock_slp.py` |
| SA-5 pipeline & transparency | `finals_core/{pipeline.py,transparency.py}`, `tests/test_pipeline_e2e.py` |
| SA-6 benchmark & ablations | `finals_core/benchmark.py`, `finals_core/REPORT_BENCH.md`, `finals_core/results/`, `tests/test_benchmark.py` |
| integration | `docs/`, `finals_core/tests/{conftest.py,test_scaffold.py}`, merges |

## 7. Gates

- Gate 1: `pytest finals_core/tests -q` green; 33/33 cases (11 datasets x 3 modes) + limit stress tests
  (`max_plies=50`, `max_sets=6`, `max_table_len=8000`) with 0 violations in the strict checker.
- Gate 2: `finals_core/REPORT_BENCH.md` with eta per case, eta_all (section 7 of the statement), total processing
  time, ablations, top bottlenecks for round 2; committed and pushed to `origin/finals/v1-cop-nesting`.
