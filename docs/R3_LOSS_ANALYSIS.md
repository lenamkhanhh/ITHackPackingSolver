# R3.1 loss analysis (demo_fast, 20 s, 11 datasets x 3 modes)

Source: `finals_core/results/work/bench_demo_fast_r31/*.report.json`, `bench_demo_fast_r31.json`, older sweeps for comparison.
Scripts and raw outputs: this folder (`q1.py` ... `q6.py`, `*_out.txt`). Nothing in the repository was edited.

## 0. Conventions

* Totals exclude `dev3-105-pcs`. 30 runs, 21 832.9 m of fabric, eta_all = **83.29 %** (83.35 % with the toy).
  Per mode: one_way 81.53 (7 436.7 m), bundle_one_way 83.40 (7 267.3 m), free_180 85.02 (7 128.9 m).
* Order areas are all about 900 m2 (897 to 908), so every dataset weighs the same. The "big orders matter more" caveat does not apply here.
* **Conversion: 1 m of fabric saved in the 30 runs = 0.003815 pp of eta_all** (100 m = 0.38 pp).
* "Set" = one garment (sum of the ratio). Marker fabric = plies x length_m. Tail = marker with <= 5 plies.
* Run-to-run noise (R3 vs R3.1, same code family): mean |dF| 3.5 m per run, std 4.5 m. The std of a 30-run sum is about 25 m = 0.10 pp.
  The R3 -> R3.1 gain (53.6 m, 0.20 pp) is about 2 sigma.
* Estimates that are guesses are marked **(guess)**.

## 1. Fabric decomposition

Columns: heavy = heaviest marker; rest = all other markers; tail = plies <= 5; single = 1-garment markers;
best = efficiency of the run's best marker; sav_best = fabric saved if every marker had the best marker's efficiency;
sav_heavy = same with the heaviest marker's efficiency (only markers below it); fold = tail fabric re-costed at the non-tail efficiency.

