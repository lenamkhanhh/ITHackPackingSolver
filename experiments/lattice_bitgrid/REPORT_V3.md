# REPORT_V3 — BOLT v3 `Lattice + Bit-Grid` (nhánh `research/v3-lattice-bitgrid`)

Đặc tả: [docs/CLAUDE_V3_LATTICE_BITGRID_E2E.md](../../docs/CLAUDE_V3_LATTICE_BITGRID_E2E.md). Mọi số liệu trong file này đều chấm lại bằng `checker/checker.py` gốc (SHA-256 `532d81a2...`) + `safety.margin_audit >= 1,0001 mm` + kiểm góc Mode B/S.

## Trạng thái các stage

| Stage | Nội dung | Trạng thái |
|---|---|---|
| 0 | Probe mật độ `p1/p2` + lợi ích `Y-Band DP` trên `DEV30` | đang chạy |
| 1 | Lõi Rust `geom + lattice + bitgrid + snap` + `cargo test` + 8 ca local | **QUA cổng 1** (`cargo test` 55/55, `pytest` 55, 8/8 ca hợp lệ) |
| 2 | MVP `Target-N-First + Elastic Release` + runner/config GHA `DEV30` | chưa bắt đầu |
| 3 | 5 đòn + ablation + config `BTC60 × 2 seed` (120 job), `RealGarment v2` (93 job) | chưa bắt đầu |
| 4 | Portfolio `Finals v3.0 = max(n)` | chưa bắt đầu |

## Stage 0 — Probe hình học `DEV30`

*(chờ kết quả probe)*

## Stage 1 — Lõi Rust

### Nền chung (`rust_core/src/geom.rs`, `layout.rs`, `instance.rs`)

- Khoảng cách chính xác `f64` đa giác–đa giác, đa giác–tròn, tròn–tròn (0 khi giao hoặc lồng nhau).
- **Quét tịnh tiến chính xác:** với mảnh trượt theo `t·d`, tập `t` mà hai mảnh cách nhau `≤ g` tính theo từng cặp cạnh bằng hình bình hành Minkowski `M ⊕ disk(g)` (giao đường thẳng với 4 đường tròn đỉnh và 4 cạnh dời `±g`). Đây là phép tính dùng cho chu kỳ lưới (`last_exit`) và đẩy khít (`first_contact`), không qua lưới bit.
- Khe tiếp xúc `GAP = 1,006 mm`; ngưỡng chặn chuyển động `GAP − 2e−6` (cho phép trượt dọc một tiếp xúc), ngưỡng hợp lệ `GAP − 1e−5`. checker cần `1,0 mm`, `margin_audit` cần `1,0001 mm`.
- `cos/sin` chính xác tại bội số `90°`, nên Mode B/S ra đúng `0°/180°`.
- Đầu ra chỉ ghi các bộ đủ mảnh (`solution_value`), ghi file nguyên khối (`write_atomic`).
- `cargo test --lib`: **16/16 xanh** (khoảng cách, chứa trong, đẩy khít đúng `GAP`, trượt dọc tiếp xúc, mảnh tròn, chu kỳ hình chữ C, lọt vào chỗ lõm, 200 cặp tam giác ngẫu nhiên khớp với quét số).

Hợp đồng module và luật làm việc: [rust_core/CONTRACTS.md](rust_core/CONTRACTS.md).

### Các module Stage 1

| Module | Nội dung | Kiểm thử | Tốc độ (release, 1 luồng, máy đang chia tải) |
|---|---|---|---|
| `lattice.rs` | Lưới `P1` (hàng lệch), `P2` (hàng xoay `180°` xen kẽ), lục giác cho mảnh tròn; chu kỳ lấy từ quét chính xác; quét góc `3° → 0,5° → 0,25°` (Mode Z), góc khóa `0°` (+`tilt`) cho B/S; mọi lưới trả về đều được kiểm chính xác trên một mảng bản sao | 8 test + 1 test mảng rộng (`-4..4` hàng, `-3..3` cột) trên mọi mảnh của 3 ca, Z/B/B-tilt/S | 110–350 ms mỗi loại mảnh (41–89 đỉnh) ở Mode Z; 1–5 ms ở B/S |
| `bitgrid.rs` | Lưới bit `u64` 2 tầng: thô `max(4, ⌈√(L·W/2,2e6)⌉)` mm + mịn `1 mm`, raster bảo thủ (chắc chắn đúng) cho đa giác và mảnh tròn, quét theo từ `u64`, điểm `BottomLeft` hoặc `Contact` | 6 test; **873/873 ứng viên `find` qua `Layout::can_place` chính xác**; khớp cài đặt ngây thơ trên 24 lưới ngẫu nhiên | `find` 0,05–0,64 ms (`BottomLeft`), 0,9–4,1 ms (`Contact`) trên tấm `6000×1500` có 200 mảnh |
| `snap.rs` | Trượt chính xác `−x/−y` tới khe `1,006 mm`, xoay nhỏ (Mode Z), `resolve` gỡ chồng lấn nhỏ | 15 test; 100 mảnh thật × 2 ca qua `self_check` (khe nhỏ nhất `1,006000000 mm`) | 146 µs/lần (tối đa 881 µs), 2,4–2,8 vòng/lần |
| `solver.rs` | Khung chiến lược + bản nền `bl_greedy` (3 luồng, tìm nhị phân trên `N`, ghi nghiệm tốt nhất nguyên khối, log sự kiện, không vượt hạn) | 9 test | — |

