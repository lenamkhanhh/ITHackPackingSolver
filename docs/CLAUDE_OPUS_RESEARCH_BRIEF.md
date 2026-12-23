# Research, Big-Jump Feasibility & Mini Real-Garment Suite Brief (Handoff cho Claude Opus)

> **Dành cho Claude Opus / Nhóm Nghiên cứu & Tạo Test (không có GitHub Actions):**  
> Tài liệu này là **bản đặc tả đầy đủ duy nhất** để bạn:
> 1. Nắm trọn toàn bộ thuật toán đã cài, kết quả đo thực nghiệm **thuần BTC** (đã loại bỏ hoàn toàn các tập tổng hợp nhân tạo out-of-meta), trần vật lý, và danh sách các hướng đã thử & bác bỏ.
> 2. **Tạo & kiểm định nghiêm ngặt** bộ dữ liệu **Mini Real-Garment Suite (`15–18` bài rập may thật)** qua đủ **6 Validation Gate + vòng lặp kiểm tra trực quan (visual loop)** để đảm bảo sát thực tiễn Chung kết 100%.
> 3. **Nghiên cứu sâu, phản biện & đánh giá khả thi** các hướng **Big-Jump còn sót lại** (Mode Z, Mode B, Mode S, đa size), kiểm chứng nhanh ở quy mô mini tại local, rồi bàn giao nhánh sạch sang đội chạy benchmark **11 tài khoản GitHub Actions (`192` slot/wave)** đo E2E đầy đủ.

---

## 0. Mô hình phối hợp & Quy tắc bất biến (ĐỌC TRƯỚC KHI LÀM)

### Phân công 2 đội
- **Đội của bạn (Claude Opus + máy cá nhân, không có GHA):**
  - Nghiên cứu lý thuyết, đọc code hiện tại, phản biện giả thuyết và **chấm điểm khả thi** các hướng Big-Jump mới.
  - Xây dựng & kiểm định **Mini Real-Garment Suite (`15–18` bài rập may thật)** theo quy trình **6 Validation Gate**.
  - Cài đặt prototype thuật toán sạch, viết unit test + chạy **mini sanity check cục bộ** (nhanh `3–10 phút`, chỉ trên `3–5` bài tiêu biểu để xác nhận cơ chế chạy đúng & có tín hiệu dương).
  - Đẩy lên **feature branch riêng** kèm báo cáo khả thi để đội bên này bắn benchmark diện rộng.
- **Đội Benchmark (Khánh + bể 11 tài khoản GitHub Actions `192` slot/wave):**
  - Chạy toàn bộ benchmark ghép cặp `300s × 3 CPU` trên `BTC60` (`DEV30` + `UNSEEN_BTC30`), `Mini Real-Garment Suite`, và cuối cùng là `val` BTC.

### 5 Luật Đỏ Bất Biến (KHÔNG BAO GIỜ VI PHẠM)
1. **KHÔNG sửa các thành phần chuẩn:** `checker/checker.py` (`SHA-256: 532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`), `solver/safety.py` (`margin_audit >= 1.0001 mm`), `jagua-rs`, và bộ giải mặc định vòng loại 120s (`solver/solve.py`, `experiments/hybrid_v1/`).
2. **KHÔNG mở hay dùng `bench/data/locked/` hoặc `test_locked`:** Chỉ được đọc/dùng `bench/data/dev/` (phần **BTC**). Tập `val` BTC (`30` bài) giữ nguyên làm holdout cuối, không dùng để tinh chỉnh tham số.
3. **KHÔNG dùng bộ test nhân tạo kiểu cũ (NestBench / tập stress tổng hợp `lt_*`):** Đã chính thức **ngừng dùng (out-of-meta)** vì khác xa phân phối rập may thật (chứa đĩa tròn / thanh chéo giả lập trong khi `60/60` bài BTC đều là đa giác rập may `0%` hình tròn). Không tạo test bằng cách random đa giác nhân tạo!
4. **KHÔNG chạy benchmark nặng `300s` hàng chục bài trên máy cá nhân:** Chỉ chạy unit test (`< 15s`) và mini check (`15–60s` trên `3–5` bài) để xác minh cơ chế & độ hợp lệ.
5. **KHÔNG đẩy trực tiếp lên `main`, KHÔNG in/log/commit khóa bí mật hoặc token.**

---

## 1. Phát biểu bài toán & Thông số kỹ thuật hiện tại

- **Bàn cắt / Tấm vải:** hình chữ nhật `L × W = 6000 × 1500 mm` (diện tích `9.000.000 mm²`).
- **Mục tiêu:** tối đa hóa số **bộ rập hoàn chỉnh nguyên `N`** xếp được (thiếu dù chỉ 1 mảnh = mất trắng cả bộ) → đo bằng tỷ lệ phủ vải `cov = N × kit_area / (L × W)`.
- **Ngân sách chạy:** `300 giây × 3 CPU` (`ubuntu-24.04` khi benchmark E2E).
- **Ràng buộc hình học bắt buộc:**
  - Mọi mảnh nằm trọn trong `[0, L] × [0, W]`.
  - **Cấm lật gương (`det = +1`)** — chỉ cho phép phép dời hình thuận chiều (tịnh tiến + quay).
  - Khoảng cách biên tối thiểu giữa 2 mảnh bất kỳ: **`>= 1.0 mm`** theo `checker/checker.py`, và ngưỡng an toàn nội bộ **`margin_audit >= 1.0001 mm`** theo `solver/safety.py`.
