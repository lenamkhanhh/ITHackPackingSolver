# REPORT_V3 — BOLT v3 `Lattice + Bit-Grid` (nhánh `research/v3-lattice-bitgrid`)

Đặc tả: [docs/CLAUDE_V3_LATTICE_BITGRID_E2E.md](../../docs/CLAUDE_V3_LATTICE_BITGRID_E2E.md). Mọi số liệu trong file này đều chấm lại bằng `checker/checker.py` gốc (SHA-256 `532d81a2...`) + `safety.margin_audit >= 1,0001 mm` + kiểm góc Mode B/S.

## Trạng thái các stage

| Stage | Nội dung | Trạng thái |
|---|---|---|
| 0 | Probe mật độ `p1/p2` + lợi ích `Y-Band DP` trên `DEV30` | **Go có điều kiện**: `P2` TB 91,6%, nhưng cắt `W` còn 86,0%; DP xếp chồng theo bộ +2,25 pp (23/30 ca, probe bị cắt) |
| 1 | Lõi Rust `geom + lattice + bitgrid + snap` + `cargo test` + 8 ca local | **QUA cổng 1** (`cargo test` 55/55, `pytest` 55, 8/8 ca hợp lệ) |
| 2 | MVP `Target-N-First + Elastic Release` + runner/config GHA `DEV30` | MVP xong, local 8/8 hợp lệ; **chờ GHA `dev30_v3_h2h` (seq 1)** |
| 3 | 5 đòn + ablation + config `BTC60 × 2 seed` (120 job), `RealGarment v2` (93 job) | **Đang làm**: fill mới thắng (+2 bộ local); `stack_fill`, `lattice_rr` chưa thắng ở 30 s, gửi ablation 4 bản × 30 ca ở 300 s (seq 3) |
| 4 | Portfolio `Finals v3.0 = max(n)` | chưa bắt đầu |

## Stage 0 — Probe hình học `DEV30`

**Phạm vi:** 23/30 ca, 73/150 loại mảnh (top-5 theo diện tích mỗi ca). Lượt chạy bị cắt theo yêu cầu (không chạy probe local quá 5 phút), số dưới đây gộp từ cache. Phương pháp: dò no-fit bằng raster, sau đó tinh chỉnh chính xác bằng shapely. **145/145 lưới báo cáo qua kiểm tra mảng bản sao chính xác** (khoảng cách nhỏ nhất `≥ 1,0001 mm`). Chi tiết: [probe/stage0_tables_vi.md](probe/stage0_tables_vi.md), mã: [probe/stage0_probe.py](probe/stage0_probe.py).

| Chỉ số (Mode Z, khe 1,006 mm) | n | TB | Trung vị | Min | Max |
|---|---:|---:|---:|---:|---:|
| `P1` (tịnh tiến, hàng lệch) | 73 | 84,38% | 82,20% | 81,01% | 95,24% |
| `P2` (hàng xoay `180°` xen kẽ) | 72 | **91,63%** | 91,38% | 88,08% | 95,33% |
| Tốt nhất (`P1`, `P2`), trọng số diện tích × qty | 73 | **91,50%** | — | — | — |
| Băng cắt đúng `W = 1500` (số hàng nguyên) | 73 | 85,96% | 86,32% | 78,63% | 95,10% |
| `Y-Band DP` so với khối 1 loại tốt nhất | 23 ca | +1,10 pp | +0,23 pp | 0 | +3,91 pp |
| Xếp chồng theo tỉ lệ bộ (CG) so với khối độc lập | 23 ca | **+2,25 pp** | +2,28 pp | 0 | +4,73 pp |

**Cổng 0 — kết luận: ĐI TIẾP (Go), có điều kiện.**

1. **Đạt ngưỡng:** mật độ lưới của mảnh lớn TB 91,6%. 91,8% số loại đạt `≥ 89,5%`. `P2` thắng `P1` ở 95,9% số loại (TB +6,0 pp), nên `P2` là lưới mặc định ở Mode Z/B.
2. **Bị chặn:** cắt đúng bề rộng `1500 mm` làm mất ~5,7 pp (91,6% → 86,0%), vì số hàng phải nguyên và để trống dải trên. Đây là chỗ mất lớn nhất.
3. **Bị chặn:** khoảng trống trong lưới là các túi kín nhỏ (71–84% diện tích trống). **Không loại mảnh nhỏ nào vừa túi** (cột "loại nhỏ vừa pocket" = 0 ở cả 23 ca). Mảnh nhỏ phải lấp dải trên, hai đầu và mép giữa các khối, không phải lỗ trong lưới.
4. **Đòn đáng làm:** `Y-Band DP` / xếp chồng theo tỉ lệ bộ (+2,25 pp TB so với khối độc lập) cho Stage 3. `ILP 1 stack` thua (−9,3 pp), loại.
5. **Trần số bộ nguyên:** mật độ cả tấm 86,5%, sau khi làm tròn xuống số bộ nguyên, cho đúng độ phủ TB 83,56% của `wp22_final_z` trên DEV30. Muốn hơn `wp22` TB +2,5 pp cần mật độ cả tấm ~89%; ở 90% thì +3,2 pp.

