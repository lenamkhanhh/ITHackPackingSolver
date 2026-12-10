# main: paired native baseline and warm-start results

432 runs; 36 unique historical inputs; seeds [42, 314159, 271828]. Checker unchanged, external hard120, three logical CPUs.

| Method | Accepted | Summed WA | Mean use | Mean/max wall |
|---|---:|---:|---:|---:|
| continuous_prior | 108/108 | 251256445.140 | 74.15% | 110.31/111.48s |
| current | 108/108 | 212878733.724 | 78.10% | 110.04/110.73s |
| ladder_cold | 108/108 | 213552413.534 | 78.03% | 109.93/110.57s |
| ladder_warm | 108/108 | 216388228.335 | 77.74% | 110.15/110.97s |

| Root seed | Method vs current | W/T/L | Waste reduction |
|---|---|---:|---:|
| 42 | continuous_prior | 2/24/10 | -16.761% |
| 42 | ladder_cold | 0/36/0 | 0.000% |
| 42 | ladder_warm | 1/32/3 | -1.366% |
| 314159 | continuous_prior | 1/24/11 | -20.229% |
| 314159 | ladder_cold | 0/35/1 | -0.955% |
| 314159 | ladder_warm | 1/31/4 | -2.492% |
| 271828 | continuous_prior | 2/24/10 | -17.116% |
| 271828 | ladder_cold | 0/36/0 | 0.000% |
| 271828 | ladder_warm | 1/31/4 | -1.096% |

Matched warm vs cold, pooled: 3/95/10; waste reduction -1.328%.

Recommended on this benchmark: **current**. Passing predeclared gates: [].

Historical tuning/replication cohort; three seeds are repeated inputs. Compatible pinned-source Linux build, not the previous Windows binary. No claim of global optimum or unseen generalization.

Infrastructure-only initial release-startup pilot is retained separately and excluded.
