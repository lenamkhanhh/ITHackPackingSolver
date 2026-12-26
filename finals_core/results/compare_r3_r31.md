## R3 vs R3.1

R3: tag `demo_fast_r3` / demo_fast / base, git fc1ab7ff. R3.1: tag `demo_fast_r31` / demo_fast / base, git da390e2d. Delta = R3.1 - R3; fabric saved = R3 - R3.1; W/T/L on total fabric, tie = |dF| <= 10 mm; a valid run beats an invalid one.

### eta_all, fabric, W/T/L, time and invalid runs per mode

| scope | valid R3 | valid R3.1 | invalid R3 | invalid R3.1 | eta_all R3 % | eta_all R3.1 % | delta pp | shared | delta pp (shared) | fabric saved m | W | T | L | proc s R3 | proc s R3.1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 11 | 0 | 0 | 81.32 | 81.59 | +0.27 | 11 | +0.27 | +25.5 | 6 | 1 | 4 | 201.4 | 203.4 |
| bundle_one_way | 11 | 11 | 0 | 0 | 83.32 | 83.46 | +0.13 | 11 | +0.13 | +12.0 | 6 | 1 | 4 | 203.2 | 201.3 |
| free_180 | 11 | 11 | 0 | 0 | 84.87 | 85.06 | +0.19 | 11 | +0.19 | +16.1 | 7 | 1 | 3 | 201.4 | 202.1 |
| ALL | 33 | 33 | 0 | 0 | 83.14 | 83.35 | +0.20 | 33 | +0.20 | +53.6 | 19 | 3 | 11 | 606.1 | 606.8 |

Worst regression: `44720` / one_way: +7.24 m fabric, -0.87 pp eta.

### W/T/L per case x mode (W/T/L, dF m = R3.1 - R3; negative dF = less fabric)

| case | one_way | bundle_one_way | free_180 |
|---|---|---|---|
| 228 | W -3.49 | W -3.42 | L +1.33 |
| 232161 | L +1.72 | L +1.00 | W -2.36 |
| 282626 | W -13.66 | W -1.76 | W -5.49 |
| 44720 | L +7.24 | L +0.96 | L +0.21 |
| 54304 | L +6.31 | L +3.22 | L +0.42 |
| 9968 | W -7.25 | W -3.56 | W -2.68 |
| IN51 | W -1.33 | W -5.53 | W -0.55 |
| PPJ-QJM-002-100CT | W -4.16 | L +0.15 | W -0.18 |
| V3207-BLUE | W -13.75 | W -1.49 | W -3.41 |
| Z80252 | L +2.87 | W -1.55 | W -3.37 |
| dev3-105-pcs | T +0.00 | T +0.00 | T +0.00 |

### Valid plans per case x mode (valid/total plans)

| case | mode | R3 | R3.1 |
|---|---|---|---|
| 228 | one_way | 5/5 | 6/6 |
| 228 | bundle_one_way | 5/5 | 6/6 |
| 228 | free_180 | 6/6 | 5/5 |
| 232161 | one_way | 5/5 | 5/5 |
| 232161 | bundle_one_way | 6/6 | 6/6 |
| 232161 | free_180 | 6/6 | 6/6 |
| 282626 | one_way | 7/7 | 7/7 |
| 282626 | bundle_one_way | 7/7 | 8/8 |
| 282626 | free_180 | 9/9 | 9/9 |
| 44720 | one_way | 5/5 | 7/7 |
| 44720 | bundle_one_way | 9/9 | 10/10 |
| 44720 | free_180 | 5/5 | 5/5 |
| 54304 | one_way | 7/7 | 7/7 |
| 54304 | bundle_one_way | 6/6 | 7/7 |
| 54304 | free_180 | 8/8 | 7/7 |
| 9968 | one_way | 6/6 | 7/7 |
| 9968 | bundle_one_way | 8/8 | 6/6 |
| 9968 | free_180 | 8/8 | 8/8 |
| IN51 | one_way | 7/7 | 5/5 |
| IN51 | bundle_one_way | 5/5 | 4/4 |
| IN51 | free_180 | 7/7 | 8/8 |
| PPJ-QJM-002-100CT | one_way | 5/5 | 6/6 |
| PPJ-QJM-002-100CT | bundle_one_way | 5/5 | 6/6 |
| PPJ-QJM-002-100CT | free_180 | 6/6 | 5/5 |
| V3207-BLUE | one_way | 8/8 | 6/6 |
| V3207-BLUE | bundle_one_way | 7/7 | 6/6 |
| V3207-BLUE | free_180 | 8/8 | 9/9 |
| Z80252 | one_way | 5/5 | 5/5 |
| Z80252 | bundle_one_way | 7/7 | 10/10 |
| Z80252 | free_180 | 8/8 | 7/7 |
| dev3-105-pcs | one_way | 5/5 | 5/5 |
| dev3-105-pcs | bundle_one_way | 6/6 | 6/6 |
| dev3-105-pcs | free_180 | 8/8 | 8/8 |

