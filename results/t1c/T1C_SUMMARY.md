# T1c Summary: Chẩn đoán chồng lấn giả & Nén lại (`V2p-exact`, `V2p-s1005`, `V2p-s1005-60`)

Cases: 30 (subgroup excess ≤ 1%: 19 cases, reused from T1 prep) | 3 CPU, seed 42 | Bootstrap: 10,000 resamples, seed 0.

## 1. Chẩn đoán (Bước 1 & Bước 2)

### Phân bố khe thật (Shapely, tọa độ gốc chưa pad) trên 30 dải `prep`

| Chỉ số | Giá trị |
|---|---:|
| `true_min_gap` nhỏ nhất (min) | 1.021088 mm |
| `true_min_gap` trung vị (median) | 1.024314 mm |
| `true_min_gap` lớn nhất (max) | 1.048946 mm |
| `min_wall_gap` (min / trung vị) | 0.000000 / 0.000000 mm |
| Số dải có cặp khe < 1.02 mm (tổng số cặp) | 0/30 (0 cặp) |
| Số dải có cặp khe < 1.00 mm (tổng số cặp) | 0/30 (0 cặp) |

### Bảng `init_loss = 0` theo 3 probe (1 s, trên doc đã `pad_warm`)

| Probe | Hình | `min_item_separation` | Đo được | `init_loss = 0` | Trung vị `init_loss` | Max `init_loss` |
|---|---|---:|---:|---:|---:|---:|
| P-simpl | đơn giản hóa (V2p) | 1.021 | 30/30 | **0/30** | 56400.0 | 495000.0 |
| P-exact | chính xác (C4) | 1.021 | 30/30 | **2/30** | 1072.0 | 51900.0 |
| P-s1005 | đơn giản hóa (V2p) | 1.005 | 30/30 | **0/30** | 37300.0 | 495000.0 |

**Kết luận (dựa trên số đo):** **H-b là nguyên nhân chính trên số đo** (H-a: 0/30 dải có cặp khe thật < 1.02 mm, 0/30 dải < 1.0 mm, `true_min_gap` min=1.021088 mm, trung vị=1.024314 mm; H-b: `P-simpl` 0/30 ca bằng 0 [trung vị 56400.0], `P-exact` 2/30 ca bằng 0 [trung vị 1072.0], `P-s1005` 0/30 ca bằng 0 [trung vị 37300.0]).

## 2. Kết quả từng biến thể (đối chiếu với V2p, V2p-60 của T1b)

| Biến thể | Số ca | TB `saved_mm` | Trung vị `saved_mm` | Tổng `fits` | `fits` (excess ≤ 1%) | Hợp lệ | Bị kill/timeout |
|---|---:|---:|---:|---:|---:|---:|---:|
| V2p (T1b) | 30 | +50.98 mm | +17.54 mm | 4/30 | 4/19 | 27/30 (90.0%) | 0 |
| V2p-60 (T1b) | 30 | +61.10 mm | +40.76 mm | 5/30 | 5/19 | 28/30 (93.3%) | 0 |
| V2p-exact | 30 | +42.17 mm | +19.78 mm | 5/30 | 5/19 | 24/30 (80.0%) | 0 |
| V2p-s1005 | 30 | +43.75 mm | +23.43 mm | 3/30 | 3/19 | 24/30 (80.0%) | 0 |
| V2p-s1005-60 | 30 | +61.24 mm | +48.64 mm | 6/30 | 6/19 | 29/30 (96.7%) | 0 |

Ghi chú jitter/khe: `V2p-exact`: jitter kích hoạt 0/30 ca, min gap pre=1.020274 mm, post(valid)=1.020274 mm; `V2p-s1005`: jitter kích hoạt 0/30 ca, min gap pre=1.004287 mm, post(valid)=1.004303 mm; `V2p-s1005-60`: jitter kích hoạt 0/30 ca, min gap pre=1.004153 mm, post(valid)=1.004153 mm.

## 3. Chênh `saved_mm` ghép cặp theo ca (bootstrap 10.000 lần, seed 0)

| So sánh | Số ca | TB Δ (mm) | Trung vị Δ (mm) | CI 95% bootstrap | W / T / L |
|---|---:|---:|---:|---|---:|
| V2p-s1005 − V2p | 30 | -7.23 | -2.75 | [-16.18, +0.41] | 11 / 3 / 16 |
| V2p-exact − V2p | 30 | -8.82 | -4.84 | [-18.41, -0.81] | 8 / 2 / 20 |