- **3 Chế độ góc quay (Orientation Modes trong `experiments/bolt_z300/orientation.py`):**
  - **Mode Z:** Xoay tự do `360°` (bài toán vòng loại BTC gốc).
  - **Mode B:** Khóa canh sợi 2 chiều `{0°, 180°} ± tilt_deg` (chuẩn quần/áo trơn không tuyết).
  - **Mode S:** Khóa canh sợi 1 chiều `{0°} ± tilt_deg` (vải có tuyết/hoa văn định hướng, cấm lật `180°`).

---

## 2. Toàn bộ thuật toán đã cài & Kết quả đã kiểm chứng (Thuần BTC)

### 2.1. Bản đồ mã nguồn cốt lõi (cần đọc trước khi đề xuất)

| Thành phần | Đường dẫn trên repo | Vai trò & điểm kỹ thuật quan trọng |
|---|---|---|
| **Solver Vô địch Mode Z & Baseline Mode B/S** | `experiments/wallpaper_router/trial_wallpaper.py` | Tri-Symmetry Wallpaper Router (`Flat + p1 + p2`). Mode Z chạy **`wp21_cleanfix`**; Mode B/S chạy **`wp21_flat_only`**. |
| **Thư viện Unroll + ExplPin** | `experiments/wallpaper_router/wallpaper_lib.py` | `unroll_p2_optimal_cut` (`O(N log N)` minimax-cut `φ* ∈ [0, 2P)`), `pinned_core_endcap_flatten_v2` (`expl=6s`), `direct_full_n_solve`. |
| **Rust Engine `p1` + Pinned-Cap** | `experiments/periodic_x/periodic.rs` | Exact **3-copy** Translational Periodic-X (`[-P, 0, +P]`) + `optimize_pinned_cap` (khóa lõi `0.000 mm` drift, rào cứng `free_x_min`) + phục hồi cold-start `LBFBuilder`. |
| **Rust Engine `p2` (5-copy chính xác)** | `experiments/bigjump_v3/periodic_p2.rs` | Exact **5-copy** (`m ∈ {-2..+2}`) 180°-Alternating Periodic-X `(x,y,θ) → (x±P, W-y, θ+π)` trên `jagua-rs` nguyên bản + phục hồi cold-start. |
| **Wrapper `p1` / `p2`** | `experiments/periodic_x/unroll_periodic.py`, `experiments/bigjump_v3/bigjump_lib.py` | Chuyển đổi tọa độ, căn tâm `y_mirror = W` và `y_offset = margin_y - HEIGHT_TRIM/2` (`0` lỗi `y_bounds`). |
| **Patch Rust tổng hợp** | `experiments/bigjump_v3/patch_spyrrow_bigjump.py` | Vá sạch lên `spyrrow v0.10.0 + sparrow b8ef0331` (`--release --features simd`), không đụng `jagua-rs`. |
| **Chính sách góc & Nền Tile** | `experiments/bolt_z300/orientation.py`, `experiments/bolt_z300/tile_v2.py` | **LƯU Ý QUAN TRỌNG:** Phase 1–2 Mode Z hiện chỉ dùng **4–8 góc rời rạc** (`0/90/180/270` + MBR offset, `include_long_edge=False`!). `SEPARATION_BUILD = 1.014 mm`, `SQUEEZE_SEPARATION = 1.009 mm`. |
| **HiGHS Coupled SLP** | `experiments/bolt_z300/slp_compact.py` | Vi nén đồng thời `(dx, dy, dθ)` mọi mảnh ở Phase 4 (`290–294.5s`) khi dư `<= 18 mm`. |
| **Kiểm định Mode B/S** | `experiments/wallpaper_router/bs_pair_runner.py` | Runner đối chứng Mode B/S có kiểm tra góc độc lập `check_orientation_compliance`. |
| **Fixed-Box (ĐÃ BÁC BỎ)** | `experiments/bigjump_v3/fixed_box.rs` | Co affine toàn dải trong hộp `6000 mm` — `0/33` hội tụ, giữ làm tài liệu lịch sử, **không dùng**. |

### 2.2. Kiến trúc dòng chảy `300s × 3 CPU` của `wp21_cleanfix`
1. **`0–3s` Quick Baseline:** Dựng nhanh 1 bộ hợp lệ ghi an toàn xuống đĩa.
2. **`3–68s` Phase 1A (Tri-Symmetry Scout, `65s × 3 CPU`):** Chạy song song **Flat (`CPU0`)**, **`p1` Periodic 3-copy (`CPU1`)**, **`p2` 180°-Alt Periodic 5-copy (`CPU2`)** trên lưới 4–8 góc rời rạc.
3. **`68–96s` Phase 1B (`28s × 3 CPU`):** Nén xoay liên tục `360°` cho cả 3 nhánh `[Flat, p1, p2]`, đo mật độ thực `flat_rho`, `p1_rho`, `p2_rho`.
4. **`96–176s` Phase 2 (Winner-Take-All Routing, `80s × 3 CPU`):**
   - Chọn `sym* = argmax(p1_rho, p2_rho)`.
   - Nếu `wall_rho(sym*) >= flat_rho + 0.65 pp` và `flat_next > 6020 mm`: dồn `2×1-CPU` đào sâu `sym*` + `1-CPU` dựng phần dư / Flat dự phòng.
   - Ngược lại: chạy trọn nhánh Flat (`2-CPU` deep `k1` + `1-CPU` Fused `2k` & Tail).
