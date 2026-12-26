<!-- BENCH:HEADER:BEGIN (hand-written, kept by the generator) -->
# REPORT_BENCH: Gate 1 / Gate 2 benchmark

Phần viết tay (generator giữ nguyên mọi thứ giữa 2 dấu HEADER).

### Vòng 3 (26/12/2026, R3 `fc1ab7ff`): dồn thời gian + warm start

| Bản | eta_all % | one_way | bundle | free_180 | so với V1 |
|---|---:|---:|---:|---:|---|
| V1 `54755a01` | 80.6653 | 79.30 | 80.97 | 81.77 | - |
| V2 `5c968d3c` | 81.3641 | 79.71 | 81.79 | 82.64 | +0.70 pp, 27W/0T/6L |
| R3 `fc1ab7ff` | 83.1447 | 81.32 | 83.32 | 84.87 | +2.48 pp, 33W/0T/0L, 676.7 m |
| R3.1 `26e998dc` | **83.3454** | 81.59 | 83.46 | 85.06 | +2.68 pp |
| **deep** 90 s, R3.2 `8ba0b8d2` | **85.2713** | 83.38 | 85.69 | 86.81 | +1.93 pp vs R3.1 demo_fast, 33W/0T/0L, 494.7 m |
| stress (≤ 50 lớp, ≤ 6 bộ, bàn ≤ 8 m), R3.2 | 83.4047 | – | – | – | 33/33 hợp lệ, 0 vi phạm giới hạn |

Thử ở vòng 3.2 và bỏ (so với R3.1, nhiễu ~±0.10 pp): polish 2 plan đầu −0.25 pp; xếp plan theo vải dự đoán −0.21 pp;
tối đa 6 bộ/marker −0.09 pp. Giữ: bundle polish chỉ warm (+0.01 pp trên 11 bài bundle). Phân tích chỗ mất vải:
`docs/R3_LOSS_ANALYSIS.md`.

R3 so với V2: +1.78 pp, 29W/2T/2L, tiết kiệm 480.7 m; 33/33 hợp lệ (strict). Lý do: V2 cho marker nặng nhất (~2/3 vải)
chỉ 1 s scout + 2 s race; R3 polish mọi marker của plan dẫn đầu song song 3 slot tới hết cửa sổ (~8 s), warm-start từ
layout scout (spyrrow `initial_solution`). Knob spyrrow: không có gì thắng mặc định (`finals_core/results/knobs_r3.md`).
Chi tiết: `docs/CLAUDE_FINALS_R3.md`; so sánh: `finals_core/results/compare_v2_r3.md`, `compare_v1_r3.md`.

### Trạng thái (26/12/2026 12:20, bản push tạm để nhận xét)

| Mục | Trạng thái |
|---|---|
| Lõi `finals_core/` (checker, COP MILP, spyrrow, dự phòng, khóa mảnh, SLP, pipeline, benchmark) | xong, `pytest finals_core/tests -q`: 236 qua, 10 bỏ qua (test chậm) |
| **Cổng 1: 33 ca `demo_fast`** | **33/33 hợp lệ (checker nghiêm + official), `eta_all` 80,67 %, tổng 594 s** |
| Thử giới hạn (`max_plies` 50, `max_sets` 6, `max_table_len` 8000) | đang chạy (3/33 xong lúc 12:17, đều hợp lệ) |
| Ablation (`sep005`, `bundle_balanced`/`phase`, `single_size`, `no_feedback`, `no_slp`) | chưa chạy |
| Profile `deep` (90 s/ca) | chưa chạy |

| Chế độ | ca | hợp lệ | `eta_all` % | TB % | thấp nhất % |
|---|---:|---:|---:|---:|---|
| `one_way` | 11 | 11 | 79,30 | 80,33 | 72,72 (9968) |
| `bundle_one_way` | 11 | 11 | 80,97 | 81,78 | 76,01 (9968) |
| `free_180` | 11 | 11 | 81,77 | 82,46 | 78,30 (228) |
| **Tất cả** | 33 | 33 | **80,67** | 81,52 | 72,72 |

Máy: laptop 6 nhân / 12 luồng, PyPI `spyrrow 0.10.0`, khe giác 0,02 mm, 1 ca chạy một lúc, mỗi ca dùng mọi luồng.
Giới hạn đề xuất tự động (không nhập tay): 100 lớp, 10 bộ/sơ đồ, bàn 7–17 m tùy mã hàng.

### Điểm nghẽn cho vòng 2 (đo được)

1. Sơ đồ lớn (10 bộ, ~200 mảnh) chỉ được giác 4–8 s trong `demo_fast` nên đạt ~78 %; sơ đồ 4 bộ giác 10 s đạt 83–84 %
   (SA-3). Cần: chọn số bộ tối đa theo ngân sách thời gian, ít sơ đồ khác nhau hơn để mỗi sơ đồ có nhiều thời gian hơn.
2. Ước lượng hiệu suất của planner gần như phẳng (82–83 %), nên lần lập đầu chọn sơ đồ dài; chỉ vòng lặp lại
   (feedback) mới sửa. Cần học đường cong hiệu suất theo (số bộ, thời gian) từ số giác thật.
3. 9968 (khổ 1390) thấp nhất ở mọi chế độ; `one_way` thấp hơn `free_180` 1,7–7 điểm %.
4. `bundle_one_way`: cách chia bộ 0°/180° lệch tới 4,6 điểm % (SA-3); pipeline mới dùng cách chia mặc định.

### Lệnh tái tạo

- Cổng 1: `python -m finals_core.benchmark --profile demo_fast --tag demo_fast --jobs 1` (sau đó `--profile deep --tag deep`).
- Thử giới hạn: `python -m finals_core.benchmark --profile demo_fast --tag demo_fast --ablation stress --jobs 1`.
- Ablation: `python -m finals_core.benchmark --profile demo_fast --ablation all`.
- Báo cáo: `python -m finals_core.benchmark report --inputs finals_core/results/bench_*.json`.
- Một ca: `python -m finals_core.pipeline finals_data/228.json --mode free_180 --profile demo_fast --out OUT.json --report REPORT.json`.
<!-- BENCH:HEADER:END -->

<!-- BENCH:GENERATED:BEGIN (rewritten by `python -m finals_core.benchmark report`) -->
## Gate 1: `deep_r32` (deep)

33/33 runs valid (11 cases x 3 modes), 0 invalid, 0 timeouts. Strict + official checker, re-graded by the harness. git 8ba0b8d2, seed 0, started 2026-12-26 16:02:48, complete=True.

| case | mode | valid | status | violations | markers | spreads | fabric m | eta % | proc s | wall s | best strategy | plans | proposed limits (plies / sets / len) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | yes | OK |  | 4 | 4 | 756.88 | 79.22 | 85.81 | 86.36 | high_eff_ratio+fb+slp | 13 | plies=100 / sets=13 / table_len=15500.0 |
| 228 | bundle_one_way | yes | OK |  | 4 | 4 | 723.82 | 82.84 | 85.44 | 86.10 | measured_only+slp | 12 | plies=100 / sets=13 / table_len=15000.0 |
| 228 | free_180 | yes | OK |  | 4 | 4 | 716.25 | 83.72 | 85.23 | 85.79 | balanced_factory+slp | 12 | plies=100 / sets=13 / table_len=15000.0 |
| 232161 | one_way | yes | OK |  | 4 | 5 | 704.65 | 85.01 | 85.96 | 86.52 | high_eff_ratio+fb+slp | 13 | plies=100 / sets=14 / table_len=10000.0 |
| 232161 | bundle_one_way | yes | OK |  | 4 | 4 | 700.59 | 85.51 | 86.18 | 86.80 | high_eff_ratio+fb+slp | 13 | plies=100 / sets=14 / table_len=9500.0 |
| 232161 | free_180 | yes | OK |  | 5 | 6 | 689.43 | 86.89 | 86.32 | 86.93 | high_eff_ratio+fb+slp | 14 | plies=100 / sets=14 / table_len=9500.0 |
| 282626 | one_way | yes | OK |  | 3 | 3 | 691.04 | 87.02 | 84.41 | 84.99 | balanced_factory+fb+slp | 13 | plies=100 / sets=13 / table_len=17500.0 |
| 282626 | bundle_one_way | yes | OK |  | 4 | 4 | 680.28 | 88.39 | 83.85 | 84.42 | measured_only+post+slp | 14 | plies=100 / sets=13 / table_len=17000.0 |
| 282626 | free_180 | yes | OK |  | 3 | 3 | 670.96 | 89.62 | 85.55 | 86.12 | min_markers+fb+slp | 12 | plies=100 / sets=13 / table_len=17000.0 |
| 44720 | one_way | yes | OK |  | 3 | 3 | 706.54 | 85.30 | 84.23 | 84.80 | min_markers+fb+slp | 9 | plies=100 / sets=14 / table_len=22500.0 |
| 44720 | bundle_one_way | yes | OK |  | 3 | 3 | 697.26 | 86.43 | 85.36 | 85.94 | measured_only+slp | 11 | plies=100 / sets=14 / table_len=22000.0 |
| 44720 | free_180 | yes | OK |  | 3 | 3 | 689.22 | 87.44 | 84.70 | 85.28 | measured_only+slp | 11 | plies=100 / sets=14 / table_len=22000.0 |
| 54304 | one_way | yes | OK |  | 4 | 5 | 700.31 | 85.37 | 83.64 | 84.22 | measured_only+slp | 11 | plies=100 / sets=14 / table_len=12000.0 |
| 54304 | bundle_one_way | yes | OK |  | 7 | 7 | 692.10 | 86.38 | 85.47 | 86.02 | measured_only+post+slp | 15 | plies=100 / sets=14 / table_len=11500.0 |
| 54304 | free_180 | yes | OK |  | 4 | 4 | 683.63 | 87.45 | 85.74 | 86.33 | high_eff_ratio+fb+slp | 15 | plies=100 / sets=14 / table_len=11500.0 |
| 9968 | one_way | yes | OK |  | 2 | 3 | 857.78 | 76.18 | 82.42 | 82.98 | min_markers+slp | 7 | plies=100 / sets=13 / table_len=16000.0 |
| 9968 | bundle_one_way | yes | OK |  | 2 | 3 | 806.68 | 81.01 | 83.80 | 84.37 | min_markers+fb+slp | 9 | plies=100 / sets=13 / table_len=15500.0 |
| 9968 | free_180 | yes | OK |  | 3 | 3 | 789.98 | 82.72 | 84.99 | 85.56 | measured_only+slp | 7 | plies=100 / sets=13 / table_len=15500.0 |
| IN51 | one_way | yes | OK |  | 4 | 4 | 705.33 | 85.66 | 85.47 | 86.04 | measured_only+slp | 10 | plies=100 / sets=13 / table_len=20500.0 |
| IN51 | bundle_one_way | yes | OK |  | 2 | 2 | 683.50 | 88.40 | 85.98 | 86.57 | min_markers+fb+slp | 13 | plies=100 / sets=13 / table_len=20000.0 |
| IN51 | free_180 | yes | OK |  | 2 | 2 | 679.81 | 88.88 | 85.38 | 86.00 | min_markers+fb+slp | 11 | plies=100 / sets=13 / table_len=20000.0 |
| PPJ-QJM-002-100CT | one_way | yes | OK |  | 5 | 5 | 730.56 | 81.92 | 85.45 | 86.02 | measured_only+slp | 13 | plies=100 / sets=14 / table_len=12000.0 |
| PPJ-QJM-002-100CT | bundle_one_way | yes | OK |  | 5 | 5 | 696.06 | 85.98 | 85.58 | 86.13 | measured_only+post+slp | 13 | plies=100 / sets=14 / table_len=12000.0 |
| PPJ-QJM-002-100CT | free_180 | yes | OK |  | 3 | 3 | 687.16 | 87.09 | 85.24 | 85.80 | measured_only+slp | 12 | plies=100 / sets=14 / table_len=12000.0 |
| V3207-BLUE | one_way | yes | OK |  | 3 | 3 | 741.25 | 81.01 | 85.25 | 85.79 | measured_only+slp | 11 | plies=100 / sets=14 / table_len=11500.0 |
| V3207-BLUE | bundle_one_way | yes | OK |  | 4 | 5 | 720.16 | 83.38 | 84.99 | 85.54 | measured_only+slp | 13 | plies=100 / sets=14 / table_len=11000.0 |
| V3207-BLUE | free_180 | yes | OK |  | 3 | 4 | 710.13 | 84.56 | 84.34 | 84.89 | high_eff_ratio+fb+slp | 12 | plies=100 / sets=14 / table_len=11000.0 |
| Z80252 | one_way | yes | OK |  | 4 | 5 | 682.39 | 88.18 | 82.62 | 83.24 | measured_only+slp | 12 | plies=100 / sets=13 / table_len=9000.0 |
| Z80252 | bundle_one_way | yes | OK |  | 4 | 6 | 677.45 | 88.83 | 84.27 | 84.82 | high_eff_ratio+fb+slp | 14 | plies=100 / sets=13 / table_len=9000.0 |
| Z80252 | free_180 | yes | OK |  | 5 | 6 | 668.62 | 90.00 | 86.31 | 86.87 | measured_only+post+slp | 16 | plies=100 / sets=13 / table_len=9000.0 |
| dev3-105-pcs | one_way | yes | OK |  | 2 | 2 | 39.92 | 93.94 | 69.21 | 69.78 | measured_only | 7 | plies=100 / sets=28 / table_len=11500.0 |
| dev3-105-pcs | bundle_one_way | yes | OK |  | 2 | 2 | 39.94 | 93.89 | 65.48 | 66.06 | max_synergy_long | 6 | plies=100 / sets=28 / table_len=11500.0 |
| dev3-105-pcs | free_180 | yes | OK |  | 2 | 2 | 39.94 | 93.90 | 67.43 | 67.99 | max_synergy_long | 6 | plies=100 / sets=28 / table_len=11500.0 |

