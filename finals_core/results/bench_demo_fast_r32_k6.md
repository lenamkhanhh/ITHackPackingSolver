# Bench `demo_fast_r32_k6` / preset `base` / profile `demo_fast`

git 8ba0b8d2, seed 0, options `{"max_sets_cap": 6}`, limits `{"max_plies": null, "max_sets": null, "max_table_len": null}`, jobs 1, started 2026-12-26 15:52:13

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 0 | 0 | 0 | 0 | 81.17 | 81.49 | 74.33 | 9968/one_way | 7516.03 | 201.07 | 19.25 |
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 83.66 | 83.64 | 79.56 | 9968/bundle_one_way | 7289.78 | 200.60 | 19.46 |
| free_180 | 11 | 0 | 0 | 0 | 0 | 85.02 | 84.86 | 81.17 | 9968/free_180 | 7173.52 | 200.86 | 19.55 |
| ALL | 33 | 0 | 0 | 0 | 0 | 83.25 | 83.33 | 74.33 | 9968/one_way | 21979.33 | 602.54 | 19.55 |

| case | mode | valid | status | violations | markers | spreads | fabric m | eta % | proc s | wall s | best strategy | plans | proposed limits (plies / sets / len) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | yes | OK |  | 5 | 5 | 799.34 | 75.02 | 18.68 | 19.21 | measured_only+post | 8 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | bundle_one_way | yes | OK |  | 3 | 3 | 734.50 | 81.64 | 17.80 | 18.36 | min_markers | 5 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | free_180 | yes | OK |  | 4 | 4 | 720.59 | 83.21 | 18.21 | 18.78 | measured_only | 6 | plies=100 / sets=7 / table_len=8000.0 |
| 232161 | one_way | yes | OK |  | 6 | 7 | 738.28 | 81.14 | 18.43 | 19.00 | measured_only+post+slp | 9 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | bundle_one_way | yes | OK |  | 4 | 5 | 717.98 | 83.43 | 18.15 | 18.76 | high_eff_ratio+fb+slp | 7 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | free_180 | yes | OK |  | 5 | 6 | 711.56 | 84.19 | 18.11 | 18.68 | measured_only+post | 6 | plies=100 / sets=8 / table_len=5500.0 |
| 282626 | one_way | yes | OK |  | 3 | 3 | 704.95 | 85.30 | 18.43 | 19.04 | min_markers+slp | 7 | plies=100 / sets=7 / table_len=9500.0 |
| 282626 | bundle_one_way | yes | OK |  | 6 | 6 | 694.08 | 86.64 | 19.05 | 19.67 | measured_only+post+slp | 9 | plies=100 / sets=7 / table_len=9000.0 |
| 282626 | free_180 | yes | OK |  | 4 | 4 | 687.40 | 87.48 | 17.94 | 18.64 | measured_only+post | 8 | plies=100 / sets=7 / table_len=9000.0 |
| 44720 | one_way | yes | OK |  | 5 | 5 | 708.07 | 85.11 | 18.34 | 18.93 | measured_only+post | 8 | plies=100 / sets=7 / table_len=11500.0 |
| 44720 | bundle_one_way | yes | OK |  | 4 | 4 | 727.30 | 82.86 | 18.26 | 18.80 | high_eff_ratio+fb | 8 | plies=100 / sets=7 / table_len=11000.0 |
| 44720 | free_180 | yes | OK |  | 3 | 3 | 698.58 | 86.27 | 19.55 | 20.11 | measured_only+post | 6 | plies=100 / sets=7 / table_len=11000.0 |
| 54304 | one_way | yes | OK |  | 6 | 7 | 717.60 | 83.31 | 19.25 | 19.82 | measured_only+post+slp | 7 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | bundle_one_way | yes | OK |  | 6 | 6 | 716.03 | 83.50 | 17.87 | 18.43 | measured_only+post | 5 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | free_180 | yes | OK |  | 6 | 7 | 703.59 | 84.97 | 17.99 | 18.54 | measured_only+post | 7 | plies=100 / sets=7 / table_len=6000.0 |
| 9968 | one_way | yes | OK |  | 3 | 3 | 879.12 | 74.33 | 17.90 | 18.43 | balanced_factory | 6 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | bundle_one_way | yes | OK |  | 2 | 3 | 821.42 | 79.56 | 18.05 | 18.62 | min_markers+fb+slp | 8 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | free_180 | yes | OK |  | 3 | 4 | 805.09 | 81.17 | 17.99 | 18.54 | min_markers+fb | 9 | plies=100 / sets=6 / table_len=7000.0 |
| IN51 | one_way | yes | OK |  | 4 | 4 | 719.62 | 83.96 | 18.45 | 19.02 | measured_only+slp | 8 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | bundle_one_way | yes | OK |  | 3 | 3 | 701.25 | 86.16 | 19.46 | 20.01 | balanced_factory | 5 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | free_180 | yes | OK |  | 3 | 3 | 688.58 | 87.75 | 18.21 | 18.78 | measured_only+post | 7 | plies=100 / sets=6 / table_len=9000.0 |
| PPJ-QJM-002-100CT | one_way | yes | OK |  | 3 | 4 | 743.70 | 80.47 | 18.10 | 18.65 | min_markers+slp | 5 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | bundle_one_way | yes | OK |  | 4 | 5 | 715.26 | 83.67 | 18.88 | 19.40 | min_markers+fb+slp | 8 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | free_180 | yes | OK |  | 4 | 4 | 706.01 | 84.77 | 18.14 | 18.67 | min_markers+fb+slp | 6 | plies=100 / sets=8 / table_len=7000.0 |
| V3207-BLUE | one_way | yes | OK |  | 3 | 4 | 769.83 | 78.00 | 18.39 | 18.92 | balanced_factory+fb+slp | 9 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | bundle_one_way | yes | OK |  | 2 | 3 | 738.33 | 81.33 | 18.13 | 18.64 | measured_only+slp | 6 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | free_180 | yes | OK |  | 2 | 3 | 727.82 | 82.50 | 18.60 | 19.13 | measured_only | 5 | plies=100 / sets=8 / table_len=6500.0 |
| Z80252 | one_way | yes | OK |  | 3 | 4 | 690.09 | 87.20 | 18.14 | 18.68 | balanced_factory+fb+slp | 6 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | bundle_one_way | yes | OK |  | 4 | 5 | 678.16 | 88.73 | 18.18 | 18.71 | min_markers+fb | 6 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | free_180 | yes | OK |  | 3 | 4 | 678.87 | 88.64 | 18.91 | 19.44 | balanced_factory+fb | 7 | plies=100 / sets=6 / table_len=4000.0 |
| dev3-105-pcs | one_way | yes | OK |  | 3 | 3 | 45.44 | 82.53 | 16.96 | 17.49 | measured_only+slp | 9 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | bundle_one_way | yes | OK |  | 3 | 3 | 45.45 | 82.50 | 16.79 | 17.35 | measured_only+slp | 9 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | free_180 | yes | OK |  | 3 | 3 | 45.42 | 82.55 | 17.22 | 17.77 | measured_only+slp | 9 | plies=100 / sets=16 / table_len=6500.0 |
