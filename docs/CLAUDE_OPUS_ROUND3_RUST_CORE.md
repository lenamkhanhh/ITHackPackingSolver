# Research Brief Vòng 3 cho Claude Opus — Đột phá Lõi Rust trên nền `jagua-rs` / `sparrow`

**Cập nhật:** 2026-12-24 · **Mốc nền `origin/main`:** `56ed272` (`wp22_final_z`)  
**Phân công 2 luồng song song:**
- **Luồng 1 (Bạn + Claude Opus — Tài liệu này):** Đột phá kiến trúc **trong lõi Rust** (chạy trực tiếp trên kernel hình học `jagua-rs` / `sparrow`) để vượt trần lưới góc rời rạc và trần nén cuối của `sparrow`.
- **Luồng 2 (Đội GHA + Antigravity):** Mài dũa, cứu ca thua `V1-tile` & tối ưu nhóm sát mép `≤ 25 mm` trên nền `wp22_final_z`, đồng thời chạy toàn bộ benchmark E2E trên cụm GitHub Actions (bên Opus **không** chạy benchmark nặng trên máy cá nhân).

---

## 0. Mốc nền hiện tại đã xác thực trên `origin/main` (`56ed272`)

Toàn bộ kết quả Vòng 1–2 đã merge lên `main`. Bản vô địch hiện tại là **`wp22_final_z`** (`tight_y_rescue` + `clean_flat_guard` + `wall_override=2.0 pp` + `rem_rebuild_quick` của Opus + `safe_deadline`):

| Bộ đánh giá sạch (`300s × 3 CPU`, `checker.py` `532d81a2...`) | Cặp / Ca | W / T / L (≥−2) | `ΔN` | Base → `wp22_final_z` | `Δcov` · 95% CI (`P>0`) |
|---|---:|---:|---:|---:|---|
| **`BTC60` × 6 seed** *(3 gốc + 3 mới)* | **359** | **`44 / 305 / 10` (`0`)** | **`+34`** | `83.7885% → 84.2079%` | **`+0.4194 pp`** (`P>0=100.00%`, `fP>0=99.96%`, dương 6/6 seed) |
| **`BTC-1000` đầy đủ** *(seed 42 vs `V1-300s`)* | **1.000** | **`112 / 855 / 33` (`0`)** | **`+79`** *(19.379→19.458)* | `83.6138% → 83.9298%` | **`+0.3160 pp`** (`[+0.213, +0.420]`, `P>0=100.00%`, `0` TO, `0` inv) |
| **`Mini Garment v2` · Mode Z** *(18 rập thật × 3 seed)* | **54** | **`3 / 51 / 0` (`0`)** | **`+3`** | `83.1777% → 83.5558%` | **`+0.3780 pp`** (`P>0=95.48%`, `0` thua) |
| **`Mini Garment v2` · Mode B khóa `0°`** *(vs `flat_only`)* | **54** | **`7 / 46 / 1` (`0`)** | **`+6`** | `80.9092% → 81.7166%` | **`+0.8075 pp`** (`P>0=98.88%`, Group C **`6W/0L, +2.29 pp`**) |
| **`DEV30` Grainline Tilt `±2°`** (`wp22_flat_tilt2`, `safe_deadline`) | 180 | S: `27/63/0` · B: `17/71/2` | S: `+27` · B: `+15` | S: `78.03%` · B: `81.07%` | S: **`+1.5021 pp` (`100%`)** · B: **`+0.6815 pp` (`99.98%`)** |

