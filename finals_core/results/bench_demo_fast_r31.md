# Bench `demo_fast_r31` / preset `base` / profile `demo_fast`

git da390e2d, seed 0, options `{}`, limits `{"max_plies": null, "max_sets": null, "max_table_len": null}`, jobs 1, started 2026-12-26 15:11:02

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 0 | 0 | 0 | 0 | 81.59 | 82.79 | 74.88 | 9968/one_way | 7476.89 | 203.36 | 19.13 |
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 83.46 | 84.39 | 79.70 | 9968/bundle_one_way | 7307.46 | 201.34 | 18.76 |
| free_180 | 11 | 0 | 0 | 0 | 0 | 85.06 | 85.66 | 81.49 | 9968/free_180 | 7169.90 | 202.09 | 19.84 |
| ALL | 33 | 0 | 0 | 0 | 0 | 83.35 | 84.28 | 74.88 | 9968/one_way | 21954.25 | 606.79 | 19.84 |

| case | mode | valid | status | violations | markers | spreads | fabric m | eta % | proc s | wall s | best strategy | plans | proposed limits (plies / sets / len) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | yes | OK |  | 5 | 5 | 785.62 | 76.33 | 18.57 | 19.13 | measured_only+post | 6 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | bundle_one_way | yes | OK |  | 4 | 4 | 749.37 | 80.02 | 18.33 | 18.96 | balanced_factory+fb | 6 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | free_180 | yes | OK |  | 3 | 4 | 722.87 | 82.95 | 18.84 | 19.41 | min_markers+fb+slp | 5 | plies=100 / sets=7 / table_len=8000.0 |
| 232161 | one_way | yes | OK |  | 6 | 7 | 734.63 | 81.54 | 18.21 | 18.78 | measured_only+post+slp | 5 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | bundle_one_way | yes | OK |  | 5 | 6 | 722.19 | 82.95 | 18.22 | 18.76 | measured_only+post+slp | 6 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | free_180 | yes | OK |  | 5 | 5 | 715.12 | 83.77 | 18.40 | 18.98 | high_eff_ratio+fb+slp | 6 | plies=100 / sets=8 / table_len=5500.0 |
| 282626 | one_way | yes | OK |  | 3 | 3 | 698.37 | 86.10 | 19.13 | 19.73 | measured_only+post+slp | 7 | plies=100 / sets=7 / table_len=9500.0 |
| 282626 | bundle_one_way | yes | OK |  | 4 | 4 | 692.04 | 86.89 | 18.39 | 18.97 | measured_only+post+slp | 8 | plies=100 / sets=7 / table_len=9000.0 |
| 282626 | free_180 | yes | OK |  | 3 | 3 | 682.78 | 88.07 | 19.42 | 20.00 | max_synergy_long+fb+slp | 9 | plies=100 / sets=7 / table_len=9000.0 |
| 44720 | one_way | yes | OK |  | 4 | 4 | 713.28 | 84.49 | 19.06 | 19.69 | measured_only | 7 | plies=100 / sets=7 / table_len=11500.0 |
| 44720 | bundle_one_way | yes | OK |  | 5 | 5 | 728.15 | 82.77 | 18.46 | 19.02 | measured_only+post | 10 | plies=100 / sets=7 / table_len=11000.0 |
| 44720 | free_180 | yes | OK |  | 3 | 3 | 708.84 | 85.02 | 19.84 | 20.49 | min_markers+fb | 5 | plies=100 / sets=7 / table_len=11000.0 |
| 54304 | one_way | yes | OK |  | 5 | 5 | 717.69 | 83.30 | 18.36 | 18.93 | measured_only+post+slp | 7 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | bundle_one_way | yes | OK |  | 4 | 4 | 710.53 | 84.14 | 18.32 | 18.87 | high_eff_ratio+fb | 7 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | free_180 | yes | OK |  | 3 | 4 | 702.56 | 85.10 | 18.06 | 18.61 | balanced_factory+fb | 7 | plies=100 / sets=7 / table_len=6000.0 |
| 9968 | one_way | yes | OK |  | 3 | 3 | 872.77 | 74.88 | 18.36 | 18.89 | balanced_factory+slp | 7 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | bundle_one_way | yes | OK |  | 2 | 3 | 819.95 | 79.70 | 17.79 | 18.30 | min_markers | 6 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | free_180 | yes | OK |  | 3 | 3 | 801.93 | 81.49 | 18.21 | 18.67 | high_eff_ratio+slp | 8 | plies=100 / sets=6 / table_len=7000.0 |
| IN51 | one_way | yes | OK |  | 4 | 4 | 714.91 | 84.51 | 18.61 | 19.09 | measured_only | 5 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | bundle_one_way | yes | OK |  | 3 | 3 | 698.60 | 86.49 | 18.26 | 18.76 | min_markers | 4 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | free_180 | yes | OK |  | 3 | 3 | 689.95 | 87.57 | 18.04 | 18.53 | measured_only+slp | 8 | plies=100 / sets=6 / table_len=9000.0 |
| PPJ-QJM-002-100CT | one_way | yes | OK |  | 6 | 6 | 740.32 | 80.84 | 18.27 | 18.76 | measured_only+post+slp | 6 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | bundle_one_way | yes | OK |  | 4 | 4 | 715.39 | 83.65 | 18.11 | 18.59 | measured_only+post+slp | 6 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | free_180 | yes | OK |  | 3 | 3 | 697.50 | 85.80 | 17.95 | 18.43 | max_synergy_long+fb+slp | 5 | plies=100 / sets=8 / table_len=7000.0 |
| V3207-BLUE | one_way | yes | OK |  | 3 | 3 | 770.05 | 77.98 | 18.13 | 18.63 | min_markers+fb | 6 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | bundle_one_way | yes | OK |  | 3 | 4 | 748.22 | 80.25 | 18.32 | 18.81 | balanced_factory+fb+slp | 6 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | free_180 | yes | OK |  | 2 | 3 | 730.61 | 82.19 | 18.35 | 18.84 | min_markers+fb+slp | 9 | plies=100 / sets=8 / table_len=6500.0 |
| Z80252 | one_way | yes | OK |  | 3 | 4 | 689.09 | 87.33 | 18.09 | 18.57 | min_markers+slp | 5 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | bundle_one_way | yes | OK |  | 5 | 6 | 682.87 | 88.12 | 18.39 | 18.85 | measured_only+post+slp | 10 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | free_180 | yes | OK |  | 3 | 4 | 676.74 | 88.92 | 18.00 | 18.71 | measured_only+post+slp | 7 | plies=100 / sets=6 / table_len=4000.0 |
| dev3-105-pcs | one_way | yes | OK |  | 1 | 1 | 40.15 | 93.40 | 18.56 | 19.05 | max_synergy_long | 5 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | bundle_one_way | yes | OK |  | 1 | 1 | 40.16 | 93.36 | 18.76 | 19.25 | max_synergy_long | 6 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | free_180 | yes | OK |  | 2 | 2 | 41.01 | 91.43 | 16.97 | 17.43 | measured_only+slp | 8 | plies=100 / sets=16 / table_len=6500.0 |