5. **`176–290s` Phase 3 (Quad-Track Completion, `114s × 3 CPU`):**
   - **Track W:** Trải lõi `p1`/`p2` bằng minimax-cut `φ*` + **Explore-Enabled Pinned-Core End-Cap Flattener (`ExplPin`, `expl=6s`)** chỉ mở khóa phần nắp biên (giữ cứng lõi trái `0.000 mm` drift).
   - **Track B:** Seam-Melt + `whole_fwd` + `180° whole_rev`.
   - **Track A:** Nén nhóm trên kho rời rạc `lib_disc`.
   - **Razor Rescue:** Bước mịn `expl_step = 0.0018` khi dư `<= 18 mm`.
6. **`290–294.5s` Phase 4:** HiGHS Coupled SLP khi dư `<= 18 mm` → Kiểm `checker.py` + `margin_audit >= 1.0001 mm` → Xuất JSON.

### 2.3. Bảng điểm xác thực độc lập (Thuần BTC, ghép cặp 1-1 trên GHA `300s × 3 CPU`)

| Tập & Chiến dịch | Cặp | W / T / L (≥−2) | `ΔN` | Baseline → Trial | `Δcov` · Pair 95% CI (`P>0`) | Ghi chú quan trọng |
|---|---:|---:|---:|---:|---:|---|
| **Mode Z · `wp21_cleanfix` trên `DEV30` (6 seed)** | **180** | **`15 / 160 / 5` (`0`)** | **`+10`** | `83.7773% → 84.0732%` | **`+0.2959 pp` · `[+0.090, +0.534]` (`99.81%`)** | **`0` ca thua trên 29/30 family** (`174` cặp ngoài `set_000153`: `15W/159T/0L`). Toàn bộ **5/5 ca thua dồn ở `set_000153`**! |
| **Mode Z · `wp21_cleanfix` trên `UNSEEN_BTC30` (3 seed)** | **90** | **`14 / 74 / 2` (`0`)** | **`+12`** | `83.7698% → 84.3196%` | **`+0.5497 pp` · `[+0.216, +0.917]` (`99.95%`)** | Tổng quát hóa cực mạnh trên 30 family chưa mở. 2 ca thua: `set_000203` (s42), `set_000138` (s42). |
| **Tổng hợp Mode Z `BTC60` (60 family khác nhau)** | **270** | **`29 / 234 / 7` (`0`)** | **`+22`** | `~83.77% → ~84.16%` | **`0` invalid, `0` timeout, `0` silent fail** | `gap_min_mm = 1.0068 mm` (dư ~`0.0067 mm` trên ngưỡng `1.0001 mm`). **4 family phá trần Oracle 660-run**: `set_000650` (`90.09%`!), `set_000384`, `set_000465`, `set_000155`. |
| **Mode B `{0°, 180°}` (`wp21_cleanfix` vs `wp21_flat_only`)** | 90 | `7 / 70 / 13` (`0`) | `−6` | `80.5573% → 80.1742%` | `−0.3831 pp` (`ori_ok = 90/90`) | `wp21_flat_only` thắng; chưa có thuật chuyên biệt cho Mode B! |
| **Mode S `{0°}` (`wp21_cleanfix` vs `wp21_flat_only`)** | 90 | `2 / 86 / 2` (`0`) | `+0` | `76.6473% → 76.6447%` | `−0.0026 pp` (`ori_ok = 90/90`) | `wp21_flat_only` hòa; chưa có thuật chuyên biệt cho Mode S! |

### 2.4. Trần vật lý & Thuế làm tròn bộ nguyên trên `BTC60` (Rất quan trọng để đặt mục tiêu thực tế!)

Đo chính xác từ `bench/splits/manifest.jsonl` trên **60 family `BTC60` (`dev` canonical)**:
- Trung bình **1 bộ hoàn chỉnh chiếm `5.13%` khổ vải** (trung vị `4.37%`, dải `2.33%–12.24%`), nên thuế lấy phần nguyên `⌊...⌋` ăn tự nhiên `~2.56 pp`.
- Bảng quy đổi **mật độ xếp liên tục đồng đều → độ phủ bộ nguyên TB trên `BTC60`**:
  - Liên tục `86%` → bộ nguyên **`83.68%`**
  - Liên tục `87%` → bộ nguyên **`84.46%`** *(hiện `wp21_cleanfix` ở `~84.2%`, tức lõi liên tục đã đạt `~86.7%`!)*
  - Liên tục `88%` → bộ nguyên **`85.48%`**
  - Liên tục `89%` → bộ nguyên **`86.58%`**
  - Liên tục `90%` → bộ nguyên **`87.16%`**
- **Hàm ý nghiên cứu:** Trên bài `BTC 1k` gốc 1-mẫu, trần thực tế có thể vươn tới của Mode Z nằm ở **`84.8%–85.6%`** (`+0.6` đến `+1.4 pp` nữa — **cực kỳ giá trị**), không có phép màu nhảy lên `88–89%` bộ nguyên vì giới hạn hình học + thuế lượng tử hóa. Trong khi đó, **Mode B (`80.56%`) và Mode S (`76.65%`)** mới chỉ dùng baseline phẳng nên còn dư địa rất lớn!