| case | mode | F m | markers | heavy F m | heavy % | heavy eff | rest F m | rest eff | tail n | tail F m | tail eff | single F m | single eff | best eff | sav_best m | sav_heavy m | fold m |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | bundle_one_way | 749.4 | 4 | 359.4 | 48 | 81.8 | 389.9 | 78.4 | 1 | 6.6 | 74.1 | 0.0 | - | 81.8 | 15.9 | 15.9 | 0.5 |
| 228 | free_180 | 722.9 | 3 | 634.4 | 88 | 83.4 | 88.4 | 79.6 | 1 | 35.2 | 77.7 | 0.0 | - | 83.4 | 4.0 | 4.0 | 2.3 |
| 228 | one_way | 785.6 | 5 | 631.4 | 80 | 77.3 | 154.2 | 72.3 | 2 | 14.0 | 72.6 | 23.5 | 63.0 | 77.3 | 10.0 | 10.0 | 0.7 |
| 232161 | bundle_one_way | 722.2 | 5 | 572.6 | 79 | 83.0 | 149.6 | 82.6 | 2 | 25.8 | 79.1 | 0.0 | - | 83.6 | 5.7 | 1.5 | 1.2 |
| 232161 | free_180 | 715.1 | 5 | 414.4 | 58 | 83.5 | 300.7 | 84.1 | 3 | 22.7 | 79.4 | 0.0 | - | 84.5 | 6.1 | 1.1 | 1.2 |
| 232161 | one_way | 734.6 | 6 | 574.7 | 78 | 82.1 | 159.9 | 79.6 | 3 | 19.6 | 77.2 | 0.0 | - | 82.1 | 4.9 | 4.9 | 1.1 |
| 282626 | bundle_one_way | 692.0 | 4 | 443.8 | 64 | 87.8 | 248.2 | 85.3 | 0 | 0.0 | - | 0.0 | - | 87.8 | 6.9 | 6.9 | 0.0 |
| 282626 | free_180 | 682.8 | 3 | 605.9 | 89 | 88.5 | 76.8 | 84.6 | 2 | 76.8 | 84.6 | 0.0 | - | 88.5 | 3.4 | 3.4 | 3.4 |
| 282626 | one_way | 698.4 | 3 | 615.7 | 88 | 87.1 | 82.7 | 78.5 | 1 | 31.0 | 82.1 | 51.7 | 76.4 | 87.1 | 8.1 | 8.1 | 1.5 |
| 44720 | bundle_one_way | 728.1 | 5 | 461.5 | 63 | 83.3 | 266.7 | 81.9 | 1 | 3.2 | 79.6 | 0.0 | - | 83.3 | 4.3 | 4.3 | 0.1 |
| 44720 | free_180 | 708.8 | 3 | 512.4 | 72 | 85.9 | 196.4 | 82.8 | 0 | 0.0 | - | 0.0 | - | 85.9 | 7.0 | 7.0 | 0.0 |
| 44720 | one_way | 713.3 | 4 | 243.9 | 34 | 85.7 | 469.4 | 83.9 | 1 | 11.3 | 83.2 | 0.0 | - | 85.7 | 10.0 | 10.0 | 0.2 |
| 54304 | bundle_one_way | 710.5 | 4 | 403.4 | 57 | 84.4 | 307.1 | 83.8 | 1 | 3.1 | 80.4 | 0.0 | - | 84.4 | 2.3 | 2.3 | 0.1 |
| 54304 | free_180 | 702.6 | 3 | 502.9 | 72 | 85.1 | 199.6 | 85.0 | 0 | 0.0 | - | 0.0 | - | 85.3 | 2.0 | 0.5 | 0.0 |
| 54304 | one_way | 717.7 | 5 | 345.4 | 48 | 84.3 | 372.3 | 82.3 | 1 | 9.1 | 79.5 | 4.5 | 77.8 | 84.3 | 8.7 | 8.7 | 0.4 |
| 9968 | bundle_one_way | 819.9 | 2 | 722.0 | 88 | 80.0 | 97.9 | 77.3 | 0 | 0.0 | - | 0.0 | - | 80.0 | 3.4 | 3.4 | 0.0 |
| 9968 | free_180 | 801.9 | 3 | 404.3 | 50 | 81.4 | 397.7 | 81.6 | 0 | 0.0 | - | 0.0 | - | 81.7 | 2.0 | 0.1 | 0.0 |
| 9968 | one_way | 872.8 | 3 | 362.1 | 41 | 75.6 | 510.7 | 74.4 | 0 | 0.0 | - | 0.0 | - | 75.6 | 8.3 | 8.3 | 0.0 |
| IN51 | bundle_one_way | 698.6 | 3 | 334.6 | 48 | 86.6 | 364.0 | 86.4 | 0 | 0.0 | - | 0.0 | - | 86.7 | 1.8 | 1.3 | 0.0 |
| IN51 | free_180 | 689.9 | 3 | 470.1 | 68 | 87.4 | 219.8 | 88.0 | 1 | 6.5 | 81.9 | 0.0 | - | 88.1 | 4.5 | 0.4 | 0.4 |
| IN51 | one_way | 714.9 | 4 | 282.2 | 39 | 85.3 | 432.7 | 84.0 | 0 | 0.0 | - | 0.0 | - | 85.6 | 9.3 | 7.4 | 0.0 |
| PPJ-QJM-002-100CT | bundle_one_way | 715.4 | 4 | 404.0 | 56 | 83.3 | 311.4 | 84.1 | 1 | 3.9 | 80.2 | 0.0 | - | 85.3 | 13.7 | 0.1 | 0.2 |
| PPJ-QJM-002-100CT | free_180 | 697.5 | 3 | 465.0 | 67 | 85.7 | 232.5 | 86.0 | 0 | 0.0 | - | 0.0 | - | 86.0 | 1.8 | 0.0 | 0.0 |
| PPJ-QJM-002-100CT | one_way | 740.3 | 6 | 391.7 | 53 | 81.0 | 348.6 | 80.7 | 2 | 16.8 | 75.8 | 0.0 | - | 81.3 | 3.9 | 2.1 | 1.1 |
| V3207-BLUE | bundle_one_way | 748.2 | 3 | 503.6 | 67 | 79.7 | 244.6 | 81.4 | 0 | 0.0 | - | 0.0 | - | 82.4 | 19.4 | 0.0 | 0.0 |
| V3207-BLUE | free_180 | 730.6 | 2 | 569.8 | 78 | 82.2 | 160.8 | 82.3 | 0 | 0.0 | - | 0.0 | - | 82.3 | 1.0 | 0.0 | 0.0 |
| V3207-BLUE | one_way | 770.1 | 3 | 347.1 | 45 | 77.7 | 423.0 | 78.2 | 0 | 0.0 | - | 0.0 | - | 78.5 | 4.7 | 0.0 | 0.0 |
| Z80252 | bundle_one_way | 682.9 | 5 | 412.3 | 60 | 88.3 | 270.5 | 87.9 | 2 | 13.6 | 87.0 | 0.0 | - | 88.3 | 1.1 | 1.1 | 0.2 |
| Z80252 | free_180 | 676.7 | 3 | 589.2 | 87 | 88.9 | 87.5 | 88.9 | 1 | 16.7 | 86.1 | 0.0 | - | 89.6 | 5.0 | 0.5 | 0.5 |
| Z80252 | one_way | 689.1 | 3 | 406.4 | 59 | 87.5 | 282.7 | 87.1 | 1 | 17.3 | 83.2 | 0.0 | - | 87.5 | 1.3 | 1.3 | 0.8 |

