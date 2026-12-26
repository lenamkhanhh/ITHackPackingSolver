## R3.1 vs proj

R3.1: tag `demo_fast_r31` / demo_fast / base, git da390e2d. proj: tag `demo_fast_r32_proj` / demo_fast / base, git 5ebb8bdb. Delta = proj - R3.1; fabric saved = R3.1 - proj; W/T/L on total fabric, tie = |dF| <= 10 mm; a valid run beats an invalid one.

### eta_all, fabric, W/T/L, time and invalid runs per mode

| scope | valid R3.1 | valid proj | invalid R3.1 | invalid proj | eta_all R3.1 % | eta_all proj % | delta pp | shared | delta pp (shared) | fabric saved m | W | T | L | proc s R3.1 | proc s proj |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 11 | 0 | 0 | 81.59 | 81.24 | -0.35 | 11 | -0.35 | -32.7 | 3 | 1 | 7 | 203.4 | 200.8 |
| bundle_one_way | 11 | 11 | 0 | 0 | 83.46 | 83.32 | -0.14 | 11 | -0.14 | -12.3 | 4 | 1 | 6 | 201.3 | 203.2 |
| free_180 | 11 | 11 | 0 | 0 | 85.06 | 84.94 | -0.12 | 11 | -0.12 | -9.6 | 4 | 1 | 6 | 202.1 | 201.4 |
| ALL | 33 | 33 | 0 | 0 | 83.35 | 83.14 | -0.21 | 33 | -0.21 | -54.6 | 11 | 3 | 19 | 606.8 | 605.4 |

Worst regression: `282626` / one_way: +12.97 m fabric, -1.57 pp eta.

### W/T/L per case x mode (W/T/L, dF m = proj - R3.1; negative dF = less fabric)

| case | one_way | bundle_one_way | free_180 |
|---|---|---|---|
| 228 | L +9.06 | L +2.46 | L +4.61 |
| 232161 | W -2.43 | L +4.43 | L +7.51 |
| 282626 | L +12.97 | L +3.27 | L +1.72 |
| 44720 | L +1.20 | L +1.48 | W -8.82 |
| 54304 | W -0.31 | W -3.51 | W -2.33 |
| 9968 | L +8.91 | W -0.11 | W -4.47 |
| IN51 | L +3.42 | L +3.20 | W -0.31 |
| PPJ-QJM-002-100CT | L +0.09 | W -0.54 | L +5.76 |
| V3207-BLUE | W -3.51 | L +5.75 | L +3.42 |
| Z80252 | L +3.31 | W -4.12 | L +2.45 |
| dev3-105-pcs | T +0.00 | T +0.00 | T +0.00 |

### Valid plans per case x mode (valid/total plans)

| case | mode | R3.1 | proj |
|---|---|---|---|
| 228 | one_way | 6/6 | 5/5 |
| 228 | bundle_one_way | 6/6 | 5/5 |
| 228 | free_180 | 5/5 | 4/4 |
| 232161 | one_way | 5/5 | 6/6 |
| 232161 | bundle_one_way | 6/6 | 7/7 |
| 232161 | free_180 | 6/6 | 8/8 |
| 282626 | one_way | 7/7 | 9/9 |
| 282626 | bundle_one_way | 8/8 | 9/9 |
| 282626 | free_180 | 9/9 | 10/10 |
| 44720 | one_way | 7/7 | 6/6 |
| 44720 | bundle_one_way | 10/10 | 11/11 |
| 44720 | free_180 | 5/5 | 5/5 |
| 54304 | one_way | 7/7 | 7/7 |
| 54304 | bundle_one_way | 7/7 | 8/8 |
| 54304 | free_180 | 7/7 | 8/8 |
| 9968 | one_way | 7/7 | 7/7 |
| 9968 | bundle_one_way | 6/6 | 5/5 |
| 9968 | free_180 | 8/8 | 11/11 |
| IN51 | one_way | 5/5 | 6/6 |
| IN51 | bundle_one_way | 4/4 | 5/5 |
| IN51 | free_180 | 8/8 | 8/8 |
| PPJ-QJM-002-100CT | one_way | 6/6 | 6/6 |
| PPJ-QJM-002-100CT | bundle_one_way | 6/6 | 5/5 |
| PPJ-QJM-002-100CT | free_180 | 5/5 | 5/5 |
| V3207-BLUE | one_way | 6/6 | 7/7 |
| V3207-BLUE | bundle_one_way | 6/6 | 6/6 |
| V3207-BLUE | free_180 | 9/9 | 10/10 |
| Z80252 | one_way | 5/5 | 5/5 |
| Z80252 | bundle_one_way | 10/10 | 7/7 |
| Z80252 | free_180 | 7/7 | 7/7 |
| dev3-105-pcs | one_way | 5/5 | 5/5 |
| dev3-105-pcs | bundle_one_way | 6/6 | 6/6 |
| dev3-105-pcs | free_180 | 8/8 | 8/8 |