### 2.5. Danh sách ĐỎ — Đã thử & Bác bỏ (**KHÔNG nghiên cứu lặp lại!**)
1. **Direct Fixed-Box `6000 mm` (`fixed_box.rs`):** `0/33` hội tụ + dễ quá giờ.
2. **Tìm nhóm Frieze 1D thứ 3 không lật gương:** Không tồn tại về mặt toán học (chỉ có duy nhất `p1` và `p2`).
3. **Chia nhỏ Phase 1A thành `2 × 32s` multi-start hoặc thêm phạt `rem_tax` vào gate (`wp21_multistart`):** Thử 150 cặp 5-seed chỉ được `+0.0338 pp` (`P>0 = 60.7%`), làm tụt mật độ lõi `−0.31..−0.47 pp`.
4. **Dùng Periodic `p1/p2` hiện tại cho Mode B `{0°, 180°}`:** Thua `wp21_flat_only` `−0.3831 pp` vì `ExplPin` thiếu xoay `360°` để làm phẳng răng cưa biên.
5. **Exact MILP / CP-SAT cho toàn dải `150–450` đa giác lõm `360°`:** Bất khả thi trong `300s`.
6. **Chạy/tối ưu trên dữ liệu nhân tạo (Vinh / NestBench):** Out-of-meta, chính thức ngừng dùng.

---

## 3. Phân tích sâu dữ liệu hiện có & Dự báo dữ liệu Chung kết thực tế

### 3.1. Hồ sơ hình học chính xác của `BTC60` (từ `bench/splits/manifest.jsonl`)

| Đặc trưng hình học | Min | P25 | Median | Mean | P75 | Max | Nhận xét |
|---|---:|---:|---:|---:|---:|---:|---|
| Diện tích 1 bộ (% tấm `6000×1500`) | `2.33%` | `3.65%` | `4.37%` | `5.13%` | `6.25%` | `12.24%` | Lượng tử hóa bộ nguyên rất mạnh |
| Số mảnh / bộ (`pieces_per_kit`) | `11` | `21` | `26.5` | `25.95` | `32` | `37` | Tổng mảnh thực tế trên bàn: `~250–900` mảnh |
| Số loại mảnh phân biệt (`types`) | `6` | `10` | `13` | `11.97` | `15` | `16` | Đa dạng mảnh lớn + mảnh phụ |
| Độ lồi tối thiểu (`convexity_min`) | `0.417` | `0.417` | `0.833` | `0.718` | `0.876` | `0.906` | Rất nhiều mảnh lõm sâu (nách, cổ, đáy) |
| Số đỉnh tối đa (`vertices_max`) | `73` | `76` | `89` | `84.3` | `89` | `96` | Đường cong rập rời rạc hóa mịn |
| Tỷ lệ mảnh tròn (`circle_frac`) | `0.000` | `0.000` | `0.000` | **`0.000`** | `0.000` | `0.000` | **`0 / 60` bài có hình tròn!** |
| Cận trên diện tích (`area_UB`, số bộ) | `8` | `16` | `22.5` | `22.6` | `27` | `42` | — |

**Phân tách dữ liệu BTC trên repo:**
- `bench/data/dev/` (`BTC60` = `DEV30` + `UNSEEN_BTC30`, canonical BTC): **Được phép dùng để nghiên cứu & phát triển.**
- `bench/data/val/` (`30` canonical BTC): **GIỮ KÍN làm holdout kiểm chứng cuối** (không tune theo `val`).
- `bench/data/test_locked/` (`210` canonical BTC): **CẤM TUYỆT ĐỐI KHÔNG MỞ.**

**Schema JSON chuẩn đầu vào bắt buộc (khớp 100% `checker/checker.py` & `trial_wallpaper.py`):**
```json
{
  "L": 6000,
  "W": 1500,
  "pieces": [
    {
      "id": "piece0",
      "quantity": 1,
      "vertices": [[0.0, 6.687], [12.76, 1.768], ...]
    }
  ]
}
```
*(Đơn vị `mm`, đa giác đơn đóng theo thứ tự đỉnh liên tiếp, không lặp đỉnh đầu ở cuối, không tự cắt.)*

### 3.2. Khoảng trống (Gap) giữa `BTC60` và Đề Chung kết Rập May Thực Tế
`BTC60` rất chuẩn cho bài vòng loại Mode Z, nhưng **thiếu 3 đặc trưng thực tiễn của ngành may** có xác suất cao xuất hiện ở Chung kết:
1. **Canh sợi thật (`0°` grainline) trên rập dài (quần tây, áo khoác, váy dài):** Thân quần dài `950–1150 mm`, đặt thẳng trục `0°` → đánh giá thực chất **Mode S (`{0°}`)** và **Mode B (`{0°, 180°}`)** thay vì khóa góc giả định trên mảnh BTC vốn không chuẩn canh sợi.
2. **Phối nhiều size trong cùng 1 bàn cắt (`Multi-Size Marker`, vd `S:1, M:2, L:2, XL:1`):** Phá vỡ giả định *"mọi bộ giống hệt nhau"* của vòng loại; lúc này mảnh nhỏ của size S phải chui vào hốc lõm của size L/XL.
3. **Rập công nghiệp nhiều mảnh (`20–35` mảnh/bộ: thân lớn + tay + cổ + cạp + nẹp + túi nhỏ)** và/hoặc **khổ vải / kích thước bàn khác `6000 × 1500`**, hoặc **lỗi vải (obstacles)** / **chia bàn (Cut-Order Planning)**.

