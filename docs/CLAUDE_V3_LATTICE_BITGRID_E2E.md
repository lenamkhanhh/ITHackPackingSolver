# Tài liệu E2E: `BOLT v3` — Lõi Rust `Exact-Snap Staggered Lattice + 2-Level Bit-Grid` (vượt `Resonance` trên 3 CPU)

> **Nhánh làm việc:** `research/v3-lattice-bitgrid` (tạo từ `main` commit `34acd8a`, **chưa chạm `main`**)
> **Mục tiêu:** Tự xây dựng end-to-end (từ Stage 0 đo thực nghiệm → Stage 4 ghép Portfolio `Finals v3.0`) một lõi xếp hình **Rust thuần CPU (không cần GPU)** dựa trên kiến trúc **Staggered-Row Lattice + Bit-Grid**, kèm **5 đòn cải tiến vượt thẳng lên trên các giới hạn của `Resonance / Seamphony`**.
> **Thời gian còn lại trước submit:** ~45 giờ (đủ làm bài bản, đo thật, không làm ẩu).

---

## 1. Bối cảnh & Bước ngoặt từ `Resonance / Seamphony`

### 1.1. Bảng so sánh thực trạng trên `BTC-1000` (`6000 × 1500 mm`, `300s`)

| Chỉ số (`BTC-1000`) | `Finals v2.6` (`wp22_final_z`, 3 CPU) | `Resonance / Seamphony` (GPU A100) | Chênh lệch |
|---|---:|---:|---:|
| **Độ phủ TB (`300s`)** | `83,9298%` (`19.458` bộ) | **`85,70%`** | **`+1,77 pp`** |
| **Số mẫu ≥ 90%** | `4 / 1.000` | **`33 / 1.000`** | **gấp 8,25×** |
| **Mẫu tốt nhất** | `~90,4%` | **`92,42%`** | **`+2,0 pp`** |
| **Độ phủ ở mốc `120s`** | `83,0177%` (`V1-120s`) | **`85,28%`** *(vs Sparrow gốc `75,04%`)* | **`+2,26 pp`** |
| **Mật độ lõi ước tính** | `87,10%` | `~89,2%` | **`+2,1 pp`** |
| **Nền tảng chạy** | `spyrrow/sparrow` Rust (3 CPU) | Rust thuần, chạy được cả CPU *(số đo trên A100)* | — |

**Mô tả công khai cốt lõi của `Resonance`:**
> *"Các mảnh giống nhau được xoay và xếp lệch hàng để khớp vào nhau, sau đó lưới bit tìm khe trống cho bộ tiếp theo."*

### 1.2. Kết quả hiện tại của `Finals v2.6` trên các bộ test khác (mốc KHÔNG ĐƯỢC LÀM TỤT)

- **`BTC60 × 6 seed` (`359` cặp vs `V1-300s`):** `84,2079%` (`+0,4194 pp`, `44W/305T/10L`, `P>0 = 100%`).
- **`RealGarment v2` (`93` ca rập thật, `31 Z / 31 B / 31 S`, 17 khổ cuộn `W=1100..1800, L=6000..15000`):**
  - Mode Z (`wp22_final_z` vs `V1-300s`, 2 seed): `3W/58T/1L`, `+0,3042 pp` (`82,58% → 82,88%`).
  - Mode B/S (`wp26_bs_direct`, 2 seed): **`5W/119T/0L`, `+0,3291 pp`** (Mode S: `3W/59T/0L, +0,4184 pp`; Mode B: `2W/60T/0L, +0,2398 pp`, `124/124 ori_ok`).