**Những hướng ĐÃ BÁC BỎ ở Vòng 1–2 (KHÔNG LẶP LẠI):**
- `Fixed-Box` (`0/33`), `Direct Full-n`, `2×32s multi-start + rem_tax`, `Phase 4 SLP 4s → 10s` (`0/180`), `univ_pincap`, `flat_multi_k`.
- Opus Vòng 1–2 đã bác bỏ: `Pair Super-Piece (G1)`, `include_long_edge (G2/E3-Z)`, `gap 1.003` đơn lẻ (`2c`), `Scout-and-Yield (E4)`, `B/S multi-start (E1)`, `B/S direct strip (E2)`, **`wp22_bigfirst`** (GHA Group C: `1W/33T/2L`, `−0.17 pp`, tied `+32.9 mm` — **NO-GO**), **`wp22_cavity`** (GHA H2H `0W/12T/0L`, `0/11` sửa thành công, `−111` đến `−574 mm` dài hơn — **NO-GO**).

---

## 1. Luật đỏ tuyệt đối (5 Red Laws)

1. **KHÔNG SỬA** `checker/checker.py` (`SHA-256: 532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`), `solver/safety.py` (`margin_audit >= 1.0001 mm`), `solver/solve.py`, `experiments/hybrid_v1/`, `experiments/bolt_z300/*`, hoặc `bench/splits/manifest.jsonl`.
2. **KHÔNG MỞ / KHÔNG DÙNG** `bench/data/locked/`, `test_locked`, hoặc `bench/data/val/` (holdout). Mọi probe local **chỉ dùng `DEV30` (`bench/data/dev/`) và `Mini Garment v2` (`bench/data/mini_garment/`)**.
3. **KHÔNG DÙNG** dữ liệu nhân tạo cũ (Vinh `lt_*`, BoundStress, NestBench).
4. **KHÔNG chạy benchmark 300s dài trên laptop** — chỉ chạy micro-probe 10–30 s trên 3–6 ca `DEV30` / `Mini Garment v2` + unit test; mọi đánh giá 300s do đội GHA chạy.
5. **Mọi variant mới đều là opt-in** (tên tiền tố `wp23_*`), giữ nguyên 100% hành vi mặc định của `wp21_*` và `wp22_final_z`, chạy trên nhánh mới `research/wp23-opus-rust-core` (tách từ `main` `56ed272`).

---

## 2. Tại sao cần Đột phá Lõi Rust — và KHÔNG nên viết NFP từ con số 0

Trên `BTC-1000`, mật độ lõi thực của `wp22_final_z` đã là **`87.10%`**, nhưng còn tới:
- **`70 / 1.000` ca** chỉ lố `≤ 25 mm` (`+0.304 pp` trần lý thuyết),
- **`132 / 1.000` ca** chỉ lố `≤ 40 mm` (`+0.571 pp` trần lý thuyết),
- **`186 / 1.000` ca** chỉ lố `≤ 60 mm` (`+0.798 pp` trần lý thuyết).

**Hai nút cổ chai vật lý của `sparrow` hiện tại mà Python router không thể vượt qua:**
1. **Lưới góc rời rạc (Discrete Rotation Grid):** Trong toàn bộ giai đoạn Explore/Compress, `sparrow` chỉ duyệt một tập hữu hạn góc rời rạc (`8` hoặc `16` góc đều) — mất hoàn toàn khả năng lồng chéo chính xác giữa hai đa giác lõm lệch nhau `3°–17°`.
2. **Thiếu bộ tối ưu Warm-Start góc liên tục ở tốc độ Rust:**
   - Python `HiGHS SLP` (`experiments/bolt_z300/slp_compact.py`) chỉ tuyến tính hóa bước rất nhỏ (`±1°`) trong 4 giây Python → hầu như không tháo được kẹt hình học lớn hơn `2–5 mm`.
   - `wp22_cavity` thất bại (`−111` đến `−574 mm`) vì tháo mảnh xếp cột sang phải (cold-start) khiến `sparrow` không nén lại kịp dải đã ép sát `6030 mm`.