---

## 4. NHIỆM VỤ 1 CHO CLAUDE OPUS — Tạo & Kiểm định Mini Real-Garment Suite (`15–18` bài siêu sạch)

> **Triết lý:** **Thà có đúng `15–18` bài rập may thật siêu sạch, kiểm duyệt từng bài bằng mắt + toán + baseline**, còn hơn tạo 100 bài bẩn/giả lập làm lệch hướng nhóm thuật toán!

### 4.1. Cấu trúc đúng 3 nhóm (mỗi nhóm `5–6` bài, tổng `15–18` bài)

| Nhóm | Số bài | Đặc điểm bắt buộc | Mục tiêu kiểm chứng |
|---|---:|---|---|
| **Group A · Quần & Áo dài chuẩn canh sợi `0°`** | `5–6` | Rập quần tây/jeans/áo dài tay thật: ống quần `950–1150 mm`, thân áo `600–750 mm`, mọi mảnh xoay sẵn đúng trục canh sợi `0°` dọc theo trục `X` của bàn vải. | Đo thực lực **Mode S (`{0°}`)**, **Mode B (`{0°, 180°}`)** và **Mode Z (`360°`)** trên rập có canh sợi thật. |
| **Group B · Phối nhiều size (`S–M–L–XL`)** | `5–6` | Gộp 1 cụm tỷ lệ thực tế (vd `1×S + 2×M + 1×L`, tổng `1` cụm = `1` super-kit chiếm `8%–18%` tấm vải, hoặc đơn hàng đa size `L = 6000–9000 mm`) từ cùng 1 mẫu rập thật đã nhảy size (grading) tuyến tính chuẩn may mặc. | Kiểm tra khả năng lồng ghép đa size (mảnh nhỏ size S lấp hốc size L) & đo độ suy giảm khi hết lặp 1 mẫu đơn. |
| **Group C · Bộ rập công nghiệp phức hợp (`20–35` mảnh/bộ)** | `5–6` | Áo sơ mi / áo khoác / bộ vest gồm thân trước, thân sau, tay dài, cổ, măng sét, nẹp, cạp, túi lót (`convexity_min <= 0.70`, `50–120` đỉnh/đường cong, chênh diện tích mảnh lớn/nhỏ `> 15×`). | Thử tải tốc độ NFP/GLS & khả năng nhồi mảnh phụ nhỏ vào hốc cong của mảnh chính. |

**Nguồn rập thật được khuyến nghị (CẤM random polygon!):**
- **`GarmentCodeData v2`** (Korosteleva et al., ETH Zurich — bộ rập may tham số hóa chuẩn công nghiệp dạng SVG/JSON có sẵn nhiều loại quần, áo, váy, áo khoác, tay, cổ, kèm kích thước thật theo `cm`/`mm` và canh sợi!).
- **`FittedGenes` / rập DXF-SVG may mặc chuẩn mở** hoặc **ESICUP garment benchmarks** (`trousers`, `shirts`, `albano`, `swim`, `marques`) — **chỉ lấy** nếu chuẩn hóa đúng đơn vị `mm` thực tế, có kiểm định mắt từng mảnh, và tách đúng cấu trúc bộ hoàn chỉnh.

### 4.2. Sáu Vòng Kiểm Định Bắt Buộc (6 Hard Validation Gates) & Vòng Lặp Check

Mọi tệp trong `bench/data/mini_garment/` **BẮT BUỘC** vượt qua đủ **6 Gate** sau mới được chấp nhận:

```mermaid
flowchart TD
    G0["Gate 0: Nguồn gốc thật<br/>GarmentCodeData / DXF-SVG thật<br/>0% random polygon, 0% Vinh/NestBench"] --> G1["Gate 1: Schema & Hình học<br/>Khớp JSON BTC + checker.py<br/>Đa giác đơn, không tự cắt, cạnh >= 0.2mm"]
    G1 --> G2["Gate 2: Kiểm định mm Vật lý<br/>Sheet 6000x1500, quần 950-1150mm<br/>1 bộ = 2.5%-15% vải, mọi mảnh <= 1480mm"]
    G2 --> G3["Gate 3: Visual Inspect Loop<br/>Render PNG bộ rập (kèm thước mm + trục 0°)<br/>Soi bằng mắt: phải ra hình rập may thật!"]
    G3 -- "Lỗi hình/tỷ lệ/canh sợi" --> FIX["Loại bỏ hoặc sửa bước convert<br/>rồi quay lại Gate 1"]
    FIX --> G1
    G3 -- "Đạt mắt" --> G4["Gate 4: Mini Baseline Smoke (local 20-30s)<br/>Chạy wp21_flat_only trên Z / B / S<br/>best_n >= 1, 0 crash, cov trong 74%-87%"]
    G4 -- "Quá dễ >92% hoặc vỡ <65% hoặc n=0" --> FIX
    G4 -- "Đạt chuẩn" --> G5["Gate 5: Đóng băng Manifest & Tách biệt<br/>Lưu bench/data/mini_garment/ + manifest riêng<br/>Tuyệt đối không trộn vào BTC60 / val / locked"]
```

