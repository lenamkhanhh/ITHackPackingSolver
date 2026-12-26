# Bench `deep_r32` / preset `base` / profile `deep`

git 8ba0b8d2, seed 0, options `{}`, limits `{"max_plies": null, "max_sets": null, "max_table_len": null}`, jobs 1, started 2026-12-26 16:02:48

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 0 | 0 | 0 | 0 | 83.38 | 84.44 | 76.18 | 9968/one_way | 7316.64 | 914.46 | 85.96 |
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 85.69 | 86.46 | 81.01 | 9968/bundle_one_way | 7117.83 | 916.39 | 86.18 |
| free_180 | 11 | 0 | 0 | 0 | 0 | 86.81 | 87.48 | 82.72 | 9968/free_180 | 7025.12 | 921.23 | 86.32 |
| ALL | 33 | 0 | 0 | 0 | 0 | 85.27 | 86.12 | 76.18 | 9968/one_way | 21459.59 | 2752.08 | 86.32 |

| case | mode | valid | status | violations | markers | spreads | fabric m | eta % | proc s | wall s | best strategy | plans | proposed limits (plies / sets / len) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | yes | OK |  | 4 | 4 | 756.88 | 79.22 | 85.81 | 86.36 | high_eff_ratio+fb+slp | 13 | plies=100 / sets=13 / table_len=15500.0 |
| 228 | bundle_one_way | yes | OK |  | 4 | 4 | 723.82 | 82.84 | 85.44 | 86.10 | measured_only+slp | 12 | plies=100 / sets=13 / table_len=15000.0 |
| 228 | free_180 | yes | OK |  | 4 | 4 | 716.25 | 83.72 | 85.23 | 85.79 | balanced_factory+slp | 12 | plies=100 / sets=13 / table_len=15000.0 |
| 232161 | one_way | yes | OK |  | 4 | 5 | 704.65 | 85.01 | 85.96 | 86.52 | high_eff_ratio+fb+slp | 13 | plies=100 / sets=14 / table_len=10000.0 |
| 232161 | bundle_one_way | yes | OK |  | 4 | 4 | 700.59 | 85.51 | 86.18 | 86.80 | high_eff_ratio+fb+slp | 13 | plies=100 / sets=14 / table_len=9500.0 |
| 232161 | free_180 | yes | OK |  | 5 | 6 | 689.43 | 86.89 | 86.32 | 86.93 | high_eff_ratio+fb+slp | 14 | plies=100 / sets=14 / table_len=9500.0 |
| 282626 | one_way | yes | OK |  | 3 | 3 | 691.04 | 87.02 | 84.41 | 84.99 | balanced_factory+fb+slp | 13 | plies=100 / sets=13 / table_len=17500.0 |
| 282626 | bundle_one_way | yes | OK |  | 4 | 4 | 680.28 | 88.39 | 83.85 | 84.42 | measured_only+post+slp | 14 | plies=100 / sets=13 / table_len=17000.0 |
| 282626 | free_180 | yes | OK |  | 3 | 3 | 670.96 | 89.62 | 85.55 | 86.12 | min_markers+fb+slp | 12 | plies=100 / sets=13 / table_len=17000.0 |
| 44720 | one_way | yes | OK |  | 3 | 3 | 706.54 | 85.30 | 84.23 | 84.80 | min_markers+fb+slp | 9 | plies=100 / sets=14 / table_len=22500.0 |
| 44720 | bundle_one_way | yes | OK |  | 3 | 3 | 697.26 | 86.43 | 85.36 | 85.94 | measured_only+slp | 11 | plies=100 / sets=14 / table_len=22000.0 |
| 44720 | free_180 | yes | OK |  | 3 | 3 | 689.22 | 87.44 | 84.70 | 85.28 | measured_only+slp | 11 | plies=100 / sets=14 / table_len=22000.0 |
| 54304 | one_way | yes | OK |  | 4 | 5 | 700.31 | 85.37 | 83.64 | 84.22 | measured_only+slp | 11 | plies=100 / sets=14 / table_len=12000.0 |
| 54304 | bundle_one_way | yes | OK |  | 7 | 7 | 692.10 | 86.38 | 85.47 | 86.02 | measured_only+post+slp | 15 | plies=100 / sets=14 / table_len=11500.0 |
| 54304 | free_180 | yes | OK |  | 4 | 4 | 683.63 | 87.45 | 85.74 | 86.33 | high_eff_ratio+fb+slp | 15 | plies=100 / sets=14 / table_len=11500.0 |
| 9968 | one_way | yes | OK |  | 2 | 3 | 857.78 | 76.18 | 82.42 | 82.98 | min_markers+slp | 7 | plies=100 / sets=13 / table_len=16000.0 |
| 9968 | bundle_one_way | yes | OK |  | 2 | 3 | 806.68 | 81.01 | 83.80 | 84.37 | min_markers+fb+slp | 9 | plies=100 / sets=13 / table_len=15500.0 |
| 9968 | free_180 | yes | OK |  | 3 | 3 | 789.98 | 82.72 | 84.99 | 85.56 | measured_only+slp | 7 | plies=100 / sets=13 / table_len=15500.0 |
| IN51 | one_way | yes | OK |  | 4 | 4 | 705.33 | 85.66 | 85.47 | 86.04 | measured_only+slp | 10 | plies=100 / sets=13 / table_len=20500.0 |
| IN51 | bundle_one_way | yes | OK |  | 2 | 2 | 683.50 | 88.40 | 85.98 | 86.57 | min_markers+fb+slp | 13 | plies=100 / sets=13 / table_len=20000.0 |
| IN51 | free_180 | yes | OK |  | 2 | 2 | 679.81 | 88.88 | 85.38 | 86.00 | min_markers+fb+slp | 11 | plies=100 / sets=13 / table_len=20000.0 |
| PPJ-QJM-002-100CT | one_way | yes | OK |  | 5 | 5 | 730.56 | 81.92 | 85.45 | 86.02 | measured_only+slp | 13 | plies=100 / sets=14 / table_len=12000.0 |
| PPJ-QJM-002-100CT | bundle_one_way | yes | OK |  | 5 | 5 | 696.06 | 85.98 | 85.58 | 86.13 | measured_only+post+slp | 13 | plies=100 / sets=14 / table_len=12000.0 |
| PPJ-QJM-002-100CT | free_180 | yes | OK |  | 3 | 3 | 687.16 | 87.09 | 85.24 | 85.80 | measured_only+slp | 12 | plies=100 / sets=14 / table_len=12000.0 |
| V3207-BLUE | one_way | yes | OK |  | 3 | 3 | 741.25 | 81.01 | 85.25 | 85.79 | measured_only+slp | 11 | plies=100 / sets=14 / table_len=11500.0 |
| V3207-BLUE | bundle_one_way | yes | OK |  | 4 | 5 | 720.16 | 83.38 | 84.99 | 85.54 | measured_only+slp | 13 | plies=100 / sets=14 / table_len=11000.0 |
| V3207-BLUE | free_180 | yes | OK |  | 3 | 4 | 710.13 | 84.56 | 84.34 | 84.89 | high_eff_ratio+fb+slp | 12 | plies=100 / sets=14 / table_len=11000.0 |
| Z80252 | one_way | yes | OK |  | 4 | 5 | 682.39 | 88.18 | 82.62 | 83.24 | measured_only+slp | 12 | plies=100 / sets=13 / table_len=9000.0 |
| Z80252 | bundle_one_way | yes | OK |  | 4 | 6 | 677.45 | 88.83 | 84.27 | 84.82 | high_eff_ratio+fb+slp | 14 | plies=100 / sets=13 / table_len=9000.0 |
| Z80252 | free_180 | yes | OK |  | 5 | 6 | 668.62 | 90.00 | 86.31 | 86.87 | measured_only+post+slp | 16 | plies=100 / sets=13 / table_len=9000.0 |
| dev3-105-pcs | one_way | yes | OK |  | 2 | 2 | 39.92 | 93.94 | 69.21 | 69.78 | measured_only | 7 | plies=100 / sets=28 / table_len=11500.0 |
| dev3-105-pcs | bundle_one_way | yes | OK |  | 2 | 2 | 39.94 | 93.89 | 65.48 | 66.06 | max_synergy_long | 6 | plies=100 / sets=28 / table_len=11500.0 |
| dev3-105-pcs | free_180 | yes | OK |  | 2 | 2 | 39.94 | 93.90 | 67.43 | 67.99 | max_synergy_long | 6 | plies=100 / sets=28 / table_len=11500.0 |