### Order efficiency per case (eta %), `deep_r32` (deep)

| case | one_way | bundle_one_way | free_180 |
|---|---|---|---|
| 228 | 79.22 | 82.84 | 83.72 |
| 232161 | 85.01 | 85.51 | 86.89 |
| 282626 | 87.02 | 88.39 | 89.62 |
| 44720 | 85.30 | 86.43 | 87.44 |
| 54304 | 85.37 | 86.38 | 87.45 |
| 9968 | 76.18 | 81.01 | 82.72 |
| IN51 | 85.66 | 88.40 | 88.88 |
| PPJ-QJM-002-100CT | 81.92 | 85.98 | 87.09 |
| V3207-BLUE | 81.01 | 83.38 | 84.56 |
| Z80252 | 88.18 | 88.83 | 90.00 |
| dev3-105-pcs | 93.94 | 93.89 | 93.90 |

### eta_all per mode and overall, `deep_r32` (deep)

eta_all = sum of order areas / sum of (W x fabric), valid runs only (statement section 7).

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 0 | 0 | 0 | 0 | 83.38 | 84.44 | 76.18 | 9968/one_way | 7316.64 | 914.46 | 85.96 |
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 85.69 | 86.46 | 81.01 | 9968/bundle_one_way | 7117.83 | 916.39 | 86.18 |
| free_180 | 11 | 0 | 0 | 0 | 0 | 86.81 | 87.48 | 82.72 | 9968/free_180 | 7025.12 | 921.23 | 86.32 |
| ALL | 33 | 0 | 0 | 0 | 0 | 85.27 | 86.12 | 76.18 | 9968/one_way | 21459.59 | 2752.08 | 86.32 |

### Total processing time, `deep_r32` (deep)

| scope | total proc s | total proc min | max per case s |
|---|---|---|---|
| one_way | 914.46 | 15.24 | 85.96 |
| bundle_one_way | 916.39 | 15.27 | 86.18 |
| free_180 | 921.23 | 15.35 | 86.32 |
| ALL | 2752.08 | 45.87 | 86.32 |

### Top bottlenecks, `deep_r32` (deep)

Lowest-eta cases:

| case | mode | eta % | fabric m | markers | best strategy |
|---|---|---|---|---|---|
| 9968 | one_way | 76.18 | 857.78 | 2 | min_markers+slp |
| 228 | one_way | 79.22 | 756.88 | 4 | high_eff_ratio+fb+slp |
| V3207-BLUE | one_way | 81.01 | 741.25 | 3 | measured_only+slp |
| 9968 | bundle_one_way | 81.01 | 806.68 | 2 | min_markers+fb+slp |
| PPJ-QJM-002-100CT | one_way | 81.92 | 730.56 | 5 | measured_only+slp |

Markers wasting the most fabric (waste m = fabric m x (1 - eta)):

| case | mode | marker | ratio | plies | length m | eta % | waste m |
|---|---|---|---|---|---|---|---|
| 9968 | bundle_one_way | 1 | L1-M1-S1-XL1 | 190 | 3.76 | 80.92 | 136.22 |
| 9968 | one_way | 1 | L1-M1-S1-XL1 | 140 | 3.98 | 76.43 | 131.32 |
| 228 | one_way | 1 | L2-M2-S2-XL1 | 94 | 6.53 | 79.48 | 126.07 |
| V3207-BLUE | free_180 | 1 | L2-M2-S1-XL2 | 120 | 4.62 | 84.72 | 84.69 |
| 232161 | one_way | 1 | L1-M2-S3-XL1 | 156 | 3.65 | 85.43 | 82.94 |
| 282626 | one_way | 1 | L1-M2-S2-XL1 | 95 | 6.47 | 87.27 | 78.25 |
| 228 | bundle_one_way | 1 | L2-M2-S2-XL1 | 75 | 6.23 | 83.31 | 78.03 |
| 9968 | one_way | 2 | L2-M2-S1-XL1 | 50 | 6.01 | 75.73 | 72.97 |
| PPJ-QJM-002-100CT | one_way | 1 | L2-M3-S2-XL1 | 65 | 6.05 | 81.45 | 72.94 |
| 54304 | bundle_one_way | 1 | L2-M3-S3-XL1 | 86 | 6.16 | 86.56 | 71.19 |

Longest runs:

| case | mode | processing s | wall s | timeout | valid |
|---|---|---|---|---|---|
| 232161 | free_180 | 86.32 | 86.93 | False | True |
| Z80252 | free_180 | 86.31 | 86.87 | False | True |
| 232161 | bundle_one_way | 86.18 | 86.80 | False | True |
| IN51 | bundle_one_way | 85.98 | 86.57 | False | True |
| 232161 | one_way | 85.96 | 86.52 | False | True |

## Gate 1: `demo_fast` (demo_fast)

33/33 runs valid (11 cases x 3 modes), 0 invalid, 0 timeouts. Strict + official checker, re-graded by the harness. git 54755a01, seed 0, started 2026-12-26 12:04:55, complete=True.

| case | mode | valid | status | violations | markers | spreads | fabric m | eta % | proc s | wall s | best strategy | plans | proposed limits (plies / sets / len) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | yes | - |  | 5 | 5 | 804.12 | 74.57 | 19.09 | 19.90 | high_eff_ratio+fb1 | 9 | plies=100 / sets=10 / table_len=11500.0 |
| 228 | bundle_one_way | yes | - |  | 6 | 6 | 784.73 | 76.41 | 17.82 | 18.70 | high_eff_ratio+fb1+slp | 9 | plies=100 / sets=10 / table_len=11500.0 |
| 228 | free_180 | yes | - |  | 4 | 4 | 765.79 | 78.30 | 19.21 | 19.99 | max_synergy_long+fb1 | 7 | plies=100 / sets=10 / table_len=11000.0 |
| 232161 | one_way | yes | - |  | 5 | 6 | 762.23 | 78.59 | 19.01 | 20.00 | high_eff_ratio+fb1 | 10 | plies=100 / sets=10 / table_len=7000.0 |
| 232161 | bundle_one_way | yes | - |  | 3 | 4 | 748.73 | 80.01 | 18.73 | 19.65 | min_markers+fb1 | 9 | plies=100 / sets=10 / table_len=7000.0 |
| 232161 | free_180 | yes | - |  | 5 | 6 | 744.94 | 80.41 | 17.67 | 18.52 | high_eff_ratio+fb1 | 9 | plies=100 / sets=10 / table_len=7000.0 |
| 282626 | one_way | yes | - |  | 2 | 2 | 716.14 | 83.97 | 18.43 | 19.29 | min_markers | 8 | plies=100 / sets=10 / table_len=14000.0 |
| 282626 | bundle_one_way | yes | - |  | 4 | 4 | 705.37 | 85.25 | 17.73 | 18.60 | high_eff_ratio+fb1+slp | 8 | plies=100 / sets=10 / table_len=13500.0 |
| 282626 | free_180 | yes | - |  | 5 | 5 | 709.60 | 84.74 | 19.35 | 20.30 | min_markers+fb1 | 9 | plies=100 / sets=10 / table_len=13500.0 |
| 44720 | one_way | yes | - |  | 3 | 3 | 718.97 | 83.82 | 19.01 | 19.97 | min_markers+fb1 | 9 | plies=100 / sets=10 / table_len=17000.0 |
| 44720 | bundle_one_way | yes | - |  | 4 | 4 | 735.30 | 81.96 | 19.14 | 20.21 | max_synergy_long+fb1 | 10 | plies=100 / sets=10 / table_len=16500.0 |
| 44720 | free_180 | yes | - |  | 7 | 7 | 721.55 | 83.52 | 20.26 | 21.35 | high_eff_ratio+fb1 | 10 | plies=100 / sets=10 / table_len=16500.0 |
| 54304 | one_way | yes | - |  | 6 | 6 | 729.82 | 81.92 | 17.56 | 18.52 | high_eff_ratio+fb1 | 9 | plies=100 / sets=10 / table_len=9000.0 |
| 54304 | bundle_one_way | yes | - |  | 7 | 7 | 739.70 | 80.82 | 18.12 | 19.01 | high_eff_ratio+fb1+slp | 10 | plies=100 / sets=10 / table_len=8500.0 |
| 54304 | free_180 | yes | - |  | 6 | 6 | 722.08 | 82.80 | 17.90 | 18.80 | high_eff_ratio+fb1+slp | 9 | plies=100 / sets=10 / table_len=8500.0 |
| 9968 | one_way | yes | - |  | 2 | 3 | 898.61 | 72.72 | 18.67 | 19.36 | balanced_factory+slp | 5 | plies=100 / sets=10 / table_len=11500.0 |
| 9968 | bundle_one_way | yes | - |  | 2 | 2 | 859.74 | 76.01 | 18.80 | 19.51 | max_synergy_long+slp | 6 | plies=100 / sets=10 / table_len=11000.0 |
| 9968 | free_180 | yes | - |  | 2 | 3 | 829.88 | 78.75 | 18.74 | 19.45 | balanced_factory+slp | 6 | plies=100 / sets=10 / table_len=11000.0 |
| IN51 | one_way | yes | - |  | 3 | 3 | 738.08 | 81.86 | 19.04 | 20.00 | min_markers+fb1 | 10 | plies=100 / sets=10 / table_len=16000.0 |
| IN51 | bundle_one_way | yes | - |  | 5 | 5 | 727.30 | 83.07 | 18.89 | 19.92 | high_eff_ratio+fb1 | 10 | plies=100 / sets=10 / table_len=15500.0 |
| IN51 | free_180 | yes | - |  | 4 | 4 | 724.21 | 83.43 | 17.82 | 18.68 | high_eff_ratio+slp | 6 | plies=100 / sets=10 / table_len=15500.0 |
| PPJ-QJM-002-100CT | one_way | yes | - |  | 3 | 3 | 770.60 | 77.66 | 18.50 | 19.31 | min_markers+fb1+slp | 10 | plies=100 / sets=10 / table_len=9000.0 |
| PPJ-QJM-002-100CT | bundle_one_way | yes | - |  | 4 | 4 | 730.01 | 81.98 | 17.92 | 18.72 | min_markers+fb1+slp | 8 | plies=100 / sets=10 / table_len=8500.0 |
| PPJ-QJM-002-100CT | free_180 | yes | - |  | 4 | 4 | 737.57 | 81.14 | 17.67 | 18.44 | max_synergy_long+fb1+slp | 7 | plies=100 / sets=10 / table_len=8500.0 |
| V3207-BLUE | one_way | yes | - |  | 5 | 5 | 801.25 | 74.94 | 18.62 | 19.30 | high_eff_ratio+fb1 | 6 | plies=100 / sets=10 / table_len=8000.0 |
| V3207-BLUE | bundle_one_way | yes | - |  | 2 | 3 | 768.03 | 78.18 | 18.68 | 19.38 | balanced_factory+slp | 7 | plies=100 / sets=10 / table_len=8000.0 |
| V3207-BLUE | free_180 | yes | - |  | 2 | 2 | 761.71 | 78.83 | 17.65 | 18.28 | min_markers+slp | 6 | plies=100 / sets=10 / table_len=7500.0 |
| Z80252 | one_way | yes | - |  | 3 | 3 | 711.26 | 84.60 | 17.96 | 18.84 | min_markers+fb1 | 9 | plies=100 / sets=10 / table_len=7500.0 |
| Z80252 | bundle_one_way | yes | - |  | 4 | 5 | 692.22 | 86.93 | 20.78 | 21.77 | high_eff_ratio+fb1 | 10 | plies=100 / sets=10 / table_len=7500.0 |
| Z80252 | free_180 | yes | - |  | 3 | 3 | 698.48 | 86.15 | 18.75 | 19.48 | high_eff_ratio+slp | 6 | plies=100 / sets=10 / table_len=7000.0 |
| dev3-105-pcs | one_way | yes | - |  | 2 | 2 | 42.14 | 88.98 | 8.98 | 9.58 | max_synergy_long+slp | 6 | plies=100 / sets=10 / table_len=5000.0 |
| dev3-105-pcs | bundle_one_way | yes | - |  | 2 | 2 | 42.14 | 88.98 | 13.98 | 14.57 | max_synergy_long+slp | 8 | plies=100 / sets=10 / table_len=5000.0 |
| dev3-105-pcs | free_180 | yes | - |  | 2 | 2 | 42.14 | 88.99 | 13.47 | 14.09 | max_synergy_long | 7 | plies=100 / sets=10 / table_len=4500.0 |