#### Checklist định lượng cho từng Gate (Claude Opus nên viết sẵn 1 script `scripts/validate_mini_garment.py` chạy tự động Gates 1–4):
- **Gate 0 (Provenance):** Ghi rõ nguồn gốc từng file (ID mẫu gốc từ `GarmentCodeData` / bộ rập, phép scale ra `mm`, quy ước trục `0°`) vào trường `metadata` của `bench/splits/mini_garment_manifest.jsonl`.
- **Gate 1 (Schema & Checker):**
  - Đọc được trực tiếp bằng `validate_layout.read_problem()` và `checker/checker.py`.
  - Mọi đa giác `Shapely Polygon.is_valid == True`, `is_simple == True`, diện tích `> 100 mm²`, không trùng đỉnh liên tiếp, không có cạnh siêu ngắn `< 0.1 mm`, `vertices_max` hợp lý (`<= 150` sau khi làm gọn bảo toàn hình học `tolerance <= 0.05 mm`).
- **Gate 2 (Physical Millimeter Sanity):**
  - `L = 6000`, `W = 1500` (trừ trường hợp ghi rõ biến thể khổ vải).
  - Với mọi mảnh: `height_at_0deg <= 1485 mm` và `width_at_0deg <= 5985 mm` (đảm bảo **xếp được ở cả Mode S `{0°}`**!).
  - Tỷ lệ diện tích 1 bộ: `2.5% <= kit_area / (L*W) <= 15.0%` (riêng Group B multi-size bundle cho phép tối đa `22%`).
  - Phân bố số mảnh & độ lõm gần thực tế may mặc (không quá đơn điệu toàn hình chữ nhật).
- **Gate 3 (Visual Inspection Loop):**
  - Script tự xuất ảnh PNG lưới các mảnh của từng bài (ghi rõ `piece_id`, `qty`, kích thước `W×H mm`, mũi tên canh sợi `0° →`, tổng `kit_pct%`) vào `bench/data/mini_garment/previews/`.
  - **Duyệt trực quan từng ảnh:** nhìn vào phải nhận ra ngay thân quần/thân áo/tay/cổ/túi thật, không bị xoay sai canh sợi, không bị đảo trục hoặc vỡ đường cong.
- **Gate 4 (Mini Baseline Calibration — chạy nhanh cục bộ `15–30s/bài`):**
  - Chạy smoke ngắn bằng `wp21_flat_only` (hoặc `V1`) trên cả **Mode Z, Mode B, Mode S**.
  - **Điều kiện qua:** `0` exception, `100%` qua `checker.py` + `margin_audit >= 1.0001 mm` + `check_orientation_compliance == True`, `best_n >= 1` trên cả 3 mode, và độ phủ Mode Z nằm trong dải rập thật **`74%–87%`** (loại ca quá dễ `>92%` hay ca dị `<65%`).
- **Gate 5 (Zero-Leakage & Đóng gói):**
  - Toàn bộ file lưu riêng tại `bench/data/mini_garment/*.json` + `bench/splits/mini_garment_manifest.jsonl`.
  - **Không sửa** `bench/splits/manifest.jsonl` cũ, **không trộn điểm** với `BTC60`.

---

## 5. NHIỆM VỤ 2 CHO CLAUDE OPUS — Nghiên cứu sâu & Đánh giá khả thi các hướng Big-Jump còn lại

Claude Opus hãy đóng vai **nhà nghiên cứu độc lập phản biện sắc bén**: đọc code thực tế ở Mục 2.1, mổ xẻ số liệu trong `results/wallpaper_router/`, rồi **đánh giá khả thi (Go / No-Go + ước lượng lợi ích `Δpp` + rủi ro)** cho **5 trục chưa khai thác dưới đây** (và tự đề xuất thêm trục mới nếu tìm ra hướng toán học chưa nằm trong Danh sách Đỏ!):

### Trục 1 · Mode Z — Ghép cặp / cụm siêu mảnh ở góc tương đối liên tục (`NFP-Optimal Pair/Cluster Super-Pieces`) *(Tiềm năng Big-Jump cấu trúc lớn nhất còn sót lại)*
- **Quan sát từ code hiện tại:** Trong `experiments/bolt_z300/orientation.py`, suốt Phase 1–2 Mode Z, `sparrow` chỉ tìm trên **4–8 góc rời rạc** (`0/90/180/270` + MBR). Hai mảnh cong/tam giác/hình thang không bao giờ được thử lồng khít ở góc tương đối lẻ (vd `17°` + `197°` tạo khối chữ nhật `93%`), còn lúc Squeeze cuối mở `360°` thì topo đã bị khóa.
- **Câu hỏi nghiên cứu cho Claude Opus:**
  1. Nếu trước Phase 1A (trong `1–3s`), ta quét **NFP chính xác ở góc tương đối liên tục `Δθ*`** để tìm 1–3 cặp mảnh lớn (cùng loại đảo `180°` hoặc 2 mảnh bổ trợ trong 1 bộ) có độ đặc bao chữ nhật / giảm diện tích bao lồi vượt trội (`>= +4–6 pp`), rồi đóng gói thành **siêu mảnh cứng** chạy song song làm 1 nhánh cạnh tranh với mảnh lẻ trong `p1/p2/Flat`:
     - Trên `BTC60`, có bao nhiêu family thực sự có cặp mảnh ghép khít vượt trội ở góc ngoài lưới 8 góc? (Kiểm định thẳng bằng script hình học chạy trong `< 60s` trên 60 file `bench/data/dev/set_*.json`!)
     - Lợi ích kép giảm `30–40%` số mảnh (tăng tốc `sparrow` ~2×) có bù nổi việc mất linh hoạt tách mảnh ở biên không?
     - Khác gì với `super_piece.py` cũ từng bị loại ở vòng 120s (cũ chỉ ghép cứng ở góc `0°/180°` không tối ưu `Δθ*` và không chạy song song cạnh tranh trong `p1/p2`)?

