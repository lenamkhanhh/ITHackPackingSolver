# Bench `demo_fast_r32_dual` / preset `base` / profile `demo_fast`

git 5ebb8bdb, seed 0, options `{"polish_dual": true}`, limits `{"max_plies": null, "max_sets": null, "max_table_len": null}`, jobs 1, started 2026-12-26 15:22:02

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 0 | 0 | 0 | 0 | 81.35 | 82.58 | 74.47 | 9968/one_way | 7499.81 | 200.19 | 18.57 |
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 83.19 | 84.15 | 79.69 | V3207-BLUE/bundle_one_way | 7330.70 | 201.83 | 18.74 |
| free_180 | 11 | 0 | 0 | 0 | 0 | 84.83 | 85.64 | 80.21 | V3207-BLUE/free_180 | 7189.16 | 205.38 | 19.30 |
| ALL | 33 | 0 | 0 | 0 | 0 | 83.10 | 84.12 | 74.47 | 9968/one_way | 22019.67 | 607.40 | 19.30 |

| case | mode | valid | status | violations | markers | spreads | fabric m | eta % | proc s | wall s | best strategy | plans | proposed limits (plies / sets / len) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | yes | OK |  | 5 | 5 | 793.52 | 75.57 | 17.90 | 18.36 | measured_only+post+slp | 7 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | bundle_one_way | yes | OK |  | 5 | 5 | 751.82 | 79.76 | 18.23 | 18.69 | measured_only+post | 5 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | free_180 | yes | OK |  | 3 | 4 | 723.85 | 82.84 | 18.84 | 19.28 | min_markers+fb+slp | 5 | plies=100 / sets=7 / table_len=8000.0 |
| 232161 | one_way | yes | OK |  | 5 | 6 | 736.33 | 81.36 | 17.79 | 18.25 | measured_only | 3 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | bundle_one_way | yes | OK |  | 5 | 6 | 721.58 | 83.02 | 18.07 | 18.56 | measured_only+post+slp | 6 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | free_180 | yes | OK |  | 4 | 4 | 715.99 | 83.67 | 18.64 | 19.12 | high_eff_ratio+fb+slp | 7 | plies=100 / sets=8 / table_len=5500.0 |
| 282626 | one_way | yes | OK |  | 3 | 3 | 700.95 | 85.79 | 18.57 | 19.05 | min_markers+fb+slp | 8 | plies=100 / sets=7 / table_len=9500.0 |
| 282626 | bundle_one_way | yes | OK |  | 5 | 5 | 695.52 | 86.46 | 18.55 | 19.05 | measured_only+post | 8 | plies=100 / sets=7 / table_len=9000.0 |
| 282626 | free_180 | yes | OK |  | 3 | 3 | 683.62 | 87.96 | 19.23 | 19.78 | max_synergy_long+fb+slp | 9 | plies=100 / sets=7 / table_len=9000.0 |
| 44720 | one_way | yes | OK |  | 4 | 4 | 708.91 | 85.01 | 18.13 | 18.61 | min_markers | 6 | plies=100 / sets=7 / table_len=11500.0 |
| 44720 | bundle_one_way | yes | OK |  | 5 | 5 | 729.42 | 82.62 | 18.26 | 18.73 | measured_only+dual | 10 | plies=100 / sets=7 / table_len=11000.0 |
| 44720 | free_180 | yes | OK |  | 4 | 4 | 701.52 | 85.91 | 18.57 | 19.04 | measured_only+dual+slp | 10 | plies=100 / sets=7 / table_len=11000.0 |
| 54304 | one_way | yes | OK |  | 6 | 6 | 718.13 | 83.25 | 18.46 | 18.95 | measured_only+post+slp | 10 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | bundle_one_way | yes | OK |  | 5 | 5 | 714.46 | 83.68 | 18.54 | 19.05 | measured_only+slp | 7 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | free_180 | yes | OK |  | 3 | 4 | 701.52 | 85.22 | 18.74 | 19.23 | measured_only+dual+slp | 8 | plies=100 / sets=7 / table_len=6000.0 |
| 9968 | one_way | yes | OK |  | 3 | 3 | 877.57 | 74.47 | 18.09 | 18.59 | balanced_factory+slp | 7 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | bundle_one_way | yes | OK |  | 2 | 3 | 819.87 | 79.71 | 18.14 | 18.65 | min_markers+slp | 7 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | free_180 | yes | OK |  | 3 | 3 | 803.62 | 81.32 | 19.30 | 19.79 | balanced_factory | 7 | plies=100 / sets=6 / table_len=7000.0 |
| IN51 | one_way | yes | OK |  | 4 | 4 | 715.03 | 84.50 | 18.11 | 18.57 | high_eff_ratio | 5 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | bundle_one_way | yes | OK |  | 3 | 3 | 702.38 | 86.02 | 18.23 | 18.69 | measured_only+slp | 6 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | free_180 | yes | OK |  | 3 | 3 | 690.04 | 87.56 | 18.09 | 18.55 | measured_only+slp | 9 | plies=100 / sets=6 / table_len=9000.0 |
| PPJ-QJM-002-100CT | one_way | yes | OK |  | 6 | 6 | 743.30 | 80.51 | 18.30 | 18.76 | measured_only+dual+slp | 5 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | bundle_one_way | yes | OK |  | 6 | 6 | 716.25 | 83.55 | 18.32 | 18.79 | measured_only+dual+slp | 7 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | free_180 | yes | OK |  | 4 | 4 | 701.80 | 85.27 | 17.87 | 18.35 | measured_only+dual+slp | 7 | plies=100 / sets=8 / table_len=7000.0 |
| V3207-BLUE | one_way | yes | OK |  | 4 | 4 | 774.80 | 77.50 | 18.56 | 19.05 | measured_only+dual+slp | 8 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | bundle_one_way | yes | OK |  | 4 | 4 | 753.52 | 79.69 | 18.11 | 18.61 | measured_only+post+slp | 8 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | free_180 | yes | OK |  | 3 | 4 | 748.65 | 80.21 | 18.47 | 19.02 | high_eff_ratio+fb+slp | 10 | plies=100 / sets=8 / table_len=6500.0 |
| Z80252 | one_way | yes | OK |  | 4 | 5 | 691.13 | 87.07 | 17.89 | 18.35 | measured_only+slp | 6 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | bundle_one_way | yes | OK |  | 5 | 6 | 685.72 | 87.76 | 18.62 | 19.10 | measured_only+dual+slp | 8 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | free_180 | yes | OK |  | 5 | 5 | 678.39 | 88.70 | 18.54 | 19.00 | measured_only+slp | 8 | plies=100 / sets=6 / table_len=4000.0 |
| dev3-105-pcs | one_way | yes | OK |  | 1 | 1 | 40.15 | 93.40 | 18.40 | 18.89 | max_synergy_long | 5 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | bundle_one_way | yes | OK |  | 1 | 1 | 40.16 | 93.36 | 18.74 | 19.20 | max_synergy_long | 6 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | free_180 | yes | OK |  | 1 | 1 | 40.15 | 93.39 | 19.09 | 19.55 | max_synergy_long | 7 | plies=100 / sets=16 / table_len=6500.0 |