### Order efficiency per case (eta %), `demo_fast` (demo_fast)

| case | one_way | bundle_one_way | free_180 |
|---|---|---|---|
| 228 | 74.57 | 76.41 | 78.30 |
| 232161 | 78.59 | 80.01 | 80.41 |
| 282626 | 83.97 | 85.25 | 84.74 |
| 44720 | 83.82 | 81.96 | 83.52 |
| 54304 | 81.92 | 80.82 | 82.80 |
| 9968 | 72.72 | 76.01 | 78.75 |
| IN51 | 81.86 | 83.07 | 83.43 |
| PPJ-QJM-002-100CT | 77.66 | 81.98 | 81.14 |
| V3207-BLUE | 74.94 | 78.18 | 78.83 |
| Z80252 | 84.60 | 86.93 | 86.15 |
| dev3-105-pcs | 88.98 | 88.98 | 88.99 |

### eta_all per mode and overall, `demo_fast` (demo_fast)

eta_all = sum of order areas / sum of (W x fabric), valid runs only (statement section 7).

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 0 | 0 | 0 | 0 | 79.30 | 80.33 | 72.72 | 9968/one_way | 7693.22 | 194.89 | 19.09 |
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 80.97 | 81.78 | 76.01 | 9968/bundle_one_way | 7533.27 | 200.59 | 20.78 |
| free_180 | 11 | 0 | 0 | 0 | 0 | 81.77 | 82.46 | 78.30 | 228/free_180 | 7457.96 | 198.49 | 20.26 |
| ALL | 33 | 0 | 0 | 0 | 0 | 80.67 | 81.52 | 72.72 | 9968/one_way | 22684.46 | 593.98 | 20.78 |

### Total processing time, `demo_fast` (demo_fast)

| scope | total proc s | total proc min | max per case s |
|---|---|---|---|
| one_way | 194.89 | 3.25 | 19.09 |
| bundle_one_way | 200.59 | 3.34 | 20.78 |
| free_180 | 198.49 | 3.31 | 20.26 |
| ALL | 593.98 | 9.90 | 20.78 |

### Limit stress, `demo_fast` (demo_fast)

Limits {"max_plies": 50, "max_sets": 6, "max_table_len": 8000.0}: 33/33 valid, 0 invalid.

| case | mode | valid | status | violations | markers | spreads | fabric m | eta % | proc s | wall s | best strategy | plans | proposed limits (plies / sets / len) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | yes | - |  | 6 | 8 | 806.98 | 74.31 | 17.84 | 18.60 | high_eff_ratio+fb2+slp | 11 | plies=50 / sets=6 / table_len=8000.0 |
| 228 | bundle_one_way | yes | - |  | 6 | 8 | 760.71 | 78.83 | 17.73 | 18.46 | high_eff_ratio+fb1+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| 228 | free_180 | yes | - |  | 5 | 7 | 739.13 | 81.13 | 18.11 | 18.93 | high_eff_ratio+fb2+slp | 12 | plies=50 / sets=6 / table_len=8000.0 |
| 232161 | one_way | yes | - |  | 5 | 8 | 755.45 | 79.30 | 18.72 | 19.56 | high_eff_ratio+fb1+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| 232161 | bundle_one_way | yes | - |  | 4 | 7 | 735.45 | 81.45 | 18.10 | 18.90 | min_markers+fb1+slp | 8 | plies=50 / sets=6 / table_len=8000.0 |
| 232161 | free_180 | yes | - |  | 5 | 7 | 737.90 | 81.18 | 18.72 | 19.51 | high_eff_ratio+fb1+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| 282626 | one_way | yes | - |  | 4 | 5 | 707.88 | 84.95 | 18.64 | 19.41 | min_markers+fb1+slp | 10 | plies=50 / sets=6 / table_len=8000.0 |
| 282626 | bundle_one_way | yes | - |  | 4 | 5 | 708.22 | 84.91 | 17.61 | 18.47 | min_markers+fb1+slp | 10 | plies=50 / sets=6 / table_len=8000.0 |
| 282626 | free_180 | yes | - |  | 4 | 5 | 704.12 | 85.40 | 18.75 | 19.56 | max_synergy_long+fb1+slp | 11 | plies=50 / sets=6 / table_len=8000.0 |
| 44720 | one_way | yes | - |  | 6 | 7 | 711.65 | 84.69 | 17.81 | 18.62 | high_eff_ratio+fb2+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| 44720 | bundle_one_way | yes | - |  | 5 | 5 | 717.57 | 83.99 | 17.64 | 18.40 | high_eff_ratio+fb1+slp | 7 | plies=50 / sets=6 / table_len=8000.0 |
| 44720 | free_180 | yes | - |  | 3 | 4 | 707.08 | 85.23 | 17.92 | 18.65 | min_markers+fb2+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| 54304 | one_way | yes | - |  | 3 | 5 | 727.07 | 82.23 | 15.08 | 15.78 | min_markers+fb1+slp | 7 | plies=50 / sets=6 / table_len=8000.0 |
| 54304 | bundle_one_way | yes | - |  | 4 | 5 | 746.73 | 80.06 | 18.07 | 18.88 | high_eff_ratio+fb1+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| 54304 | free_180 | yes | - |  | 3 | 6 | 706.72 | 84.59 | 18.54 | 19.28 | min_markers+fb2+slp | 10 | plies=50 / sets=6 / table_len=8000.0 |
| 9968 | one_way | yes | - |  | 4 | 7 | 885.84 | 73.77 | 17.68 | 18.59 | high_eff_ratio+fb2+slp | 11 | plies=50 / sets=6 / table_len=8000.0 |
| 9968 | bundle_one_way | yes | - |  | 5 | 5 | 857.77 | 76.19 | 18.72 | 19.51 | single_size_baseline+fb1+slp | 7 | plies=50 / sets=6 / table_len=8000.0 |
| 9968 | free_180 | yes | - |  | 3 | 4 | 817.84 | 79.90 | 18.69 | 19.43 | max_synergy_long+fb1+slp | 6 | plies=50 / sets=6 / table_len=8000.0 |
| IN51 | one_way | yes | - |  | 4 | 4 | 747.39 | 80.84 | 17.75 | 18.61 | high_eff_ratio+fb2+slp | 13 | plies=50 / sets=6 / table_len=8000.0 |
| IN51 | bundle_one_way | yes | - |  | 5 | 6 | 724.12 | 83.44 | 18.74 | 19.51 | high_eff_ratio+fb1+slp | 7 | plies=50 / sets=6 / table_len=8000.0 |
| IN51 | free_180 | yes | - |  | 4 | 5 | 697.88 | 86.58 | 18.73 | 19.50 | high_eff_ratio+fb1+slp | 8 | plies=50 / sets=6 / table_len=8000.0 |
| PPJ-QJM-002-100CT | one_way | yes | - |  | 4 | 6 | 771.71 | 77.55 | 17.81 | 18.56 | max_synergy_long+fb2 | 11 | plies=50 / sets=6 / table_len=8000.0 |
| PPJ-QJM-002-100CT | bundle_one_way | yes | - |  | 6 | 7 | 741.51 | 80.71 | 18.08 | 18.80 | high_eff_ratio+fb1+slp | 10 | plies=50 / sets=6 / table_len=8000.0 |
| PPJ-QJM-002-100CT | free_180 | yes | - |  | 4 | 6 | 734.29 | 81.50 | 18.68 | 19.35 | min_markers+fb1+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| V3207-BLUE | one_way | yes | - |  | 4 | 6 | 791.70 | 75.85 | 18.76 | 19.59 | max_synergy_long+fb1+slp | 11 | plies=50 / sets=6 / table_len=8000.0 |
| V3207-BLUE | bundle_one_way | yes | - |  | 5 | 7 | 766.40 | 78.35 | 17.79 | 18.62 | single_size_baseline+fb1+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| V3207-BLUE | free_180 | yes | - |  | 3 | 5 | 748.36 | 80.24 | 17.46 | 18.22 | high_eff_ratio+fb2+slp | 7 | plies=50 / sets=6 / table_len=8000.0 |
| Z80252 | one_way | yes | - |  | 4 | 7 | 706.11 | 85.22 | 17.61 | 18.42 | high_eff_ratio+fb2+slp | 12 | plies=50 / sets=6 / table_len=8000.0 |
| Z80252 | bundle_one_way | yes | - |  | 3 | 6 | 687.21 | 87.56 | 18.70 | 19.43 | min_markers+fb1+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| Z80252 | free_180 | yes | - |  | 3 | 6 | 685.08 | 87.84 | 18.02 | 18.81 | min_markers+fb1+slp | 9 | plies=50 / sets=6 / table_len=8000.0 |
| dev3-105-pcs | one_way | yes | - |  | 3 | 3 | 45.41 | 82.58 | 9.60 | 10.18 | high_eff_ratio+slp | 8 | plies=50 / sets=6 / table_len=8000.0 |
| dev3-105-pcs | bundle_one_way | yes | - |  | 3 | 3 | 45.44 | 82.53 | 9.35 | 9.90 | high_eff_ratio+slp | 7 | plies=50 / sets=6 / table_len=8000.0 |
| dev3-105-pcs | free_180 | yes | - |  | 3 | 3 | 46.54 | 80.58 | 10.21 | 10.77 | high_eff_ratio+slp | 8 | plies=50 / sets=6 / table_len=8000.0 |

### Ablations vs base, `demo_fast` (demo_fast)

| preset | shared runs | eta_all base % | eta_all preset % | delta pp | delta fabric m | delta proc s | invalid base | invalid preset |
|---|---|---|---|---|---|---|---|---|
| stress | 33 | 80.67 | 81.42 | 0.76 | -211.25 | -22.29 | 0 | 0 |

`stress`: delta eta (pp) per case

| case | one_way | bundle_one_way | free_180 |
|---|---|---|---|
| 228 | -0.26 | +2.41 | +2.82 |
| 232161 | +0.71 | +1.44 | +0.77 |
| 282626 | +0.98 | -0.34 | +0.66 |
| 44720 | +0.86 | +2.02 | +1.71 |
| 54304 | +0.31 | -0.76 | +1.80 |
| 9968 | +1.05 | +0.18 | +1.16 |
| IN51 | -1.02 | +0.36 | +3.15 |
| PPJ-QJM-002-100CT | -0.11 | -1.27 | +0.36 |
| V3207-BLUE | +0.90 | +0.17 | +1.41 |
| Z80252 | +0.62 | +0.63 | +1.69 |
| dev3-105-pcs | -6.40 | -6.45 | -8.41 |

### Top bottlenecks, `demo_fast` (demo_fast)

Lowest-eta cases:

| case | mode | eta % | fabric m | markers | best strategy |
|---|---|---|---|---|---|
| 9968 | one_way | 72.72 | 898.61 | 2 | balanced_factory+slp |
| 228 | one_way | 74.57 | 804.12 | 5 | high_eff_ratio+fb1 |
| V3207-BLUE | one_way | 74.94 | 801.25 | 5 | high_eff_ratio+fb1 |
| 9968 | bundle_one_way | 76.01 | 859.74 | 2 | max_synergy_long+slp |
| 228 | bundle_one_way | 76.41 | 784.73 | 6 | high_eff_ratio+fb1+slp |

Markers wasting the most fabric (waste m = fabric m x (1 - eta)):