### Trục 2 · Mode Z — Nâng cấp lõi Rust `sparrow` & Tinh chỉnh hình học toàn dải
3 ý tưởng kỹ thuật cụ thể cần đánh giá khả thi:
- **2a. Lưới góc thông minh trong `periodic` build:** `orientation.py` đã có sẵn tùy chọn **`include_long_edge=True`** (thêm góc khớp cạnh dài nhất của đa giác) nhưng `trial_wallpaper.py` chưa bao giờ bật! Ngoài ra, tăng từ `8` lên `12–16` góc chỉ riêng cho top 2–3 mảnh lớn nhất (giữ 4 góc cho mảnh nhỏ để không chậm NFP) có đẩy mật độ lõi `p1/p2` lên thêm `+0.5–1.0 pp` không?
- **2b. Full-Strip Ruin-and-Recreate (LNS) / 2-End Elastic Unroll:** Hiện `ExplPin` khóa chết toàn bộ lõi bên trái và chỉ tối ưu `1–2` bộ ở nắp bên phải. Nếu thay vì khóa 1 đầu, ta: (i) tối ưu đồng thời **cả 2 nắp trái & phải** khi unroll `p1/p2`, hoặc (ii) xác định **cửa sổ `x ∈ [x_0, x_0 + W_win]` thưa nhất** trên toàn dải `N` bộ rồi chạy `Pinned-Window` (khóa 2 bên ngoài, mở tự do 360° ở giữa) — có giúp thoát hố cực tiểu của mối nối không?
- **2c. Siết chuẩn biên độ khe cuối (`Precision Final Separation`):** Hiện `gap_min_mm` thực tế trên `270` cặp `BTC60` đang dư tới **`1.0068 mm`** (`SEPARATION_BUILD = 1.014`, `SQUEEZE_SEPARATION = 1.009`), trong khi ngưỡng an toàn chỉ cần `>= 1.0001 mm`. Với ~400–600 mảnh, độ béo dư `~0.006 mm/mảnh` có đang cắn mất `2–6 mm` ở các ca sát mép `+1` bộ không? Hạ dần xuống `1.003–1.004 mm` ở duy nhất bước Razor/SLP cuối (có `checker` + `margin_audit` bảo vệ chặt) đem lại bao nhiêu ca sát mép?

### Trục 3 · Mode Z — Chữa dứt điểm 7 ca thua trên `BTC60` (Zero-Loss Router)
- Trên `DEV30` (180 cặp), **29/30 family không thua 1 trận nào** — toàn bộ **5/5 trận thua rơi vào đúng 1 family `set_000153`**! Cộng thêm 2 trận thua trên `UNSEEN_BTC30` (`set_000203` seed 42, `set_000138` seed 42).
- **Nhiệm vụ cho Claude Opus:** Đọc hình học 3 file `bench/data/dev/set_000153.json`, `set_000203.json`, `set_000138.json` + đối chiếu logic gate Phase 2 trong `trial_wallpaper.py` để chẩn đoán **nguyên nhân gốc** (không overfit theo tên file!): tại sao `wp21_cleanfix` thua ở đúng lớp hình học này (vì `k` chọn sai, gate `+0.65 pp` nhảy sai sang Wall/Flat, hay thiếu thời gian cho Flat)? Đề xuất luật định tuyến tổng quát hóa sạch.

### Trục 4 · Mode B (`{0°, 180°}`) & Mode S (`{0°}`) — Mặt trận gần như còn trắng!
- Trên `DEV30` (180 cặp), Mode B hiện chỉ đạt `80.56%` (`wp21_flat_only`) và Mode S chỉ đạt `76.65%`; `wp21_cleanfix` thua `−0.3831 pp` trên Mode B dù về toán học **`p2` bảo toàn hoàn toàn tập góc `{0°, 180°}`**!
- **Câu hỏi nghiên cứu cho Claude Opus:**
  1. Tại sao `p1/p2` lại thua trên Mode B? (Do thiếu xoay `360°` ở `ExplPin`, hay do tham số `k`/thời gian chia cho periodic làm yếu Flat?)
  2. Dưới Mode S (`1` góc) và Mode B (`2` góc), **tốc độ tính NFP của `sparrow` nhanh hơn `4–8×`** so với Mode Z (`8` góc). Lịch thời gian explore/compress hiện tại được tune cho 8 góc — liệu tăng độ sâu tìm kiếm / multi-basin restart / ghép cặp đầu-đuôi `0°+180°` (đặc biệt trên ống quần/thân áo của Group A trong Mini Garment Suite!) có tạo ra **Big-Jump `+1.0` đến `+2.5 pp`** cho Mode B/S không?

### Trục 5 · Tổng quát hóa Chung kết — Phối nhiều size (`Multi-Size Ratio-Bundle`) & Biến thể đề
- Nếu đề Chung kết cho đơn hàng gồm **nhiều size với tỷ lệ cố định** (vd `S:1, M:2, L:2, XL:1`) hoặc **yêu cầu cắt tối ưu trên nhiều bàn (Cut-Order Planning)**, kiến trúc `p1/p2` & `Flat` hiện tại cần mở rộng thế nào (vd **Cross-Size Periodic Super-Tile**, hoặc giải bài toán 2 tầng *Master Cut-Order LP + Subproblem Nesting*)?

