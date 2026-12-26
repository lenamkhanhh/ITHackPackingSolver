# Periodic tiles against plain strip nesting

**Status: decision made, negative. Periodic tiles do not reach the +1 point threshold on average; step 3 was not done.**
- Measured: period density against plain efficiency, 20 s (120 runs) and 60 s (40 runs), 2 seeds per cell; all 96
  periodic runs unrolled to 3 copies pass the strict checker of `finals_core`.
- Not measured: markers with flattened ends, plain markers of 12+ sets, `bundle_one_way`, budgets above 60 s.
  `finite.py` and the second half of `plib.py` (end flattening) were never run.

## Setting

- Engine: spyrrow 0.10.0 + sparrow b8ef0331 with the qualifier-round patches (`f303ece8`), SIMD, x86-64-v3, built in WSL.
  Plain nesting ran in the SAME build. Neither patches nor wheel are on this branch (patches are in the git history).
- 2 threads per run, 2 runs at a time, shared laptop, run order shuffled. Separation 0.04 mm, angles 0 or 0 / 180.
- p1 = copies by translation; p2 = every second copy turned 180 degrees (free_180 only here).
- Period density = tile area / (W x P): the limit for an endless marker, so it favours the periodic side.
- Sets S/M/L/XL: 6 = 2/2/1/1 (1/2/2/1 for 9968, V3207-BLUE); 4 = 1/1/1/1; 3 = 1/1/1/0 (0/1/1/1 for those two).

## Paired difference, period density - plain efficiency (same case, sets, seed)

| test | mode | engine | pairs | mean, points | standard error | wins |
|---|---|---|---|---|---|---|
| 20 s, 3 / 4 / 6 sets | one_way | p1 | 24 | +0.52 | 0.21 | 18 |
| 20 s, 3 / 4 / 6 sets | free_180 | p1 | 24 | -0.24 | 0.24 | 12 |
| 20 s, 3 / 4 / 6 sets | free_180 | p2 | 24 | +0.14 | 0.24 | 12 |
| 60 s, 6 sets | one_way | p1 | 8 | +0.29 | 0.62 | 5 |
| 60 s, 4 sets | free_180 | p1 | 8 | +0.05 | 0.38 | 5 |
| 60 s, 4 sets | free_180 | p2 | 8 | +0.14 | 0.54 | 5 |

## 20 s, seeds 0 and 1

