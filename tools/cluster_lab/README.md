# cluster_lab: gate for cross-size cluster bands (R4, NO-GO)

Question: do rigid cross-size clusters (2 big pieces at 0 deg) tile a strip denser than spyrrow, so that a seed built
from them (`NestRequest.warm_start`) lets spyrrow converge to a shorter one_way marker?

Tools (not wired into the pipeline; run from this folder with the venv python, pinned to CPUs 8-11):

* `lat.py`: raster (4 mm) NFP via FFT overlap map; `lattice_density` (plane lattice bound), `strip_density` (column lattice
  in a strip of height W: k copies stacked with step u, next column shifted by (0, vx), multiples 1..4 checked),
  `pair_table(case, ids, K, out)` (best cluster of every two pieces, K contact offsets per pair by hull solidity).
* `g0_bigs.py case ratio time seeds area_thr [ids]`: spyrrow on the big pieces only (one_way) for a baseline.
* `match.py`: minimum total length over pairings of a marker's big pieces into clusters (DP over pairings).
* `pairs_9968.json`, `pairs_228.json`: the pair tables (a, b, strip density, (dy, dx, (uy, ux, k, vx)) in 4 mm pixels).

## Result (see the notes in the workspace for the full table)

Calibration: single-piece strip lattices match spyrrow on single-type nests (XL BK 0.590 lattice vs 0.590 spyrrow, S BK 0.649
vs 0.628, XL FRT 0.695 vs 0.669). Cross-type pairs help (mean pair density BK+FRT 0.659 vs same type 0.590; best 0.717), but
after assigning the 20 big pieces of the marker to pairs the ideal total length (every column repeated infinitely,
no transitions, raster optimism of 1-2 mm per contact) is only 2.0-2.6 % shorter than spyrrow on the bigs alone.

| order, marker | spyrrow bigs only | spyrrow full marker (240 s A/B0) | ideal cluster bands, bigs only |
|---|---|---|---|
| 9968 L1M2S1XL1 | 4760 mm (12 s), 4764 (60 s) | 4859 | 4636 (-2.6 %); BK+FRT same-size pairs only: 4694 |
| 228 L1M2S2XL1 | 5172-5193 mm (20 s) | 5490 | 5067 (-2.0 %); same-size pairs: 5746 (worse) |

The gate needs >= 3 points of efficiency (about 4 % length); the ideal bound gives at most 1.5-2 points, before smalls
(9968: +100 mm, 228: +310 mm over the bigs-only length) and transitions. NO-GO.