Số Rust (`examples/lattice_probe`, quét chính xác) trên 5 ca khớp hướng này: mảnh lớn nhất `P1` 81–85%, `P2` 87–93%.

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

## Stage 2 — MVP `Lattice blocks + Bit-Grid fill + Exact Snap + Target-N-First + Elastic Release`

Mã: [rust_core/src/strat_lattice.rs](rust_core/src/strat_lattice.rs), driver trong [rust_core/src/solver.rs](rust_core/src/solver.rs).

1. **Chuẩn bị 1 lần mỗi đề:** tối đa 5 loại mảnh lớn (diện tích ≥ 15% mảnh lớn nhất). Mỗi loại lấy lưới tốt nhất (`P1/P2`, mảnh tròn dùng lưới lục giác), rồi chọn số hàng phủ bề rộng tấm tốt nhất: `rows·area/(dx·W)`.
2. **`lattice_fill` cho mục tiêu `N`:**
   - Mỗi loại lớn thành một khối `rows × cols` chứa đúng `N·qty` bản sao. Khối đặt sát đáy, hoặc xen kẽ đáy/đỉnh tùy seed.
   - Cả khối được **đẩy trái như một vật cứng** bằng quét chính xác, nên ăn khớp với mép răng cưa của khối trước (Frontier Meshing dạng đơn giản).
   - **Elastic Release:** bản sao ra ngoài `L`, cùng `0 / 3 / 7` bản sao phải nhất của khối cuối, được nhả vào hàng đợi lấp chỗ.
   - Mọi mảnh còn lại lấp từ lớn đến nhỏ: lưới bit 2 tầng đề xuất 3 vị trí cho mỗi góc cho phép, `snap` chính xác `−x/−y`, chọn vị trí có `x1` nhỏ nhất.
3. **`grid_fill`:** cùng phần lấp nhưng không có khối lưới (đối chứng ablation, cũng là một nhánh portfolio).
4. **Driver Target-(N+1)-First:** 3 luồng mở đầu ở `0,85 / 0,75 / 0,6 × ub`, rồi tìm nhị phân trên `N`. Chiến lược chính xoay vòng theo luồng và lượt (`lattice_fill`, `grid_fill`). `bl_greedy` chỉ là dự phòng khi chưa có nghiệm nào. Nghiệm tốt nhất luôn được ghi nguyên khối.

### Local nhanh (`stage1_verify.py --budget 30`, solver chạy ~20 s)

| Ca | ub | Bản nền Stage 1 | **MVP Stage 2** | `wp22_final_z` 300 s (tham chiếu) |
|---|---:|---:|---:|---:|
| `set_000598` | 8 | 5 | **6** | 7 |
| `set_000673` | 11 | 7 | **8** | 9 |
| `set_000771` | 20 | 10 | **16** | 17 |
| `set_000532` | 25 | 15 | **19** | 22 |
| `set_000432` | 35 | 21 | **28** | 30 |
| `real_048` (B, 3 mảnh tròn) | 13 | 8 | **10** | — |
| `real_038` (S) | 11 | 9 | 9 | — |
| `W > L` 1450×6000 | 15 | 12 | 12 | — |

Cả 8/8 ca hợp lệ (`checker.py`, `margin_audit ≥ 1,0001 mm`, góc đúng 120/120 và 63/63). Cột tham chiếu `wp22_final_z` lấy từ [rows_wp22_final_z_btc1000_s42.jsonl](../../results/wallpaper_router/rows_wp22_final_z_btc1000_s42.jsonl) chạy 300 s. Bảng local chỉ để kiểm lỗi nhanh (20 s so với 300 s), không phải phép so sánh. Số thật phải đến từ wave GHA H2H. Kết quả: [results/stage2_local_30s.json](results/stage2_local_30s.json), ảnh: [results/stage2_png/](results/stage2_png/).