### Totals (30 runs)

| class | fabric m | share | efficiency % |
|---|---|---|---|
| heaviest marker of each run | 13 986 | 64.1 % | 83.78 |
| all other markers | 7 847 | 35.9 % | 82.32 |
| tail markers (<= 5 plies), 27 markers | 333 | 1.5 % | 80.99 |
| non-tail markers | 21 500 | 98.5 % | 83.29 |
| single-set markers, 4 markers (2 of them shelf columns) | 79.7 | 0.4 % | 72.52 |

| scenario | one_way | bundle | free_180 | all |
|---|---|---|---|---|
| every marker at the best marker's efficiency | 69.3 m | 74.5 m | 36.8 m | **180.7 m = 0.69 pp** |
| every marker at the heaviest marker's efficiency | 60.9 m | 36.9 m | 17.2 m | 115.0 m = 0.44 pp |
| tail fold (tail area at non-tail efficiency) | 5.8 m | 2.3 m | 8.0 m | **16.0 m = 0.06 pp** |
| remove the shelf-packed markers (see 5) | | | | 6.7 m = 0.03 pp |

Findings:

* The heaviest marker is 64 % of the fabric and its efficiency (83.8 %) is within 0.33 pp of the run's best marker on average.
  It is the best marker in 16 of 30 runs. The loss is the absolute level of the big markers, not a spread between markers.
* The "best marker" bound (0.69 pp) is optimistic: the best marker is often a short single-size or 3-4-set marker
  (V3207 bundle: 30-ply `L4`, 19.4 m of the 74.5 m; PPJ bundle 13.7 m; 228 bundle 15.9 m). The heaviest-marker bound (0.44 pp) is closer to reachable.
* Tail markers cost 1.5 % of the fabric and run only 2.3 pp below the other markers. Folding them away is worth at most 16 m (0.06 pp).
* one_way carries the most tail/single fabric (119 m tail + 80 m single, two of the four single-set markers are shelf columns); free_180 has 158 m of tail but loses only 8 m to it.

## 2. Efficiency vs number of sets, and nest time

Data: 317 measured layouts of R3.1 (`engine.layouts`, shelf fallbacks excluded) and 629 with R3 pooled. Efficiency = set area x sets / (length x W).
`engine` = cold nest of 1-2 s (scout/feedback, 1 s for 287 of 350 columns). `polish` = warm chain on the heavy ratios (about 8 s window, 2 slots, 13-17 nest-seconds on a heavy marker).
Pooled R3 + R3.1, mean efficiency % (n):

| source | mode | 1-2 sets | 3-4 | 5 | 6 | 7 | 8+ |
|---|---|---|---|---|---|---|---|
| cold 1-2 s | one_way | 71.5 (10) | 78.6 (12) | 78.4 (28) | 77.1 (58) | 76.1 (25) | 75.9 (19) |
| cold 1-2 s | bundle | 70.5 (16) | 78.2 (16) | 79.1 (35) | 79.8 (54) | 78.5 (16) | 78.9 (21) |
| cold 1-2 s | free_180 | 72.6 (23) | 78.4 (26) | 82.3 (37) | 79.8 (42) | 78.7 (19) | 78.5 (20) |
| polished | one_way | 78.5 (1) | 82.2 (8) | 80.7 (10) | 82.1 (11) | 81.6 (10) | 80.2 (13) |
| polished | bundle | - | 81.6 (10) | 86.8 (11) | 82.6 (12) | 84.2 (9) | 82.9 (7) |
| polished | free_180 | - | 84.1 (4) | 84.5 (16) | 85.6 (19) | 84.0 (5) | 84.3 (6) |