**LƯU Ý KIẾN TRÚC QUAN TRỌNG:** **KHÔNG viết lại Minkowski-sum NFP / collision kernel từ số 0 bằng Rust** (rủi ro cao chậm hơn `jagua-rs` 10–50× và bug hình học). Kernel hình học **`jagua-rs`** (đã đi kèm trong `spyrrow v0.10.0` / `sparrow b8ef0331`) **đã hỗ trợ góc xoay thực liên tục `f64` (`DTransformation`) và kiểm va chạm CDE/quadtree siêu nhanh bằng SIMD!** Hãy tận dụng trực tiếp `jagua-rs` / `sparrow` qua cơ chế vá sạch giống [experiments/bigjump_v3/patch_spyrrow_bigjump.py](../experiments/bigjump_v3/patch_spyrrow_bigjump.py).

---

## 3. Ba mũi nhọn nghiên cứu Rust cho Claude Opus (Xếp theo ưu tiên)

### Mũi nhọn 1 (Ưu tiên cao nhất — Tiềm năng lớn nhất): **Rust Warm-Start Continuous-Angle Compactor / Polisher (`continuous_compact.rs`)**

**Ý tưởng:**
- Đầu vào: Một dải `N+1` hợp lệ đã được `wp22_final_z` ép sát mép (vd `6005–6060 mm`), giữ nguyên **100% vị trí khởi tạo (warm-start)** — tuyệt đối không phá ra cột!
- Trong Rust (dùng trực tiếp `jagua-rs` CDE collision detection + overlap penalty của `sparrow` hoặc exact distance / separation):
  1. **Co nhẹ biên phải `L_target`** theo từng bước nhỏ (`−2` đến `−5 mm` mỗi bước, hoặc co dần về `L = 6000 mm`).
  2. Chạy **Continuous-Angle Local Search / Simulated Annealing / Nelder-Mead / Multi-Piece Micro-Shake** cho phép mọi mảnh (hoặc chỉ các mảnh đang va chạm + láng giềng 1–2 hop trong CDE) thay đổi **liên tục `(dx, dy, dθ)`** (`dθ ∈ [-12°, +12°]` ở Mode Z; `dθ = 0` hoặc `[-tilt, +tilt]` ở Mode B/S) — tốc độ hàng chục đến hàng trăm nghìn đánh giá/giây!
  3. Khác hoàn toàn với `sparrow::Separator` ở chỗ: **không bị trói vào lưới góc rời rạc** (chỉ cần giữ luật `OrientationPolicy` của Mode Z/B/S) và **tập trung toàn bộ CPU vào vùng va chạm + truyền lực sang trái/phải**.
- **Cổng Go/No-Go local (trước khi viết variant GHA):**
  - Lấy **5–8 dải sát mép thật (`6010–6060 mm`)** từ `DEV30` (vd `set_000384`, `set_000650`, `set_000850`, `set_000153`, `set_000879`, lấy từ log/smoke `wp22_final_z`).
  - Trong **15–20 giây** (1–3 CPU), `continuous_compact.rs` phải:
    1. **KHÔNG BAO GIỜ làm dài thêm** (luôn trả về `extent_out <= extent_in`),
    2. Qua **100% `checker.py` + `margin_audit >= 1.0001 mm`**,
    3. Rút ngắn thực được **`≥ 10–25 mm` trên ≥ 40% số dải sát mép** (và thực sự kéo ít nhất `1–2` dải `> 6000 mm` xuống **`≤ 6000.0 mm`**!).
  - Nếu chỉ rút được `0–3 mm` (tương đương `SLP HiGHS` hiện có): ghi **NO-GO** và chuyển ngay sang Mũi nhọn 2.

---

### Mũi nhọn 2: **Geometry-Aware / Adaptive Angle Discretization & 2-Stage Angle Refinement trong Rust `sparrow`**