### Time per phase (s, summed over the runs whose REPORT.json has the key; `-` = key absent on that side)

| phase | R3 s | R3.1 s | delta s | runs R3 | runs R3.1 |
|---|---|---|---|---|---|
| init_s | 0.1 | 0.1 | +0.0 | 33 | 33 |
| plan_s | 45.5 | 45.9 | +0.3 | 33 | 33 |
| scout_s | 217.8 | 216.5 | -1.4 | 33 | 33 |
| feedback_s | 25.7 | 25.6 | -0.1 | 33 | 33 |
| polish_s | 274.9 | 273.5 | -1.4 | 33 | 33 |
| post_milp_s | 0.3 | 0.3 | -0.0 | 33 | 33 |
| slp_s | 14.8 | 17.9 | +3.1 | 33 | 33 |
| check_s | 21.9 | 22.1 | +0.1 | 33 | 33 |
| write_s | 2.2 | 2.3 | +0.0 | 33 | 33 |
| total_s | 606.1 | 606.8 | +0.7 | 33 | 33 |

### A freer mode LOWER than a stricter one (both valid)

R3: 5 case(s):

| case | stricter | freer | eta stricter % | eta freer % | gap pp | extra fabric m |
|---|---|---|---|---|---|---|
| 44720 | one_way | bundle_one_way | 85.36 | 82.88 | -2.48 | +21.14 |
| 44720 | one_way | free_180 | 85.36 | 85.05 | -0.31 | +2.58 |
| dev3-105-pcs | one_way | bundle_one_way | 93.40 | 93.36 | -0.04 | +0.02 |
| dev3-105-pcs | bundle_one_way | free_180 | 93.36 | 91.43 | -1.94 | +0.85 |
| dev3-105-pcs | one_way | free_180 | 93.40 | 91.43 | -1.97 | +0.87 |

R3.1: 4 case(s):

| case | stricter | freer | eta stricter % | eta freer % | gap pp | extra fabric m |
|---|---|---|---|---|---|---|
| 44720 | one_way | bundle_one_way | 84.49 | 82.77 | -1.72 | +14.86 |
| dev3-105-pcs | one_way | bundle_one_way | 93.40 | 93.36 | -0.04 | +0.02 |
| dev3-105-pcs | bundle_one_way | free_180 | 93.36 | 91.43 | -1.94 | +0.85 |
| dev3-105-pcs | one_way | free_180 | 93.40 | 91.43 | -1.97 | +0.87 |

### Focus cases (9968, 228, V3207-BLUE)

| case | mode | eta R3 % | eta R3.1 % | delta pp | fabric R3 m | fabric R3.1 m | dF m | W/T/L | proc s R3 | proc s R3.1 | plans R3 | plans R3.1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | 75.99 | 76.33 | +0.34 | 789.10 | 785.62 | -3.49 | W | 17.9 | 18.6 | 5/5 | 6/6 |
| 228 | bundle_one_way | 79.66 | 80.02 | +0.36 | 752.79 | 749.37 | -3.42 | W | 18.4 | 18.3 | 5/5 | 6/6 |
| 228 | free_180 | 83.11 | 82.95 | -0.15 | 721.54 | 722.87 | +1.33 | L | 19.0 | 18.8 | 6/6 | 5/5 |
| 9968 | one_way | 74.26 | 74.88 | +0.62 | 880.02 | 872.77 | -7.25 | W | 18.0 | 18.4 | 6/6 | 7/7 |
| 9968 | bundle_one_way | 79.35 | 79.70 | +0.34 | 823.51 | 819.95 | -3.56 | W | 17.9 | 17.8 | 8/8 | 6/6 |
| 9968 | free_180 | 81.22 | 81.49 | +0.27 | 804.61 | 801.93 | -2.68 | W | 18.1 | 18.2 | 8/8 | 8/8 |
| V3207-BLUE | one_way | 76.61 | 77.98 | +1.37 | 783.80 | 770.05 | -13.75 | W | 18.4 | 18.1 | 8/8 | 6/6 |
| V3207-BLUE | bundle_one_way | 80.10 | 80.25 | +0.16 | 749.71 | 748.22 | -1.49 | W | 18.3 | 18.3 | 7/7 | 6/6 |
| V3207-BLUE | free_180 | 81.81 | 82.19 | +0.38 | 734.02 | 730.61 | -3.41 | W | 18.2 | 18.4 | 8/8 | 9/9 |