- **Benchmark 10 test trích từ `RealGarment-100` (`thanh10-multi-algo`, `68/68` valid & `ori_ok`, `300s × 3 CPU`, `seed=42`):**
  - `wp21_flat_only` và `wp24_bj_div`: **`Σn = 92`**, Mean **`80,09%`**, Median **`80,98%`**.
  - `wp22_final_z` và `Finals v2.6`: **`Σn = 91`**, Mean **`79,35%`**, Median **`80,15%`**.
  - Toàn bộ chênh lệch nằm ở **1 case duy nhất**: `real_048_bucket_hat_M_L_XL_rotB` (Mode B, **3 mảnh tròn `radius = 114/119/124`**): `wp21_flat_only` đạt **`11/13` (`81,33%`)** ngay ở `70,27s`, còn 4 bản chia CPU cho wallpaper chỉ đạt **`10/13` (`73,94%`)** dù `best_next_len_mm` rất sát `6000 mm` (`wp25: 6008,48 mm`, `wp22: 6032,46 mm`, `Finals v2.6: 6043,0 mm`, `wp26_bs_direct: 6056,11 mm`).
  - **Tốc độ hội tụ Mode S:** `wp26_bs_direct` tìm ra `best_n` TB sau **`25,8s`** (vs `61,2–62,1s` của các bản khác, nhanh hơn **`2,4×`**).
  - **Lãng phí đuôi (`tail_after_best`):** Trên 10 test Thành, mọi bản đều tìm ra `best_n` ở `~60–77s`, còn **`~200–220s`** chạy sau đó không lên được thêm bộ nào.
- **Tilt `±2°` (chỉ bật khi BTC cho phép nghiêng canh sợi `--tilt 1|2`):** `DEV30` Mode S **`+1,5021 pp` (`27W/63T/0L`)**, Mode B **`+0,6815 pp` (`17W/71T/2L`)**.

### 1.3. Bằng chứng hình học từ `BTC60` giải thích TẠI SAO hướng `Resonance` ăn Big-Jump lớn đến vậy

Thống kê trực tiếp trên 60 ca canonical `BTC60` (`6000 × 1500 mm`):
- Số loại mảnh (`ntypes`): `6..16` (trung vị **`13,0`**).
- Số mảnh mỗi bộ (`per_set`): `11..37` (trung vị **`26,5`**).
- Cận trên số bộ (`ub`): `8..42` (trung vị **`22,5`**).
- Số đỉnh mỗi đa giác: `4..96` (trung vị **`36,0`**).

Ví dụ thực tế 5 ca đầu `BTC60`:
- `set_000018`: 4 loại mảnh lớn (`32–50,8 cm²`) có `qty = 1..4` ⇒ nhân `ub ≈ 20` bộ thành **`20–80` bản sao GIỐNG HỆT NHAU mỗi loại**; phần còn lại là các mảnh nhỏ `0,1–16,3 cm²`.
- `set_000046`: mảnh lớn `46,5 cm² (q=4)` và `44,8 cm² (q=2)`, kèm hàng loạt mảnh vụn `1,1–3,2 cm²` (`qty=1..4`).
- `set_000056`: mảnh lớn `51,8–71,7 cm² (q=2..4)`, kèm mảnh nhỏ `0,2–7,2 cm²`.

**Kết luận cốt lõi:** Kiến trúc cũ (`Sparrow / BOLT`) nhồi đủ mọi loại mảnh khác nhau vào 1 tile `1–3` bộ rồi lặp theo trục X ⇒ **các mảnh lớn không được phép xếp cạnh bản sao giống hệt nhau của chính nó** và bị mất khe ở ranh giới giữa các tile hỗn hợp. Khi chuyển sang gom nhóm **mảnh giống nhau xếp lưới lệch hàng (`p1/p2` double-lattice)** thì mật độ cục bộ mảnh lớn có thể lên tới **`90%–95%`**, sau đó **lưới bit** lấp sạch hàng trăm mảnh nhỏ vào các khe hở + vùng biên mà không có đường nối tile!

---

## 2. Phân tích 5 điểm yếu cấu trúc của `Resonance` & 5 đòn vượt mặt

Đây là bản thiết kế để không chỉ đuổi kịp `85,70%` trên A100 mà **phá trần và vượt cả `Resonance` ngay trên 3 CPU** (cũng như thắng áp đảo trên đề Chung kết Mode Z/B/S):