**Thuế sai số lưới đo thật** (khoảng còn đẩy được bằng `snap` sau ứng viên `BottomLeft`): trung bình `1,2–1,5 mm`, p95 `3,4 mm`, tối đa `16 mm`. Đây là lý do mọi vị trí đều đi qua `snap` chính xác (đòn 1).

**Lỗi nền đã sửa:** `poly_circle_dist` khi thoát sớm trả `√((cap+r)²) − r`, có thể tròn xuống dưới `cap` 1 ulp, làm `can_place` loại oan cặp mảnh tròn–đa giác đúng bằng `GAP` (bị worker solver phát hiện trên `real_048`). Đã sửa (`6404cb47`) kèm test hồi quy.

### Cổng 1 — 8 ca local (`stage1_verify.py --budget 30`, solver nền `bl_greedy`)

| Ca | Mode | L × W | ub | n | Độ phủ | `checker.py` | `margin_audit ≥ 1,0001` | Góc đúng luật |
|---|---|---|---:|---:|---:|---|---|---|
| `set_000598` | Z | 6000 × 1500 | 8 | 5 | 61,22% | hợp lệ | đạt | — |
| `set_000673` | Z | 6000 × 1500 | 11 | 7 | 63,44% | hợp lệ | đạt | — |
| `set_000771` | Z | 6000 × 1500 | 20 | 10 | 49,91% | hợp lệ | đạt | — |
| `set_000532` | Z | 6000 × 1500 | 25 | 15 | 57,73% | hợp lệ | đạt | — |
| `set_000432` | Z | 6000 × 1500 | 35 | 21 | 59,52% | hợp lệ | đạt | — |
| `real_048_bucket_hat_M_L_XL_rotB` (3 mảnh tròn) | B | 6000 × 1500 | 13 | 8 | 59,15% | hợp lệ | đạt | 96/96 |
| `real_038_shirt_short_sleeve_L_rotS` | S | 6000 × 1500 | 11 | 9 | 75,90% | hợp lệ | đạt | 63/63 |
| `w_gt_l_1450x6000` (xoay `W > L`) | Z | 1450 × 6000 | 15 | 12 | 78,16% | hợp lệ | đạt | — |

**Kết luận cổng 1: QUA 8/8.** Mỗi ca dừng sau ~20,5–21,1 s cho ngân sách 30 s (wrapper giữ 4 s, Rust giữ 6 s). Độ phủ thấp là đúng dự kiến: đây mới là bản nền xếp tham lam, chưa dùng lưới `p1/p2` và lưới bit. Chất lượng là việc của Stage 2. Kết quả máy đọc: [results/stage1_verify.json](results/stage1_verify.json), ảnh: [results/stage1_png/](results/stage1_png/).

### Python và GHA (chuẩn bị cho Stage 2)

- [v3_wrapper.py](v3_wrapper.py): cùng giao diện với `finals_solve.py`, tự xoay `W > L`, chấm lại bằng `checker.py` + `margin_audit` + kiểm góc; nghiệm không hợp lệ bị thay bằng nghiệm rỗng (không bao giờ để lại file lỗi).
- [v3_gha_runner.py](v3_gha_runner.py), [build_v3_gha_config.py](build_v3_gha_config.py), [gha/README.md](gha/README.md): suite `dev30_v3` (30 job), `dev30_v3_h2h` (30 cặp vs `wp22_final_z`), `btc60_v3_h2h` (120 cặp), `rg2_v3_h2h` (93 cặp). Config sẽ sinh lại khi solver Stage 2 xong. `thanh10_v3` đang tắt vì danh sách 10 ca chưa có trong repo.

## Nhật ký quyết định

| Ngày | Quyết định | Lý do |
|---|---|---|
| 26/12 | Crate chỉ phụ thuộc `serde_json`, luồng dùng `std::thread` | build lạnh nhanh trên runner GHA và Windows, ít RAM khi nhiều build chạy cùng lúc |
| 26/12 | Lưới bit chỉ đề xuất vị trí; mọi quyết định hợp lệ là hình học `f64` chính xác | tránh thuế sai số lưới (đòn 1) |
