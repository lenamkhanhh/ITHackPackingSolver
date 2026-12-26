# Bench `demo_fast_r32_bw` / preset `base` / profile `demo_fast`

git 8ba0b8d2, seed 0, options `{}`, limits `{"max_plies": null, "max_sets": null, "max_table_len": null}`, jobs 1, started 2026-12-26 15:48:28

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 83.47 | 84.39 | 80.06 | 228/bundle_one_way | 7305.79 | 202.00 | 18.87 |
| ALL | 11 | 0 | 0 | 0 | 0 | 83.47 | 84.39 | 80.06 | 228/bundle_one_way | 7305.79 | 202.00 | 18.87 |

| case | mode | valid | status | violations | markers | spreads | fabric m | eta % | proc s | wall s | best strategy | plans | proposed limits (plies / sets / len) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | bundle_one_way | yes | OK |  | 3 | 3 | 749.01 | 80.06 | 18.87 | 19.43 | measured_only+post | 5 | plies=100 / sets=7 / table_len=8500.0 |
| 232161 | bundle_one_way | yes | OK |  | 6 | 7 | 721.78 | 83.00 | 18.28 | 18.81 | measured_only+post+slp | 6 | plies=100 / sets=8 / table_len=5500.0 |
| 282626 | bundle_one_way | yes | OK |  | 4 | 4 | 699.22 | 86.00 | 18.08 | 18.61 | measured_only+post | 8 | plies=100 / sets=7 / table_len=9000.0 |
| 44720 | bundle_one_way | yes | OK |  | 5 | 5 | 726.14 | 83.00 | 18.82 | 19.38 | measured_only+post | 10 | plies=100 / sets=7 / table_len=11000.0 |
| 54304 | bundle_one_way | yes | OK |  | 5 | 5 | 710.74 | 84.12 | 18.28 | 18.84 | measured_only+post+slp | 6 | plies=100 / sets=7 / table_len=6000.0 |
| 9968 | bundle_one_way | yes | OK |  | 2 | 3 | 816.01 | 80.08 | 18.10 | 18.66 | min_markers | 6 | plies=100 / sets=6 / table_len=7500.0 |
| IN51 | bundle_one_way | yes | OK |  | 3 | 3 | 705.69 | 85.62 | 18.38 | 18.91 | balanced_factory+slp | 6 | plies=100 / sets=6 / table_len=9500.0 |
| PPJ-QJM-002-100CT | bundle_one_way | yes | OK |  | 5 | 5 | 715.27 | 83.67 | 18.44 | 18.96 | measured_only+post+slp | 6 | plies=100 / sets=8 / table_len=7000.0 |
| V3207-BLUE | bundle_one_way | yes | OK |  | 3 | 4 | 740.64 | 81.08 | 17.85 | 18.37 | balanced_factory+fb | 5 | plies=100 / sets=8 / table_len=6500.0 |
| Z80252 | bundle_one_way | yes | OK |  | 4 | 5 | 681.13 | 88.35 | 18.46 | 18.98 | min_markers+fb+slp | 7 | plies=100 / sets=6 / table_len=4500.0 |
| dev3-105-pcs | bundle_one_way | yes | OK |  | 1 | 1 | 40.16 | 93.36 | 18.45 | 18.98 | max_synergy_long | 6 | plies=100 / sets=16 / table_len=6500.0 |
