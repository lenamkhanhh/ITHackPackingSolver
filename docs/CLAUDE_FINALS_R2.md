# Finals round 2 (optimization) on `finals/v1-cop-nesting`

Base: V1 = commit `54755a01` (frozen). V1 demo_fast sweep: 33/33 valid, eta_all **80.6653 %**, 594 s
(`finals_core/results/bench_demo_fast.json`). Stress (max_plies 50, max_sets 6, max_table_len 8000): 33/33 valid,
eta_all **81.4228 %** (`bench_demo_fast__stress.json`): smaller markers already beat the V1 defaults (10 sets, up to
17 m) at 20 s, which supports the adaptive-K hypothesis. All numbers below are hypotheses to MEASURE, not facts:
+3-6 pp, pessimism 2.5 pp, marker cost 0.002 * ideal, exploration/compression 70/30.

## Round-2 pipeline (solve_order)

| phase | budget share | what |
|---|---:|---|
| 0 init | - | limits = user.merged(propose_limits(..., time_budget_s)); K scales; columns |
| 1 scout | ~30 % | nest the unique columns of DEFAULT_STRATEGIES (4; single_size_baseline only in ablations / fallback), 1-2 s each for small weights, heavy columns first; early valid checkpoint |
| 2 feedback | < 0.5 s, 1 round | replan_with_real(pessimism_pp=2.5; high_eff_ratio marker_cost 0.002 * ideal) + plan_measured_only (real lengths only) |
| 3 polish | ~55 % | polish.polish_plan on the leading plan's top 1-2 markers by plies * length: race (nesting.race) one_way 3 seeds; bundle phase variants (floor, alt True, alt False, + all-0 when deep or n_sets <= 6); free_180 2 seeds + 1 bundle branch; conc = max(1, min(3, workers // 4)); never lose the incumbent |
| 3b post-polish re-MILP | short | update real lengths with the polished ones, plan_measured_only again, compare with the previous best by REAL fabric |
| 4 SLP | ~8 % | compact_marker_slp on the final plan's heavy markers (allow_rotation False), keep only valid improvements |
| 5 select | rest | selection.select_best: full strict check of >= 3 distinct plans, min real fabric (tie |dF| <= 10 mm: fewer spreads); status OK / INFEASIBLE / UNKNOWN |

Rules: incumbent preservation at marker and plan level (polish/SLP/feedback/re-nest replace only when valid and
better); one shared absolute deadline for all seeds/branches; total spyrrow threads <= workers; wall clock measured
for the whole pipeline (init, MILP, nesting, checker, serialization) with per-phase timings in REPORT.json
(`timings`: init_s, plan_s, scout_s, feedback_s, polish_s, post_milp_s, slp_s, check_s, write_s, total_s); a layout
from another mode is adopted only after a strict check in the target mode with all angle locks, position locks and
limits; never write OUT.json when best is not valid (CLI exit 0 OK, 2 INFEASIBLE, 3 UNKNOWN); early valid
checkpoint written atomically; single-size plans stay as the fallback (max_sets = 1 and one-size orders must work).

## New / changed contracts (base commit of round 2; stubs are binding)

- `nesting/race.py`: RaceBranch, RaceOutcome, race_variants, race_nests (R2-C).
- `polish.py`: PolishTarget, PolishResult, select_polish_targets, polish_plan (R2-E).
- `selection.py`: Ranked, SelectionResult, plan_fabric_mm, plan_signature, select_best, classify_no_solution (R2-F).
- `cop`: DEFAULT_STRATEGIES, k_scales, plan_measured_only, single_size_plan; new kwargs
  propose_limits(time_budget_s), build_plans(k_caps), replan_with_real(pessimism_pp, marker_cost_mm) (R2-B);
  Surrogate learning curve (R2-N).
- `NestRequest.expl_frac` (R2-G); `renest_with_locks(max_len=...)` (R2-D); `SolveResult.status/status_reason` (R2-A).

## Ownership (round 2)

| agent | files |
|---|---|
| R2-A pipeline | `pipeline.py`, `tests/test_pipeline_e2e.py` |
| R2-B planner | `cop/{__init__,strategies,milp_planner,column_gen}.py`, `tests/test_cop.py` |
| R2-N surrogate | `cop/surrogate.py`, `tests/test_surrogate.py` |
| R2-C race | `nesting/race.py`, `tests/test_race.py` |
| R2-E polish | `polish.py`, `tests/test_polish.py` |
| R2-F selection | `selection.py`, `tests/test_selection.py` |
| R2-G engine tuning | `nesting/{__init__,spyrrow_engine,bundle_split}.py`, `tests/test_nesting.py`, `results/engine_tuning_r2.md` |
| R2-D lock / SLP / fallback | `nesting/{lock_renest,compact_finisher,fallback}.py`, `tests/test_lock_slp.py` |
| R2-H benchmark compare | `benchmark.py`, `tests/test_benchmark.py` |
| R2-I analysis + render | `tools/render.py`, `tests/test_render.py`, `results/analysis_v1.md`, `results/png_v1/` |
| R2-J independent cross-check | `tools/xcheck.py`, `tests/test_xcheck.py`, `results/xcheck_v1.md` |
| R2-L edge cases | `tests/test_edge_cases.py`, `tests/data_edge/` |
| integration | `docs/`, `tests/conftest.py`, `REPORT_BENCH.md` header, merges, benchmark runs |

Never modify `checker.py` to make results look better; never touch `main` or any `finals/web*` branch.