Within-dataset slope (efficiency pp per extra set, sets >= 3, dataset x mode fixed effects):

| source | one_way | bundle | free_180 | all |
|---|---|---|---|---|
| cold 1-2 s | +0.06 | +0.43 | +0.27 | +0.26 |
| polished (about 8 s) | +0.45 | -0.44 | -0.14 | **-0.09** (n=54, noise about +-0.3) |

* Cold nests gain about +0.26 pp per set, up to 5 sets, then flat. After polish the curve is flat or falling beyond 6 sets. There is **no evidence that markers larger than the current caps (6 to 8 sets) pay at about 8 s**.
* Efficiency does not rise with strip length (the end-waste effect is small against nest convergence): polished one_way 4-5 m 80.5, 5-6 m 79.3, 6-7 m 82.8; free_180 4-5 m 83.1, 5-6 m 84.8, 6-7 m 87.2 (n=2). No usable trend.
* Older sweep, other direction: V1 (max_sets 10, 100 plies) -> stress (max_sets 6, 50 plies, same time) gained +0.76 pp eta_all (19 of 30 runs better by > 0.5 pp, 6 worse). Smaller markers helped there. (Confounded with plies and V1's weaker polish.)
* Time matters more than size. Same sets, cold -> polished: +4.9 pp (one_way, 6 sets 77.1 -> 82.1), +2.8 pp (bundle, 79.8 -> 82.6), +5.8 pp (free, 79.8 -> 85.6).
* Polish gain on the incumbent (R3.1, 66 targets >= 100 m): mean 3.5 % of marker length, std 1.7 %. By nest-seconds spent on the marker (fabric weighted):
  0-3 s 0.85 %, 3-8 s 2.80 %, 8-14 s 4.17 %, > 14 s 3.71 %. For markers >= 300 m: T 8-12 s 3.84 %, 12-16 s 3.46 %, > 16 s 3.41 %.
  The curve saturates beyond about 10 nest-seconds. Regression on heavy markers: +0.5 % length per ln(T). 89 of 97 polish nests still improved the incumbent.
* Polish gain by sets: 1-4 sets 3.15 %, 5-6 sets 3.31 %, 7 sets 3.51 %, 8+ 3.59 %. Bigger markers start worse and polish repairs them, but the end efficiency is the same.

## 3. Mode gaps

eta % per dataset:

| case | one_way | bundle | free_180 | b - o | f - b | f - o |
|---|---|---|---|---|---|---|
| 228 | 76.33 | 80.02 | 82.95 | +3.69 | +2.93 | +6.63 |
| 232161 | 81.54 | 82.95 | 83.77 | +1.41 | +0.82 | +2.22 |
| 282626 | 86.10 | 86.89 | 88.07 | +0.79 | +1.18 | +1.97 |
| **44720** | 84.49 | **82.77** | 85.02 | **-1.72** | +2.25 | +0.53 |
| 54304 | 83.30 | 84.14 | 85.10 | +0.84 | +0.95 | +1.79 |
| 9968 | 74.88 | 79.70 | 81.49 | +4.82 | +1.79 | +6.61 |
| IN51 | 84.51 | 86.49 | 87.57 | +1.97 | +1.08 | +3.06 |
| PPJ-QJM-002-100CT | 80.84 | 83.65 | 85.80 | +2.82 | +2.15 | +4.96 |
| V3207-BLUE | 77.98 | 80.25 | 82.19 | +2.28 | +1.93 | +4.21 |
| Z80252 | 87.33 | 88.12 | 88.92 | +0.80 | +0.80 | +1.59 |

Mean: bundle - one_way +1.77 pp, free - bundle +1.59 pp. Only one inversion among the 10 real datasets: **44720 bundle is 1.72 pp (14.9 m, 0.057 pp of eta_all) below one_way**.
(Toy: free 91.4 < one_way 93.4, 2 markers instead of 1; ignored.)

Why 44720 bundle lost (plan choice plus nest luck, not engine capability):

* one_way polished `S2-M2-L1` to 85.7 % (6 419 mm) and `M2-L1-XL1` to 85.7 %. In bundle the 1-2 s scout nest of `S2-M2-L1` gave 75.6 % (7 275 mm) and `M2-L1-XL1` 78.2 %, so the leading plan (`max_synergy_long+fb`, scout leader `balanced_factory`) did not use them.
* The bundle search space contains the one_way solutions, so a polished bundle `S2-M2-L1` could not be worse than 85.7 %. Costing the one_way final plan with the bundle layouts gives 768.6 m, 55 m worse than one_way itself (cold layouts), so the bundle run had no way to see the plan.
* The bundle plan ended with 83.3 % (`S1-M1-L1-XL1`, 83 plies) as the heavy marker plus a shelf-packed `S2-M2` (7 plies, 78.7 %, source "shelf (no time left)", 2.0 m lost).
* A cold 1 s nest is a poor predictor of the polished ratio: polish gain std is 1.4 pp of efficiency (range 0 to 7 % of length), about the same as the 2.2 pp mean spread between polished ratios of one run.

Other gaps (matched ratios, both measured, length of the freer mode vs the stricter one, negative = freer shorter):

| pair | n | mean | freer longer | polished vs polished | cold vs cold |
|---|---|---|---|---|---|
| one_way -> bundle | 63 | -1.77 % | 13 | -2.96 % (n=7) | -2.32 % (n=34) |
| bundle -> free_180 | 57 | -0.94 % | 25 | -2.66 % (n=4) | -0.84 % (n=29) |
| one_way -> free_180 | 66 | -3.67 % | 13 | -5.58 % (n=6) | -3.59 % (n=39) |

* Pairs where the strict mode polished a ratio and the freer mode only has the cold nest: 13 for one_way/bundle (mean +3.85 %, freer longer) and 14 for bundle/free (+3.83 %). These are most of the "freer is longer" pairs (13 of 63 and 25 of 57 in total). The cause is effort asymmetry (plan choice), not nest capability.
* Where both were polished the freer mode wins by 2.7 to 5.6 %. The gap one_way -> free is larger when both are polished (-5.6 %) than when both are cold (-3.6 %): the freer modes profit more from polish.
* bundle's pipeline alternates warm and cold-start "split" jobs (every second job). The 3 cold split jobs logged (non-toy) never improved the incumbent.
* Cross-mode costing (final plan of the stricter mode costed with the freer mode's measured layouts) never gives less fabric than the freer final plan in the 30 pairs. Ratios the freer mode never nested are the missing part: 44720 one_way -> bundle (228 m of `S2-L1-XL1`), PPJ one_way -> bundle (5 ratios).

## 4. Plan choice

Per run: `phases.polish.plan` is the leader polished; the final plan is `best_strategy`. For the polished plan I take the `plans[]` entry with the most polished targets.

* Final plan vs polished plan: 18 of 30 final strategies are the polished plan (+slp). 12 of 30 are `measured_only(+post)` recompositions of measured columns (post MILP and recomposition). In 10 of 30 runs the final ratio set differs from the polished plan's ratio set.
* The recomposition is worth 29.1 m over the polished plan itself (10 runs); `post_milp` added a plan in 11 runs, improved 11, 9.3 m.
* The scout-leading strategy equals the final base strategy in 8 of 30 runs (the feedback replans change the leader).
* Fabric of the final plan on polished ratios: >= 90 % in 26 of 30 runs; < 90 %: 228 one_way 82 %, IN51 one_way 82 %, 282626 bundle 87 %, 282626 one_way 88 %.
* Counterfactual (each other plan of `plans[]`, every unpolished marker shortened by g = polish gain; take the best): **g = 3.4 % (R3.1 mean): 20.9 m = 0.08 pp; g = 2 %: 6.5 m = 0.02 pp.** Only three runs exceed 2 m: 228 one_way 5.4 m, 44720 one_way 5.0 m, 282626 bundle 2.7 m.
  This is a lower bound: plans never nested well (44720 bundle `S2-M2-L1`) are not in `plans[]`. Direct evidence for that tail: 44720 bundle 14.9 m behind one_way; V2 -> R3 regression of 17.1 m on the same run.
* Partial sweep `bench_demo_fast_r32_dual` (option `polish_dual`, 26 of 33 runs finished, sweep incomplete) is 41.7 m **worse** than R3.1 on the same runs (one_way +20.9, bundle +20.4, free +0.4). Polishing two plans does not pay yet (within noise of +-25 m, but no sign of gain).
* Best length ever seen per ratio (any of 5 sweeps) vs the R3.1 final marker: only 41.9 m (0.16 pp) above. Nest outcomes for a given ratio are tight; the variance is in which ratios get polished.
* Headroom from ratio choice: the heavy marker of each run vs the best polished ratio (>= 5 sets) of the same run: **66.3 m = 0.25 pp** (not the best in 20 of 28 runs; PPJ bundle +9.2 m, V3207 bundle +7.9 m, PPJ free +6.0 m). Mean spread of polished efficiency inside a run: 2.2 pp.

| case | mode | polish plan | final | same ratios | polished-plan F m | final F m | final fabric on polished ratios % | best other plan, if polished (m) | est. loss m |
|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | min_markers | measured_only+post | False | 796.1 | 785.6 | 82 | measured_only 786.4 -> 780.2 | 5.4 |
| 228 | bundle_one_way | balanced_factory+fb | balanced_factory+fb | True | 749.4 | 749.4 | 99 | high_eff_ratio+fb 769.6 -> 753.3 | 0.0 |
| 228 | free_180 | min_markers+fb | min_markers+fb+slp | True | 722.9 | 722.9 | 100 | min_markers+fb 725.2 -> 725.2 | 0.0 |
| 232161 | one_way | measured_only | measured_only+post+slp | False | 736.4 | 734.6 | 92 | measured_only+post 735.4 -> 733.3 | 1.3 |
| 232161 | bundle_one_way | measured_only | measured_only+post+slp | False | 725.3 | 722.2 | 95 | measured_only+post 723.9 -> 722.6 | 0.0 |
| 232161 | free_180 | high_eff_ratio+fb | high_eff_ratio+fb+slp | True | 715.1 | 715.1 | 97 | high_eff_ratio+fb 716.4 -> 715.7 | 0.0 |
| 282626 | one_way | measured_only | measured_only+post+slp | False | 700.8 | 698.4 | 88 | measured_only+post 699.4 -> 696.6 | 1.8 |
| 282626 | bundle_one_way | min_markers+fb | measured_only+post+slp | False | 693.8 | 692.0 | 87 | measured_only+post 692.4 -> 689.3 | 2.7 |
| 282626 | free_180 | max_synergy_long+fb | max_synergy_long+fb+slp | True | 682.8 | 682.8 | 100 | max_synergy_long+fb 683.2 -> 683.2 | 0.0 |
| 44720 | one_way | balanced_factory+fb | measured_only | False | 713.8 | 713.3 | 100 | high_eff_ratio 724.4 -> 708.3 | 5.0 |
| 44720 | bundle_one_way | max_synergy_long+fb | measured_only+post | False | 732.6 | 728.1 | 94 | measured_only 729.1 -> 727.3 | 0.8 |
| 44720 | free_180 | min_markers+fb | min_markers+fb | True | 708.8 | 708.8 | 100 | min_markers 730.1 -> 713.5 | 0.0 |
| 54304 | one_way | measured_only | measured_only+post+slp | True | 717.7 | 717.7 | 93 | measured_only 718.1 -> 716.0 | 1.7 |
| 54304 | bundle_one_way | high_eff_ratio+fb | high_eff_ratio+fb | True | 710.5 | 710.5 | 94 | measured_only 712.5 -> 709.7 | 0.8 |
| 54304 | free_180 | balanced_factory+fb | balanced_factory+fb | True | 702.6 | 702.6 | 100 | max_synergy_long+fb 720.9 -> 704.6 | 0.0 |
| 9968 | one_way | balanced_factory | balanced_factory+slp | True | 872.8 | 872.8 | 100 | min_markers 876.0 -> 872.2 | 0.6 |
| 9968 | bundle_one_way | min_markers | min_markers | True | 819.9 | 819.9 | 100 | max_synergy_long+fb 834.9 -> 824.6 | 0.0 |
| 9968 | free_180 | high_eff_ratio | high_eff_ratio+slp | True | 801.9 | 801.9 | 100 | high_eff_ratio 803.4 -> 803.4 | 0.0 |
| IN51 | one_way | measured_only | measured_only | True | 714.9 | 714.9 | 82 | balanced_factory 729.3 -> 716.9 | 0.0 |
| IN51 | bundle_one_way | min_markers | min_markers | True | 698.6 | 698.6 | 100 | balanced_factory 722.2 -> 705.2 | 0.0 |
| IN51 | free_180 | measured_only | measured_only+slp | True | 689.9 | 689.9 | 99 | measured_only 690.6 -> 690.4 | 0.0 |
| PPJ-QJM-002-100CT | one_way | measured_only | measured_only+post+slp | True | 740.3 | 740.3 | 98 | measured_only+post 740.8 -> 740.2 | 0.1 |
| PPJ-QJM-002-100CT | bundle_one_way | measured_only | measured_only+post+slp | False | 717.6 | 715.4 | 99 | measured_only+post 716.9 -> 716.8 | 0.0 |
| PPJ-QJM-002-100CT | free_180 | max_synergy_long+fb | max_synergy_long+fb+slp | True | 697.5 | 697.5 | 100 | max_synergy_long+fb 698.4 -> 698.4 | 0.0 |
| V3207-BLUE | one_way | min_markers+fb | min_markers+fb | True | 770.1 | 770.1 | 100 | measured_only 798.7 -> 783.0 | 0.0 |
| V3207-BLUE | bundle_one_way | balanced_factory+fb | balanced_factory+fb+slp | True | 748.2 | 748.2 | 100 | balanced_factory+fb 748.3 -> 748.3 | 0.0 |
| V3207-BLUE | free_180 | min_markers+fb | min_markers+fb+slp | True | 730.6 | 730.6 | 100 | min_markers+fb 730.9 -> 730.9 | 0.0 |
| Z80252 | one_way | min_markers | min_markers+slp | True | 689.1 | 689.1 | 97 | min_markers 689.6 -> 689.0 | 0.1 |
| Z80252 | bundle_one_way | min_markers+fb | measured_only+post+slp | False | 684.2 | 682.9 | 96 | measured_only+post 683.3 -> 682.3 | 0.6 |
| Z80252 | free_180 | min_markers+fb | measured_only+post+slp | False | 677.8 | 676.7 | 98 | measured_only 691.5 -> 676.9 | 0.0 |

## 5. Time

Mean per run, 30 runs (budget 20 s; `nest_end` 17.8 s, `hard_end` 18.8 s, 12 workers = 3 nests x 4 threads):

| phase | mean s | min | max | share of 20 s |
|---|---|---|---|---|
| init | 0.00 | 0.00 | 0.01 | 0.0 % |
| plan (serial, before scout) | 1.53 | 1.07 | 1.80 | 7.6 % |
| scout | 6.48 | 5.24 | 7.59 | 32.4 % |
| feedback | 0.85 | 0.06 | 1.62 | 4.3 % |
| polish | 8.08 | 6.52 | 10.69 | 40.4 % |
| post_milp | 0.01 | 0.01 | 0.02 | 0.0 % |
| SLP | 0.57 | 0.00 | 2.08 | 2.9 % |
| check (strict check of all candidate plans) | 0.73 | 0.45 | 1.08 | 3.7 % |
| write | 0.07 | 0.03 | 0.14 | 0.4 % |
| **total** | **18.42** | 17.79 | 19.84 | 92.1 % |

* **Unused time to 20 s: 1.58 s per run (one_way 1.52, bundle 1.74, free 1.49).** Slowest run 19.84 s, so the margin is thin on the worst case: a safe reclaim is about 0.5 s.
* Polish window ends on average 0.8 s before `nest_end`. Slot utilisation 95 % (min 65 %), 22.7 nest-seconds per run in a 8.0 s window.
* Scout and feedback: about 11.7 columns nested per run (344 of 488 nest-seconds, 70 %; 358 of 470 columns, 76 %, are not in the final plan) and 12.7 skipped (101 columns of the final layouts are "shelf (no time left)" estimates; 4 shelf-packed markers (66.9 m of fabric, 6.7 m lost against the other markers of their run) sit in final plans).
* Fabric at the scout checkpoint minus final: 931.8 m (4.1 %). Polish alone: 760.2 m in 242 s of polish wall time = 3.1 m/s (R3: 700.6 m).
* **SLP: 15.6 m (0.059 pp) in 17.2 s over 19 runs that ran it** (0.9 m/s; 11 runs skipped it). Best: 228 free 2.3 m, 232161 bundle 1.7 m, PPJ bundle 1.5 m.
  Per second it still beats the marginal polish second: +1 s of polish is about +0.06 % of heavy-marker length (regression 0.5 %/ln T) = about 0.3 m per run, vs 0.9 m per SLP second.
* Polish nest outcomes: 89 of 97 improved; all 3 non-toy cold-start `split1` jobs (bundle) did not; 4 warm starts were refused (collision loss).

## 6. Ranked next directions

Gains are in pp of eta_all (30 runs). Baseline 83.29 %.

| rank | direction | estimated gain | evidence |
|---|---|---|---|
| 1 | **Re-rank ratios by polished result; polish 2 ratio variants for the heavy marker instead of 2 seeds of the same ratio**, then build the plan from polished lengths | bound 0.25 pp (66 m); **0.10-0.15 pp (guess)** | polished efficiency spread inside a run 2.2 pp; heavy marker is not the best polished ratio in 20 of 28 runs; cold 1 s nest vs polished differs by 3.5 % (std 1.7 %); 44720 bundle never polished the `S2-M2-L1` that one_way got to 85.7 %; seeds of the same ratio saturate beyond about 10 nest-seconds |
| 2 | **Reclaim idle and wasted time for polish**: overlap the 1.5 s serial plan with first scout nests, scout fewer low-prior columns (76 % of scouted columns are never used), strict-check only the top 2 plans (check 0.73 s), use about 0.5 s of the 1.58 s tail | **0.10-0.20 pp (guess)**: +3 s of polish = +37 % time = +0.16 % of polished length (0.5 %/ln T) = about 35 m = 0.13 pp | timings above; gain saturates (T > 12 s no better), so the upper end is unlikely. Risk: scout cuts hurt plan choice (direction 5) |
| 3 | **Small-marker cleanup**: no shelf-packed columns in final plans (reserve a minimum nest for a final-plan column), fold tails into neighbouring markers when the plan allows (tail 333 m at 81.0 %) | 0.06 pp tail fold + 0.03 pp shelf = **0.04-0.09 pp** (upper bound measured) | 27 tail markers 333 m; 4 shelf markers 66.9 m at 62-79 % (6.7 m lost) |
| 4 | **Bundle and free_180 nests with warm seeds from a feasible cheaper-mode layout** (a one_way layout is a valid bundle/free start if the angle signature allows it) plus no cold-split jobs in bundle once a warm start exists | about 0.05 pp **(guess)** | 44720 bundle -14.9 m vs one_way; freer-mode polished length is 2.7-5.6 % shorter than strict, but cold-only freer nests are 3.8 % longer than polished strict; 3 cold `split1` jobs gave no gain |
| 5 | **Plan choice robustness** (project final fabric with a learning curve instead of 1-2 s lengths; top-2 plan polish early then keep the winner) | 0.02-0.08 pp (counterfactual 6.5-20.9 m); partial R3.2 dual sweep +41.7 m worse | counterfactual in section 4; most of the plan-choice loss is the ratio-polish effect of direction 1 |

Not promising at this budget:

* Larger markers: polished slope -0.09 pp/set, flat beyond 6 sets; V1 -> stress (10 -> 6 sets) was +0.76 pp. If anything the cap could drop to 6 (**guess** 0.0 to +0.1 pp, untested on R3.1).
* More time on one ratio past about 10-12 nest-seconds: gain curve flat (3.8 % -> 3.4 %).
* Folding tail markers alone: 0.06 pp at best.
* The headline R3 -> R3.1 gain (0.20 pp) is within 2 sigma of sweep noise; do not rank sub-0.1 pp changes on one sweep (std of the 30-run sum about 0.10 pp).

Total of directions 1-5, if all realised: about 0.3-0.5 pp **(guess)**. The remaining big levers are in the nest engine and are not visible in these logs: the heavy marker is already within 0.2 % of the best length ever seen for its ratio.

