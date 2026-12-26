## R3.1 vs dual

R3.1: tag `demo_fast_r31` / demo_fast / base, git da390e2d. dual: tag `demo_fast_r32_dual` / demo_fast / base, git 5ebb8bdb. Delta = dual - R3.1; fabric saved = R3.1 - dual; W/T/L on total fabric, tie = |dF| <= 10 mm; a valid run beats an invalid one.

### eta_all, fabric, W/T/L, time and invalid runs per mode

| scope | valid R3.1 | valid dual | invalid R3.1 | invalid dual | eta_all R3.1 % | eta_all dual % | delta pp | shared | delta pp (shared) | fabric saved m | W | T | L | proc s R3.1 | proc s dual |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 11 | 0 | 0 | 81.59 | 81.35 | -0.25 | 11 | -0.25 | -22.9 | 1 | 1 | 9 | 203.4 | 200.2 |
| bundle_one_way | 11 | 11 | 0 | 0 | 83.46 | 83.19 | -0.27 | 11 | -0.27 | -23.2 | 2 | 1 | 8 | 201.3 | 201.8 |
| free_180 | 11 | 11 | 0 | 0 | 85.06 | 84.83 | -0.23 | 11 | -0.23 | -19.3 | 3 | 0 | 8 | 202.1 | 205.4 |
| ALL | 33 | 33 | 0 | 0 | 83.35 | 83.10 | -0.25 | 33 | -0.25 | -65.4 | 6 | 2 | 25 | 606.8 | 607.4 |

Worst regression: `V3207-BLUE` / free_180: +18.03 m fabric, -1.98 pp eta.

### W/T/L per case x mode (W/T/L, dF m = dual - R3.1; negative dF = less fabric)

| case | one_way | bundle_one_way | free_180 |
|---|---|---|---|
| 228 | L +7.90 | L +2.45 | L +0.98 |
| 232161 | L +1.70 | W -0.61 | L +0.87 |
| 282626 | L +2.58 | L +3.48 | L +0.84 |
| 44720 | W -4.37 | L +1.27 | W -7.31 |
| 54304 | L +0.43 | L +3.94 | W -1.04 |
| 9968 | L +4.79 | W -0.08 | L +1.69 |
| IN51 | L +0.12 | L +3.78 | L +0.10 |
| PPJ-QJM-002-100CT | L +2.98 | L +0.86 | L +4.30 |
| V3207-BLUE | L +4.75 | L +5.30 | L +18.03 |
| Z80252 | L +2.04 | L +2.85 | L +1.65 |
| dev3-105-pcs | T +0.00 | T +0.00 | W -0.86 |

### Valid plans per case x mode (valid/total plans)

| case | mode | R3.1 | dual |
|---|---|---|---|
| 228 | one_way | 6/6 | 7/7 |
| 228 | bundle_one_way | 6/6 | 5/5 |
| 228 | free_180 | 5/5 | 5/5 |
| 232161 | one_way | 5/5 | 3/3 |
| 232161 | bundle_one_way | 6/6 | 6/6 |
| 232161 | free_180 | 6/6 | 7/7 |
| 282626 | one_way | 7/7 | 8/8 |
| 282626 | bundle_one_way | 8/8 | 8/8 |
| 282626 | free_180 | 9/9 | 9/9 |
| 44720 | one_way | 7/7 | 6/6 |
| 44720 | bundle_one_way | 10/10 | 10/10 |
| 44720 | free_180 | 5/5 | 10/10 |
| 54304 | one_way | 7/7 | 10/10 |
| 54304 | bundle_one_way | 7/7 | 7/7 |
| 54304 | free_180 | 7/7 | 8/8 |
| 9968 | one_way | 7/7 | 7/7 |
| 9968 | bundle_one_way | 6/6 | 7/7 |
| 9968 | free_180 | 8/8 | 7/7 |
| IN51 | one_way | 5/5 | 5/5 |
| IN51 | bundle_one_way | 4/4 | 6/6 |
| IN51 | free_180 | 8/8 | 9/9 |
| PPJ-QJM-002-100CT | one_way | 6/6 | 5/5 |
| PPJ-QJM-002-100CT | bundle_one_way | 6/6 | 7/7 |
| PPJ-QJM-002-100CT | free_180 | 5/5 | 7/7 |
| V3207-BLUE | one_way | 6/6 | 8/8 |
| V3207-BLUE | bundle_one_way | 6/6 | 8/8 |
| V3207-BLUE | free_180 | 9/9 | 10/10 |
| Z80252 | one_way | 5/5 | 6/6 |
| Z80252 | bundle_one_way | 10/10 | 8/8 |
| Z80252 | free_180 | 7/7 | 8/8 |
| dev3-105-pcs | one_way | 5/5 | 5/5 |
| dev3-105-pcs | bundle_one_way | 6/6 | 6/6 |
| dev3-105-pcs | free_180 | 8/8 | 7/7 |