### Kết quả GHA seq 2 (`v3lb-dev30-h2h-seq2`, 30 cặp, 300 s × 3 CPU, seed 42)

| Chỉ số | `wp22_final_z` | v3 MVP |
|---|---:|---:|
| Hợp lệ / quá giờ / góc đúng | 30/30 / 0 / 30/30 | 30/30 / 0 / 30/30 |
| Tổng số bộ | 571 | 530 (−41) |
| Độ phủ TB | 84,00% | 76,75% (−7,25 pp) |
| Thắng / hòa / thua | — | 0 / 1 / 29 |

Khe nhỏ nhất 1,005998–1,006000 mm, wall 290,2–290,8 s, build Rust 7–14 s. Ca hòa: `set_000465` (34 = 34, tìm ra ở 10,1 s). Thiếu 1 bộ: `set_000347`, `set_000836`, `set_000357`. **Nghiệm tốt nhất đến trước 15 s ở 27/30 ca**: ~275 s còn lại chỉ là dựng lại từ đầu (1.000–1.400 lượt), nên thêm thời gian không giúp bản MVP. Nguồn: [sync/GHA_FEEDBACK_seq2.md](sync/GHA_FEEDBACK_seq2.md).

**Thử nghiệm phụ: ép nghiệm v3 bằng sparrow (`probe/squeeze_probe.py`, warm start, local 25 s, `tile_v2`/`wallpaper_lib` frozen chỉ đọc):**

| Ca | n | Dài trước | Sau 25 s | Sau 50 s | Cần | `wp22` |
|---|---:|---:|---:|---:|---:|---:|
| `set_000532` | 20 | 5959 | 5577 (−6,4%) | — | ≤ 6000 | 22 |
| `set_000532` | 22 | 6586 | 6232 | 6180 | ≤ 6000 | 22 |
| `set_000836` | 33 | 6257 | 6056 | — | ≤ 6000 | 33 |

Kết luận tạm: sparrow ép nghiệm v3 được 6–7%, đưa v3 về gần mức `wp22` nhưng chưa vượt trong 50 s. Ghim khối lưới (`pin_first_n`) bị spyrrow từ chối warm start (chưa rõ lý do); chưa dùng hướng này trong solver.

### Wave GHA đề nghị (seq 1)

| Config | Job | Run tag |
|---|---:|---|
| [gha/config_dev30_v3_h2h.json](gha/config_dev30_v3_h2h.json) | 30 cặp (v3 vs `wp22_final_z`, 300 s × 3 CPU) | `v3lb-dev30-h2h-seq1` |
| [gha/config_dev30_v3.json](gha/config_dev30_v3.json) | 30 đơn (chỉ v3) | `v3lb-dev30-seq1` |

## Stage 3 — Ablation từng đòn (local 30 s, 8 ca DEV30, chấm lại bằng `checker.py` + `margin_audit` + góc)

Chẩn đoán từ PNG (`render_png.py`, tô màu theo loại mảnh) trên `set_000532`: lõi khối lưới `P2` khít (~89%), chỗ mất nằm ở dải trên, tam giác mép dưới, và mảnh vừa do phần lấp đặt thành cột rời phía phải. Bốn nhánh làm song song (mỗi nhánh 1 worktree), số dưới đây chạy nối tiếp baseline và biến thể trong cùng phiên.

| Đòn | Mã | Tổng n (8 ca) | Kết luận |
|---|---|---:|---|
| Bản Stage 2 (`lattice_fill` + `grid_fill`) | — | 141 | mốc |
| Mọi loại lớn thành khối nối tiếp theo X (`V3_NB=5`) | `strat_lattice.rs` | 139 | **bỏ** |
| **Lấp mới:** khóa `x0 − 30·số tiếp xúc` + ưu tiên lỗ trong phần đã dùng cho mảnh ≤ 0,8 mảnh lớn nhất | `fill.rs` | **143** (`grid_fill` 131 → 137) | **giữ, mặc định** |
| Xếp chồng làn theo tỉ lệ bộ (`Y-Band` LP + sinh cột) | `yband.rs`, `strat_stack.rs` | 140 một mình, 141 trong portfolio | chưa thắng; chờ GHA 300 s |
| Ruin-and-recreate đuôi, dựng trong dải `1,12·L` | `compact.rs`, `strat_rr.rs` | 141 | chưa thắng; chờ GHA 300 s |
| Sau khi gộp: mặc định (`lattice_fill` + `grid_fill`, fill mới) | — | **143** | bản gửi GHA seq 3 (mặc định) |
| Sau khi gộp: cả 4 chiến lược (fill mới) | — | 142 | hợp lệ 8/8; `lattice_rr` cho nghiệm tốt nhất ở 4/8 ca |

