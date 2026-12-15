# Parity Report (M1/M2 & C1–C4)

## 1. Phần 1 — Microbench M1/M2 (40 ca BTC, 3 CPU × ~70 s)
| Cấu hình | TB `best_len_per_kit` (mm) | Δ vs A mm [CI 95%] | Δ % vs A [CI 95%] | `flip` | Med `excess_n1` | P90 `excess_n1` |
|---|---:|---|---|---:|---:|---:|
| A (`--workers 3` tuần tự, 23 s) | 377.3170 | — | — | 5 | +1.795% | +6.894% |
| B (`--workers 1` song song, 70 s) | 383.3468 | +6.0298 [+4.2108, +7.9975] | +1.504% [+1.116%, +1.893%] | 1 | +3.698% | +8.854% |
| C (9 lượt × 23 s, 3 song song) | 385.4190 | +8.1021 [+6.0541, +10.3203] | +2.063% [+1.642%, +2.476%] | 1 | +4.347% | +8.883% |
| D (18×8 s → top 3 nén 15 s) | 383.0883 | +5.7713 [+4.0852, +7.5829] | +1.458% [+1.066%, +1.836%] | 2 | +3.693% | +8.675% |

- 160/160 cấu hình (1.440/1.440 lượt Sparrow) hợp lệ 100% (`results/parity/M_ROWS.jsonl`, `M_SUMMARY.md`).

## 2. Cấu hình chọn cho C1
- Chọn **A** (dựng khối lần lượt `k = 1..4`, mỗi khối `--workers 3`, chia đều thời gian pha 1) theo hiệu chỉnh từ kết quả M1/M2 vì A ngắn hơn B 1,504% với CI 95% hoàn toàn dương (`[+1.116%, +1.893%]`).

## 3. Các thay đổi C4 (hình chính xác ở lượt nén cuối)
- Kiểm tra `lib/m_geom/pipeline.py` và `lib/m_rot/sparrow_warm.py`: code Python không đơn giản hóa đa giác đầu vào (chỉ ngoại tiếp hình tròn bằng 64 cạnh).
- Trong Sparrow `6186a79` (`src/config.rs`, `DEFAULT_SPARROW_CONFIG`), hai tham số mặc định là `poly_simpl_tolerance: Some(0.001)` và `narrow_concavity_cutoff_ratio: Some((0.01, 0.01))`.
- Thêm `parity_c4_patch.py` trên `cli/src/cli.rs` (cùng `budget31v2/native/combined.patch`): khi đặt biến môi trường `SPARROW_EXACT_GEOM=1` ở lượt nén C3 cuối (`n+1`/`n+2`), đặt cả `poly_simpl_tolerance = None` và `narrow_concavity_cutoff_ratio = None` trước `Importer::new`.

## 4. DEV40 ghép cặp với `control90` (seed 42, 3 CPU, budget 120 s)
- **Lượt 1 (`C1 = A`, chưa sửa lỗi):** `control90` 992 vs `parity` 988 (**Δ = −4**, W/T/L = 2/34/4), 40/40 hợp lệ & margin OK, `wall_max = 102.27 s`, C3 chạy 13/40 ca. Thua nặng nhất −2 ở `lt_xoay_cheo_010` và `lt_xoay_cheo_026` (0 bộ trong 0,265 s).
- **Lượt 2 (`fix1`, thêm fallback `solver_v2` khi 0 bộ, `results/parity/DEV40_ROWS.jsonl`):** `control90` **987** vs `parity` **991** (**Δ = +4**, W/T/L = **3/34/3**), thua nặng nhất **−1** (`lt_rang_long_014`, `set_000018`, `set_000753`), thắng lớn nhất **+5** (`lt_chenh_kich_thuoc_040`). 40/40 hợp lệ & margin OK, `wall_max = 100.06 s`, C3 chạy **15/40** ca (22 ca dồn C1 vòng 2). Pha TB: `baseline` 0.31 s, `c1_r1` 53.06 s, `c2` 0.75 s, `c1_r2` 33.94 s, `c3` 32.47 s, `final` 0.73 s.

## 5. 33 ca tham chiếu (`results/parity/REF33_ROWS.jsonl`) so với `minh:3` (700)
- `parity`: **682** bộ vs `minh:3` đã lưu **700** (**Δ = −18**, W/T/L = **0 / 16 / 17**; thua nặng nhất −2 ở `set_000475`, 16 ca thua −1). So với `next` (`control90`) đã lưu (684): Δ = −2 (W/T/L = 2/27/4).
- Hợp lệ: **33/33 (100%)**, margin OK: **33/33** (`min_gap_lb = 1.0203 mm`), `wall_max = 97.66 s` (≤ 110 s). C3 chạy **18/33** ca (`c3` TB 34.86 s, `c2` TB 0.70 s).
- **Cổng (≥ 695 bộ, 100% hợp lệ, margin ≥ 1,0001, wall ≤ 110 s): FAIL (682 < 695).**

## 6. Lỗi gặp phải & thay đổi so với spec
- **Lỗi mất nghiệm ở 2 ca mảnh chéo DEV40:** `lt_xoay_cheo_010` và `lt_xoay_cheo_026` có mảnh cao > 1500 mm ở góc 0°/90° nên `baseline` và C1 ra 0 bộ; đã sửa 1 lần (commit `fa62182`) bằng fallback `solver_v2` giống `e2e_solver.py` khi `placements` rỗng (không đổi tham số).
- **Khác spec (có duyệt):** (1) Đổi C1 từ fallback `B` sang `A` (`--workers 3` tuần tự) theo kết quả M1/M2 và chỉ đạo của Claude; bỏ kết quả loạt DEV40 bản `B` đã chạy trước khi hủy. (2) Nới mảnh thêm 0,525 mm (thay vì 0,520 mm) khi dựng profile C2 để bù sai số đa giác hóa bo tròn của Shapely, đảm bảo khe thật ≥ 1,02 mm.
