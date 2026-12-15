# T1 Compression Benchmark Summary (V0–V3)

Cases: 30 (subgroup excess ≤ 1%: 19 cases) | Budget: 35 s wall, 3 CPU, seed 42 | Bootstrap: 10,000 resamples, seed 0.

## 1. Kết quả từng biến thể (V0–V3)

| Biến thể | Số ca | TB `saved_mm` | Trung vị `saved_mm` | Tổng `fits` | `fits` (excess ≤ 1%) | Hợp lệ | Bị kill/timeout |
|---|---:|---:|---:|---:|---:|---:|---:|
| V0 | 30 | +8.90 mm | +0.00 mm | 2/30 | 2/19 | 20/30 (66.7%) | 0 |
| V1 | 30 | +5.31 mm | +0.00 mm | 2/30 | 2/19 | 18/30 (60.0%) | 0 |
| V2 | 30 | +36.60 mm | +5.26 mm | 3/30 | 3/19 | 22/30 (73.3%) | 0 |
| V3 | 30 | +24.33 mm | +5.11 mm | 3/30 | 3/19 | 30/30 (100.0%) | 0 |

## 2. Chênh `saved_mm` ghép cặp so với V0 (Vx − V0)

| So sánh | Số ca | TB Δ (mm) | Trung vị Δ (mm) | CI 95% bootstrap (10.000, seed 0) | W / T / L |
|---|---:|---:|---:|---|---:|
| V1 − V0 | 30 | -3.59 | +0.00 | [-7.57, -0.46] | 7 / 18 / 5 |
| V2 − V0 | 30 | +27.70 | +0.00 | [+9.39, +55.08] | 13 / 15 / 2 |
| V3 − V0 | 30 | +15.43 | +0.31 | [+2.11, +33.70] | 21 / 0 / 9 |

## 3. Chẩn đoán riêng V0 (`saved_mm ≤ 0` hoặc bị kill/timeout)

- Tổng số ca V0: 30 | `saved_mm ≤ 0`: **17** | Bị kill/timeout: **0** | Hợp (≤ 0 hoặc bị kill): **17**.
- Log V0 trên toàn bộ 30 ca: **30/30** ca có `init_loss > 0` ngay tại `start_len` (trước khi thu hẹp bước đầu); **10/30** ca không bao giờ gỡ hết `loss = 0` trong 31 s.
- Phân loại lý do từ `log.txt`: {'no_feasible_shrink': 17}

| Ca | `start_len` | `end_len` | `saved_mm` | `valid` | `killed` | `init_loss` | `first_S0` | Lý do (log) |
|---|---:|---:|---:|---|---|---|---|---|
| lt_bien_nhieu_dinh_075 | 6049.90 | 6049.90 | -0.00 | True | False | 121 K | 00:00:11 | no_feasible_shrink(expl_infeas=1) |
| lt_nhieu_loai_002 | 6090.28 | 6090.28 | -0.00 | True | False | 84.7 K | NEVER | no_feasible_shrink(expl_infeas=1) |
| lt_rang_long_014 | 6119.77 | 6119.77 | -0.00 | True | False | 99.7 K | 00:00:00 | no_feasible_shrink(expl_infeas=8) |
| set_000125 | 6201.27 | 6201.27 | +0.00 | False | False | 162 K | NEVER | invalid_pre_jitter:valid=False,n=0,margin_ok=False | no_feasible_shrink(expl_infeas=1) |
| set_000153 | 6066.04 | 6066.04 | +0.00 | False | False | 153 K | NEVER | invalid_pre_jitter:valid=False,n=0,margin_ok=False | no_feasible_shrink(expl_infeas=1) |
| set_000155 | 6013.25 | 6013.25 | -0.00 | True | False | 100 K | NEVER | no_feasible_shrink(expl_infeas=1) |
| set_000164 | 6103.80 | 6103.80 | -0.00 | True | False | 171 K | NEVER | no_feasible_shrink(expl_infeas=1) |
| set_000250 | 6106.07 | 6106.07 | +0.00 | False | False | 121 K | NEVER | invalid_pre_jitter:valid=False,n=0,margin_ok=False | no_feasible_shrink(expl_infeas=1) |
| set_000325 | 6302.53 | 6302.53 | +0.00 | False | False | 98.4 K | NEVER | invalid_pre_jitter:valid=False,n=0,margin_ok=False | no_feasible_shrink(expl_infeas=1) |
| set_000350 | 6089.11 | 6089.11 | +0.00 | False | False | 180 K | 00:00:10 | invalid_pre_jitter:valid=False,n=0,margin_ok=False | no_feasible_shrink(expl_infeas=1) |
| set_000450 | 6069.82 | 6069.82 | -0.00 | True | False | 249 K | NEVER | no_feasible_shrink(expl_infeas=1) |
| set_000475 | 6031.59 | 6031.59 | +0.00 | False | False | 75.1 K | NEVER | invalid_pre_jitter:valid=False,n=0,margin_ok=False | no_feasible_shrink(expl_infeas=1) |
| set_000700 | 6140.91 | 6140.91 | +0.00 | False | False | 171 K | 00:00:12 | invalid_pre_jitter:valid=False,n=0,margin_ok=False | no_feasible_shrink(expl_infeas=1) |
| set_000725 | 6170.92 | 6170.92 | -0.00 | True | False | 210 K | 00:00:14 | no_feasible_shrink(expl_infeas=1) |
| set_000825 | 6097.86 | 6097.86 | +0.00 | False | False | 219 K | 00:00:14 | invalid_pre_jitter:valid=False,n=0,margin_ok=False | no_feasible_shrink(expl_infeas=1) |
| set_000950 | 6032.72 | 6032.72 | +0.00 | False | False | 199 K | NEVER | invalid_pre_jitter:valid=False,n=0,margin_ok=False | no_feasible_shrink(expl_infeas=1) |
| set_000974 | 6145.53 | 6145.53 | +0.00 | False | False | 112 K | 00:00:00 | invalid_pre_jitter:valid=False,n=0,margin_ok=False | no_feasible_shrink(expl_infeas=1) |