### Đòn 1 — Triệt tiêu "Thuế sai số lưới bit" (`Raster Gap Tax`)
- **Điểm yếu của `Resonance`:** Lưới bit thuần (dù `1 mm` hay `2 mm`) muốn qua `checker.py` khe `1 mm` buộc phải giãn biên thêm `≥ 0,5 mm + sai số làm tròn lưới` (`~0,7–1,5 mm` mỗi cặp). Qua 20–25 cột dọc trục X, mất oan **`20–35 mm`**; dọc trục Y (`W = 1500 mm`), mất `10 mm` là có thể rớt cả 1 hàng (từ `5` xuống `4` hàng). Đây cũng là lý do `Resonance` chạy thêm 3 phút trên A100 (`120s → 300s`) mà chỉ tăng `+0,42 pp`.
- **Cải tiến của mình:** **`Bit-Grid` CHỈ để tìm top ứng viên khe trống**, còn **bước ĐẶT thật luôn chạy `Exact f64 Continuous Snap`**:
  - Kiểm tra va chạm đa giác/hình tròn chính xác bằng `f64` (kết hợp spatial hash + Minkowski/SAT/segment-distance).
  - Từ điểm ứng viên `(x, y, θ)` của bit-grid, **đẩy khít liên tục `(dx, dy)`** (và tinh chỉnh nhỏ `dθ` nếu là Mode Z) xuống đúng khe an toàn **`1,005 mm`** (`margin_audit >= 1,0001 mm`).
  - Khi dải `N_target` chỉ còn hụt `≤ 25 mm` so với `L`, gọi **HiGHS SLP / Coupled Local Polish** (đã có sẵn trong [experiments/bolt_z300/slp_compact.py](../experiments/bolt_z300/slp_compact.py)) để bóp nhẹ toàn cụm.

### Đòn 2 — Triệt tiêu "Lãng phí dải trống trên đỉnh" (`Y-Band Pairing DP`)
- **Điểm yếu của `Resonance`:** Xếp riêng từng loại mảnh theo `R` hàng rất dễ dư dải ngang — VD mảnh A cao `410 mm/hàng × 3 hàng = 1230 mm`, bỏ trống **`270 mm` (`18%` chiều rộng vải)** ở mép trên; mảnh B xếp riêng ở khối kế tiếp lại dư tiếp `200 mm`.
- **Cải tiến của mình:** **`Y-Band Pairing DP` trên `[0, W]`**:
  1. Với từng loại mảnh lớn `i` (và mỗi kiểu lattice `p1`/`p2`/góc tốt), dựng **Pareto front các dải ngang** `{(r hàng, chiều cao H_i(r), bước ngang dx_i(r), mật độ ρ_i(r))}` với `H_i(r) <= W`.
  2. Chạy **DP 1D trên chiều cao `W`** để ghép cặp 2 (hoặc 3) dải mảnh khác loại xếp chồng theo trục Y (VD: `3` hàng mảnh A `1230 mm` + `1` hàng mảnh B `260 mm` = **`1490 mm`, phủ chiều cao `99,3%`**!).
  3. **Mẹo ghép biên (Cân bằng số bộ `N`):** Vì mỗi bộ cần `qty_i` mảnh, chọn số cột `c_i` sao cho `r_i * c_i ≈ N * qty_i`; phần dư `N * qty_i - r_i * c_i` đẩy thẳng sang `Elastic Release` / `Bit-Grid`.

### Đòn 3 — Phá bẫy tham lam `"xếp N bộ rồi mới tìm khe cho bộ N+1"`
- **Điểm yếu của `Resonance`:** Mô tả của họ ghi *"sau đó lưới bit tìm khe trống cho bộ tiếp theo"*. Khi đã lấp đầy `N` bộ, không gian trống còn lại bị xé vụn thành hàng chục hốc nhỏ ⇒ **mảnh lớn của bộ `N+1` không chui vừa** dù tổng diện tích dư thừa.
- **Cải tiến của mình:** **`Target-(N+1)-First Direct Feasibility` + `Elastic Lattice Release`**:
  1. **Xếp trực tiếp cho mục tiêu `N_target` ngay từ đầu** (ước lượng khởi đầu từ `floor(0.88 * L * W / set_area)` rồi binary/linear search lên `N_target + 1, ...` — giữ luôn nghiệm hợp lệ tốt nhất).
  2. Với mỗi `N_target`: gom **đủ `N_target × qty_i` bản sao** của các mảnh lớn vào hệ lưới `Y-Band Lattice` trước, rồi **đổ đồng thời toàn bộ `N_target` bộ mảnh vừa/nhỏ** vào mọi khe trống + biên phải.
  3. **`Elastic Lattice Release`:** Nếu khối lattice của `N_target` lố `L` chỉ vài chục mm (VD `5–180 mm`), **lần lượt nhả `1..k` mảnh ở mép phải khối lattice** (`k = 1..6`) để `Bit-Grid + Exact Snap` tự tìm góc xoay nhét vào các hốc tường trên/dưới hoặc rãnh nối giữa 2 khối lattice.

