# Bench `demo_fast_r32` / preset `stress` / profile `demo_fast`

git 9e740f9f, seed 0, options `{}`, limits `{"max_plies": 50, "max_sets": 6, "max_table_len": 8000.0}`, jobs 1, started 2026-12-26 16:49:32

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 0 | 0 | 0 | 0 | 81.52 | 81.82 | 74.25 | 228/one_way | 7484.06 | 201.60 | 19.18 |
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 83.63 | 83.61 | 79.48 | 9968/bundle_one_way | 7292.55 | 198.47 | 19.08 |
| free_180 | 11 | 0 | 0 | 0 | 0 | 85.14 | 84.99 | 81.60 | 9968/free_180 | 7162.49 | 202.03 | 19.15 |
| ALL | 33 | 0 | 0 | 0 | 0 | 83.40 | 83.47 | 74.25 | 228/one_way | 21939.11 | 602.10 | 19.18 |

| case | mode | valid | status | violations | markers | spreads | fabric m | eta % | proc s | wall s | best strategy | plans | proposed limits (plies / sets / len) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | yes | OK |  | 5 | 6 | 807.59 | 74.25 | 18.58 | 19.05 | measured_only+post+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| 228 | bundle_one_way | yes | OK |  | 3 | 4 | 745.39 | 80.45 | 18.44 | 18.99 | min_markers+slp | 7 | plies=50 / sets=6 / table_len=8000.0 |
| 228 | free_180 | yes | OK |  | 4 | 5 | 723.07 | 82.93 | 17.91 | 18.39 | measured_only+slp | 8 | plies=50 / sets=6 / table_len=8000.0 |
| 232161 | one_way | yes | OK |  | 4 | 7 | 733.04 | 81.72 | 19.18 | 19.64 | high_eff_ratio+fb+slp | 8 | plies=50 / sets=6 / table_len=8000.0 |
| 232161 | bundle_one_way | yes | OK |  | 5 | 8 | 718.67 | 83.35 | 18.02 | 18.53 | min_markers+fb+slp | 6 | plies=50 / sets=6 / table_len=8000.0 |
| 232161 | free_180 | yes | OK |  | 5 | 8 | 709.38 | 84.45 | 19.04 | 19.51 | measured_only+post+slp | 6 | plies=50 / sets=6 / table_len=8000.0 |
| 282626 | one_way | yes | OK |  | 3 | 4 | 693.60 | 86.70 | 18.05 | 18.51 | min_markers+slp | 6 | plies=50 / sets=6 / table_len=8000.0 |
| 282626 | bundle_one_way | yes | OK |  | 4 | 5 | 694.29 | 86.61 | 17.87 | 18.32 | measured_only | 5 | plies=50 / sets=6 / table_len=8000.0 |
| 282626 | free_180 | yes | OK |  | 4 | 4 | 681.05 | 88.29 | 18.14 | 18.65 | high_eff_ratio+fb+slp | 8 | plies=50 / sets=6 / table_len=8000.0 |
| 44720 | one_way | yes | OK |  | 4 | 5 | 711.88 | 84.66 | 18.20 | 18.66 | measured_only+post+slp | 6 | plies=50 / sets=6 / table_len=8000.0 |
| 44720 | bundle_one_way | yes | OK |  | 4 | 5 | 728.76 | 82.70 | 17.93 | 18.37 | min_markers+fb | 7 | plies=50 / sets=6 / table_len=8000.0 |
| 44720 | free_180 | yes | OK |  | 3 | 4 | 697.77 | 86.37 | 18.34 | 18.80 | min_markers+fb+slp | 8 | plies=50 / sets=6 / table_len=8000.0 |
| 54304 | one_way | yes | OK |  | 6 | 8 | 718.29 | 83.23 | 18.46 | 18.94 | measured_only+post+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| 54304 | bundle_one_way | yes | OK |  | 4 | 6 | 710.60 | 84.13 | 19.08 | 19.55 | min_markers+fb+slp | 7 | plies=50 / sets=6 / table_len=8000.0 |
| 54304 | free_180 | yes | OK |  | 4 | 6 | 698.66 | 85.57 | 18.24 | 18.72 | balanced_factory+fb | 8 | plies=50 / sets=6 / table_len=8000.0 |
| 9968 | one_way | yes | OK |  | 3 | 4 | 876.02 | 74.60 | 17.85 | 18.33 | balanced_factory | 6 | plies=50 / sets=6 / table_len=8000.0 |
| 9968 | bundle_one_way | yes | OK |  | 2 | 5 | 822.19 | 79.48 | 17.91 | 18.42 | min_markers | 6 | plies=50 / sets=6 / table_len=8000.0 |
| 9968 | free_180 | yes | OK |  | 3 | 5 | 800.86 | 81.60 | 18.34 | 18.81 | high_eff_ratio | 7 | plies=50 / sets=6 / table_len=8000.0 |
| IN51 | one_way | yes | OK |  | 4 | 5 | 712.38 | 84.81 | 18.41 | 18.92 | min_markers+fb+slp | 7 | plies=50 / sets=6 / table_len=8000.0 |
| IN51 | bundle_one_way | yes | OK |  | 3 | 4 | 701.01 | 86.19 | 18.21 | 18.75 | balanced_factory | 3 | plies=50 / sets=6 / table_len=8000.0 |
| IN51 | free_180 | yes | OK |  | 3 | 4 | 690.86 | 87.46 | 19.15 | 19.68 | min_markers | 5 | plies=50 / sets=6 / table_len=8000.0 |
| PPJ-QJM-002-100CT | one_way | yes | OK |  | 3 | 4 | 743.93 | 80.44 | 17.91 | 18.43 | balanced_factory+slp | 6 | plies=50 / sets=6 / table_len=8000.0 |
| PPJ-QJM-002-100CT | bundle_one_way | yes | OK |  | 6 | 8 | 711.85 | 84.07 | 18.51 | 19.06 | measured_only+post+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| PPJ-QJM-002-100CT | free_180 | yes | OK |  | 5 | 7 | 706.99 | 84.65 | 18.85 | 19.38 | measured_only+post+slp | 7 | plies=50 / sets=6 / table_len=8000.0 |
| V3207-BLUE | one_way | yes | OK |  | 2 | 5 | 753.85 | 79.66 | 18.84 | 19.36 | balanced_factory+slp | 6 | plies=50 / sets=6 / table_len=8000.0 |
| V3207-BLUE | bundle_one_way | yes | OK |  | 2 | 5 | 732.32 | 82.00 | 17.63 | 18.16 | measured_only | 5 | plies=50 / sets=6 / table_len=8000.0 |
| V3207-BLUE | free_180 | yes | OK |  | 2 | 5 | 731.21 | 82.12 | 17.86 | 18.38 | balanced_factory+slp | 6 | plies=50 / sets=6 / table_len=8000.0 |
| Z80252 | one_way | yes | OK |  | 3 | 6 | 688.05 | 87.46 | 19.09 | 19.70 | measured_only+post+slp | 8 | plies=50 / sets=6 / table_len=8000.0 |
| Z80252 | bundle_one_way | yes | OK |  | 4 | 6 | 682.02 | 88.23 | 18.19 | 18.71 | min_markers+fb | 6 | plies=50 / sets=6 / table_len=8000.0 |
| Z80252 | free_180 | yes | OK |  | 3 | 6 | 677.22 | 88.86 | 18.49 | 19.03 | min_markers+fb+slp | 8 | plies=50 / sets=6 / table_len=8000.0 |
| dev3-105-pcs | one_way | yes | OK |  | 3 | 3 | 45.44 | 82.53 | 17.02 | 17.51 | measured_only+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| dev3-105-pcs | bundle_one_way | yes | OK |  | 3 | 3 | 45.45 | 82.50 | 16.69 | 17.14 | measured_only+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| dev3-105-pcs | free_180 | yes | OK |  | 3 | 3 | 45.41 | 82.58 | 17.66 | 18.13 | measured_only | 8 | plies=50 / sets=6 / table_len=8000.0 |
