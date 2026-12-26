# Bench `demo_fast_r32_proj` / preset `base` / profile `demo_fast`

git 5ebb8bdb, seed 0, options `{"lead_rank": "projected"}`, limits `{"max_plies": null, "max_sets": null, "max_table_len": null}`, jobs 1, started 2026-12-26 15:32:59

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 0 | 0 | 0 | 0 | 81.24 | 82.47 | 74.12 | 9968/one_way | 7509.59 | 200.75 | 18.66 |
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 83.32 | 84.27 | 79.64 | V3207-BLUE/bundle_one_way | 7319.77 | 203.23 | 19.45 |
| free_180 | 11 | 0 | 0 | 0 | 0 | 84.94 | 85.56 | 81.81 | V3207-BLUE/free_180 | 7179.45 | 201.37 | 19.14 |
| ALL | 33 | 0 | 0 | 0 | 0 | 83.14 | 84.10 | 74.12 | 9968/one_way | 22008.81 | 605.35 | 19.45 |

| case | mode | valid | status | violations | markers | spreads | fabric m | eta % | proc s | wall s | best strategy | plans | proposed limits (plies / sets / len) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | yes | OK |  | 3 | 3 | 794.68 | 75.46 | 17.91 | 18.39 | min_markers+slp | 5 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | bundle_one_way | yes | OK |  | 3 | 3 | 751.84 | 79.76 | 18.13 | 18.62 | min_markers+fb | 5 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | free_180 | yes | OK |  | 4 | 4 | 727.48 | 82.43 | 18.11 | 18.61 | balanced_factory | 4 | plies=100 / sets=7 / table_len=8000.0 |
| 232161 | one_way | yes | OK |  | 5 | 6 | 732.20 | 81.81 | 18.17 | 18.67 | measured_only+post+slp | 6 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | bundle_one_way | yes | OK |  | 5 | 6 | 726.61 | 82.44 | 18.47 | 19.09 | measured_only+post | 7 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | free_180 | yes | OK |  | 5 | 5 | 722.63 | 82.90 | 18.71 | 19.26 | measured_only+post+slp | 8 | plies=100 / sets=8 / table_len=5500.0 |
| 282626 | one_way | yes | OK |  | 5 | 5 | 711.34 | 84.53 | 18.57 | 19.14 | measured_only+post+slp | 9 | plies=100 / sets=7 / table_len=9500.0 |
| 282626 | bundle_one_way | yes | OK |  | 3 | 3 | 695.31 | 86.48 | 18.51 | 19.07 | measured_only+post+slp | 9 | plies=100 / sets=7 / table_len=9000.0 |
| 282626 | free_180 | yes | OK |  | 3 | 3 | 684.49 | 87.85 | 18.12 | 18.67 | measured_only+post+slp | 10 | plies=100 / sets=7 / table_len=9000.0 |
| 44720 | one_way | yes | OK |  | 4 | 4 | 714.48 | 84.35 | 18.66 | 19.22 | min_markers | 6 | plies=100 / sets=7 / table_len=11500.0 |
| 44720 | bundle_one_way | yes | OK |  | 5 | 5 | 729.62 | 82.60 | 18.77 | 19.30 | measured_only+post+slp | 11 | plies=100 / sets=7 / table_len=11000.0 |
| 44720 | free_180 | yes | OK |  | 3 | 3 | 700.02 | 86.09 | 19.14 | 19.68 | min_markers+fb | 5 | plies=100 / sets=7 / table_len=11000.0 |
| 54304 | one_way | yes | OK |  | 5 | 5 | 717.38 | 83.34 | 18.27 | 18.82 | measured_only+post+slp | 7 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | bundle_one_way | yes | OK |  | 3 | 3 | 707.01 | 84.56 | 18.32 | 18.87 | min_markers+fb+slp | 8 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | free_180 | yes | OK |  | 4 | 5 | 700.24 | 85.38 | 18.06 | 18.58 | max_synergy_long+fb | 8 | plies=100 / sets=7 / table_len=6000.0 |
| 9968 | one_way | yes | OK |  | 2 | 3 | 881.68 | 74.12 | 17.87 | 18.44 | min_markers+slp | 7 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | bundle_one_way | yes | OK |  | 2 | 3 | 819.84 | 79.71 | 18.38 | 18.91 | min_markers | 5 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | free_180 | yes | OK |  | 3 | 4 | 797.46 | 81.95 | 18.67 | 19.23 | min_markers+fb+slp | 11 | plies=100 / sets=6 / table_len=7000.0 |
| IN51 | one_way | yes | OK |  | 4 | 4 | 718.33 | 84.11 | 18.30 | 18.83 | measured_only+slp | 6 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | bundle_one_way | yes | OK |  | 3 | 3 | 701.80 | 86.09 | 19.45 | 20.00 | balanced_factory | 5 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | free_180 | yes | OK |  | 3 | 3 | 689.64 | 87.61 | 18.61 | 19.14 | min_markers+fb+slp | 8 | plies=100 / sets=6 / table_len=9000.0 |
| PPJ-QJM-002-100CT | one_way | yes | OK |  | 5 | 5 | 740.40 | 80.83 | 17.96 | 18.50 | measured_only+post+slp | 6 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | bundle_one_way | yes | OK |  | 5 | 5 | 714.85 | 83.72 | 17.92 | 18.49 | measured_only+post+slp | 5 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | free_180 | yes | OK |  | 3 | 3 | 703.26 | 85.10 | 18.05 | 18.60 | high_eff_ratio+fb+slp | 5 | plies=100 / sets=8 / table_len=7000.0 |
| V3207-BLUE | one_way | yes | OK |  | 3 | 3 | 766.54 | 78.34 | 18.11 | 18.67 | min_markers+fb+slp | 7 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | bundle_one_way | yes | OK |  | 3 | 3 | 753.97 | 79.64 | 17.85 | 18.44 | min_markers | 6 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | free_180 | yes | OK |  | 2 | 3 | 734.03 | 81.81 | 18.20 | 18.77 | min_markers+fb+slp | 10 | plies=100 / sets=8 / table_len=6500.0 |
| Z80252 | one_way | yes | OK |  | 4 | 5 | 692.40 | 86.91 | 18.39 | 18.94 | measured_only+post | 5 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | bundle_one_way | yes | OK |  | 4 | 5 | 678.75 | 88.66 | 18.36 | 18.94 | high_eff_ratio+fb+slp | 7 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | free_180 | yes | OK |  | 4 | 4 | 679.19 | 88.60 | 18.48 | 19.04 | measured_only+post | 7 | plies=100 / sets=6 / table_len=4000.0 |
| dev3-105-pcs | one_way | yes | OK |  | 1 | 1 | 40.15 | 93.40 | 18.54 | 19.09 | max_synergy_long | 5 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | bundle_one_way | yes | OK |  | 1 | 1 | 40.16 | 93.36 | 19.09 | 19.62 | max_synergy_long | 6 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | free_180 | yes | OK |  | 2 | 2 | 41.01 | 91.43 | 17.22 | 17.75 | measured_only+slp | 8 | plies=100 / sets=16 / table_len=6500.0 |