| case | mode | marker | ratio | plies | length m | eta % | waste m |
|---|---|---|---|---|---|---|---|
| 228 | one_way | 1 | L2-M3-S3-XL2 | 65 | 9.84 | 75.65 | 155.73 |
| 9968 | one_way | 1 | L1-M1-S1-XL1 | 140 | 4.09 | 74.30 | 147.29 |
| V3207-BLUE | one_way | 1 | L2-M3-S2-XL3 | 84 | 7.30 | 76.04 | 146.89 |
| 228 | bundle_one_way | 1 | L2-M3-S3-XL2 | 65 | 9.70 | 76.75 | 146.55 |
| 9968 | bundle_one_way | 1 | L2-M2-S3-XL3 | 52 | 10.04 | 75.82 | 126.24 |
| 9968 | free_180 | 1 | L1-M1-S1-XL1 | 140 | 3.88 | 78.29 | 118.08 |
| 232161 | one_way | 1 | L1-M2-S1-XL1 | 192 | 2.91 | 79.12 | 116.78 |
| 232161 | bundle_one_way | 1 | L1-M2-S1-XL1 | 190 | 2.88 | 80.04 | 109.22 |
| PPJ-QJM-002-100CT | bundle_one_way | 1 | L3-M3-S2-XL2 | 80 | 7.56 | 82.42 | 106.31 |
| V3207-BLUE | free_180 | 1 | L3-M2-S2-XL2 | 80 | 6.29 | 79.15 | 104.96 |

Longest runs:

| case | mode | processing s | wall s | timeout | valid |
|---|---|---|---|---|---|
| Z80252 | bundle_one_way | 20.78 | 21.77 | False | True |
| 44720 | free_180 | 20.26 | 21.35 | False | True |
| 282626 | free_180 | 19.35 | 20.30 | False | True |
| 228 | free_180 | 19.21 | 19.99 | False | True |
| 44720 | bundle_one_way | 19.14 | 20.21 | False | True |

## Gate 1: `demo_fast_r3` (demo_fast)

33/33 runs valid (11 cases x 3 modes), 0 invalid, 0 timeouts. Strict + official checker, re-graded by the harness. git fc1ab7ff, seed 0, started 2026-12-26 13:55:57, complete=True.

| case | mode | valid | status | violations | markers | spreads | fabric m | eta % | proc s | wall s | best strategy | plans | proposed limits (plies / sets / len) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | yes | OK |  | 5 | 5 | 789.10 | 75.99 | 17.88 | 18.41 | measured_only+post | 5 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | bundle_one_way | yes | OK |  | 3 | 3 | 752.79 | 79.66 | 18.44 | 18.97 | measured_only+post | 5 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | free_180 | yes | OK |  | 5 | 6 | 721.54 | 83.11 | 18.95 | 19.50 | measured_only+post+slp | 6 | plies=100 / sets=7 / table_len=8000.0 |
| 232161 | one_way | yes | OK |  | 5 | 6 | 732.91 | 81.73 | 19.09 | 19.62 | min_markers+fb+slp | 5 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | bundle_one_way | yes | OK |  | 6 | 7 | 721.18 | 83.06 | 18.83 | 19.37 | measured_only+post | 6 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | free_180 | yes | OK |  | 5 | 5 | 717.48 | 83.49 | 19.16 | 19.75 | measured_only+post | 6 | plies=100 / sets=8 / table_len=5500.0 |
| 282626 | one_way | yes | OK |  | 3 | 3 | 712.03 | 84.45 | 18.41 | 19.25 | measured_only+slp | 7 | plies=100 / sets=7 / table_len=9500.0 |
| 282626 | bundle_one_way | yes | OK |  | 5 | 5 | 693.79 | 86.67 | 18.54 | 19.15 | measured_only+post | 7 | plies=100 / sets=7 / table_len=9000.0 |
| 282626 | free_180 | yes | OK |  | 3 | 3 | 688.26 | 87.37 | 18.17 | 18.70 | min_markers+fb | 9 | plies=100 / sets=7 / table_len=9000.0 |
| 44720 | one_way | yes | OK |  | 4 | 4 | 706.05 | 85.36 | 18.28 | 18.84 | min_markers | 5 | plies=100 / sets=7 / table_len=11500.0 |
| 44720 | bundle_one_way | yes | OK |  | 5 | 5 | 727.19 | 82.88 | 18.61 | 19.20 | measured_only+post | 9 | plies=100 / sets=7 / table_len=11000.0 |
| 44720 | free_180 | yes | OK |  | 3 | 3 | 708.63 | 85.05 | 17.94 | 18.46 | min_markers+fb | 5 | plies=100 / sets=7 / table_len=11000.0 |
| 54304 | one_way | yes | OK |  | 5 | 5 | 711.39 | 84.04 | 18.55 | 19.12 | measured_only+post+slp | 7 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | bundle_one_way | yes | OK |  | 3 | 3 | 707.30 | 84.53 | 18.98 | 19.50 | high_eff_ratio+fb+slp | 6 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | free_180 | yes | OK |  | 3 | 4 | 702.14 | 85.15 | 18.31 | 18.84 | measured_only+slp | 8 | plies=100 / sets=7 / table_len=6000.0 |
| 9968 | one_way | yes | OK |  | 3 | 3 | 880.02 | 74.26 | 17.98 | 18.46 | balanced_factory | 6 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | bundle_one_way | yes | OK |  | 2 | 3 | 823.51 | 79.35 | 17.86 | 18.37 | min_markers+fb+slp | 8 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | free_180 | yes | OK |  | 3 | 3 | 804.61 | 81.22 | 18.09 | 18.59 | high_eff_ratio+slp | 8 | plies=100 / sets=6 / table_len=7000.0 |
| IN51 | one_way | yes | OK |  | 4 | 4 | 716.24 | 84.36 | 18.29 | 18.78 | measured_only+post+slp | 7 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | bundle_one_way | yes | OK |  | 3 | 3 | 704.13 | 85.81 | 17.82 | 18.31 | min_markers | 5 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | free_180 | yes | OK |  | 4 | 4 | 690.50 | 87.50 | 18.14 | 18.66 | balanced_factory+slp | 7 | plies=100 / sets=6 / table_len=9000.0 |
| PPJ-QJM-002-100CT | one_way | yes | OK |  | 4 | 4 | 744.48 | 80.39 | 18.30 | 18.81 | high_eff_ratio+fb+slp | 5 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | bundle_one_way | yes | OK |  | 6 | 6 | 715.24 | 83.67 | 18.25 | 18.75 | measured_only+slp | 5 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | free_180 | yes | OK |  | 2 | 3 | 697.68 | 85.78 | 18.21 | 18.72 | measured_only+post | 6 | plies=100 / sets=8 / table_len=7000.0 |
| V3207-BLUE | one_way | yes | OK |  | 3 | 3 | 783.80 | 76.61 | 18.42 | 18.95 | min_markers+fb | 8 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | bundle_one_way | yes | OK |  | 3 | 3 | 749.71 | 80.10 | 18.34 | 18.89 | min_markers+fb+slp | 7 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | free_180 | yes | OK |  | 3 | 4 | 734.02 | 81.81 | 18.20 | 18.73 | balanced_factory+fb | 8 | plies=100 / sets=8 / table_len=6500.0 |
| Z80252 | one_way | yes | OK |  | 3 | 4 | 686.22 | 87.69 | 18.08 | 18.60 | balanced_factory+slp | 5 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | bundle_one_way | yes | OK |  | 4 | 5 | 684.41 | 87.92 | 18.83 | 19.38 | min_markers+fb | 7 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | free_180 | yes | OK |  | 4 | 4 | 680.11 | 88.48 | 19.17 | 19.73 | measured_only | 8 | plies=100 / sets=6 / table_len=4000.0 |
| dev3-105-pcs | one_way | yes | OK |  | 1 | 1 | 40.15 | 93.40 | 18.17 | 18.66 | max_synergy_long | 5 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | bundle_one_way | yes | OK |  | 1 | 1 | 40.16 | 93.36 | 18.76 | 19.24 | max_synergy_long | 6 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | free_180 | yes | OK |  | 2 | 2 | 41.01 | 91.43 | 17.03 | 17.52 | measured_only+slp | 8 | plies=100 / sets=16 / table_len=6500.0 |

### Order efficiency per case (eta %), `demo_fast_r3` (demo_fast)

| case | one_way | bundle_one_way | free_180 |
|---|---|---|---|
| 228 | 75.99 | 79.66 | 83.11 |
| 232161 | 81.73 | 83.06 | 83.49 |
| 282626 | 84.45 | 86.67 | 87.37 |
| 44720 | 85.36 | 82.88 | 85.05 |
| 54304 | 84.04 | 84.53 | 85.15 |
| 9968 | 74.26 | 79.35 | 81.22 |
| IN51 | 84.36 | 85.81 | 87.50 |
| PPJ-QJM-002-100CT | 80.39 | 83.67 | 85.78 |
| V3207-BLUE | 76.61 | 80.10 | 81.81 |
| Z80252 | 87.69 | 87.92 | 88.48 |
| dev3-105-pcs | 93.40 | 93.36 | 91.43 |

### eta_all per mode and overall, `demo_fast_r3` (demo_fast)

eta_all = sum of order areas / sum of (W x fabric), valid runs only (statement section 7).

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 0 | 0 | 0 | 0 | 81.32 | 82.57 | 74.26 | 9968/one_way | 7502.39 | 201.45 | 19.09 |
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 83.32 | 84.27 | 79.35 | 9968/bundle_one_way | 7319.42 | 203.25 | 18.98 |
| free_180 | 11 | 0 | 0 | 0 | 0 | 84.87 | 85.49 | 81.22 | 9968/free_180 | 7185.99 | 201.36 | 19.17 |
| ALL | 33 | 0 | 0 | 0 | 0 | 83.14 | 84.11 | 74.26 | 9968/one_way | 22007.80 | 606.07 | 19.17 |

### Total processing time, `demo_fast_r3` (demo_fast)

| scope | total proc s | total proc min | max per case s |
|---|---|---|---|
| one_way | 201.45 | 3.36 | 19.09 |
| bundle_one_way | 203.25 | 3.39 | 18.98 |
| free_180 | 201.36 | 3.36 | 19.17 |
| ALL | 606.07 | 10.10 | 19.17 |

### Top bottlenecks, `demo_fast_r3` (demo_fast)

Lowest-eta cases:

| case | mode | eta % | fabric m | markers | best strategy |
|---|---|---|---|---|---|
| 9968 | one_way | 74.26 | 880.02 | 3 | balanced_factory |
| 228 | one_way | 75.99 | 789.10 | 5 | measured_only+post |
| V3207-BLUE | one_way | 76.61 | 783.80 | 3 | min_markers+fb |
| 9968 | bundle_one_way | 79.35 | 823.51 | 2 | min_markers+fb+slp |
| 228 | bundle_one_way | 79.66 | 752.79 | 3 | measured_only+post |

Markers wasting the most fabric (waste m = fabric m x (1 - eta)):

| case | mode | marker | ratio | plies | length m | eta % | waste m |
|---|---|---|---|---|---|---|---|
| 228 | one_way | 1 | L2-M2-S2-XL1 | 94 | 6.78 | 76.54 | 149.61 |
| 9968 | bundle_one_way | 1 | L1-M1-S1-XL1 | 190 | 3.81 | 79.82 | 146.12 |
| 228 | free_180 | 1 | L1-M2-S2-XL1 | 121 | 5.27 | 83.66 | 104.23 |
| V3207-BLUE | one_way | 1 | L2-M1-S1-XL2 | 100 | 4.38 | 77.07 | 100.33 |
| 232161 | one_way | 1 | L2-M2-S3-XL1 | 130 | 4.37 | 82.36 | 100.26 |
| V3207-BLUE | bundle_one_way | 1 | L3-M2-S1-XL2 | 90 | 5.55 | 80.67 | 96.61 |
| 232161 | bundle_one_way | 1 | L2-M2-S3-XL1 | 132 | 4.33 | 83.20 | 95.96 |
| 9968 | one_way | 1 | L1-M1-S1-XL1 | 90 | 4.05 | 75.06 | 90.96 |
| 228 | bundle_one_way | 1 | L2-M2-S2-XL1 | 70 | 6.46 | 80.35 | 88.91 |
| V3207-BLUE | free_180 | 1 | L1-M2-S1-XL2 | 120 | 4.04 | 82.69 | 83.98 |

Longest runs:

| case | mode | processing s | wall s | timeout | valid |
|---|---|---|---|---|---|
| Z80252 | free_180 | 19.17 | 19.73 | False | True |
| 232161 | free_180 | 19.16 | 19.75 | False | True |
| 232161 | one_way | 19.09 | 19.62 | False | True |
| 54304 | bundle_one_way | 18.98 | 19.50 | False | True |
| 228 | free_180 | 18.95 | 19.50 | False | True |

## Gate 1: `demo_fast_r31` (demo_fast)

33/33 runs valid (11 cases x 3 modes), 0 invalid, 0 timeouts. Strict + official checker, re-graded by the harness. git da390e2d, seed 0, started 2026-12-26 15:11:02, complete=True.

| case | mode | valid | status | violations | markers | spreads | fabric m | eta % | proc s | wall s | best strategy | plans | proposed limits (plies / sets / len) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | yes | OK |  | 5 | 5 | 785.62 | 76.33 | 18.57 | 19.13 | measured_only+post | 6 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | bundle_one_way | yes | OK |  | 4 | 4 | 749.37 | 80.02 | 18.33 | 18.96 | balanced_factory+fb | 6 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | free_180 | yes | OK |  | 3 | 4 | 722.87 | 82.95 | 18.84 | 19.41 | min_markers+fb+slp | 5 | plies=100 / sets=7 / table_len=8000.0 |
| 232161 | one_way | yes | OK |  | 6 | 7 | 734.63 | 81.54 | 18.21 | 18.78 | measured_only+post+slp | 5 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | bundle_one_way | yes | OK |  | 5 | 6 | 722.19 | 82.95 | 18.22 | 18.76 | measured_only+post+slp | 6 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | free_180 | yes | OK |  | 5 | 5 | 715.12 | 83.77 | 18.40 | 18.98 | high_eff_ratio+fb+slp | 6 | plies=100 / sets=8 / table_len=5500.0 |
| 282626 | one_way | yes | OK |  | 3 | 3 | 698.37 | 86.10 | 19.13 | 19.73 | measured_only+post+slp | 7 | plies=100 / sets=7 / table_len=9500.0 |
| 282626 | bundle_one_way | yes | OK |  | 4 | 4 | 692.04 | 86.89 | 18.39 | 18.97 | measured_only+post+slp | 8 | plies=100 / sets=7 / table_len=9000.0 |
| 282626 | free_180 | yes | OK |  | 3 | 3 | 682.78 | 88.07 | 19.42 | 20.00 | max_synergy_long+fb+slp | 9 | plies=100 / sets=7 / table_len=9000.0 |
| 44720 | one_way | yes | OK |  | 4 | 4 | 713.28 | 84.49 | 19.06 | 19.69 | measured_only | 7 | plies=100 / sets=7 / table_len=11500.0 |
| 44720 | bundle_one_way | yes | OK |  | 5 | 5 | 728.15 | 82.77 | 18.46 | 19.02 | measured_only+post | 10 | plies=100 / sets=7 / table_len=11000.0 |
| 44720 | free_180 | yes | OK |  | 3 | 3 | 708.84 | 85.02 | 19.84 | 20.49 | min_markers+fb | 5 | plies=100 / sets=7 / table_len=11000.0 |
| 54304 | one_way | yes | OK |  | 5 | 5 | 717.69 | 83.30 | 18.36 | 18.93 | measured_only+post+slp | 7 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | bundle_one_way | yes | OK |  | 4 | 4 | 710.53 | 84.14 | 18.32 | 18.87 | high_eff_ratio+fb | 7 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | free_180 | yes | OK |  | 3 | 4 | 702.56 | 85.10 | 18.06 | 18.61 | balanced_factory+fb | 7 | plies=100 / sets=7 / table_len=6000.0 |
| 9968 | one_way | yes | OK |  | 3 | 3 | 872.77 | 74.88 | 18.36 | 18.89 | balanced_factory+slp | 7 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | bundle_one_way | yes | OK |  | 2 | 3 | 819.95 | 79.70 | 17.79 | 18.30 | min_markers | 6 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | free_180 | yes | OK |  | 3 | 3 | 801.93 | 81.49 | 18.21 | 18.67 | high_eff_ratio+slp | 8 | plies=100 / sets=6 / table_len=7000.0 |
| IN51 | one_way | yes | OK |  | 4 | 4 | 714.91 | 84.51 | 18.61 | 19.09 | measured_only | 5 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | bundle_one_way | yes | OK |  | 3 | 3 | 698.60 | 86.49 | 18.26 | 18.76 | min_markers | 4 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | free_180 | yes | OK |  | 3 | 3 | 689.95 | 87.57 | 18.04 | 18.53 | measured_only+slp | 8 | plies=100 / sets=6 / table_len=9000.0 |
| PPJ-QJM-002-100CT | one_way | yes | OK |  | 6 | 6 | 740.32 | 80.84 | 18.27 | 18.76 | measured_only+post+slp | 6 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | bundle_one_way | yes | OK |  | 4 | 4 | 715.39 | 83.65 | 18.11 | 18.59 | measured_only+post+slp | 6 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | free_180 | yes | OK |  | 3 | 3 | 697.50 | 85.80 | 17.95 | 18.43 | max_synergy_long+fb+slp | 5 | plies=100 / sets=8 / table_len=7000.0 |
| V3207-BLUE | one_way | yes | OK |  | 3 | 3 | 770.05 | 77.98 | 18.13 | 18.63 | min_markers+fb | 6 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | bundle_one_way | yes | OK |  | 3 | 4 | 748.22 | 80.25 | 18.32 | 18.81 | balanced_factory+fb+slp | 6 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | free_180 | yes | OK |  | 2 | 3 | 730.61 | 82.19 | 18.35 | 18.84 | min_markers+fb+slp | 9 | plies=100 / sets=8 / table_len=6500.0 |
| Z80252 | one_way | yes | OK |  | 3 | 4 | 689.09 | 87.33 | 18.09 | 18.57 | min_markers+slp | 5 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | bundle_one_way | yes | OK |  | 5 | 6 | 682.87 | 88.12 | 18.39 | 18.85 | measured_only+post+slp | 10 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | free_180 | yes | OK |  | 3 | 4 | 676.74 | 88.92 | 18.00 | 18.71 | measured_only+post+slp | 7 | plies=100 / sets=6 / table_len=4000.0 |
| dev3-105-pcs | one_way | yes | OK |  | 1 | 1 | 40.15 | 93.40 | 18.56 | 19.05 | max_synergy_long | 5 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | bundle_one_way | yes | OK |  | 1 | 1 | 40.16 | 93.36 | 18.76 | 19.25 | max_synergy_long | 6 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | free_180 | yes | OK |  | 2 | 2 | 41.01 | 91.43 | 16.97 | 17.43 | measured_only+slp | 8 | plies=100 / sets=16 / table_len=6500.0 |

### Order efficiency per case (eta %), `demo_fast_r31` (demo_fast)

| case | one_way | bundle_one_way | free_180 |
|---|---|---|---|
| 228 | 76.33 | 80.02 | 82.95 |
| 232161 | 81.54 | 82.95 | 83.77 |
| 282626 | 86.10 | 86.89 | 88.07 |
| 44720 | 84.49 | 82.77 | 85.02 |
| 54304 | 83.30 | 84.14 | 85.10 |
| 9968 | 74.88 | 79.70 | 81.49 |
| IN51 | 84.51 | 86.49 | 87.57 |
| PPJ-QJM-002-100CT | 80.84 | 83.65 | 85.80 |
| V3207-BLUE | 77.98 | 80.25 | 82.19 |
| Z80252 | 87.33 | 88.12 | 88.92 |
| dev3-105-pcs | 93.40 | 93.36 | 91.43 |

### eta_all per mode and overall, `demo_fast_r31` (demo_fast)

eta_all = sum of order areas / sum of (W x fabric), valid runs only (statement section 7).

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 0 | 0 | 0 | 0 | 81.59 | 82.79 | 74.88 | 9968/one_way | 7476.89 | 203.36 | 19.13 |
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 83.46 | 84.39 | 79.70 | 9968/bundle_one_way | 7307.46 | 201.34 | 18.76 |
| free_180 | 11 | 0 | 0 | 0 | 0 | 85.06 | 85.66 | 81.49 | 9968/free_180 | 7169.90 | 202.09 | 19.84 |
| ALL | 33 | 0 | 0 | 0 | 0 | 83.35 | 84.28 | 74.88 | 9968/one_way | 21954.25 | 606.79 | 19.84 |

### Total processing time, `demo_fast_r31` (demo_fast)

| scope | total proc s | total proc min | max per case s |
|---|---|---|---|
| one_way | 203.36 | 3.39 | 19.13 |
| bundle_one_way | 201.34 | 3.36 | 18.76 |
| free_180 | 202.09 | 3.37 | 19.84 |
| ALL | 606.79 | 10.11 | 19.84 |

### Top bottlenecks, `demo_fast_r31` (demo_fast)

Lowest-eta cases:

| case | mode | eta % | fabric m | markers | best strategy |
|---|---|---|---|---|---|
| 9968 | one_way | 74.88 | 872.77 | 3 | balanced_factory+slp |
| 228 | one_way | 76.33 | 785.62 | 5 | measured_only+post |
| V3207-BLUE | one_way | 77.98 | 770.05 | 3 | min_markers+fb |
| 9968 | bundle_one_way | 79.70 | 819.95 | 2 | min_markers |
| 228 | bundle_one_way | 80.02 | 749.37 | 4 | balanced_factory+fb |

Markers wasting the most fabric (waste m = fabric m x (1 - eta)):

| case | mode | marker | ratio | plies | length m | eta % | waste m |
|---|---|---|---|---|---|---|---|
| 9968 | bundle_one_way | 1 | L1-M1-S1-XL1 | 190 | 3.80 | 80.03 | 144.19 |
| 228 | one_way | 1 | L2-M2-S2-XL1 | 94 | 6.72 | 77.31 | 143.26 |
| 228 | free_180 | 1 | L1-M2-S2-XL1 | 120 | 5.29 | 83.41 | 105.22 |
| 232161 | one_way | 1 | L2-M2-S3-XL1 | 131 | 4.39 | 82.09 | 102.90 |
| V3207-BLUE | bundle_one_way | 1 | L1-M2-S1-XL2 | 120 | 4.20 | 79.68 | 102.32 |
| V3207-BLUE | free_180 | 1 | L1-M2-S1-XL2 | 140 | 4.07 | 82.16 | 101.67 |
| 232161 | bundle_one_way | 1 | L2-M2-S3-XL1 | 132 | 4.34 | 83.03 | 97.16 |
| 9968 | one_way | 1 | L1-M1-S1-XL1 | 90 | 4.02 | 75.59 | 88.37 |
| 282626 | one_way | 1 | L1-M2-S2-XL1 | 95 | 6.48 | 87.12 | 79.30 |
| V3207-BLUE | one_way | 1 | L2-M1-S1-XL2 | 80 | 4.34 | 77.73 | 77.30 |

Longest runs:

| case | mode | processing s | wall s | timeout | valid |
|---|---|---|---|---|---|
| 44720 | free_180 | 19.84 | 20.49 | False | True |
| 282626 | free_180 | 19.42 | 20.00 | False | True |
| 282626 | one_way | 19.13 | 19.73 | False | True |
| 44720 | one_way | 19.06 | 19.69 | False | True |
| 228 | free_180 | 18.84 | 19.41 | False | True |

## Gate 1: `demo_fast_r32_bw` (demo_fast)

11/11 runs valid (11 cases x 1 modes), 0 invalid, 0 timeouts. Strict + official checker, re-graded by the harness. git 8ba0b8d2, seed 0, started 2026-12-26 15:48:28, complete=True.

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

### Order efficiency per case (eta %), `demo_fast_r32_bw` (demo_fast)

| case | bundle_one_way |
|---|---|
| 228 | 80.06 |
| 232161 | 83.00 |
| 282626 | 86.00 |
| 44720 | 83.00 |
| 54304 | 84.12 |
| 9968 | 80.08 |
| IN51 | 85.62 |
| PPJ-QJM-002-100CT | 83.67 |
| V3207-BLUE | 81.08 |
| Z80252 | 88.35 |
| dev3-105-pcs | 93.36 |

### eta_all per mode and overall, `demo_fast_r32_bw` (demo_fast)

eta_all = sum of order areas / sum of (W x fabric), valid runs only (statement section 7).

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 83.47 | 84.39 | 80.06 | 228/bundle_one_way | 7305.79 | 202.00 | 18.87 |
| ALL | 11 | 0 | 0 | 0 | 0 | 83.47 | 84.39 | 80.06 | 228/bundle_one_way | 7305.79 | 202.00 | 18.87 |

### Total processing time, `demo_fast_r32_bw` (demo_fast)