**Vì sao xếp chồng làn chưa thắng:** chiều dài kế hoạch LP ngắn hơn chiều dài thật 10–12% (ví dụ `set_000532`, n=20: kế hoạch 5359 mm, thực tế ~5950 mm). Nguyên nhân: mép trái/phải của làn `P2` mảnh lớn răng cưa 650–860 mm, lớn hơn chu kỳ lưới `dx` 360–500 mm, nên hai khối khác loại chỉ ăn khớp một phần ở chỗ nối. Muốn `set_000532` đạt 22 bộ như `wp22` thì phần hao ở đầu làn phải dưới 2%; hiện là ~11%.

**Vì sao R&R chưa thắng:** với mục tiêu N+1, bản dựng trong dải dài vượt `L` trung bình 399 mm; R&R rút được trung bình 74 mm và chỉ khép được 4/154 lần (lát cắt 2 s ở ngân sách 20 s; ở 300 s lát cắt ~24 s).

**Kiểm đề Chung kết (S3-D, `finals_smoke.py`, 30 s):** 27 job (THANH10, RG2 Z/B/S khổ 12–15 m, mảnh tròn, `W > L`, `tilt` 1/2) + 12 đề lạ + 30 lượt seed: **tất cả hợp lệ**, góc đúng luật, không lỗi solver. So với `wp22` 300 s trên 17 ca RG2: bằng 7, kém 1 bộ 10 (20 s so với 300 s, không cùng điều kiện).

**Ablation 300 s trên GHA (seq 3, `v3lb-dev30-abl-seq3`, 120 job đơn, 120/120 hợp lệ, 0 quá giờ, góc đúng 120/120):**

| Bản (30 ca DEV30, seed 42) | Tổng n | Độ phủ TB | so với mặc định | so với `wp22` (571, 84,00%) |
|---|---:|---:|---|---|
| MVP seq 2 (fill cũ) | 530 | 76,75% | — | 0 / 1 / 29 |
| Mặc định (fill mới) | 535 | 78,03% | — | 0 / 2 / 28 |
| **`+stack_fill`** | **539** | **78,56%** | **4 thắng / 26 hòa / 0 thua** | 0 / 4 / 26 |
| `+lattice_rr` | 533 | 77,70% | 0 / 28 / 2 | 0 / 1 / 29 → **bỏ** |
| `+stack_fill+lattice_rr` | 536 | 78,07% | 3 / 25 / 2 | 0 / 2 / 28 |

`stack_fill` hòa `wp22` ở `set_000056`, `set_000357`, `set_000650`, `set_000771`. Nguồn: [sync/GHA_FEEDBACK_seq3.md](sync/GHA_FEEDBACK_seq3.md).

**Mép khối răng cưa (S4-C, đã gộp, bật mặc định):** "khóa kéo hàng" (mỗi hàng lưới được dời một bản sao về đầu/đuôi theo bước `u`, vẫn giữ khớp với hàng trên/dưới, mọi bước qua `can_place`) + quấn hàng theo `min x` thật của bản sao đầu. Local 30 s, 8 ca: `lattice_fill` 143 → 145, **`stack_fill` 140 → 147** (`wp22` 300 s: 153). Chấm điểm khối hữu hạn và cắt đầu khối: không thắng, tắt.

**Kết quả GHA seq 4 (`v3lb-dev30-hyb-seq4`, 30 cặp bản lai vs `wp22_final_z`, 300 s × 3 CPU):**

| Chỉ số | `wp22` | bản lai v3 |
|---|---:|---:|
| Hợp lệ / quá giờ / góc | 30 / 0 / 30 | 30 / 0 / 30 (1 ca 301,1 s > 300) |
| Tổng số bộ | 570 | 564 |
| Độ phủ TB | 84,00% | 82,38% (−1,48 pp; seq 3: −5,44 pp) |
| Thắng / hòa / thua | — | **2 / 20 / 8**, không ca nào thua 2 bộ |
| `max(wp22, v3)` | — | 572 bộ, 84,04% (+0,18 pp) |

