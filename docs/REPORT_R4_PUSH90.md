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

## GitHub Actions, 10 mã × 3 mode, 240 s, 4 CPU, θ = 0 (8 repo geo-sweeps, secret `WP23_ARTIFACT_KEY`)

Mỗi job chạy mọi bản của một ô (mã, mode, seed) trên CÙNG một máy runner, nên chênh lệch là ghép cặp. 1080 lần chạy,
0 lần sai (strict + official sau khi đọc lại OUT.json).

| Bản (native = đối chứng) | eta | one_way | bundle | free_180 |
|---|---:|---:|---:|---:|
| **native, A/B2 (3 seed)** | **86.38 %** | 84.85 | 86.62 | 87.68 |

Theo mã (native, trung bình 3 seed): Z80252 **90.08**, 282626 89.64, IN51 88.59, 54304 87.98, 44720 87.44,
232161 86.07, PPJ 85.94, V3207-BLUE 84.65, 228 82.53, 9968 80.92.

## Go / No-Go của vòng 4 (chênh so với native, ghép cặp, ± là sai số chuẩn)

| Hướng | Đo | Kết quả | Quyết định |
|---|---|---|---|
| Engine native AVX2 + SIMD | GHA 90 cặp; máy này 15 cặp | **+0.59 ± 0.07** (GHA), +0.83 ± 0.13 (local) | **GO** (mặc định, tự bật; thêm wheel cp312 win) |
| Khử đối xứng 180° bundle (`bundle_sym`) | GHA 30 cặp bundle | +0.04 ± 0.08 (tắt so với bật) | giữ bật (chỉ bỏ bài toán trùng, trung tính) |
| Biến thể `one` (`bundle_one_variant`, `free_one_variant`) | GHA 60 cặp | −0.09 ± 0.08; free −0.24 ± 0.08 | NO-GO (tắt); lỗi chia 0 đã sửa |
| Cặp phần dư + đổi 2-lấy-2 (`pairs=auto`) | GHA 90 cặp | −0.11 ± 0.06 | NO-GO (tắt) |
| Khe `FIRST_SEP_MM` 0.015 thay 0.04 | GHA 60 cặp | −0.12 ± 0.07 (bundle −0.21, free −0.25) | NO-GO |
| Nest ngắn / dài hơn | GHA 60 cặp mỗi bản | −0.03 ± 0.06 / −0.04 ± 0.06 | NO-GO |
| Dò ít hơn (`EXPLORE_UNTIL` 0.5) | GHA 60 cặp | +0.02 ± 0.05 | trung tính |
| Nối tiếp sớm (`FRESH_NESTS` 3) | GHA 60 cặp | +0.02 ± 0.05 | trung tính |
| Giữ 5 layout (`SURVIVORS` 5) | GHA 60 cặp | −0.03 ± 0.04 | trung tính |
| Bớt lạc quan (`OPTIMISM` 0.4) | GHA 60 cặp | −0.08 ± 0.05 | NO-GO |
| Nén cuối 15 % thời gian | GHA 60 cặp | 0.00 ± 0.06 | trung tính |
| Marker ≤ 140 mảnh | GHA 60 cặp | +0.03 ± 0.07 | trung tính |
| Không dừng sớm (`STALE_NESTS` ∞) | GHA 60 cặp | +0.03 ± 0.04 | trung tính |
| Engine: phá ưu tiên đuôi phải | 60 cặp 10 s; 15 cặp 240 s | +0.11 ± 0.06; +0.03 ± 0.11 | NO-GO ở 240 s |
| Engine: "trọng lực" khi hết chồng lấn | 36 cặp 10 s | −0.12 ± 0.19 | NO-GO |
| Engine: chia việc các luồng (M4) | 60 cặp 10 s; 30 cặp 20 s | −0.55 / +0.12 ± 0.21 / +0.02 ± 0.29 | NO-GO |
| Engine bản AVX-512 (x86-64-v4) | lượt thử / giây | −3.9 % / +1.7 % | NO-GO (không nhanh hơn) |
| Ghép cụm mảnh khác cỡ làm mầm | cận lý tưởng +1.6–1.9 điểm < ngưỡng 3 | – | NO-GO (khổ vải vừa 3 hàng XL, dư 14 %) |
| Góc gốc tự dò (`theta auto`) | GHA 120 ca của Vinh | thua tính chung | NO-GO, mặc định 0° (cả web) |

Kết luận vòng 4: trong 240 s × 4 CPU, chỉ engine native thắng rõ. Mọi hằng số của bộ tìm kiếm `max` đang ở vùng
phẳng (mọi thay đổi trong ±0.12 pp). Phần còn lại tới 90 % chủ yếu do hình mảnh (EDA bên dưới).

## Chẩn đoán (EDA, `C:\Users\Administrator\.kiro\crew\workspace\r4eda\R4_EDA.md`)

- Độ đầy hộp bao của mảnh giải thích eta `one_way` với r = 0.966 (n = 10). 9968 0.63, 228 0.67, Z80252 0.82.
- 9968 `one_way`: 14.3 / 22.4 pp hao hụt nằm ở khe giữa các mảnh hình nêm cùng hướng; 2 dải mép 100 mm mật độ 0.56
  (giữa 0.81). Hàng thứ 4 XL không vừa ở 0° (cần 1554 > 1390 mm).
- Đuôi sơ đồ không mất; chọn plan chỉ 0.05–0.15 pp; 70–80 % khoảng cách tới 90 % là do hình mảnh + giới hạn engine.

## Hạ tầng

- Engine build được trên Windows (Rust ở `E:\r4rust`, `engine/build_spyrrow_native_win.ps1`, ~1.5 phút, cho kết quả giống
  hệt wheel đã có).
- GitHub Actions: `tools/r4bench/gha_ab.py run --owners <8 repo> --secret-name WP23_ARTIFACT_KEY --key-file
  <wp23 key> --arms-file tools/r4bench/arms/<file>.json --seeds ...`. 8 repo có secret `WP23_ARTIFACT_KEY`
  (lenamkhanhh, KenGieth, lenamkhanh070820072-cloud, thegayaic-cpu, user07080403-lab, wibulord2k7, khanhdz36667,
  Nhan-cpp) = 160 job cùng lúc. Cần `http.postBuffer` lớn (gói ~2.6 MB, nếu không git trả 401). 2 repo còn lại
  (huypham1042007-alt, KhangCloudOps) chỉ có `MVP_ARTIFACT_KEY` (thiếu khóa trên máy này).
- Bộ kiểm hợp lệ ngoài BTC: `finals_data_ext/` (28 đơn cohort FinalGarment-100 + 10 đơn GCD = 1), `tools/r4bench/validity.py`.
