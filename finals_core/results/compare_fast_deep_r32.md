## fast_R3.1 vs deep_R3.2

fast_R3.1: tag `demo_fast_r31` / demo_fast / base, git da390e2d. deep_R3.2: tag `deep_r32` / deep / base, git 8ba0b8d2. Delta = deep_R3.2 - fast_R3.1; fabric saved = fast_R3.1 - deep_R3.2; W/T/L on total fabric, tie = |dF| <= 10 mm; a valid run beats an invalid one.

### eta_all, fabric, W/T/L, time and invalid runs per mode

| scope | valid fast_R3.1 | valid deep_R3.2 | invalid fast_R3.1 | invalid deep_R3.2 | eta_all fast_R3.1 % | eta_all deep_R3.2 % | delta pp | shared | delta pp (shared) | fabric saved m | W | T | L | proc s fast_R3.1 | proc s deep_R3.2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 11 | 0 | 0 | 81.59 | 83.38 | +1.79 | 11 | +1.79 | +160.3 | 11 | 0 | 0 | 203.4 | 914.5 |
| bundle_one_way | 11 | 11 | 0 | 0 | 83.46 | 85.69 | +2.23 | 11 | +2.23 | +189.6 | 11 | 0 | 0 | 201.3 | 916.4 |
| free_180 | 11 | 11 | 0 | 0 | 85.06 | 86.81 | +1.76 | 11 | +1.76 | +144.8 | 11 | 0 | 0 | 202.1 | 921.2 |
| ALL | 33 | 33 | 0 | 0 | 83.35 | 85.27 | +1.93 | 33 | +1.93 | +494.7 | 33 | 0 | 0 | 606.8 | 2752.1 |

Worst regression: none (no shared valid run uses more fabric).

### W/T/L per case x mode (W/T/L, dF m = deep_R3.2 - fast_R3.1; negative dF = less fabric)

| case | one_way | bundle_one_way | free_180 |
|---|---|---|---|
| 228 | W -28.73 | W -25.56 | W -6.62 |
| 232161 | W -29.98 | W -21.60 | W -25.69 |
| 282626 | W -7.33 | W -11.76 | W -11.81 |
| 44720 | W -6.75 | W -30.89 | W -19.62 |
| 54304 | W -17.39 | W -18.42 | W -18.93 |
| 9968 | W -15.00 | W -13.27 | W -11.95 |
| IN51 | W -9.57 | W -15.11 | W -10.14 |
| PPJ-QJM-002-100CT | W -9.76 | W -19.33 | W -10.34 |
| V3207-BLUE | W -28.80 | W -28.06 | W -20.48 |
| Z80252 | W -6.71 | W -5.42 | W -8.12 |
| dev3-105-pcs | W -0.23 | W -0.23 | W -1.08 |

### Valid plans per case x mode (valid/total plans)

| case | mode | fast_R3.1 | deep_R3.2 |
|---|---|---|---|
| 228 | one_way | 6/6 | 13/13 |
| 228 | bundle_one_way | 6/6 | 12/12 |
| 228 | free_180 | 5/5 | 12/12 |
| 232161 | one_way | 5/5 | 13/13 |
| 232161 | bundle_one_way | 6/6 | 13/13 |
| 232161 | free_180 | 6/6 | 14/14 |
| 282626 | one_way | 7/7 | 13/13 |
| 282626 | bundle_one_way | 8/8 | 14/14 |
| 282626 | free_180 | 9/9 | 12/12 |
| 44720 | one_way | 7/7 | 9/9 |
| 44720 | bundle_one_way | 10/10 | 11/11 |
| 44720 | free_180 | 5/5 | 11/11 |
| 54304 | one_way | 7/7 | 11/11 |
| 54304 | bundle_one_way | 7/7 | 15/15 |
| 54304 | free_180 | 7/7 | 15/15 |
| 9968 | one_way | 7/7 | 7/7 |
| 9968 | bundle_one_way | 6/6 | 9/9 |
| 9968 | free_180 | 8/8 | 7/7 |
| IN51 | one_way | 5/5 | 10/10 |
| IN51 | bundle_one_way | 4/4 | 13/13 |
| IN51 | free_180 | 8/8 | 11/11 |
| PPJ-QJM-002-100CT | one_way | 6/6 | 13/13 |
| PPJ-QJM-002-100CT | bundle_one_way | 6/6 | 13/13 |
| PPJ-QJM-002-100CT | free_180 | 5/5 | 12/12 |
| V3207-BLUE | one_way | 6/6 | 11/11 |
| V3207-BLUE | bundle_one_way | 6/6 | 13/13 |
| V3207-BLUE | free_180 | 9/9 | 12/12 |
| Z80252 | one_way | 5/5 | 12/12 |
| Z80252 | bundle_one_way | 10/10 | 14/14 |
| Z80252 | free_180 | 7/7 | 16/16 |
| dev3-105-pcs | one_way | 5/5 | 7/7 |
| dev3-105-pcs | bundle_one_way | 6/6 | 6/6 |
| dev3-105-pcs | free_180 | 8/8 | 6/6 |

