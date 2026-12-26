# Marker finisher (`finals_core/nesting/finisher.py`)

**Status.** Working, tests pass, not wired into `pipeline.py`.
Measured: 30 dominant markers x 2 seeds at a 10 s budget, 7 freshly nested markers, old SLP as baseline.
Also measured: one seed with the native engine build of `finals/bolt-core`.
Not measured: gain inside a full 240 s solve, base angles other than 0.

## What it does

1. **LP on exact no-fit polygons** (`nfp_lp.py`): all pieces move at once, translation only. Every LP point is a valid
   layout, so no line search. About 5-9 LPs of roughly 15 ms reach a local optimum.
2. **spyrrow restarted from that layout**: exact outlines (no simplification), 0.0005 mm clearance, 1 s exploration and
   the rest compression. A throwaway solve of tiny rectangles supplies the start solution object that the stock build
   does not let Python create; the real outlines are written relative to its translations.
3. **The LP again**, then the strict checker. The input marker comes back if the result is not shorter and valid.

Set ids are kept. Pieces turn only in `free_180`, never when they have a custom angle. Locked markers are not touched.

## Result: 30 dominant markers, 10 s budget, stock spyrrow 0.10.0

Length reduction in percent. The new finisher uses 4 threads, the old SLP one.

| | mean | median | worst | best | wall mean / max |
|---|---|---|---|---|---|
| old `compact_marker_slp` | 0.015 | 0.000 | 0.000 | 0.371 | 1.9 / 9.7 s |
| new, LP step only | 0.088 | 0.037 | | | about 0.2-1.3 s |
| new, seed 0 | **0.375** | 0.220 | 0.006 | 1.242 | 9.7 / 12.3 s |
| new, seed 1 | **0.279** | 0.148 | 0.006 | 1.278 | 10.2 / 19.5 s |
| new, seed 0, native engine build | **0.483** | 0.351 | 0.005 | 2.084 | 9.3 / 10.5 s |

Longer reduction than the old SLP on 30 of 30 markers with both stock-engine seeds (margin over 0.001 points); all 90 results
pass the strict checker. These layouts had already been through the old SLP, so its near-zero gain is expected.

The old SLP usually stops after 1-2 s without using its budget. It is stuck, not short of time: from the same layouts
the exact LP still gains.

| Order | Mode | old SLP | new, seed 0 | new, seed 1 |
|---|---|---|---|---|
| 228 | bundle_one_way | 0.371 | 1.242 | 1.278 |
| 228 | free_180 | 0.001 | 0.019 | 0.019 |
| 228 | one_way | 0.000 | 0.007 | 0.007 |
| 232161 | bundle_one_way | 0.016 | 0.475 | 0.185 |
| 232161 | free_180 | 0.000 | 0.149 | 0.348 |
| 232161 | one_way | 0.000 | 0.392 | 0.006 |
| 282626 | bundle_one_way | 0.000 | 0.151 | 0.291 |
| 282626 | free_180 | 0.000 | 0.006 | 0.170 |
| 282626 | one_way | 0.000 | 0.356 | 0.020 |
| 44720 | bundle_one_way | 0.000 | 0.009 | 0.009 |
| 44720 | free_180 | 0.001 | 0.016 | 0.016 |
| 44720 | one_way | 0.000 | 0.167 | 0.053 |
| 54304 | bundle_one_way | 0.000 | 0.115 | 0.115 |
| 54304 | free_180 | 0.000 | 1.208 | 0.010 |
| 54304 | one_way | 0.000 | 0.107 | 1.028 |
| 9968 | bundle_one_way | 0.000 | 0.433 | 0.602 |
| 9968 | free_180 | 0.031 | 0.582 | 0.297 |
| 9968 | one_way | 0.000 | 0.214 | 0.214 |
| IN51 | bundle_one_way | 0.000 | 0.006 | 0.006 |
| IN51 | free_180 | 0.000 | 0.126 | 0.126 |
| IN51 | one_way | 0.000 | 0.174 | 0.099 |
| PPJ-QJM-002-100CT | bundle_one_way | 0.001 | 0.610 | 0.092 |
| PPJ-QJM-002-100CT | free_180 | 0.000 | 0.427 | 0.007 |
| PPJ-QJM-002-100CT | one_way | 0.043 | 0.604 | 0.210 |
| V3207-BLUE | bundle_one_way | 0.000 | 0.227 | 0.486 |
| V3207-BLUE | free_180 | 0.000 | 0.048 | 0.048 |
| V3207-BLUE | one_way | 0.000 | 1.048 | 0.533 |
| Z80252 | bundle_one_way | 0.000 | 0.940 | 0.490 |
| Z80252 | free_180 | 0.000 | 0.560 | 0.881 |
| Z80252 | one_way | 0.000 | 0.830 | 0.708 |

## Freshly nested markers (8 s, 2 workers, never compacted), then 10 s

Single runs. `continue` is the existing `continue_from` with 4 workers: the fair rival for the same time.

| Marker | old SLP | LP only | finisher | continue |
|---|---|---|---|---|
| 228 free_180 | 0.368 | 0.376 | 1.336 | 0.299 |
| 44720 free_180 | 0.112 | 0.131 | 0.462 | 0.299 |
| V3207-BLUE one_way | 0.138 | 0.768 | 2.381 | 1.686 |
| 282626 bundle_one_way | 0.146 | 0.339 | 4.220 | 4.880 |
| 54304 one_way | 0.026 | 0.033 | 0.594 | 0.390 |
| Z80252 free_180 | 0.227 | 0.472 | 0.954 | failed (start judged infeasible) |
| 44720 bundle_one_way | 0.027 | 0.034 | 0.106 | 0.100 |

## Limits

- **Overrun.** The engine checks its clock only between separations. With the stock engine 9 of 60 runs took over 11 s; the maximum without
  known interference was 12.3 s. The 19.5 s run probably overlapped other jobs of this benchmark; not re-run.
  Leave 3 s of margin before a hard deadline.
- With the native build no run took over 11 s. Against stock seed 0 it is better on 14 markers and worse on 10; one
  seed is not enough to say how much the faster engine adds.
- **Seed noise is large**: single markers go from 0.01 to 1.2 % between seeds. Some markers stay near 0 with both.
- The first two fresh rows overlapped a test run, so their timings and engine gains are less reliable.

## Tried and dropped

- Swap / move / shake a few pieces, separate with slack LPs, compact (10 s, one process, 9 markers): about 60-220
  trials each, 3 accepted in total, at most 0.056 %. Flips were not tried.
- Tuning on 9 markers, mean gain: default 0.72 (seed 0) and 0.58 (seed 1); 3 s restarts 0.51; earlier give-up
  (`iter_no_imprv_limit=50, strike_limit=2`) 0.51; `early_termination=False` 0.61. All but the first two are one seed,
  so differences of about 0.1 are noise. Four 1-worker runs (0.27) were clearly worse than one 4-worker run (0.69).

Reproduce: `docs/lab/finisher_bench.py` (usage in its first lines).

## Hook

In `pipeline.py`, `slp_pass`, replace the `nesting.compact_marker_slp(...)` line by:

    cand = finish_marker(inst1, m, self.mode, time_s=t_s, workers=min(4, self.opts.workers), seed=self.seed, custom_piece_angles=self.custom_check)

with `from .nesting.finisher import finish_marker`. Two settings around it matter: `t_s` is capped at 5 s there, too short
for the engine step (raise the cap to about 10 s for the marker with the most fabric), and `end` needs about 3 s of
extra margin for the overrun.
