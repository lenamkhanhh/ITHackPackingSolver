# development: paired native baseline and warm-start results

60 runs; 4 unique historical inputs; seeds [42, 314159, 271828]. Checker unchanged, external hard120, three logical CPUs.

| Method | Accepted | Summed WA | Mean use | Mean/max wall |
|---|---:|---:|---:|---:|
| continuous_prior | 12/12 | 28143266.378 | 73.94% | 110.26/111.01s |
| continuous_upper | 12/12 | 42070734.273 | 61.05% | 109.87/110.21s |
| current | 12/12 | 24494840.555 | 77.32% | 109.83/110.25s |
| ladder_cold | 12/12 | 24494840.555 | 77.32% | 109.92/110.54s |
| ladder_warm | 12/12 | 24494840.555 | 77.32% | 110.31/110.69s |

| Root seed | Method vs current | W/T/L | Waste reduction |
|---|---|---:|---:|
| 42 | continuous_prior | 0/3/1 | -14.895% |
| 42 | continuous_upper | 0/0/4 | -71.753% |
| 42 | ladder_cold | 0/4/0 | 0.000% |
| 42 | ladder_warm | 0/4/0 | 0.000% |
| 314159 | continuous_prior | 0/3/1 | -14.895% |
| 314159 | continuous_upper | 0/0/4 | -71.753% |
| 314159 | ladder_cold | 0/4/0 | 0.000% |
| 314159 | ladder_warm | 0/4/0 | 0.000% |
| 271828 | continuous_prior | 0/3/1 | -14.895% |
| 271828 | continuous_upper | 0/0/4 | -71.753% |
| 271828 | ladder_cold | 0/4/0 | 0.000% |
| 271828 | ladder_warm | 0/4/0 | 0.000% |

Matched warm vs cold, pooled: 0/12/0; waste reduction 0.000%.

Historical tuning/replication cohort; three seeds are repeated inputs. Compatible pinned-source Linux build, not the previous Windows binary. No claim of global optimum or unseen generalization.

Infrastructure-only initial release-startup pilot is retained separately and excluded.