### Time per phase (s, summed over the runs whose REPORT.json has the key; `-` = key absent on that side)

| phase | fast_R3.1 s | deep_R3.2 s | delta s | runs fast_R3.1 | runs deep_R3.2 |
|---|---|---|---|---|---|
| init_s | 0.1 | 0.1 | -0.0 | 33 | 33 |
| plan_s | 45.9 | 48.4 | +2.5 | 33 | 33 |
| scout_s | 216.5 | 903.8 | +687.4 | 33 | 33 |
| feedback_s | 25.6 | 26.8 | +1.2 | 33 | 33 |
| polish_s | 273.5 | 1610.9 | +1337.4 | 33 | 33 |
| post_milp_s | 0.3 | 1.2 | +0.9 | 33 | 33 |
| slp_s | 17.9 | 102.6 | +84.7 | 33 | 33 |
| check_s | 22.1 | 47.7 | +25.6 | 33 | 33 |
| write_s | 2.3 | 2.8 | +0.5 | 33 | 33 |
| total_s | 606.8 | 2752.1 | +2145.3 | 33 | 33 |

### A freer mode LOWER than a stricter one (both valid)

fast_R3.1: 4 case(s):

| case | stricter | freer | eta stricter % | eta freer % | gap pp | extra fabric m |
|---|---|---|---|---|---|---|
| 44720 | one_way | bundle_one_way | 84.49 | 82.77 | -1.72 | +14.86 |
| dev3-105-pcs | one_way | bundle_one_way | 93.40 | 93.36 | -0.04 | +0.02 |
| dev3-105-pcs | bundle_one_way | free_180 | 93.36 | 91.43 | -1.94 | +0.85 |
| dev3-105-pcs | one_way | free_180 | 93.40 | 91.43 | -1.97 | +0.87 |

deep_R3.2: 2 case(s):

| case | stricter | freer | eta stricter % | eta freer % | gap pp | extra fabric m |
|---|---|---|---|---|---|---|
| dev3-105-pcs | one_way | bundle_one_way | 93.94 | 93.89 | -0.05 | +0.02 |
| dev3-105-pcs | one_way | free_180 | 93.94 | 93.90 | -0.05 | +0.02 |

### Focus cases (9968, 228, V3207-BLUE)

| case | mode | eta fast_R3.1 % | eta deep_R3.2 % | delta pp | fabric fast_R3.1 m | fabric deep_R3.2 m | dF m | W/T/L | proc s fast_R3.1 | proc s deep_R3.2 | plans fast_R3.1 | plans deep_R3.2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | 76.33 | 79.22 | +2.90 | 785.62 | 756.88 | -28.73 | W | 18.6 | 85.8 | 6/6 | 13/13 |
| 228 | bundle_one_way | 80.02 | 82.84 | +2.83 | 749.37 | 723.82 | -25.56 | W | 18.3 | 85.4 | 6/6 | 12/12 |
| 228 | free_180 | 82.95 | 83.72 | +0.77 | 722.87 | 716.25 | -6.62 | W | 18.8 | 85.2 | 5/5 | 12/12 |
| 9968 | one_way | 74.88 | 76.18 | +1.31 | 872.77 | 857.78 | -15.00 | W | 18.4 | 82.4 | 7/7 | 7/7 |
| 9968 | bundle_one_way | 79.70 | 81.01 | +1.31 | 819.95 | 806.68 | -13.27 | W | 17.8 | 83.8 | 6/6 | 9/9 |
| 9968 | free_180 | 81.49 | 82.72 | +1.23 | 801.93 | 789.98 | -11.95 | W | 18.2 | 85.0 | 8/8 | 7/7 |
| V3207-BLUE | one_way | 77.98 | 81.01 | +3.03 | 770.05 | 741.25 | -28.80 | W | 18.1 | 85.3 | 6/6 | 11/11 |
| V3207-BLUE | bundle_one_way | 80.25 | 83.38 | +3.13 | 748.22 | 720.16 | -28.06 | W | 18.3 | 85.0 | 6/6 | 13/13 |
| V3207-BLUE | free_180 | 82.19 | 84.56 | +2.37 | 730.61 | 710.13 | -20.48 | W | 18.4 | 84.3 | 9/9 | 12/12 |