### Đòn 4 — Không chỉ đồng nhất `A+A` & Không bỏ rơi bài ít bộ
- **Điểm yếu của `Resonance`:**
  1. Nếu 2 mảnh khác loại `A` và `B` (cùng hoặc bội số `qty`, VD thân trước + thân sau, thân + tay áo) lồng vào nhau thành **cặp khóa `Super-Dimer (A+B)`** đạt mật độ `93%` trong khi `A+A` chỉ `86%` và `B+B` chỉ `85%`, thì thuần mảnh giống nhau bị hụt điểm.
  2. Trên đề Chung kết ít bộ (như `real_031`: `ub = 6`, `24` loại mảnh), mỗi mảnh chỉ lặp `6` lần → xếp mảng đồng nhất chịu hiệu ứng biên rất nặng!
- **Cải tiến của mình:**
  1. Thử thêm **`Super-Dimer (A+B)` Lattice** cho các cặp mảnh lớn có cùng `qty` (hoặc tỷ lệ `1:1`, `1:2`) — chỉ giữ nếu mật độ `dimer > max(ρ(A), ρ(B)) + 0,5 pp`.
  2. **Portfolio lai (`Finals v3.0 = max(Lattice+BitGrid, Finals v2.6)`):** Trong `300s × 3 CPU`, chia thời gian hợp lý giữa **Lõi Rust `Lattice + Bit-Grid`** và **`Finals v2.6` (`wp22_final_z` + `wp26_bs_direct`)**, lấy nghiệm `max(n)` (phá hòa bằng `min(max_x)`). **Đảm bảo về mặt toán học: KHÔNG BAO GIỜ thua `Finals v2.6` trên bất kỳ bộ test nào.**

### Đòn 5 — Chạy nhanh hơn GPU ở tầng lọc thô + Góc chính xác `0,25°` (`Coarse-to-Fine 4mm → 1mm`)
- **Điểm yếu của `Resonance`:** Quét lưới mịn nhiều góc tốn compute lớn nên họ cần **GPU A100**; nếu chấm Chung kết chỉ có **CPU**, tốc độ lưới bit ngây thơ tụt hàng chục lần và bị giới hạn góc rời rạc.
- **Cải tiến của mình (thiết kế tối ưu riêng cho L1/L2 cache CPU):**
  - **Tầng 1 — Lưới thô `4 mm`:** Tấm `6000 × 1500 mm` = `1500 × 375` bit = **`70 KB`** (chỉ **`24` từ `u64`/hàng**, nằm trọn trong **L1/L2 cache CPU**!). Quét toàn tấm ở 36–72 góc chỉ tốn **`< 0,5 ms`/mảnh trên 1 lõi CPU**. Lưu top `M = 16–32` vị trí có điểm `(min_x, -contact_score)` tốt nhất.
  - **Tầng 2 — Lưới tinh `1 mm` (`1,125 MB`, `94` từ `u64`/hàng) + `Exact f64 Snap`:** Chỉ kiểm tra cục bộ quanh top ứng viên từ Tầng 1 → nhanh gấp **50–100×** quét thẳng `1 mm`.
  - **Tầng Lattice tối ưu góc liên tục `0,25°` trên đa giác `f64`** (quét thô `3°` → tinh `0,5°` → tinh `0,25°`, chỉ tốn vài ms mỗi loại mảnh lớn) → ăn thêm `1–2%` mật độ lưới so với góc rời rạc.