| scope | total proc s | total proc min | max per case s |
|---|---|---|---|
| bundle_one_way | 202.00 | 3.37 | 18.87 |
| ALL | 202.00 | 3.37 | 18.87 |

### Top bottlenecks, `demo_fast_r32_bw` (demo_fast)

Lowest-eta cases:

| case | mode | eta % | fabric m | markers | best strategy |
|---|---|---|---|---|---|
| 228 | bundle_one_way | 80.06 | 749.01 | 3 | measured_only+post |
| 9968 | bundle_one_way | 80.08 | 816.01 | 2 | min_markers |
| V3207-BLUE | bundle_one_way | 81.08 | 740.64 | 3 | balanced_factory+fb |
| 44720 | bundle_one_way | 83.00 | 726.14 | 5 | measured_only+post |
| 232161 | bundle_one_way | 83.00 | 721.78 | 6 | measured_only+post+slp |

Markers wasting the most fabric (waste m = fabric m x (1 - eta)):

| case | mode | marker | ratio | plies | length m | eta % | waste m |
|---|---|---|---|---|---|---|---|
| 9968 | bundle_one_way | 1 | L1-M1-S1-XL1 | 190 | 3.80 | 80.03 | 144.19 |
| 232161 | bundle_one_way | 1 | L2-M2-S3-XL1 | 132 | 4.31 | 83.47 | 94.16 |
| V3207-BLUE | bundle_one_way | 1 | L1-M2-S1-XL2 | 120 | 4.12 | 81.12 | 93.37 |
| 228 | bundle_one_way | 1 | L2-M2-S2-XL1 | 70 | 6.46 | 80.35 | 88.91 |
| 44720 | bundle_one_way | 1 | L1-M1-S1-XL1 | 83 | 5.54 | 83.62 | 75.25 |
| PPJ-QJM-002-100CT | bundle_one_way | 1 | L2-M2-S2-XL1 | 76 | 5.19 | 83.19 | 66.29 |
| 54304 | bundle_one_way | 1 | L1-M3-S2-XL1 | 82 | 4.91 | 84.67 | 61.67 |
| 282626 | bundle_one_way | 1 | L1-M2-S2-XL1 | 62 | 6.56 | 86.11 | 56.45 |
| 228 | bundle_one_way | 2 | L1-M2-S2-XL1 | 50 | 5.51 | 80.10 | 54.79 |
| IN51 | bundle_one_way | 1 | L2-M1-S1-XL1 | 58 | 6.38 | 85.44 | 53.88 |

Longest runs:

| case | mode | processing s | wall s | timeout | valid |
|---|---|---|---|---|---|
| 228 | bundle_one_way | 18.87 | 19.43 | False | True |
| 44720 | bundle_one_way | 18.82 | 19.38 | False | True |
| Z80252 | bundle_one_way | 18.46 | 18.98 | False | True |
| dev3-105-pcs | bundle_one_way | 18.45 | 18.98 | False | True |
| PPJ-QJM-002-100CT | bundle_one_way | 18.44 | 18.96 | False | True |

## Gate 1: `demo_fast_r32_dual` (demo_fast)

33/33 runs valid (11 cases x 3 modes), 0 invalid, 0 timeouts. Strict + official checker, re-graded by the harness. git 5ebb8bdb, seed 0, started 2026-12-26 15:22:02, complete=True.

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

### Order efficiency per case (eta %), `demo_fast_r32_dual` (demo_fast)

| case | one_way | bundle_one_way | free_180 |
|---|---|---|---|
| 228 | 75.57 | 79.76 | 82.84 |
| 232161 | 81.36 | 83.02 | 83.67 |
| 282626 | 85.79 | 86.46 | 87.96 |
| 44720 | 85.01 | 82.62 | 85.91 |
| 54304 | 83.25 | 83.68 | 85.22 |
| 9968 | 74.47 | 79.71 | 81.32 |
| IN51 | 84.50 | 86.02 | 87.56 |
| PPJ-QJM-002-100CT | 80.51 | 83.55 | 85.27 |
| V3207-BLUE | 77.50 | 79.69 | 80.21 |
| Z80252 | 87.07 | 87.76 | 88.70 |
| dev3-105-pcs | 93.40 | 93.36 | 93.39 |

### eta_all per mode and overall, `demo_fast_r32_dual` (demo_fast)

eta_all = sum of order areas / sum of (W x fabric), valid runs only (statement section 7).

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 0 | 0 | 0 | 0 | 81.35 | 82.58 | 74.47 | 9968/one_way | 7499.81 | 200.19 | 18.57 |
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 83.19 | 84.15 | 79.69 | V3207-BLUE/bundle_one_way | 7330.70 | 201.83 | 18.74 |
| free_180 | 11 | 0 | 0 | 0 | 0 | 84.83 | 85.64 | 80.21 | V3207-BLUE/free_180 | 7189.16 | 205.38 | 19.30 |
| ALL | 33 | 0 | 0 | 0 | 0 | 83.10 | 84.12 | 74.47 | 9968/one_way | 22019.67 | 607.40 | 19.30 |

### Total processing time, `demo_fast_r32_dual` (demo_fast)

| scope | total proc s | total proc min | max per case s |
|---|---|---|---|
| one_way | 200.19 | 3.34 | 18.57 |
| bundle_one_way | 201.83 | 3.36 | 18.74 |
| free_180 | 205.38 | 3.42 | 19.30 |
| ALL | 607.40 | 10.12 | 19.30 |

### Top bottlenecks, `demo_fast_r32_dual` (demo_fast)

Lowest-eta cases:

| case | mode | eta % | fabric m | markers | best strategy |
|---|---|---|---|---|---|
| 9968 | one_way | 74.47 | 877.57 | 3 | balanced_factory+slp |
| 228 | one_way | 75.57 | 793.52 | 5 | measured_only+post+slp |
| V3207-BLUE | one_way | 77.50 | 774.80 | 4 | measured_only+dual+slp |
| V3207-BLUE | bundle_one_way | 79.69 | 753.52 | 4 | measured_only+post+slp |
| 9968 | bundle_one_way | 79.71 | 819.87 | 2 | min_markers+slp |

Markers wasting the most fabric (waste m = fabric m x (1 - eta)):

| case | mode | marker | ratio | plies | length m | eta % | waste m |
|---|---|---|---|---|---|---|---|
| 9968 | bundle_one_way | 1 | L1-M1-S1-XL1 | 190 | 3.81 | 79.81 | 146.19 |
| 228 | one_way | 1 | L2-M2-S2-XL1 | 70 | 6.75 | 76.93 | 109.03 |
| 228 | free_180 | 1 | L1-M2-S2-XL1 | 120 | 5.28 | 83.47 | 104.81 |
| V3207-BLUE | free_180 | 1 | L1-M2-S1-XL2 | 120 | 4.21 | 79.45 | 103.80 |
| 232161 | one_way | 1 | L2-M2-S3-XL1 | 126 | 4.38 | 82.20 | 98.29 |
| 9968 | one_way | 1 | L1-M1-S1-XL1 | 90 | 4.09 | 74.37 | 94.36 |
| V3207-BLUE | bundle_one_way | 1 | L3-M2-S1-XL2 | 84 | 5.56 | 80.56 | 90.77 |
| 54304 | free_180 | 1 | L1-M2-S2-XL1 | 145 | 4.18 | 85.43 | 88.19 |
| 228 | bundle_one_way | 1 | L2-M2-S2-XL1 | 66 | 6.44 | 80.63 | 82.34 |
| 44720 | bundle_one_way | 1 | L1-M1-S1-XL1 | 83 | 5.58 | 83.01 | 78.64 |

Longest runs:

| case | mode | processing s | wall s | timeout | valid |
|---|---|---|---|---|---|
| 9968 | free_180 | 19.30 | 19.79 | False | True |
| 282626 | free_180 | 19.23 | 19.78 | False | True |
| dev3-105-pcs | free_180 | 19.09 | 19.55 | False | True |
| 228 | free_180 | 18.84 | 19.28 | False | True |
| dev3-105-pcs | bundle_one_way | 18.74 | 19.20 | False | True |

## Gate 1: `demo_fast_r32_k6` (demo_fast)

33/33 runs valid (11 cases x 3 modes), 0 invalid, 0 timeouts. Strict + official checker, re-graded by the harness. git 8ba0b8d2, seed 0, started 2026-12-26 15:52:13, complete=True.

| case | mode | valid | status | violations | markers | spreads | fabric m | eta % | proc s | wall s | best strategy | plans | proposed limits (plies / sets / len) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | yes | OK |  | 5 | 5 | 799.34 | 75.02 | 18.68 | 19.21 | measured_only+post | 8 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | bundle_one_way | yes | OK |  | 3 | 3 | 734.50 | 81.64 | 17.80 | 18.36 | min_markers | 5 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | free_180 | yes | OK |  | 4 | 4 | 720.59 | 83.21 | 18.21 | 18.78 | measured_only | 6 | plies=100 / sets=7 / table_len=8000.0 |
| 232161 | one_way | yes | OK |  | 6 | 7 | 738.28 | 81.14 | 18.43 | 19.00 | measured_only+post+slp | 9 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | bundle_one_way | yes | OK |  | 4 | 5 | 717.98 | 83.43 | 18.15 | 18.76 | high_eff_ratio+fb+slp | 7 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | free_180 | yes | OK |  | 5 | 6 | 711.56 | 84.19 | 18.11 | 18.68 | measured_only+post | 6 | plies=100 / sets=8 / table_len=5500.0 |
| 282626 | one_way | yes | OK |  | 3 | 3 | 704.95 | 85.30 | 18.43 | 19.04 | min_markers+slp | 7 | plies=100 / sets=7 / table_len=9500.0 |
| 282626 | bundle_one_way | yes | OK |  | 6 | 6 | 694.08 | 86.64 | 19.05 | 19.67 | measured_only+post+slp | 9 | plies=100 / sets=7 / table_len=9000.0 |
| 282626 | free_180 | yes | OK |  | 4 | 4 | 687.40 | 87.48 | 17.94 | 18.64 | measured_only+post | 8 | plies=100 / sets=7 / table_len=9000.0 |
| 44720 | one_way | yes | OK |  | 5 | 5 | 708.07 | 85.11 | 18.34 | 18.93 | measured_only+post | 8 | plies=100 / sets=7 / table_len=11500.0 |
| 44720 | bundle_one_way | yes | OK |  | 4 | 4 | 727.30 | 82.86 | 18.26 | 18.80 | high_eff_ratio+fb | 8 | plies=100 / sets=7 / table_len=11000.0 |
| 44720 | free_180 | yes | OK |  | 3 | 3 | 698.58 | 86.27 | 19.55 | 20.11 | measured_only+post | 6 | plies=100 / sets=7 / table_len=11000.0 |
| 54304 | one_way | yes | OK |  | 6 | 7 | 717.60 | 83.31 | 19.25 | 19.82 | measured_only+post+slp | 7 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | bundle_one_way | yes | OK |  | 6 | 6 | 716.03 | 83.50 | 17.87 | 18.43 | measured_only+post | 5 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | free_180 | yes | OK |  | 6 | 7 | 703.59 | 84.97 | 17.99 | 18.54 | measured_only+post | 7 | plies=100 / sets=7 / table_len=6000.0 |
| 9968 | one_way | yes | OK |  | 3 | 3 | 879.12 | 74.33 | 17.90 | 18.43 | balanced_factory | 6 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | bundle_one_way | yes | OK |  | 2 | 3 | 821.42 | 79.56 | 18.05 | 18.62 | min_markers+fb+slp | 8 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | free_180 | yes | OK |  | 3 | 4 | 805.09 | 81.17 | 17.99 | 18.54 | min_markers+fb | 9 | plies=100 / sets=6 / table_len=7000.0 |
| IN51 | one_way | yes | OK |  | 4 | 4 | 719.62 | 83.96 | 18.45 | 19.02 | measured_only+slp | 8 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | bundle_one_way | yes | OK |  | 3 | 3 | 701.25 | 86.16 | 19.46 | 20.01 | balanced_factory | 5 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | free_180 | yes | OK |  | 3 | 3 | 688.58 | 87.75 | 18.21 | 18.78 | measured_only+post | 7 | plies=100 / sets=6 / table_len=9000.0 |
| PPJ-QJM-002-100CT | one_way | yes | OK |  | 3 | 4 | 743.70 | 80.47 | 18.10 | 18.65 | min_markers+slp | 5 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | bundle_one_way | yes | OK |  | 4 | 5 | 715.26 | 83.67 | 18.88 | 19.40 | min_markers+fb+slp | 8 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | free_180 | yes | OK |  | 4 | 4 | 706.01 | 84.77 | 18.14 | 18.67 | min_markers+fb+slp | 6 | plies=100 / sets=8 / table_len=7000.0 |
| V3207-BLUE | one_way | yes | OK |  | 3 | 4 | 769.83 | 78.00 | 18.39 | 18.92 | balanced_factory+fb+slp | 9 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | bundle_one_way | yes | OK |  | 2 | 3 | 738.33 | 81.33 | 18.13 | 18.64 | measured_only+slp | 6 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | free_180 | yes | OK |  | 2 | 3 | 727.82 | 82.50 | 18.60 | 19.13 | measured_only | 5 | plies=100 / sets=8 / table_len=6500.0 |
| Z80252 | one_way | yes | OK |  | 3 | 4 | 690.09 | 87.20 | 18.14 | 18.68 | balanced_factory+fb+slp | 6 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | bundle_one_way | yes | OK |  | 4 | 5 | 678.16 | 88.73 | 18.18 | 18.71 | min_markers+fb | 6 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | free_180 | yes | OK |  | 3 | 4 | 678.87 | 88.64 | 18.91 | 19.44 | balanced_factory+fb | 7 | plies=100 / sets=6 / table_len=4000.0 |
| dev3-105-pcs | one_way | yes | OK |  | 3 | 3 | 45.44 | 82.53 | 16.96 | 17.49 | measured_only+slp | 9 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | bundle_one_way | yes | OK |  | 3 | 3 | 45.45 | 82.50 | 16.79 | 17.35 | measured_only+slp | 9 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | free_180 | yes | OK |  | 3 | 3 | 45.42 | 82.55 | 17.22 | 17.77 | measured_only+slp | 9 | plies=100 / sets=16 / table_len=6500.0 |