Thắng: `set_000153` 28 → 29 (sparrow ép 29 bộ còn 5973,6 mm), `set_000465` 34 → 35 (pha A v3 tự đạt 35). Nguồn nghiệm tốt nhất: v3 18 ca, sparrow 12 ca. 7/8 ca thua chỉ còn thiếu 7,6–59,4 mm (`set_000745`: 6007,6 mm). Nguồn: [sync/GHA_FEEDBACK_seq4.md](sync/GHA_FEEDBACK_seq4.md).

**Kết quả GHA seq 5 (`v3lb-dev30-hyb-seq5`, bản lai sau 4 sửa):** 30/30 hợp lệ, 0 quá giờ, **30/30 trong 300 s** (wall 214,5–296,1 s), góc đúng 30/30, khe nhỏ nhất 1,0006 mm. So với `wp22`: **1 thắng / 24 hòa / 5 thua**, 567 vs 571 bộ, **82,99% vs 83,95% (−0,96 pp)**, `max(wp22, v3)` 572 bộ (+0,08 pp). SLP khép `set_000745` (6000,98 → 5999,73 mm, n = 22); điểm khởi đầu thứ 2 cứu `set_000432` (n = 30); `set_000465` giữ 35 (+1). 5 ca thua còn thiếu 52–85 mm; 4/5 chưa từng đổi điểm khởi đầu. Nguồn: [sync/GHA_FEEDBACK_seq5.md](sync/GHA_FEEDBACK_seq5.md).

**Kết quả GHA seq 6 (`v3lb-btc60-hyb-seq6`, `BTC60 × 2 seed` = 120 cặp bản lai vs `wp22`):** 120/120 hợp lệ, 0 quá giờ, 120/120 trong 300 s (216,6–296,3 s), góc đúng 120/120, khe nhỏ nhất 1,0006 mm.

| Phần | Cặp | Thắng / hòa / thua | `wp22` | bản lai | `max(wp22, v3)` |
|---|---:|---|---:|---:|---:|
| Toàn bộ | 120 | 5 / 73 / 42 (không ca nào ±2) | 84,19% | 82,49% (−1,69 pp) | 84,33% (+0,14 pp) |
| DEV30 | 60 | 2 / 38 / 20 | 84,02% | 82,25% | 84,12% (+0,09 pp) |
| UNSEEN30 | 60 | 3 / 35 / 22 | 84,35% | 82,73% | 84,54% (+0,19 pp) |

Thắng: `set_000591` (+4,11 pp), `set_000753` × 2 seed (+3,65 pp), `set_000153` (+2,96 pp), `set_000465` (+2,52 pp). 20/42 ca thua còn thiếu ≤ 60 mm, 5 ca ≤ 25 mm (ít nhất 5,6 mm). Ca chưa tinh chỉnh (UNSEEN30) không kém DEV30, nên chưa thấy học thuộc DEV30. Nguồn: [sync/GHA_FEEDBACK_seq6.md](sync/GHA_FEEDBACK_seq6.md).

**Sửa cho seq 7:** SLP chạy cả sau đợt ép cuối (trước đây bị bỏ qua khi còn < 12 s, nên 5 ca thiếu 5,6–24,2 mm không được thử); sửa mảnh tròn bị sparrow từ chối (phóng bán kính bằng đa giác 32 cạnh của spyrrow ở pha B; local `rg2_023` B tròn 7 → 8). **seq 7 = `RealGarment v2` (93 cặp vs `Finals v2.6`)**.

**Sửa cho seq 6:** đổi điểm khởi đầu sớm hơn (sau ≥ 2 đợt, lợi < 20 mm, còn > L + 30 mm; hoặc sau 1 đợt còn > L + 150 mm), dựng điểm mới 15 s; lõi Rust thêm S5-A (xếp làn ít chỗ nối: kế hoạch LP + chi phí chỗ nối + làn dài hết dải; local 8 ca: 148). **seq 6 = `BTC60 × 2 seed` (120 cặp vs `wp22`)** để đo trên ca chưa tinh chỉnh.

**Sửa cho seq 5:** dừng sớm hơn 9 s (thay 6 s); khi còn thiếu ≤ 25 mm thì chạy bộ tinh chỉnh SLP (`bolt_z300/slp_compact.py`, chỉ import); khi một điểm khởi đầu hết tiến (2 đợt, đợt sau lợi < 25 mm) thì dựng điểm khởi đầu mới (seed khác, tấm dài hơn 15%); khi đã được n0+1 mà bố cục pha B hết bộ thì thêm 1 bộ các mảnh góc 0 (không dừng sớm như `set_000772` còn 122 s).