### Bổ sung bắt buộc cho Đề Chung kết (`Mode B`, `Mode S`, `Circle`, `W > L`, `L = 12–15 m`)
1. **Đúng luật xoay:**
   - **Mode Z:** quét đầy đủ `θ ∈ [0°, 180°)` kèm cặp đối đầu `θ + 180°` (`p2` staggered row).
   - **Mode B (`{0°, 180°}`):** lattice **`0°/180°` xếp lệch hàng** — cực kỳ hợp chuẩn nhà máy may!
   - **Mode S (`{0°}`):** lattice **`0°` tịnh tiến lệch hàng**.
   - **Mảnh tròn `radius`:** sinh thẳng **lưới lục giác (Hexagonal Close Packing, mật độ lý thuyết `90,69%`)** — xử lý trực tiếp điểm yếu kiểu **`real_048_bucket_hat_M_L_XL_rotB`** (`+7,39 pp` đang chờ gỡ!).
   - **`--tilt 1|2`:** nếu bật dung sai canh sợi, cho phép quét góc trong `[-t, +t]` và `[180-t, 180+t]` (Mode B) / `[-t, +t]` (Mode S).
2. **`W > L`:** tái sử dụng phép xoay `90°` chuẩn như `finals_solve.py` (tự xoay đầu vào trước khi giải và xoay ngược đầu ra).
3. **Khổ lớn `L = 12000..15000 mm`:** tự động co giãn bước lưới thô (`step_coarse = max(4, ceil(sqrt(L*W / 2.2e6)))`) để bit-grid thô luôn nằm gọn trong L2 cache CPU.
4. **`Frontier Meshing` (nâng cấp khuyến nghị ở Stage 3):** Giữa khối mảnh `A` và khối mảnh `B`, không đặt vạch thẳng `x = max_x(A)` — lấy **đường biên răng cưa phải** của khối `A` rồi trượt khối `B` (tịnh tiến `-dx` toàn khối) ăn khớp thẳng vào phần lõm của `A` bằng exact `f64` collision!

---

## 3. Yêu cầu tư duy phản biện cho Claude Opus

**Đừng tin mù quáng mọi giả định trong tài liệu này — hãy kiểm chứng bằng số thật trước khi xây nặng:**
1. Ngay ở **Stage 0**, tự đo trên `DEV30` xem **mật độ `p1/p2` staggered lattice thực tế** của từng mảnh lớn đạt trung bình bao nhiêu (`86%? 89%? 92%?`), và **`Y-Band DP` trên `W = 1500` tăng thêm bao nhiêu pp** so với xếp từng khối độc lập.
2. Nếu một đòn nào (VD `Super-Dimer`, `Frontier Meshing`, hay contact score kiểu mới) **không tạo ra thắng thật trên ablation**, mạnh dạn loại bỏ thay vì giữ code cồng kềnh.
3. Chủ động **soi PNG các ca thua/hụt `N+1` sát nhất** (kèm `best_next_len_mm`) ở từng stage để phát hiện lỗ hổng thật và đề xuất ý tưởng hình học tốt hơn nữa (VD: sắp thứ tự đặt mảnh nhỏ theo *perimeter/area* hoặc *tightest-pocket-first*, local ruin-and-recreate trực tiếp trên bit-grid cho 15 mảnh cuối cùng, co giãn số cột `c_i` giữa các khối A/B, ...).
4. **Mọi số liệu báo cáo** đều phải đi qua **`checker/checker.py` gốc** + `safety.margin_audit >= 1,0001 mm` + `check_orientation_compliance`.

---

## 4. Kiến trúc kỹ thuật đề xuất (`experiments/lattice_bitgrid/`)

**Giữ toàn bộ code mới gọn trong `experiments/lattice_bitgrid/`** — không sửa các thư mục đóng băng, chưa sửa `finals_solve.py` cho đến Stage 4 (sau khi qua cổng Go/No-Go trên GHA).