### Order efficiency per case (eta %), `demo_fast_r32_k6` (demo_fast)

| case | one_way | bundle_one_way | free_180 |
|---|---|---|---|
| 228 | 75.02 | 81.64 | 83.21 |
| 232161 | 81.14 | 83.43 | 84.19 |
| 282626 | 85.30 | 86.64 | 87.48 |
| 44720 | 85.11 | 82.86 | 86.27 |
| 54304 | 83.31 | 83.50 | 84.97 |
| 9968 | 74.33 | 79.56 | 81.17 |
| IN51 | 83.96 | 86.16 | 87.75 |
| PPJ-QJM-002-100CT | 80.47 | 83.67 | 84.77 |
| V3207-BLUE | 78.00 | 81.33 | 82.50 |
| Z80252 | 87.20 | 88.73 | 88.64 |
| dev3-105-pcs | 82.53 | 82.50 | 82.55 |

### eta_all per mode and overall, `demo_fast_r32_k6` (demo_fast)

eta_all = sum of order areas / sum of (W x fabric), valid runs only (statement section 7).

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 0 | 0 | 0 | 0 | 81.17 | 81.49 | 74.33 | 9968/one_way | 7516.03 | 201.07 | 19.25 |
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 83.66 | 83.64 | 79.56 | 9968/bundle_one_way | 7289.78 | 200.60 | 19.46 |
| free_180 | 11 | 0 | 0 | 0 | 0 | 85.02 | 84.86 | 81.17 | 9968/free_180 | 7173.52 | 200.86 | 19.55 |
| ALL | 33 | 0 | 0 | 0 | 0 | 83.25 | 83.33 | 74.33 | 9968/one_way | 21979.33 | 602.54 | 19.55 |

### Total processing time, `demo_fast_r32_k6` (demo_fast)

| scope | total proc s | total proc min | max per case s |
|---|---|---|---|
| one_way | 201.07 | 3.35 | 19.25 |
| bundle_one_way | 200.60 | 3.34 | 19.46 |
| free_180 | 200.86 | 3.35 | 19.55 |
| ALL | 602.54 | 10.04 | 19.55 |

### Top bottlenecks, `demo_fast_r32_k6` (demo_fast)

Lowest-eta cases:

| case | mode | eta % | fabric m | markers | best strategy |
|---|---|---|---|---|---|
| 9968 | one_way | 74.33 | 879.12 | 3 | balanced_factory |
| 228 | one_way | 75.02 | 799.34 | 5 | measured_only+post |
| V3207-BLUE | one_way | 78.00 | 769.83 | 3 | balanced_factory+fb+slp |
| 9968 | bundle_one_way | 79.56 | 821.42 | 2 | min_markers+fb+slp |
| PPJ-QJM-002-100CT | one_way | 80.47 | 743.70 | 3 | min_markers+slp |

Markers wasting the most fabric (waste m = fabric m x (1 - eta)):

| case | mode | marker | ratio | plies | length m | eta % | waste m |
|---|---|---|---|---|---|---|---|
| 9968 | bundle_one_way | 1 | L1-M1-S1-XL1 | 190 | 3.81 | 79.82 | 146.12 |
| 232161 | one_way | 1 | L1-M2-S2-XL1 | 192 | 3.34 | 81.15 | 120.96 |
| V3207-BLUE | one_way | 1 | L2-M1-S1-XL2 | 120 | 4.34 | 77.77 | 115.71 |
| 9968 | free_180 | 1 | L2-M1-S1-XL1 | 120 | 4.72 | 81.09 | 107.05 |
| PPJ-QJM-002-100CT | one_way | 1 | L1-M2-S1-XL1 | 144 | 3.83 | 80.99 | 104.85 |
| 54304 | one_way | 1 | L1-M2-S2-XL1 | 141 | 4.26 | 83.79 | 97.29 |
| 9968 | one_way | 1 | L1-M1-S1-XL1 | 90 | 4.10 | 74.16 | 95.36 |
| 232161 | bundle_one_way | 1 | L1-M2-S2-XL1 | 178 | 3.23 | 83.86 | 92.90 |
| 228 | one_way | 1 | L1-M1-S2-XL1 | 78 | 4.86 | 76.23 | 90.03 |
| PPJ-QJM-002-100CT | bundle_one_way | 1 | L1-M2-S2-XL1 | 120 | 4.39 | 83.95 | 84.48 |

Longest runs:

| case | mode | processing s | wall s | timeout | valid |
|---|---|---|---|---|---|
| 44720 | free_180 | 19.55 | 20.11 | False | True |
| IN51 | bundle_one_way | 19.46 | 20.01 | False | True |
| 54304 | one_way | 19.25 | 19.82 | False | True |
| 282626 | bundle_one_way | 19.05 | 19.67 | False | True |
| Z80252 | free_180 | 18.91 | 19.44 | False | True |

## Gate 1: `demo_fast_r32_proj` (demo_fast)

33/33 runs valid (11 cases x 3 modes), 0 invalid, 0 timeouts. Strict + official checker, re-graded by the harness. git 5ebb8bdb, seed 0, started 2026-12-26 15:32:59, complete=True.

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

### Order efficiency per case (eta %), `demo_fast_r32_proj` (demo_fast)

| case | one_way | bundle_one_way | free_180 |
|---|---|---|---|
| 228 | 75.46 | 79.76 | 82.43 |
| 232161 | 81.81 | 82.44 | 82.90 |
| 282626 | 84.53 | 86.48 | 87.85 |
| 44720 | 84.35 | 82.60 | 86.09 |
| 54304 | 83.34 | 84.56 | 85.38 |
| 9968 | 74.12 | 79.71 | 81.95 |
| IN51 | 84.11 | 86.09 | 87.61 |
| PPJ-QJM-002-100CT | 80.83 | 83.72 | 85.10 |
| V3207-BLUE | 78.34 | 79.64 | 81.81 |
| Z80252 | 86.91 | 88.66 | 88.60 |
| dev3-105-pcs | 93.40 | 93.36 | 91.43 |

### eta_all per mode and overall, `demo_fast_r32_proj` (demo_fast)

eta_all = sum of order areas / sum of (W x fabric), valid runs only (statement section 7).

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 0 | 0 | 0 | 0 | 81.24 | 82.47 | 74.12 | 9968/one_way | 7509.59 | 200.75 | 18.66 |
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 83.32 | 84.27 | 79.64 | V3207-BLUE/bundle_one_way | 7319.77 | 203.23 | 19.45 |
| free_180 | 11 | 0 | 0 | 0 | 0 | 84.94 | 85.56 | 81.81 | V3207-BLUE/free_180 | 7179.45 | 201.37 | 19.14 |
| ALL | 33 | 0 | 0 | 0 | 0 | 83.14 | 84.10 | 74.12 | 9968/one_way | 22008.81 | 605.35 | 19.45 |

### Total processing time, `demo_fast_r32_proj` (demo_fast)

| scope | total proc s | total proc min | max per case s |
|---|---|---|---|
| one_way | 200.75 | 3.35 | 18.66 |
| bundle_one_way | 203.23 | 3.39 | 19.45 |
| free_180 | 201.37 | 3.36 | 19.14 |
| ALL | 605.35 | 10.09 | 19.45 |

### Top bottlenecks, `demo_fast_r32_proj` (demo_fast)

Lowest-eta cases:

| case | mode | eta % | fabric m | markers | best strategy |
|---|---|---|---|---|---|
| 9968 | one_way | 74.12 | 881.68 | 2 | min_markers+slp |
| 228 | one_way | 75.46 | 794.68 | 3 | min_markers+slp |
| V3207-BLUE | one_way | 78.34 | 766.54 | 3 | min_markers+fb+slp |
| V3207-BLUE | bundle_one_way | 79.64 | 753.97 | 3 | min_markers |
| 9968 | bundle_one_way | 79.71 | 819.84 | 2 | min_markers |

Markers wasting the most fabric (waste m = fabric m x (1 - eta)):

| case | mode | marker | ratio | plies | length m | eta % | waste m |
|---|---|---|---|---|---|---|---|
| 9968 | bundle_one_way | 1 | L1-M1-S1-XL1 | 190 | 3.81 | 79.87 | 145.63 |
| 9968 | one_way | 1 | L1-M1-S1-XL1 | 140 | 4.07 | 74.70 | 144.23 |
| PPJ-QJM-002-100CT | one_way | 1 | L1-M3-S2-XL2 | 96 | 6.10 | 81.28 | 109.59 |
| 9968 | free_180 | 1 | L2-M1-S1-XL1 | 120 | 4.68 | 81.74 | 102.56 |
| 232161 | bundle_one_way | 1 | L2-M2-S3-XL1 | 132 | 4.37 | 82.39 | 101.61 |
| 232161 | one_way | 1 | L2-M2-S3-XL1 | 131 | 4.38 | 82.28 | 101.59 |
| V3207-BLUE | free_180 | 1 | L1-M2-S1-XL2 | 140 | 4.07 | 82.19 | 101.43 |
| V3207-BLUE | one_way | 1 | M3-S2-XL3 | 80 | 5.64 | 78.33 | 97.75 |
| 228 | one_way | 1 | L1-M2-S2-XL1 | 65 | 5.88 | 75.02 | 95.47 |
| 228 | one_way | 2 | L2-M2-S2-XL1 | 55 | 6.82 | 76.16 | 89.41 |

Longest runs:

| case | mode | processing s | wall s | timeout | valid |
|---|---|---|---|---|---|
| IN51 | bundle_one_way | 19.45 | 20.00 | False | True |
| 44720 | free_180 | 19.14 | 19.68 | False | True |
| dev3-105-pcs | bundle_one_way | 19.09 | 19.62 | False | True |
| 44720 | bundle_one_way | 18.77 | 19.30 | False | True |
| 232161 | free_180 | 18.71 | 19.26 | False | True |

## Gate 1: `demo_fast_v2` (demo_fast)

33/33 runs valid (11 cases x 3 modes), 0 invalid, 0 timeouts. Strict + official checker, re-graded by the harness. git 5c968d3c, seed 0, started 2026-12-26 13:13:57, complete=True.