### Time per phase (s, summed over the runs whose REPORT.json has the key; `-` = key absent on that side)

| phase | R3.1 s | dual s | delta s | runs R3.1 | runs dual |
|---|---|---|---|---|---|
| init_s | 0.1 | 0.1 | -0.0 | 33 | 33 |
| plan_s | 45.9 | 44.7 | -1.2 | 33 | 33 |
| scout_s | 216.5 | 214.3 | -2.2 | 33 | 33 |
| feedback_s | 25.6 | 24.9 | -0.7 | 33 | 33 |
| polish_s | 273.5 | 275.8 | +2.3 | 33 | 33 |
| post_milp_s | 0.3 | 0.3 | -0.0 | 33 | 33 |
| slp_s | 17.9 | 20.2 | +2.2 | 33 | 33 |
| check_s | 22.1 | 22.1 | +0.0 | 33 | 33 |
| write_s | 2.3 | 2.3 | +0.0 | 33 | 33 |
| total_s | 606.8 | 607.4 | +0.6 | 33 | 33 |

### A freer mode LOWER than a stricter one (both valid)

R3.1: 4 case(s):

| case | stricter | freer | eta stricter % | eta freer % | gap pp | extra fabric m |
|---|---|---|---|---|---|---|
| 44720 | one_way | bundle_one_way | 84.49 | 82.77 | -1.72 | +14.86 |
| dev3-105-pcs | one_way | bundle_one_way | 93.40 | 93.36 | -0.04 | +0.02 |
| dev3-105-pcs | bundle_one_way | free_180 | 93.36 | 91.43 | -1.94 | +0.85 |
| dev3-105-pcs | one_way | free_180 | 93.40 | 91.43 | -1.97 | +0.87 |

dual: 3 case(s):

| case | stricter | freer | eta stricter % | eta freer % | gap pp | extra fabric m |
|---|---|---|---|---|---|---|
| 44720 | one_way | bundle_one_way | 85.01 | 82.62 | -2.39 | +20.51 |
| dev3-105-pcs | one_way | bundle_one_way | 93.40 | 93.36 | -0.04 | +0.02 |
| dev3-105-pcs | one_way | free_180 | 93.40 | 93.39 | -0.01 | +0.00 |

### Focus cases (9968, 228, V3207-BLUE)

| case | mode | eta R3.1 % | eta dual % | delta pp | fabric R3.1 m | fabric dual m | dF m | W/T/L | proc s R3.1 | proc s dual | plans R3.1 | plans dual |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | 76.33 | 75.57 | -0.76 | 785.62 | 793.52 | +7.90 | L | 18.6 | 17.9 | 6/6 | 7/7 |
| 228 | bundle_one_way | 80.02 | 79.76 | -0.26 | 749.37 | 751.82 | +2.45 | L | 18.3 | 18.2 | 6/6 | 5/5 |
| 228 | free_180 | 82.95 | 82.84 | -0.11 | 722.87 | 723.85 | +0.98 | L | 18.8 | 18.8 | 5/5 | 5/5 |
| 9968 | one_way | 74.88 | 74.47 | -0.41 | 872.77 | 877.57 | +4.79 | L | 18.4 | 18.1 | 7/7 | 7/7 |
| 9968 | bundle_one_way | 79.70 | 79.71 | +0.01 | 819.95 | 819.87 | -0.08 | W | 17.8 | 18.1 | 6/6 | 7/7 |
| 9968 | free_180 | 81.49 | 81.32 | -0.17 | 801.93 | 803.62 | +1.69 | L | 18.2 | 19.3 | 8/8 | 7/7 |
| V3207-BLUE | one_way | 77.98 | 77.50 | -0.48 | 770.05 | 774.80 | +4.75 | L | 18.1 | 18.6 | 6/6 | 8/8 |
| V3207-BLUE | bundle_one_way | 80.25 | 79.69 | -0.56 | 748.22 | 753.52 | +5.30 | L | 18.3 | 18.1 | 6/6 | 8/8 |
| V3207-BLUE | free_180 | 82.19 | 80.21 | -1.98 | 730.61 | 748.65 | +18.03 | L | 18.4 | 18.5 | 9/9 | 10/10 |