```text
experiments/lattice_bitgrid/
├── rust_core/
│   ├── Cargo.toml            # edition 2021, rayon, serde, serde_json, smallvec (NO GPU deps)
│   └── src/
│       ├── main.rs           # CLI: --input --output --budget --seed --mode --tilt --events
│       ├── geom.rs           # Polygon/Circle exact f64, AABB, spatial grid, segment dist, exact collision (min_gap >= 1.005 mm)
│       ├── lattice.rs        # p1 & p2 staggered-row lattice optimizer (0.25° refine, Hex packing for circles, Mode Z/B/S/tilt)
│       ├── super_dimer.rs    # (Stage 3) Heterogeneous (A+B) dimer finder for matching qty pairs
│       ├── yband.rs          # Pareto band list per piece + 1D DP packing on [0, W]
│       ├── bitgrid.rs        # Two-level u64 bitset (coarse 4mm ~70KB + fine 1mm ~1.1MB), AND scan + contact scoring
│       ├── snap.rs           # Exact f64 continuous push/slide snap + micro-rotation polish + elastic lattice release
│       └── solver.rs         # Target-(N+1)-First multi-start loop across 3 CPU threads (rayon) + strict deadline
├── v3_wrapper.py             # Python adapter: W>L rotation, runs Rust binary, optional HiGHS SLP tail, checker.py + margin_audit + ori_ok
├── v3_gha_runner.py          # Linux GHA runner (compiles/uses cargo release binary, pins 3 CPU, grades via grade.py + ori_ok)
├── build_v3_gha_config.py    # Config/plan builder for DEV30 / BTC60 / RealGarment v2 / RealGarment-100 waves
├── test_lattice_bitgrid.py   # Pytest + exact geometry/orientation/W>L/circle smoke tests
└── REPORT_V3.md              # Claude cập nhật liên tục kết quả từng stage + bảng ablation
```

**Môi trường Rust đã có sẵn:** `rustc 1.96.0`, `cargo 1.96.0` (Windows local & Linux GHA `ubuntu-24.04` cài rustup nếu cần trong script build).

**Hợp đồng CLI & Output:**
- Tương thích 1-1 với `finals_solve.py`: `input.json output.json --budget 300 --seed 42 --mode auto --tilt 0 --events events.jsonl`.
- **An toàn thời gian:** Dừng vòng tìm kiếm trước `budget - 6s`, luôn xuất atomic solution hợp lệ tốt nhất ngay khi tìm được (không bao giờ mất nghiệm nếu sát deadline).
- **An toàn hình học:** Đặt biên nội bộ trong Rust **`1,006–1,010 mm`** (để chắc chắn qua `safety.margin_audit >= 1,0001 mm` sau serialization JSON), riêng mảnh tròn `radius` nhớ ghi đúng schema `("piece_id", "set_id", "center")` — **không bịa thêm field lỗi schema**.

---

## 5. Lộ trình E2E 5 chặng & Cổng Go/No-Go

### Stage 0 — Kiểm chứng giả thuyết hình học (~30 phút, chạy local)
- Viết probe nhỏ đo trên **30 ca `DEV30`** (`bench/data/dev/`):
  - Mật độ staggered-row `p1` và `p2` tối ưu của top 5 loại mảnh lớn mỗi ca (khi tự do & khi bị cắt vào đúng `W = 1500 mm`).
  - Lợi ích lý thuyết của **`Y-Band Pairing DP`** (so với đặt từng mảnh độc lập).
  - So sánh với mật độ lõi hiện tại của `wp22_final_z` (`~87,1%`).
- **Cổng 0:** Ghi rõ số liệu vào `REPORT_V3.md`. Nếu `p1/p2` mảnh lớn đạt trung bình **`≥ 89,5%–92%+`** → đi thẳng Stage 1–4. Nếu thấp hơn nhiều ở nhóm mảnh đặc biệt nào → phân tích nguyên nhân (lõm sâu, thiếu dimer `A+B`, v.v.) trước khi code sâu.

### Stage 1 — Lõi Rust (`geom + lattice + bitgrid + exact snap`) + Test local
- Hoàn thiện `geom.rs`, `lattice.rs`, `bitgrid.rs`, `snap.rs`, `cargo test` xanh 100% (unit test exact distance, polygon-circle, circle-circle, staggered lattice `p1/p2`, hex circle lattice, bit-grid vs exact collision agreement).
- Chạy thử local `v3_wrapper.py` (ngân sách ngắn `≤ 30s`) trên:
  - 5 ca `DEV30` (đủ cỡ `ub = 8..35`)
  - `RealGarment-100/real_048_bucket_hat_M_L_XL_rotB.json` (Mode B + 3 mảnh tròn `radius`)
  - `RealGarment-100/real_038_shirt_short_sleeve_L_rotS.json` (Mode S)
  - 1 ca tổng hợp xoay **`W > L`** (`1450 × 6000`).