**Bản lai `v3_hybrid.py` (seq 4):** pha A = v3 thuần (~30 s, ghi ngay nghiệm hợp lệ n0); pha B = Rust trên tấm dài `L·(n0+1,6)/n0`, hẹp `W−1` (để sparrow có khe theo `y`) → bố cục ≥ n0+1 bộ; pha C = sparrow ép (warm start, hàm `squeeze_placed_spyrrow_tight_y` của `wp22`, chỉ import) n0+1 bộ về `≤ L` theo từng đợt 60 s, chấm lại bằng `checker` + `margin_audit` + góc trước khi ghi; được thì thêm 1 bộ (xếp cột sau đuôi) và ép tiếp. Local 60 s (`set_000836`, n0=32): 33 bộ ép từ 6300 → 6086 mm (cần 6000); `set_000465` (n0=34): 35 bộ → 6186 mm. Kiểm trong payload GHA dựng lại (`gha/local_dryrun.py --entry-only`): import đúng, hợp lệ, `best_next_len` ghi vào sự kiện `done`.

## Nhật ký quyết định

| Ngày | Quyết định | Lý do |
|---|---|---|
| 26/12 | Crate chỉ phụ thuộc `serde_json`, luồng dùng `std::thread` | build lạnh nhanh trên runner GHA và Windows, ít RAM khi nhiều build chạy cùng lúc |
| 26/12 | Lưới bit chỉ đề xuất vị trí; mọi quyết định hợp lệ là hình học `f64` chính xác | tránh thuế sai số lưới (đòn 1) |
| 26/12 | GHA seq 1 hỏng 30/30 (`rc=1` sau 0,16 s): `v3_wrapper.load_graders` chỉ tìm `bs_pair_runner.py` trong `experiments/wallpaper_router/`, còn payload GHA để file này ở gốc. Sửa: tìm cả gốc payload và `frozen/` (`V3_FROZEN_DIR`), nhận `V3_RUST_BIN`; thêm test dựng payload phẳng + `gha/local_dryrun.py` (chạy thử đúng cách workflow dựng: `set_000153` hợp lệ, n=26 ở 20 s). Gửi lại seq 2 | build Rust trên Linux đã chạy tốt (TB 9,9 s); `wp22_final_z` 30/30 hợp lệ, 570 bộ, TB 83,85% |
| 26/12 | Ablation: đặt mọi loại lớn thành khối nối tiếp theo trục X (`V3_NB=5`): tổng 139 so với 141 (8 ca, 30 s) | khối cắt theo `W` để trống dải trên và mép răng cưa giữa khối; cần xếp chồng làn theo `Y` (Stage 3) thay vì thêm khối |

## Stage 4 (seq 8): Finals v3.0 portfolio (`finals_v3.py`)

GHA seq 7 (RG2, 93 cặp): v3_hybrid 0W/69T/24L so với Finals v2.6 (76,83% so với 79,33%); vòng tròn 7/7 hòa. Kết hợp seq 6 (BTC60: 5W/73T/42L) cho thấy v3 chỉ hơn ở Mode Z ub cao.

`finals_v3.py` (cùng CLI với `v3_hybrid.py`):
- Mode B/S hoặc Mode Z với ub < 12: chạy nguyên Finals v2.6 (`finals_solve.py`), không hồi quy.
- Mode Z với ub >= 12: cánh 1 = `v3_hybrid` 85 s (pha A 28 s + squeeze), cánh 2 = `finals_solve.py` (wp22_final_z) với thời gian còn lại; chấm cả hai bằng checker + margin_audit + orientation, lấy max(n), hòa thì lấy cánh champion.
- Biến môi trường: `V3_FV3_ARM1_S` (85), `V3_FV3_Z_UB_MIN` (12), `V3_FV3_RESERVE_S` (9).

Kiểm tra cục bộ: pytest 70 pass, 1 skip; cargo test 83 pass; smoke 30 s `set_000591` hợp lệ (n=20, chỉ cánh v3 do ngân sách 30 s quá ngắn cho cánh champion). Cánh champion chưa chạy cục bộ vì máy không có spyrrow; GHA sẽ kiểm.

seq 8: `btc60_v3_h2h` 120 cặp, `--v3-entry finals_v3.py` đối đầu wp22_final_z 300 s, run_tag `v3lb-btc60-fv3-seq8`.
