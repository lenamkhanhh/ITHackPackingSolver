# T1b Compression Benchmark Summary (`pad_warm`: V0p, V2p, V3p, V2p-60)

Cases: 30 (subgroup excess ≤ 1%: 19 cases, reused from T1 prep) | 3 CPU, seed 42 | Bootstrap: 10,000 resamples, seed 0.

## 1. Kết quả từng biến thể (đối chiếu với V0, V2 của T1)

| Biến thể | Số ca | TB `saved_mm` | Trung vị `saved_mm` | Tổng `fits` | `fits` (excess ≤ 1%) | Hợp lệ | Bị kill/timeout |
|---|---:|---:|---:|---:|---:|---:|---:|
| V0 (T1) | 30 | +8.90 mm | +0.00 mm | 2/30 | 2/19 | 20/30 (66.7%) | 0 |
| V2 (T1) | 30 | +36.60 mm | +5.26 mm | 3/30 | 3/19 | 22/30 (73.3%) | 0 |
| V0p | 30 | +5.72 mm | +0.00 mm | 2/30 | 2/19 | 16/30 (53.3%) | 0 |
| V2p | 30 | +50.98 mm | +17.54 mm | 4/30 | 4/19 | 27/30 (90.0%) | 0 |
| V3p | 30 | +35.69 mm | +15.59 mm | 4/30 | 3/19 | 30/30 (100.0%) | 0 |
| V2p-60 | 30 | +61.10 mm | +40.76 mm | 5/30 | 5/19 | 28/30 (93.3%) | 0 |

## 2. Chênh `saved_mm` ghép cặp theo ca (bootstrap 10.000 lần, seed 0)

| So sánh | Số ca | TB Δ (mm) | Trung vị Δ (mm) | CI 95% bootstrap | W / T / L |
|---|---:|---:|---:|---|---:|
| V2p − V2 | 30 | +14.38 | +9.73 | [+5.61, +24.04] | 25 / 1 / 4 |
| V3p − V3 | 30 | +11.36 | +8.07 | [+7.26, +16.17] | 29 / 0 / 1 |
| V2p − V0 | 30 | +42.08 | +17.54 | [+20.40, +75.81] | 28 / 1 / 1 |

## 3. Số ca có `init_loss = 0` ở từng biến thể

| Biến thể | Số ca đo được | `init_loss = 0` | Số ca `init_loss > 0` | Chi tiết ca > 0 |
|---|---:|---:|---:|---|
| V0p | 30/30 | **2/30** | 28 | lt_bien_nhieu_dinh_075(4.53 K), lt_bien_nhieu_dinh_088(2.03 K), lt_nhieu_loai_002(1.66 K), lt_rang_long_014(4.69 K), lt_rap_trai_phai_008(21.0 K), set_000018(10.6), set_000125(230), set_000153(472) (+20 more) |
| V2p | 30/30 | **0/30** | 30 | lt_bien_nhieu_dinh_075(148 K), lt_bien_nhieu_dinh_088(17.9 K), lt_nhieu_loai_002(8.15 K), lt_rang_long_014(57.2 K), lt_rap_trai_phai_008(21.0 K), set_000018(63.5 K), set_000075(74.0 K), set_000125(55.7 K) (+22 more) |
| V3p | 30/30 | **0/30** | 30 | lt_bien_nhieu_dinh_075(50.1 K+49.2 K+49.2 K), lt_bien_nhieu_dinh_088(7.79 K+2.66 K+2.66 K), lt_nhieu_loai_002(3.48 K+2.58 K+2.58 K), lt_rang_long_014(3.04 K+20.7 K+20.7 K), lt_rap_trai_phai_008(8.34 K+7.35 K+7.35 K), set_000018(2.93 K+4.40 K+16.5 K), set_000075(31.2 K+10.9 K+23.9 K), set_000125(18.7 K+18.7 K+18.7 K) (+22 more) |
| V2p-60 | 30/30 | **0/30** | 30 | lt_bien_nhieu_dinh_075(148 K), lt_bien_nhieu_dinh_088(17.9 K), lt_nhieu_loai_002(8.15 K), lt_rang_long_014(57.2 K), lt_rap_trai_phai_008(21.0 K), set_000018(63.5 K), set_000075(74.0 K), set_000125(55.7 K) (+22 more) |