- **Cổng 1:** **8/8 ca** qua `checker/checker.py` gốc, `margin_audit >= 1,0001 mm`, `100% ori_ok`.

### Stage 2 — Bản MVP `Target-N-First + Elastic Release` & Chuẩn bị Wave GHA `DEV30`
- Ghép `solver.rs` đầy đủ (chạy song song 3 CPU với các thứ tự ưu tiên & cách chia khối khác nhau).
- Tạo `v3_gha_runner.py` + `build_v3_gha_config.py` cho suite `dev30_v3` (**30 job đơn hoặc 30 cặp H2H vs `wp22_final_z`, `300s × 3 CPU`**).
- Test local `1–2` ca nhanh để chắc chắn script runner sạch lỗi cú pháp, **push commit lên `origin/research/v3-lattice-bitgrid` và báo** để bên mình dispatch wave GHA `DEV30` (~6 phút)!
- **Cổng 2 (sau khi có số GHA `DEV30`):** So sánh trực tiếp standalone `v3-MVP` vs `wp22_final_z` (`~84,2%`). Mục tiêu MVP: `30/30` valid, **`0` TO**, bắt đầu **thắng rõ trên các ca đông bộ (`ub ≥ 15`)**.

### Stage 3 — Full 5 đòn nâng cấp + Chẩn đoán lỗi trực quan + Chuẩn bị Wave GHA lớn
- Soi PNG các ca hụt/thua ở Stage 2, hoàn thiện:
  - `Y-Band Pairing DP` (`yband.rs`)
  - `Frontier Meshing` (ăn khớp răng cưa giữa 2 khối lattice)
  - `Super-Dimer (A+B)` (`super_dimer.rs`)
  - `Coarse-to-Fine 4mm → 1mm` + tối ưu contact score / ruin-recreate bit-grid cho các mảnh cuối
  - Hỗ trợ mượt **Mode B/S**, **`--tilt 1|2`**, **`radius`**, **`L = 12–15 m`**.
- **Ablation từng đòn** (ghi rõ đòn nào tăng thật, đòn nào bỏ).
- Tạo config GHA sẵn cho:
  - `BTC60 × 2 seed` (`120` job, 1 wave duy nhất trên 6 core accounts!)
  - `RealGarment v2` (`93` job, 1 wave duy nhất!)
  - `thanh10` (`10` ca trích `RealGarment-100`).
- **Push + báo** để bên mình chạy xác nhận GHA!

### Stage 4 — Tích hợp Portfolio `Finals v3.0` (`Lattice+BitGrid` + `Finals v2.6`)
- Khi Stage 3 đã có số GHA chứng minh thắng rõ: thiết kế `finals_v3_solve.py` (hoặc cập nhật opt-in/router rõ ràng):
  - Chia ngân sách `300s × 3 CPU` tối ưu theo kết quả đo Stage 3 (ví dụ: `60–120s` cho `v3 Lattice+BitGrid` + `180–240s` cho `Finals v2.6`, dừng sớm ngay nếu chạm `ub`, lấy **`max(n)`**).
  - Kiểm chứng H2H **`BTC60 × 2 seed`** vs `Finals v2.6` (`P>0 ≥ 99%`, `0` invalid, `0` TO) + **`RealGarment v2` (`93` ca)** (`0` regressions, `100% ori_ok`) + nếu còn giờ chạy luôn **`BTC-1000`** để đo trực diện với mốc `85,70%` của `Resonance`!

---

## 6. Luật Đỏ, Danh sách hướng ĐÃ BÁC BỎ & Giao thức phối hợp GHA