| case | mode | sets | s | seeds | plain mean / best | p1 mean / best | p2 mean / best | p1 - plain (mean / best) | p2 - plain (mean / best) | overhang p1 / p2 mm |
|---|---|---|---|---|---|---|---|---|---|---|
| 228 | free_180 | 3 | 20 | 2 | 84.72 / 84.93 | 84.25 / 84.34 | 84.06 / 84.74 | -0.47 / -0.59 | -0.66 / -0.19 | 59 / 481 |
| 228 | free_180 | 4 | 20 | 2 | 83.52 / 83.62 | 82.68 / 83.08 | 83.31 / 84.06 | -0.84 / -0.54 | -0.21 / +0.44 | 61 / 334 |
| 228 | free_180 | 6 | 20 | 2 | 83.98 / 84.43 | 83.52 / 83.89 | 83.26 / 84.36 | -0.46 / -0.54 | -0.72 / -0.07 | 95 / 248 |
| 228 | one_way | 3 | 20 | 2 | 75.58 / 76.09 | 76.07 / 76.10 | - | +0.49 / +0.01 | - | 295 / - |
| 228 | one_way | 4 | 20 | 2 | 77.17 / 77.75 | 78.04 / 78.18 | - | +0.87 / +0.44 | - | 453 / - |
| 228 | one_way | 6 | 20 | 2 | 77.23 / 78.53 | 76.49 / 76.70 | - | -0.74 / -1.83 | - | 261 / - |
| 9968 | free_180 | 3 | 20 | 2 | 82.93 / 83.43 | 82.33 / 82.51 | 83.08 / 83.10 | -0.60 / -0.92 | +0.16 / -0.33 | 229 / 312 |
| 9968 | free_180 | 4 | 20 | 2 | 82.32 / 82.45 | 82.98 / 83.15 | 83.10 / 83.15 | +0.66 / +0.71 | +0.78 / +0.71 | 184 / 434 |
| 9968 | free_180 | 6 | 20 | 2 | 82.86 / 83.50 | 81.10 / 81.78 | 83.05 / 83.41 | -1.76 / -1.72 | +0.19 / -0.09 | 190 / 272 |
| 9968 | one_way | 3 | 20 | 2 | 76.34 / 76.72 | 77.09 / 77.57 | - | +0.75 / +0.85 | - | 465 / - |
| 9968 | one_way | 4 | 20 | 2 | 75.38 / 75.88 | 75.58 / 76.06 | - | +0.20 / +0.18 | - | 429 / - |
| 9968 | one_way | 6 | 20 | 2 | 73.73 / 73.88 | 75.44 / 76.84 | - | +1.71 / +2.96 | - | 289 / - |
| PPJ-QJM-002-100CT | free_180 | 3 | 20 | 2 | 86.37 / 87.20 | 88.07 / 88.10 | 87.71 / 87.98 | +1.69 / +0.90 | +1.34 / +0.78 | 313 / 604 |
| PPJ-QJM-002-100CT | free_180 | 4 | 20 | 2 | 85.90 / 86.00 | 86.43 / 86.52 | 86.88 / 87.97 | +0.53 / +0.51 | +0.98 / +1.97 | 419 / 556 |
| PPJ-QJM-002-100CT | free_180 | 6 | 20 | 2 | 86.76 / 87.23 | 87.19 / 87.71 | 87.29 / 87.86 | +0.43 / +0.48 | +0.53 / +0.62 | 140 / 290 |
| PPJ-QJM-002-100CT | one_way | 3 | 20 | 2 | 83.28 / 83.42 | 84.39 / 84.78 | - | +1.11 / +1.36 | - | 418 / - |
| PPJ-QJM-002-100CT | one_way | 4 | 20 | 2 | 82.12 / 83.04 | 82.75 / 83.19 | - | +0.62 / +0.16 | - | 243 / - |
| PPJ-QJM-002-100CT | one_way | 6 | 20 | 2 | 83.84 / 83.98 | 84.34 / 84.76 | - | +0.50 / +0.78 | - | 592 / - |
| V3207-BLUE | free_180 | 3 | 20 | 2 | 84.52 / 84.98 | 83.96 / 84.35 | 84.26 / 85.28 | -0.55 / -0.63 | -0.25 / +0.30 | 51 / 230 |
| V3207-BLUE | free_180 | 4 | 20 | 2 | 83.41 / 83.68 | 83.72 / 83.76 | 83.91 / 84.69 | +0.32 / +0.08 | +0.50 / +1.01 | 64 / 266 |
| V3207-BLUE | free_180 | 6 | 20 | 2 | 84.86 / 85.11 | 83.01 / 83.50 | 83.91 / 84.31 | -1.85 / -1.61 | -0.96 / -0.79 | 15 / 297 |
| V3207-BLUE | one_way | 3 | 20 | 2 | 82.38 / 82.45 | 82.70 / 82.99 | - | +0.32 / +0.54 | - | 44 / - |
| V3207-BLUE | one_way | 4 | 20 | 2 | 81.78 / 82.01 | 81.75 / 81.90 | - | -0.02 / -0.11 | - | 16 / - |
| V3207-BLUE | one_way | 6 | 20 | 2 | 81.25 / 81.64 | 81.62 / 81.98 | - | +0.37 / +0.33 | - | 0 / - |

## 60 s, seeds 10 and 11

| case | mode | sets | s | seeds | plain mean / best | p1 mean / best | p2 mean / best | p1 - plain (mean / best) | p2 - plain (mean / best) | overhang p1 / p2 mm |
|---|---|---|---|---|---|---|---|---|---|---|
| 228 | free_180 | 4 | 60 | 2 | 84.51 / 85.20 | 84.51 / 84.74 | 83.47 / 83.94 | -0.00 / -0.46 | -1.04 / -1.26 | 161 / 222 |
| 228 | one_way | 6 | 60 | 2 | 80.00 / 80.50 | 79.29 / 80.73 | - | -0.71 / +0.23 | - | 248 / - |
| 9968 | free_180 | 4 | 60 | 2 | 84.05 / 84.51 | 83.24 / 84.07 | 83.54 / 83.69 | -0.81 / -0.44 | -0.51 / -0.82 | 146 / 454 |
| 9968 | one_way | 6 | 60 | 2 | 76.45 / 76.95 | 78.06 / 78.24 | - | +1.60 / +1.30 | - | 192 / - |
| PPJ-QJM-002-100CT | free_180 | 4 | 60 | 2 | 86.54 / 87.04 | 87.21 / 87.41 | 88.38 / 88.77 | +0.67 / +0.37 | +1.84 / +1.73 | 496 / 365 |
| PPJ-QJM-002-100CT | one_way | 6 | 60 | 2 | 83.63 / 84.44 | 84.96 / 85.21 | - | +1.33 / +0.77 | - | 473 / - |
| V3207-BLUE | free_180 | 4 | 60 | 2 | 84.23 / 84.58 | 84.59 / 84.78 | 84.53 / 85.46 | +0.36 / +0.20 | +0.30 / +0.88 | 55 / 254 |
| V3207-BLUE | one_way | 6 | 60 | 2 | 83.18 / 83.48 | 82.12 / 82.82 | - | -1.06 / -0.66 | - | 23 / - |