### Time per phase (s, summed over the runs whose REPORT.json has the key; `-` = key absent on that side)

| phase | R3.1 s | proj s | delta s | runs R3.1 | runs proj |
|---|---|---|---|---|---|
| init_s | 0.1 | 0.1 | -0.0 | 33 | 33 |
| plan_s | 45.9 | 45.2 | -0.7 | 33 | 33 |
| scout_s | 216.5 | 217.5 | +1.1 | 33 | 33 |
| feedback_s | 25.6 | 25.6 | -0.0 | 33 | 33 |
| polish_s | 273.5 | 272.9 | -0.6 | 33 | 33 |
| post_milp_s | 0.3 | 0.3 | +0.0 | 33 | 33 |
| slp_s | 17.9 | 16.3 | -1.6 | 33 | 33 |
| check_s | 22.1 | 22.2 | +0.2 | 33 | 33 |
| write_s | 2.3 | 2.4 | +0.2 | 33 | 33 |
| total_s | 606.8 | 605.4 | -1.4 | 33 | 33 |

### A freer mode LOWER than a stricter one (both valid)

R3.1: 4 case(s):

| case | stricter | freer | eta stricter % | eta freer % | gap pp | extra fabric m |
|---|---|---|---|---|---|---|
| 44720 | one_way | bundle_one_way | 84.49 | 82.77 | -1.72 | +14.86 |
| dev3-105-pcs | one_way | bundle_one_way | 93.40 | 93.36 | -0.04 | +0.02 |
| dev3-105-pcs | bundle_one_way | free_180 | 93.36 | 91.43 | -1.94 | +0.85 |
| dev3-105-pcs | one_way | free_180 | 93.40 | 91.43 | -1.97 | +0.87 |

proj: 5 case(s):

| case | stricter | freer | eta stricter % | eta freer % | gap pp | extra fabric m |
|---|---|---|---|---|---|---|
| 44720 | one_way | bundle_one_way | 84.35 | 82.60 | -1.75 | +15.14 |
| Z80252 | bundle_one_way | free_180 | 88.66 | 88.60 | -0.06 | +0.44 |
| dev3-105-pcs | one_way | bundle_one_way | 93.40 | 93.36 | -0.04 | +0.02 |
| dev3-105-pcs | bundle_one_way | free_180 | 93.36 | 91.43 | -1.94 | +0.85 |
| dev3-105-pcs | one_way | free_180 | 93.40 | 91.43 | -1.97 | +0.87 |

### Focus cases (9968, 228, V3207-BLUE)

| case | mode | eta R3.1 % | eta proj % | delta pp | fabric R3.1 m | fabric proj m | dF m | W/T/L | proc s R3.1 | proc s proj | plans R3.1 | plans proj |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | 76.33 | 75.46 | -0.87 | 785.62 | 794.68 | +9.06 | L | 18.6 | 17.9 | 6/6 | 5/5 |
| 228 | bundle_one_way | 80.02 | 79.76 | -0.26 | 749.37 | 751.84 | +2.46 | L | 18.3 | 18.1 | 6/6 | 5/5 |
| 228 | free_180 | 82.95 | 82.43 | -0.53 | 722.87 | 727.48 | +4.61 | L | 18.8 | 18.1 | 5/5 | 4/4 |
| 9968 | one_way | 74.88 | 74.12 | -0.76 | 872.77 | 881.68 | +8.91 | L | 18.4 | 17.9 | 7/7 | 7/7 |
| 9968 | bundle_one_way | 79.70 | 79.71 | +0.01 | 819.95 | 819.84 | -0.11 | W | 17.8 | 18.4 | 6/6 | 5/5 |
| 9968 | free_180 | 81.49 | 81.95 | +0.46 | 801.93 | 797.46 | -4.47 | W | 18.2 | 18.7 | 8/8 | 11/11 |
| V3207-BLUE | one_way | 77.98 | 78.34 | +0.36 | 770.05 | 766.54 | -3.51 | W | 18.1 | 18.1 | 6/6 | 7/7 |
| V3207-BLUE | bundle_one_way | 80.25 | 79.64 | -0.61 | 748.22 | 753.97 | +5.75 | L | 18.3 | 17.8 | 6/6 | 6/6 |
| V3207-BLUE | free_180 | 82.19 | 81.81 | -0.38 | 730.61 | 734.03 | +3.42 | L | 18.4 | 18.2 | 9/9 | 10/10 |