**Ý tưởng:**
- Kiểm tra sâu trong source `sparrow b8ef0331` xem `allowed_orientations` của mỗi mảnh (`Item`) được truyền vào `LBFBuilder` / `Separator` / `SampledEvaluator` ra sao.
- Hiện tại ở Mode Z, `tile_v2.py` truyền góc rời rạc cố định hoặc `continuous` nhưng `sparrow` tự lấy mẫu đều (vd `0°, 45°, 90°, ...` hoặc `16` góc đều).
- Thử nghiệm 2 cơ chế **ngay trong Rust / per-piece**:
  - **(2a) Geometry-Aware Angle Set cho từng mảnh:** Bổ sung góc cạnh dài nhất (`min-area bounding box` / top-2 longest edges + hướng ngược `180°`) + tinh lưới cục bộ quanh góc tối ưu từ Phase 1A (vd: sau Phase 1A biết mảnh `i` nằm quanh `θ*`, Phase 2 tập trung lưới `[θ* − 15°, θ* + 15°]` bước `2°` thay vì rải đều `360°`!).
  - **(2b) Phục hồi 2-mảnh cặp lồng nhau (Warm-Start Sub-Window Local Swap trong Rust):** Thay vì tháo cả nửa phải như `wp22_cavity`, chỉ chọn **1 cụm nhỏ `6–12` mảnh cục bộ quanh lỗ trống lớn nhất** (giữ nguyên mọi mảnh khác cố định, **warm-start** và cho trượt dần biên phải vào sau khi cụm đó khít hơn).
- **Cổng Go/No-Go local:** Trên 5 ca `DEV30` (20–30 s/lượt, 3 seed), phải cải thiện mật độ tile `p1/p2` hoặc rút ngắn dải `≥ +0.30 pp` / `≥ −10 mm` so với cấu hình góc hiện tại của `wp22_final_z`, với thời gian build/chạy tương đương (không làm chậm `sparrow` quá `1.3×`).

---

### Mũi nhọn 3 (Bonus chiến lược cho Chung kết thực tế — làm nếu Mũi 1–2 xong sớm hoặc NO-GO): **Rust Per-Piece Orientation & Multi-Size Ratio-Bundle Readiness**

- Kiểm tra đảm bảo `periodic.rs` (`p1`), `periodic_p2.rs` (`p2`), và `continuous_compact.rs` hỗ trợ sạch **luật góc riêng từng mảnh** (`allowed_angles[piece_id]`, ví dụ thân khóa `{0°, 180°}`, túi/cổ tự do `360°` hoặc `{0°, 90°, 180°, 270°}`) mà không phá khóa góc `ori_ok = 100%`.
- Thiết kế thử nghiệm trên `Mini Garment v2` Group B/C xem việc khóa `0°/180°` thân + mở xoay chi tiết nhỏ cho bao nhiêu `+pp`.

---

## 4. Quy trình bàn giao để đội GHA bench ngay

1. Làm việc trên nhánh mới **`research/wp23-opus-rust-core`** (tách từ `main` `56ed272`).
2. **Commit 1 (Probe & Go/No-Go):** Đặt toàn bộ mã đo/probe và báo cáo ngắn vào `experiments/wp23_opus_rust/` (`REPORT.md` + log probe JSONL + kết quả `checker_sha.json`). Chỉ tiến sang Commit 2 nếu vượt cổng Go/No-Go rõ ràng!
3. **Commit 2 (Opt-in Variant + GHA Wave Config):**
   - Tích hợp sạch qua `experiments/bigjump_v3/patch_spyrrow_bigjump.py` (không phá `build_spyrrow_bigjump.sh` trên Ubuntu 24.04 — nhớ kiểm tra Rust compiler warnings/errors sạch!).
   - Thêm variant opt-in **`wp23_<ten>`** xây **trực tiếp trên nền `wp22_final_z`** (giữ đủ `tight_y_rescue`, `clean_flat_guard`, `wall_override_pp=0.020`, `rem_rebuild_quick`, `safe_deadline`), không đổi bất kỳ variant cũ nào.
   - Kèm unit test Python/Rust đầy đủ + file `config_wp23_*.json` (12–36 cặp trên `DEV30` hoặc `Mini Garment v2`, seed mới) để đội GHA chỉ cần `merge → prepare → dispatch → watch` trong 11 phút là có verdict E2E!