| case | mode | valid | status | violations | markers | spreads | fabric m | eta % | proc s | wall s | best strategy | plans | proposed limits (plies / sets / len) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 228 | one_way | yes | OK |  | 4 | 4 | 797.14 | 75.22 | 17.23 | 17.77 | high_eff_ratio+fb+slp | 9 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | bundle_one_way | yes | OK |  | 4 | 4 | 774.79 | 77.39 | 18.26 | 18.82 | measured_only+slp | 6 | plies=100 / sets=7 / table_len=8500.0 |
| 228 | free_180 | yes | OK |  | 4 | 4 | 754.04 | 79.52 | 17.67 | 18.30 | measured_only+post+slp | 7 | plies=100 / sets=7 / table_len=8000.0 |
| 232161 | one_way | yes | OK |  | 4 | 4 | 755.00 | 79.34 | 18.57 | 19.14 | high_eff_ratio+fb+slp | 9 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | bundle_one_way | yes | OK |  | 5 | 6 | 750.21 | 79.85 | 17.92 | 18.44 | measured_only+post+slp | 10 | plies=100 / sets=8 / table_len=5500.0 |
| 232161 | free_180 | yes | OK |  | 6 | 6 | 739.62 | 80.99 | 17.77 | 18.29 | measured_only+post+slp | 10 | plies=100 / sets=8 / table_len=5500.0 |
| 282626 | one_way | yes | OK |  | 4 | 4 | 725.52 | 82.88 | 18.65 | 19.21 | measured_only+post+slp | 11 | plies=100 / sets=7 / table_len=9500.0 |
| 282626 | bundle_one_way | yes | OK |  | 5 | 5 | 714.69 | 84.14 | 18.17 | 18.69 | measured_only+post+slp | 12 | plies=100 / sets=7 / table_len=9000.0 |
| 282626 | free_180 | yes | OK |  | 3 | 3 | 709.01 | 84.81 | 18.05 | 18.58 | measured_only+post+slp | 11 | plies=100 / sets=7 / table_len=9000.0 |
| 44720 | one_way | yes | OK |  | 6 | 6 | 717.14 | 84.04 | 17.84 | 18.38 | measured_only+post+slp | 10 | plies=100 / sets=7 / table_len=11500.0 |
| 44720 | bundle_one_way | yes | OK |  | 5 | 5 | 710.07 | 84.87 | 17.75 | 18.31 | measured_only+post+slp | 12 | plies=100 / sets=7 / table_len=11000.0 |
| 44720 | free_180 | yes | OK |  | 4 | 4 | 708.09 | 85.11 | 17.60 | 18.14 | measured_only+post+slp | 10 | plies=100 / sets=7 / table_len=11000.0 |
| 54304 | one_way | yes | OK |  | 3 | 4 | 736.28 | 81.20 | 16.81 | 17.40 | measured_only+post+slp | 10 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | bundle_one_way | yes | OK |  | 5 | 6 | 734.09 | 81.44 | 18.09 | 18.66 | measured_only+post+slp | 8 | plies=100 / sets=7 / table_len=6000.0 |
| 54304 | free_180 | yes | OK |  | 5 | 6 | 727.46 | 82.18 | 17.53 | 18.09 | measured_only+post+slp | 10 | plies=100 / sets=7 / table_len=6000.0 |
| 9968 | one_way | yes | OK |  | 3 | 4 | 897.11 | 72.84 | 18.06 | 18.58 | high_eff_ratio+fb+slp | 9 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | bundle_one_way | yes | OK |  | 2 | 3 | 834.81 | 78.28 | 17.45 | 17.98 | min_markers+slp | 7 | plies=100 / sets=6 / table_len=7500.0 |
| 9968 | free_180 | yes | OK |  | 3 | 3 | 818.66 | 79.82 | 18.33 | 18.87 | high_eff_ratio+slp | 8 | plies=100 / sets=6 / table_len=7000.0 |
| IN51 | one_way | yes | OK |  | 4 | 4 | 732.84 | 82.45 | 18.61 | 19.14 | high_eff_ratio+fb+slp | 9 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | bundle_one_way | yes | OK |  | 3 | 3 | 707.86 | 85.36 | 18.04 | 18.57 | measured_only+slp | 7 | plies=100 / sets=6 / table_len=9500.0 |
| IN51 | free_180 | yes | OK |  | 2 | 2 | 710.83 | 85.00 | 18.31 | 18.85 | min_markers+fb+slp | 10 | plies=100 / sets=6 / table_len=9000.0 |
| PPJ-QJM-002-100CT | one_way | yes | OK |  | 5 | 5 | 760.62 | 78.68 | 18.36 | 18.90 | high_eff_ratio+fb+slp | 8 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | bundle_one_way | yes | OK |  | 6 | 6 | 719.01 | 83.23 | 17.52 | 18.03 | measured_only+post+slp | 10 | plies=100 / sets=8 / table_len=7000.0 |
| PPJ-QJM-002-100CT | free_180 | yes | OK |  | 6 | 6 | 729.60 | 82.02 | 17.67 | 18.20 | measured_only+post+slp | 8 | plies=100 / sets=8 / table_len=7000.0 |
| V3207-BLUE | one_way | yes | OK |  | 5 | 5 | 786.65 | 76.33 | 17.85 | 18.37 | measured_only+post+slp | 12 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | bundle_one_way | yes | OK |  | 4 | 4 | 778.84 | 77.10 | 17.40 | 17.93 | measured_only+post+slp | 8 | plies=100 / sets=8 / table_len=6500.0 |
| V3207-BLUE | free_180 | yes | OK |  | 3 | 4 | 751.23 | 79.93 | 17.62 | 18.20 | balanced_factory+fb+slp | 10 | plies=100 / sets=8 / table_len=6500.0 |
| Z80252 | one_way | yes | OK |  | 4 | 5 | 705.20 | 85.33 | 18.48 | 19.02 | measured_only+post+slp | 10 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | bundle_one_way | yes | OK |  | 4 | 5 | 691.71 | 87.00 | 18.28 | 18.82 | measured_only+post+slp | 7 | plies=100 / sets=6 / table_len=4500.0 |
| Z80252 | free_180 | yes | OK |  | 4 | 6 | 689.09 | 87.33 | 18.55 | 19.11 | measured_only+post+slp | 10 | plies=100 / sets=6 / table_len=4000.0 |
| dev3-105-pcs | one_way | yes | OK |  | 1 | 1 | 40.15 | 93.40 | 16.10 | 16.64 | max_synergy_long+slp | 6 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | bundle_one_way | yes | OK |  | 1 | 1 | 40.15 | 93.38 | 17.34 | 17.86 | max_synergy_long | 6 | plies=100 / sets=16 / table_len=6500.0 |
| dev3-105-pcs | free_180 | yes | OK |  | 2 | 2 | 41.03 | 91.40 | 14.29 | 14.81 | measured_only+slp | 8 | plies=100 / sets=16 / table_len=6500.0 |

### Order efficiency per case (eta %), `demo_fast_v2` (demo_fast)

| case | one_way | bundle_one_way | free_180 |
|---|---|---|---|
| 228 | 75.22 | 77.39 | 79.52 |
| 232161 | 79.34 | 79.85 | 80.99 |
| 282626 | 82.88 | 84.14 | 84.81 |
| 44720 | 84.04 | 84.87 | 85.11 |
| 54304 | 81.20 | 81.44 | 82.18 |
| 9968 | 72.84 | 78.28 | 79.82 |
| IN51 | 82.45 | 85.36 | 85.00 |
| PPJ-QJM-002-100CT | 78.68 | 83.23 | 82.02 |
| V3207-BLUE | 76.33 | 77.10 | 79.93 |
| Z80252 | 85.33 | 87.00 | 87.33 |
| dev3-105-pcs | 93.40 | 93.38 | 91.40 |

### eta_all per mode and overall, `demo_fast_v2` (demo_fast)

eta_all = sum of order areas / sum of (W x fabric), valid runs only (statement section 7).

| scope | cases | invalid | timeouts | infeasible | unknown | eta_all % | mean eta % | min eta % | min at | fabric m | total proc s | max proc s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| one_way | 11 | 0 | 0 | 0 | 0 | 79.71 | 81.07 | 72.84 | 9968/one_way | 7653.63 | 196.56 | 18.65 |
| bundle_one_way | 11 | 0 | 0 | 0 | 0 | 81.79 | 82.91 | 77.10 | V3207-BLUE/bundle_one_way | 7456.22 | 196.22 | 18.28 |
| free_180 | 11 | 0 | 0 | 0 | 0 | 82.64 | 83.47 | 79.52 | 228/free_180 | 7378.66 | 193.39 | 18.55 |
| ALL | 33 | 0 | 0 | 0 | 0 | 81.36 | 82.48 | 72.84 | 9968/one_way | 22488.51 | 586.17 | 18.65 |

### Total processing time, `demo_fast_v2` (demo_fast)

| scope | total proc s | total proc min | max per case s |
|---|---|---|---|
| one_way | 196.56 | 3.28 | 18.65 |
| bundle_one_way | 196.22 | 3.27 | 18.28 |
| free_180 | 193.39 | 3.22 | 18.55 |
| ALL | 586.17 | 9.77 | 18.65 |

### Top bottlenecks, `demo_fast_v2` (demo_fast)

Lowest-eta cases:

| case | mode | eta % | fabric m | markers | best strategy |
|---|---|---|---|---|---|
| 9968 | one_way | 72.84 | 897.11 | 3 | high_eff_ratio+fb+slp |
| 228 | one_way | 75.22 | 797.14 | 4 | high_eff_ratio+fb+slp |
| V3207-BLUE | one_way | 76.33 | 786.65 | 5 | measured_only+post+slp |
| V3207-BLUE | bundle_one_way | 77.10 | 778.84 | 4 | measured_only+post+slp |
| 228 | bundle_one_way | 77.39 | 774.79 | 4 | measured_only+slp |

Markers wasting the most fabric (waste m = fabric m x (1 - eta)):

| case | mode | marker | ratio | plies | length m | eta % | waste m |
|---|---|---|---|---|---|---|---|
| 228 | one_way | 1 | L2-M2-S2-XL1 | 95 | 6.88 | 75.53 | 159.81 |
| 9968 | bundle_one_way | 1 | L1-M1-S1-XL1 | 190 | 3.86 | 78.76 | 155.88 |
| 9968 | one_way | 1 | L1-M1-S1-XL1 | 140 | 4.13 | 73.69 | 152.06 |
| V3207-BLUE | one_way | 1 | M3-S2-XL3 | 93 | 5.75 | 76.84 | 123.81 |
| 232161 | bundle_one_way | 1 | L2-M2-S3-XL1 | 132 | 4.51 | 79.86 | 119.88 |
| 228 | bundle_one_way | 1 | L2-M2-S2-XL1 | 80 | 6.64 | 78.20 | 115.85 |
| V3207-BLUE | bundle_one_way | 1 | L3-M2-S1-XL2 | 84 | 5.74 | 77.96 | 106.33 |
| PPJ-QJM-002-100CT | one_way | 1 | L1-M3-S2-XL2 | 84 | 6.21 | 79.78 | 105.55 |
| V3207-BLUE | free_180 | 1 | L1-M2-S1-XL2 | 120 | 4.13 | 80.95 | 94.40 |
| IN51 | free_180 | 1 | L1-M2-S2-XL1 | 85 | 7.41 | 85.07 | 93.99 |

Longest runs:

| case | mode | processing s | wall s | timeout | valid |
|---|---|---|---|---|---|
| 282626 | one_way | 18.65 | 19.21 | False | True |
| IN51 | one_way | 18.61 | 19.14 | False | True |
| 232161 | one_way | 18.57 | 19.14 | False | True |
| Z80252 | free_180 | 18.55 | 19.11 | False | True |
| Z80252 | one_way | 18.48 | 19.02 | False | True |

## Provenance

| file | tag | profile | preset | runs | invalid | git | complete |
|---|---|---|---|---|---|---|---|
| bench_deep_r32.json | deep_r32 | deep | base | 33 | 0 | 8ba0b8d2 | True |
| bench_demo_fast.json | demo_fast | demo_fast | base | 33 | 0 | 54755a01 | True |
| bench_demo_fast__stress.json | demo_fast | demo_fast | stress | 33 | 0 | d1193a07 | True |
| bench_demo_fast_r3.json | demo_fast_r3 | demo_fast | base | 33 | 0 | fc1ab7ff | True |
| bench_demo_fast_r31.json | demo_fast_r31 | demo_fast | base | 33 | 0 | da390e2d | True |
| bench_demo_fast_r32_bw.json | demo_fast_r32_bw | demo_fast | base | 11 | 0 | 8ba0b8d2 | True |
| bench_demo_fast_r32_dual.json | demo_fast_r32_dual | demo_fast | base | 33 | 0 | 5ebb8bdb | True |
| bench_demo_fast_r32_k6.json | demo_fast_r32_k6 | demo_fast | base | 33 | 0 | 8ba0b8d2 | True |
| bench_demo_fast_r32_proj.json | demo_fast_r32_proj | demo_fast | base | 33 | 0 | 5ebb8bdb | True |
| bench_demo_fast_v2.json | demo_fast_v2 | demo_fast | base | 33 | 0 | 5c968d3c | True |

<!-- BENCH:GENERATED:END -->