---

## 6. Khung Đánh giá Khả thi & Vòng lặp Kiểm chứng Mini tại Local (Không cần GHA)

Trước khi viết code lớn cho bất kỳ ý tưởng nào, Claude Opus **bắt buộc** lập bảng chấm điểm khả thi:

| Tiêu chí | Yêu cầu đánh giá cụ thể |
|---|---|
| **1. Cơ chế toán/hình học** | Giải thích rõ **tại sao** cơ chế này phá được nút thắt của `wp21_cleanfix` / `wp21_flat_only` (không được trùng Danh sách Đỏ). |
| **2. Bằng chứng định lượng nhanh (pre-check)** | Đo trực tiếp trên `60` file `BTC60` (hoặc `Mini Garment Suite`) bằng script hình học nhẹ (`< 60s`), ví dụ: bao nhiêu `%` bài có cặp siêu mảnh cải thiện `>= 4 pp`? Bao nhiêu bài có `gap` sát mép `+1` bộ? |
| **3. Chi phí thời gian trong `300s × 3 CPU`** | Ước lượng chi phí CPU cụ thể; chỉ ra rõ lấy thời gian từ pha nào (hoặc chạy song song thế nào) mà **không làm yếu nhánh Flat/Wall hiện tại**. |
| **4. Rủi ro hồi quy & Bảo toàn bất biến** | Đảm bảo `0` ảnh hưởng xấu khi không kích hoạt, `100%` qua `checker.py` + `margin_audit >= 1.0001 mm` + `ori_ok` trên Mode B/S. |
| **5. Dự báo `Δpp` & Quyết định** | Ước lượng thực tế (`+0.2..+1.5 pp` trên `BTC60` hoặc `Mini Garment`) → chốt **GO / DEFER / REJECT**. |

### Vòng lặp kiểm chứng cục bộ (chỉ `5–10 phút` trên máy cá nhân trước khi gửi sang đội GHA)
1. **Chạy đủ 23 unit test hiện có + unit test mới cho code vừa thêm (`< 15s`):**
   ```bash
   python -m unittest discover -s experiments/periodic_x -p "test_*.py" -v
   python -m unittest discover -s experiments/bigjump_v3 -p "test_*.py" -v
   python -m unittest discover -s experiments/wallpaper_router -p "test_*.py" -v
   python -m unittest discover -s tools/gha_orchestrator/tests -p "test_*.py" -v
   ```
2. **Mini-Smoke nhắm mục tiêu (`30–60s/bài` trên `3–5` bài tiêu biểu, KHÔNG chạy đủ 30–60 bài 300s ở local):**
   - Với Mode Z: chọn `3–5` bài đại diện từ `BTC60` (gợi ý: `set_000153` [ca thua], `set_000465` [ca thắng `p1`], `set_000650` [ca thắng `p2`], `set_000836` [ca `p2` mạnh], + 1 bài sát mép `+1` bộ).
   - Với Mode B/S: chọn `3–5` bài từ **Group A (Quần/Áo canh sợi)** trong Mini Garment Suite + `2` bài `DEV30`.
   - Kiểm tra 4 dấu hiệu bắt buộc: (a) **cơ chế mới thực sự kích hoạt trong log**, (b) **`0` crash / `0` timeout**, (c) **`100%` pass `checker.py` + `margin_audit >= 1.0001 mm` + `ori_ok`**, (d) **mật độ / chiều dài dải `L_used` cải thiện rõ rệt so với `wp21_cleanfix` / `wp21_flat_only` cùng ngân sách ngắn**.
3. **Nếu chưa rõ tín hiệu ở Mini-Smoke:** phân tích log → chỉnh giả thuyết hoặc **Reject sớm** (tránh lãng phí lượt chạy GHA).

---

## 7. Hợp đồng bàn giao ngược về đội Benchmark (11 tài khoản GHA)

Khi hoàn thành **Nhiệm vụ 1 (Mini Real-Garment Suite)** và/hoặc **Nhiệm vụ 2 (Prototype Big-Jump)**, đẩy lên một **feature branch mới** (vd `research/mini-garment-suite` hoặc `research/wp22-superpiece`) gồm đúng 4 đầu mục:
1. **Báo cáo ngắn (`REPORT.md` trong nhánh):** Bảng đánh giá khả thi các trục, kết quả kiểm định 6 Gate (kèm ảnh preview PNG của Mini Garment Suite), và kết quả Mini-Smoke cục bộ.
2. **Dữ liệu đã qua 6 Gate (nếu làm Nhiệm vụ 1):** `bench/data/mini_garment/*.json` + `bench/splits/mini_garment_manifest.jsonl` + `scripts/validate_mini_garment.py`.
3. **Mã nguồn thuật toán sạch (nếu làm Nhiệm vụ 2):** Tách thành **variant mới** trong `trial_wallpaper.py` (hoặc module mới), **giữ nguyên `wp21_cleanfix` và `wp21_flat_only` làm đối chứng**, kèm unit test bảo vệ.
4. **Danh sách exact command/variant cần đội Benchmark bắn lên 11 acc GHA:** Ghi rõ chạy trên tập nào (`DEV30` / `BTC60` / `mini_garment`), mode nào (`Z` / `B` / `S`), và tiêu chí thắng để chốt merge vào `main`.