### 6.1. 5 Luật Đỏ (TUYỆT ĐỐI KHÔNG VI PHẠM)
1. **Không sửa** `checker/checker.py` (SHA-256: `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`), `solver/safety.py`, `solver/solve.py`, `experiments/hybrid_v1/*`, `experiments/bolt_z300/*`, `experiments/periodic_x/*`, `experiments/bigjump_v3/*`, `bench/splits/manifest.jsonl`.
2. **Không mở hay tune trên** `bench/data/val/` hoặc `bench/data/locked/`. Chỉ dùng `bench/data/dev/` (`BTC60` = `DEV30` + `UNSEEN_BTC30`), `bench/data/mini_garment/`, `bench/data/realgarment_v2/`, và `RealGarment-100/`.
3. **Không đụng nhánh `main`** — mọi commit & push chỉ lên `origin/research/v3-lattice-bitgrid`.
4. **Không chạy nặng 300s hàng loạt trên laptop** — test local `≤ 30–60s` trên vài ca mẫu; mọi benchmark `300s` lớn để bên mình chạy trên GitHub Actions.
5. **Không commit/in token hay bí mật** (`MVP_ARTIFACT_KEY`, PAT, ...).

### 6.2. Những hướng ĐÃ THỬ & BÁC BỎ trên `Finals v2.6` (**KHÔNG làm lại!**)
| Hướng | Kết quả trên unseen | Lý do bỏ |
|---|---|---|
| `fixed_box.rs` (co đều affine khóa `[0, 6000]`) | `0/33` ca hội tụ | GLS tách ~300 chồng lấn toàn tấm kém, dễ lố timeout |
| `wp21_multistart` (`2×32s` + `rem_tax`) | `+0,034 pp` (`11W/130T/9L`) | Nhiễu, không rõ lợi thế |
| `wp22_bigfirst` (Two-Stage Big-First) | `−0,166 pp` (`1W/33T/2L` MG2) | Thua trên bài rập thật Group C |
| `wp22_cavity` (Cavity Ruin-and-Recreate) | `0W/12T/0L` | `0/11` lần sửa ngắn hơn |
| `wp23_cc_z / p33 / p33x` (Rust `continuous_compact.rs`) | `BTC60: 7W/111T/2L` (UNSEEN30 `−1`), `MG2: −` | Chỉ giúp khi strip sát `L` trong khung cũ, không tạo big-jump |
| `wp24_bj_div` (đa dạng pool + nới tầm bộ lớn) | `BTC60: −0,085 pp` (`6W/107T/7L`) | Hồi quy trên BTC60 |
| `wp25_geonest_unpin` (GeoNest *arXiv:2609.38863*) | `BTC60: +0,033 pp`, `RG2: 1W/91T/1L` | `0` thắng trực tiếp trên RG2 |
| `wp26_fine_angle` (học góc Phase 1B cho Phase 2) | `BTC60: −0,039 pp` (`5W/109T/6L`) | Nhiễu, không hơn `wp22_final_z` |

### 6.3. Hạ tầng GHA bên mình (để Claude chuẩn bị config chạy được ngay)
- **8 tài khoản đang sống (`142` slot/wave):**
  - **6 core (`120` slot):** `lenamkhanhh`, `KenGieth`, `lenamkhanh070820072-cloud`, `thegayaic-cpu`, `user07080403-lab`, `wibulord2k7`.
  - **2 phụ (`+22` slot khi wave `121–142` job):** `khanhdz36667`, `Nhan-cpp`.
  - **KHÔNG dùng 3 tài khoản đang tắt Actions:** `huypham1042007-alt`, `KhangCloudOps`, `SkyHappyyy`.
- **Gợi ý cho `v3_gha_runner.py`:** Dùng `tools/gha_orchestrator/` có sẵn (xem mẫu `experiments/wallpaper_router/build_wp21_configs.py` và `bs_pair_runner.py`). Build Rust binary bằng `cargo build --release` trong lệnh `command` trên runner `ubuntu-24.04` (hoặc cache qua payload gọn), pin đúng 3 CPU bằng `os.sched_setaffinity(0, cores[:3])`, chấm lại bằng `grade.py` + `check_orientation_compliance`.
- **Mỗi khi xong Stage 2 / Stage 3 / Stage 4:** commit + push lên `origin/research/v3-lattice-bitgrid`, cập nhật `experiments/lattice_bitgrid/REPORT_V3.md`, rồi nhắn rõ **tên file config + số job** để bên mình pull và bắn wave GHA ngay!