"Overhang" = length of 3 unrolled copies - 3P: what the two ragged ends cost without flattening.

## Real markers of 3 raw copies (60 s tiles, ends not flattened)

These are valid finite markers. The plain column is ONE tile at equal time, not a plain marker of the same length.
Break-even = marker length at which raw copies equal the plain tile, from the mean period and overhang.

| case | mode | kind | 3 copies, m | plain, one tile | 3 raw copies | difference | break-even length, m |
|---|---|---|---|---|---|---|---|
| 228 | free_180 | p1 | 10.9 | 84.51 | 83.28 | -1.23 | never |
| 228 | free_180 | p2 | 11.1 | 84.51 | 81.80 | -2.71 | never |
| 228 | one_way | p1 | 16.9 | 80.00 | 78.13 | -1.87 | never |
| 9968 | free_180 | p1 | 11.1 | 84.05 | 82.14 | -1.91 | never |
| 9968 | free_180 | p2 | 11.4 | 84.05 | 80.20 | -3.85 | never |
| 9968 | one_way | p1 | 17.7 | 76.45 | 77.21 | +0.76 | 9 |
| PPJ-QJM-002-100CT | free_180 | p1 | 9.1 | 86.54 | 82.44 | -4.11 | 65 |
| PPJ-QJM-002-100CT | free_180 | p2 | 8.8 | 86.54 | 84.73 | -1.81 | 18 |
| PPJ-QJM-002-100CT | one_way | p1 | 13.5 | 83.63 | 81.97 | -1.66 | 30 |
| V3207-BLUE | free_180 | p1 | 7.9 | 84.23 | 84.00 | -0.23 | 13 |
| V3207-BLUE | free_180 | p2 | 8.1 | 84.23 | 81.87 | -2.37 | 72 |
| V3207-BLUE | one_way | p1 | 12.1 | 83.18 | 81.96 | -1.22 | never |

## Conclusion

- On average the gain is 0 to 0.5 points before paying for the ends: do not integrate as a general engine.
- Exceptions at 60 s: 9968 one_way (p1 +1.6), PPJ one_way (p1 +1.3) and PPJ free_180 (p2 +1.8). Each rests on 2 seeds
  and was picked after seeing the results; confirm with new seeds before using it. 228 and V3207-BLUE show no steady gain.
- Likely reason (not tested): the engine handles 3 copies (p1) or 5 (p2) of every piece, so it gets less search per second.

## Interface needed if a case-specific use is wanted

`solve(config, None, None, {"periodic": 1.0 or 2.0})` returns `width` = P and one copy of the tile. The optimizer would need
a candidate "tile ratio r, k copies, length kP + overhang" for markers of k x r sets (`plib.solve_tile`, `best_cut`,
`unroll`), accepted only when shorter than the plain marker of the same ratio. It needs the patched wheel.

## Commands

    # inside WSL; OLD = folder with experiments/{periodic_x,bigjump_v3,hybrid_v1/build} from `git archive f303ece8`
    bash -l experiments/periodic_finals/wsl_setup.sh OLD
    bash -l experiments/periodic_finals/wsl_build.sh
    bash experiments/periodic_finals/wsl.sh decide.py decide.jsonl --seeds 0,1 --time 20
    bash experiments/periodic_finals/wsl.sh decide.py long.jsonl --seeds 10,11 --time 60 --sets 6 --modes one_way
    bash experiments/periodic_finals/wsl.sh decide.py long.jsonl --seeds 10,11 --time 60 --sets 4 --modes free_180
    python experiments/periodic_finals/summary.py decide.jsonl

WSL has no C compiler and no sudo password was available, so linking uses `zig cc` (PyPI package `ziglang`) in the venv.
