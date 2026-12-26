# R4 PUSH-TO-90 — bảng tiến hóa (nhánh `finals/r4-push90`)

Cập nhật 26/12/2026 18:35. Nền: `origin/finals/bolt-core` `fe004b71` (profile `max` của Vinh + engine native + finisher
LP). Đo trên máy Ryzen 7 7445HS (6 lõi / 12 luồng), mỗi lần chạy giữ riêng 4 CPU logic bằng affinity, 240 s, `--theta 0`,
`--workers 4`, chạy 2 lần song song (CPU 0-3 và 4-7). Mỗi OUT.json được đọc lại và chấm bằng `finals_core.checker` strict
VÀ official 0.01 mm. Công cụ: `tools/r4bench/ab.py` (`summary FILE --base ARM`).

## Mốc

| Mốc | Phạm vi | eta | So với trước | Hợp lệ |
|---|---|---:|---|---|
| PyPI (bolt-core) | 5 mã khó × 3 mode, seed 0 | 83.29 % | – | 15/15 |
| **M0 = engine native AVX2** | cùng 15 ô | **84.11 %** | **+0.83 pp (se 0.13), thắng 14/15** | 15/15 |
| Vinh, GHA 4 CPU, 10 mã × 3 mode | 30 ô | 86.01 % (native), 85.33 % (PyPI, 2 seed) | +0.52 ± 0.10 | 30/30 |

5 mã khó: 9968, 228, V3207-BLUE, PPJ-QJM-002-100CT, 44720. Từng ô (M0 / PyPI):

| mã | one_way | bundle_one_way | free_180 |
|---|---|---|---|
| 9968 | 77.22 / 76.45 | 81.03 / 79.92 | 83.14 / 82.72 |
| 228 | 79.88 / 80.13 | 83.95 / 82.80 | 85.14 / 83.59 |
| V3207-BLUE | 83.25 / 81.64 | 84.44 / 83.57 | 85.02 / 84.56 |
| PPJ-QJM-002-100CT | 83.88 / 82.79 | 86.16 / 85.70 | 87.20 / 86.11 |
| 44720 | 86.31 / 85.94 | 86.79 / 86.43 | 88.30 / 86.98 |

## Go / No-Go của vòng 4

| Hướng | Đo | Kết quả | Quyết định |
|---|---|---|---|
| Engine native AVX2 + SIMD (cp313 win) | A/B0, 15 cặp 240 s | +0.83 pp | GO (mặc định, tự bật) |
| Khử đối xứng 180° của cách chia bundle (`bundle_sym`) | A/B1 đang chạy | – | mặc định bật (chỉ bỏ bài toán trùng) |
| Biến thể `one` cho bundle / free (`bundle_one_variant`, `free_one_variant`) | A/B1 đang chạy | – | tắt chờ số |
| Cặp phần dư + đổi 2-lấy-2 (`pairs=auto`) | 1 cặp 60 s 44720: +0.72 (nhiễu); A/B1 đang chạy | – | tắt chờ số |
| Engine: phá ưu tiên đuôi phải (patch sparrow) | 60 cặp 10 s | +0.11 ± 0.06 pp (1.9 se) | chưa chắc; A/B1 đo ở 240 s |
| Engine: "trọng lực" khi hết chồng lấn (patch sparrow) | 36 cặp 10 s | −0.12 ± 0.19 | NO-GO |
| Ghép cụm mảnh khác cỡ làm mầm | cận lý tưởng +1.6–1.9 điểm < ngưỡng 3 | – | NO-GO (khổ vải vừa 3 hàng XL, dư 14 %) |
| Góc gốc tự dò (`theta auto`) | GHA 120 ca của Vinh | thua tính chung | NO-GO, mặc định 0° (cả web) |

## Chẩn đoán (EDA, `C:\Users\Administrator\.kiro\crew\workspace\r4eda\R4_EDA.md`)

- Độ đầy hộp bao của mảnh giải thích eta `one_way` với r = 0.966 (n = 10). 9968 0.63, 228 0.67, Z80252 0.82.
- 9968 `one_way`: 14.3 / 22.4 pp hao hụt nằm ở khe giữa các mảnh hình nêm cùng hướng; 2 dải mép 100 mm mật độ 0.56
  (giữa 0.81). Hàng thứ 4 XL không vừa ở 0° (cần 1554 > 1390 mm).
- Đuôi sơ đồ không mất; chọn plan chỉ 0.05–0.15 pp; 70–80 % khoảng cách tới 90 % là do hình mảnh + giới hạn engine.

## Hạ tầng

- Engine build được trên Windows (Rust ở `E:\r4rust`, `engine/build_spyrrow_native_win.ps1`, ~1.5 phút, cho kết quả giống
  hệt wheel đã có).
- GitHub Actions 10 tài khoản × 20 job (`tools/r4bench/gha_ab.py`): **bị chặn**, cần file khóa
  `ithack-mvp-dataset-20261213-artifact.key` (khóa `wp23` có trên máy không giải mã được).
- Bộ kiểm hợp lệ ngoài BTC: `finals_data_ext/` (28 đơn cohort FinalGarment-100 + 10 đơn GCD = 1), `tools/r4bench/validity.py`.
