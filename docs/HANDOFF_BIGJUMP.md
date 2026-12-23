# Sổ Tay Handoff Nghiên Cứu Big-Jump — `BOLT-Z-WALLPAPER`

> **Mục đích tài liệu này:** Giúp thành viên mới (hoặc agent tiếp nhận) hiểu trọn **bản đồ tư duy, những gì đã chứng minh thắng, những gì đã thử và bác bỏ (KHÔNG làm lại), các bẫy kỹ thuật từng gặp, và chính xác cần làm gì tiếp theo** chỉ trong 5 phút đọc.

- **Bản vô địch hiện tại (`300s × 3 CPU`, Mode Z xoay 360°):** **`wp21_cleanfix`** tại [experiments/wallpaper_router/trial_wallpaper.py](../experiments/wallpaper_router/trial_wallpaper.py) (nâng cấp từ `wp2_router_optcut_explpin`: xóa sạch `218 → 0` lỗi âm thầm bằng 5-copy `p2`, căn tâm `y_mirror = W`, phục hồi cold-start `LBFBuilder`, và rào Mode S).
- **Kết quả xác nhận độc lập (`wp21_cleanfix` vs `V1-300s`):**
  - **`DEV30` 6-seed (`180` cặp):** **`15W / 160T / 5L` (`0` thua nặng), `ΔN = +10`, `83,7773% → 84,0732%` (`+0,2959 pp`), Pair 95% CI `[+0,090; +0,534]` (`P>0 = 99,81%`)**, `0/180` invalid/timeout/silent-failure, **`0` ca thua trên 29/30 family** (`+0,2543 pp` trên đúng 5 seed cũ vs `+0,1841 pp` của `wp2`).
  - **`UNSEEN_BTC30` (30 family BTC chưa từng mở × 3 seed = `90` cặp):** **`14W / 74T / 2L` (`0` thua nặng), `ΔN = +12`, `83,7698% → 84,3196%` (`+0,5497 pp`), Pair 95% CI `[+0,216; +0,917]` (`P>0 = 99,95%`)**.
  - **Khóa góc Chung kết (`180` cặp, `ori_ok = 360/360`):** **Mode B (`{0°, 180°}`)** `wp21_flat_only` (`80,56%`) thắng Wallpaper (`80,17%`, `-0,383 pp`) → **chọn `wp21_flat_only` cho Mode B/S**, **chọn `wp21_cleanfix` cho Mode Z**.
- **Tài liệu nghiên cứu tiếp (giao Claude Opus / nhóm nghiên cứu & tạo test rập thật):** [docs/CLAUDE_OPUS_RESEARCH_BRIEF.md](CLAUDE_OPUS_RESEARCH_BRIEF.md)
- **Tệp kết quả đối chiếu (thuần BTC):** [REPORT.md](../experiments/wallpaper_router/REPORT.md) · [report_wp21_cleanfix_confirm6_180pairs.json](../results/wallpaper_router/report_wp21_cleanfix_confirm6_180pairs.json) · [report_wp21_dev100_160pairs.json](../results/wallpaper_router/report_wp21_dev100_160pairs.json) · [report_wp21_mode_bs_180pairs.json](../results/wallpaper_router/report_wp21_mode_bs_180pairs.json)

---

## 1. Sơ đồ tư duy Big-Jump (Mindmap các hướng đã đánh & trạng thái)

```mermaid
flowchart TD
    ROOT["Bài toán BTC 300s x 3 CPU<br/>6000x1500 mm, bộ nguyên, xoay 360, cấm lật"]
    ROOT --> Q["Giới hạn toán học DEV30<br/>1 bộ = 5.57% vải -> thuế làm tròn ~2.78%<br/>90% ảo -> 87.05% | 88% ảo -> 85.24%"]
    ROOT --> FLAT["Nền Flat-Wall: BOLT-Z Final<br/>Multi-scale Tile + Fused 2k + Seam-Melt + SLP<br/>90 cặp: 83.88% (-0.074pp vs V1)"]
    ROOT --> FRIEZE["Định lý 2D Euclid không lật gương<br/>Chỉ có đúng 2 nhóm Frieze 1D: p1 và p2"]
    ROOT --> FB["Big-Jump 3: Fixed-Box 6000mm<br/>Co đều affine + GLS khóa hộp<br/>BÁC BỎ: 0/33 hội tụ + lố timeout"]
    ROOT --> DN["Big-Jump 5: Direct Full-n<br/>Phá tile cho n <= 12<br/>BỎ QUA: DEV30 có 252-420 mảnh"]
    ROOT --> MILP["Exact MILP / CP-SAT<br/>LOẠI SỚM: quá cỡ 150-450 mảnh lõm 360"]

    FRIEZE --> P1["Big-Jump 1: Periodic-X p1 tịnh tiến<br/>3-copy trên jagua-rs nguyên bản<br/>Thắng mật độ 13/29 family<br/>Phá Oracle set_000465: 90.3% -> n=35"]
    FRIEZE --> P2["Big-Jump 4: Periodic-X p2 xoay 180 xen kẽ<br/>Đảo đầu bằng nửa số mảnh<br/>Thắng mật độ 16/29 family<br/>Phá Oracle set_000650 90.09% & set_000384"]

    P1 --> CAP["Big-Jump 2: OptCut phi* + ExplPin<br/>Khóa lõi 0.000mm drift + rào free_x_min<br/>Cắt -60 tới -193.1 mm, hợp lệ 100%"]
    P2 --> CAP
    FLAT --> ROUTER["VÔ ĐỊCH: BOLT-Z-WALLPAPER wp2<br/>Tri-Symmetry Router Flat + p1 + p2<br/>150 cặp 5-seed: +0.1841pp, P>0=98.0%<br/>3 family phá trần Oracle 660-run"]
    CAP --> ROUTER
```

---

## 2. Sơ đồ luồng thực thi `300s × 3 CPU` của bản vô địch (`wp2_router_optcut_explpin`)

```mermaid
flowchart LR
    S0["0-3s<br/>Quick 1-kit<br/>Baseline an toàn"] --> P1A["3-68s · Phase 1A<br/>CPU0: Flat guess<br/>CPU1: p1 Periodic<br/>CPU2: p2 180-Alt"]
    P1A --> P1B["68-96s · Phase 1B<br/>Nén 360 liên tục<br/>song song Flat + p1 + p2"]
    P1B --> GATE{"Gate Phase 2<br/>max(p1,p2) >= Flat + 0.65pp<br/>và flat_next > 6020mm?"}
    GATE -- "Đúng" --> P2W["96-176s · Phase 2 Wall<br/>2x1-CPU đào sâu sym*<br/>1-CPU dự phòng Flat/rem"]
    GATE -- "Sai" --> P2F["96-176s · Phase 2 Flat<br/>2-CPU deep k1<br/>1-CPU Fused 2k + Tail"]
    P2W --> P3["176-290s · Phase 3<br/>Track W: OptCut + ExplPin<br/>Track B: Seam-Melt + 180rev<br/>Track A: Discrete Group<br/>Razor Rescue 0.0018"]
    P2F --> P3
    P3 --> P4["290-294.5s · Phase 4<br/>HiGHS Coupled SLP<br/>khi dư <= 18mm"]
    P4 --> OUT["Checker + Margin >= 1.0001mm<br/>Atomic JSON Output"]
```

---

## 3. Vì sao `84,16%` đã sát trần vật lý của `DEV30`? (Đừng đuổi trần ảo `88–89%` trên bài gốc!)

Trên `DEV30`, **trung bình 1 bộ rập hoàn chỉnh chiếm tới `5,57%` cả tấm vải** (`2,5%–12%` tùy ca). Vì luật chỉ chấm **bộ nguyên `⌊...⌋`** (thiếu 1 mảnh mất trắng cả bộ), thuế làm tròn xuống (quantization tax) tự nhiên lấy đi **`~2,78%`** dù xếp khít tới đâu:

| Mốc tính thẳng trên `DEV30` (30 family) | Độ phủ TB (bộ nguyên) | Ý nghĩa thực tế |
|---|---:|---|
| Diện tích lỏng 100%, khe 0 mm, lấy `⌊UB⌋` | `97,61%` | Nấu chảy mảnh thành chất lỏng |
| Giả sử **30/30 ca** đều đạt mật độ hình học **`90%`** | **`87,05%`** | **Vẫn không thể chạm 88%!** |
| Giả sử **30/30 ca** đều đạt mật độ hình học **`89%`** | **`86,48%`** | Rất hiếm rập lõm + khe 1 mm đạt nổi |
| Giả sử **30/30 ca** đều đạt mật độ hình học **`88%`** | **`85,24%`** | Trần siêu lạc quan |
| Oracle cộng dồn cũ *(max 660 lượt 300s trước chiến dịch)* | `84,22%` | Toàn bộ `V1` + 10 bản `BOLT-Z` |
| `V1-300s` *(trung bình 5 seed)* | `83,98%` | Đối chứng gốc |
| **`BOLT-Z-WALLPAPER` (`wp2`)** *(TB 5 seed / seed cao nhất)* | **`84,16%` / `84,40%`** | **1 lần chạy ngang trần Oracle 660 lượt cũ** |
| **Oracle cộng dồn mới** *(thêm 3 ca phá trần)* | **`84,63%`** | Lõi `p1/p2` thực tế đã đạt `88%–90,55%`! |

**Kết luận cho người làm tiếp:** Trên đúng bài gốc `6000 × 1500` 1 sản phẩm, **không còn Big-Jump `+2–4 pp` nào nữa** — chỉ còn biên `+0,2–0,4 pp` (tiệm cận Oracle `84,63%`) bằng cách tăng xác suất bắt trúng basin `90%`. Big-Jump lớn tiếp theo nằm ở **đề Chung kết** (khóa góc `B`/`S`, trộn đa size S+M+L, lỗi vải).

---

## 4. DANH SÁCH ĐỎ — Những hướng ĐÃ THỬ / BÁC BỎ & Bẫy kỹ thuật (**KHÔNG làm lại!**)

### A. Những hướng đã thử nghiệm và bác bỏ sạch có bằng chứng
1. **Direct Fixed-Box `[0, 5999,95] × [0, 1500]` giải đè toàn dải (`experiments/bigjump_v3/fixed_box.rs`):**
   - **Kết quả:** **`0 / 33` ca hội tụ** trên `DEV30` (`report_bigjump34_dev30.json`).
   - **Nguyên nhân gốc:** Co đều affine trên 6.000 mm tạo ~300 điểm chồng lấn nhỏ rải khắp tấm cùng lúc; GLS của Sparrow tách kém hơn nhiều so với nén đường nối cục bộ. Ngoài ra `Separator::separate` chỉ kiểm `term.kill()` ở vòng ngoài nên dễ lố wall-time `+10–15s` gây timeout. **Tuyệt đối không đưa lại vào bản cuối.**
2. **Tìm nhóm tuần hoàn 1D thứ 3 không lật gương:**
   - **Toán học:** Không tồn tại. Chỉ có duy nhất `p1` (tịnh tiến) và `p2` (xoay 180° xen kẽ); 5 nhóm Frieze còn lại đều cần lật gương (`det = -1`).
3. **Chỉ chạy riêng `p1` hoặc chỉ chạy riêng `p2`:**
   - Đo trực tiếp trên `DEV30`: `p1` thắng mật độ `p2` ở **13/29** family (vd `set_000465`: `90,3% vs 87,1%`), còn `p2` thắng mật độ `p1` ở **16/29** family (vd `set_000836`: `88,65% vs 85,45%`, `set_000650`: `90,55% vs 88,28%`, `set_000153`: `86,60% vs 85,81%`). Phải luôn dùng **Tri-Symmetry Router (`Flat + p1 + p2`)**.
4. **Cắt `p2` cứng ở `x = 0` hoặc chạy Pinned-Cap không bật Exploration (`wp1_router_base`):**
   - `wp2` (`OptCut φ* ∈ [0, 2P)` + `ExplPin expl=6s`) vượt thẳng `wp1` tới **`+0,144 pp` (+3 kit)** trên cùng seed 42; `OptCut` cắt `-104,3 mm` trên `set_000850` và `ExplPin` cắt `-193,1 mm` trên `set_000465`.
5. **Direct Full-`n` ngưỡng `≤ 250` mảnh cho nhóm `n ≤ 12` (`wp3_router_direct_smalln`):**
   - Trên `DEV30`, các ca `n ≤ 12` có tổng `252–420` mảnh, không kích hoạt ở ngưỡng `250` và không tạo lợi thế hơn Wallpaper Router.
6. **Super-piece ghép cứng / MILP / CP-SAT / hạ khe checker / mở `test_locked`:** Đã kiểm chứng trước đó (xem Mục 8 `README.md` và `experiments/bolt_z300/REPORT.md`), không lặp lại.
7. **Multi-Start `2 × 32s` Phase 1A + phạt `rem_tax` vào cổng Phase 2 (`wp21_multistart`, `report_wp21_confirm5_150pairs.json`):**
   - **Kết quả 150 cặp 5-seed:** `11W/130T/9L`, `+0,0338 pp` (`P>0 = 60,7%`) — thua xa `wp21_cleanfix` (`1×65s`: `+0,2543 pp` cùng 5 seed, `+0,2959 pp` 6 seed). Cắt nửa thời gian Phase 1A làm tụt mật độ lõi `−0,31..−0,47 pp`, còn `rem_tax` đẩy nhầm ca `rem=1` về Flat. **Không chia nhỏ `65s` Phase 1A.**
8. **Bật Periodic `p1/p2` ở Mode B khóa góc `{0°, 180°}` (`report_wp21_mode_bs_180pairs.json`):**
   - **Kết quả 90 cặp 3-seed:** `wp21_cleanfix` (`80,17%`) thua `wp21_flat_only` (`80,56%`, `7W/70T/13L`, `−0,3831 pp`, `ori_ok = 90/90`). Khi không có xoay liên tục 360°, `ExplPin` không làm phẳng được phần nhô răng cưa của lõi tuần hoàn. **Chốt luật chọn bản theo Mode: Mode Z dùng `wp21_cleanfix`; Mode B & Mode S dùng `wp21_flat_only`.**

### B. 9 Bẫy kỹ thuật xương máu (đã sửa sạch, ĐỪNG phá vỡ khi chỉnh code!)
1. **Rào cứng `free_x_min` trong `PinnedCapEvaluator` (`periodic.rs`):** Nếu thiếu `free_x_min`, mảnh tự do ở nắp biên sẽ nhảy chui qua khe lõm của bản sao khóa vào vùng lõi chưa chạm tới → `0/7` hợp lệ. Giữ nguyên `core_barrier_x` và `free_x_min` → **100% hợp lệ, `0,000 mm` dịch chuyển lõi**.
2. **Tâm đối xứng trục Y & `y_offset` của `p2` (`bigjump_lib.py`):** Tuyệt đối **KHÔNG** chuẩn hóa bằng `ty - min_y` như `p1` và **KHÔNG** dùng `y_mirror = W - HEIGHT_TRIM` kèm trừ `margin_y` (từng làm rớt **`97/97` lượt `squeeze_p2`** với lý do `y_bounds` do `sep - margin_y = -0,0008..-0,0080 mm < -1e-4`!). Cách đúng đã kiểm chứng (`0` lỗi trên `820` cặp): đặt **`y_mirror = W`**, `strip_height = (W - HEIGHT_TRIM) + 2 * margin_y`, dịch đầu vào/đầu ra bằng **`y_offset = margin_y - HEIGHT_TRIM / 2`**. Khi đó mọi mảnh chạm sàn/trần trong `jagua-rs` đều xuất ra trong `[+0,002; W - 0,002]` kể cả ở `relief = SQUEEZE_RELIEF_MAX = 0,0072` và vẫn giữ đối xứng 180° quanh `W / 2` chính xác tuyệt đối.
3. **5-copy chính xác & tự va chạm 2 đường seam của `p2` (`periodic_p2.rs`, `patch_spyrrow_bigjump.py`):**
   - Khác với `p1`, mảnh nhỏ đặt gần `x_base` hoặc `x_base + P` ở độ cao `y ≈ W/2` có thể tự đè lên bản sao xoay 180° của chính nó (`P2SepEvaluator` kiểm cả 2 đường seam).
   - Ngoài ra, ở **37/100** ca `dev`, mảnh lớn nhất có chiều dài `> P` ở `k_p2 = 1`, khiến copy `m = 0` va chạm `m = ±2` ngoài tầm CDE 3-copy (`24` lượt `[build_p2] verify failed -> gap_0.0000` ở `confirm5` cũ). Đã nâng `periodic_p2.rs` lên **5-copy chính xác (`m ∈ {-2, -1, 0, +1, +2}`, `item.demand *= 5`, `box_w = 5P + 2*pad`, `x_base = pad + 2P`, `change_period` dịch `-2Δ` / `-3Δ`)** → `0/820` lỗi `gap_0.0000` mà vẫn giữ được `k_p2 = 1` gọn nhẹ!
4. **Phục hồi khả thi cold-start `LBFBuilder` (`periodic.rs`, `periodic_p2.rs`):** `LBFBuilder` của Sparrow đôi khi để lại chồng lấn ban đầu; trước đây cả `periodic.rs` lẫn `periodic_p2.rs` gọi `bail!` ngay ở `t ≈ 0,1s` gây **`97` lượt chết âm thầm (`56` `p1` + `41` `p2`)**. Đã sửa cold-start (`init_periodic.is_none()`): lấy đúng `[min_x, max_x]` thực của `LBFBuilder` + tối đa 8 vòng nới `1,15×` kèm `sep.separate()` ngắn 2s (vẫn giữ `bail!` cho warm-start để Python tăng `relief`). Kết quả: **`97 → 0` crash**.
5. **Rào `Mode S` (`allow_180_flip == False`) trong `trial_wallpaper.py`:** `p2` lật 180° các copy lẻ nên phạm luật ở `Mode S` (`{0°}` một chiều). Đã khóa `p2_pair = None` và `rev_flag = False` khi `not policy.allow_180_flip` → kiểm định độc lập `bs_pair_runner.py` đạt **`180/180` cặp (`360/360` lượt) `ori_ok = True`**.
6. **Chữ ký API `spyrrow v0.10.0`:** `PlacedItem(id, (x, y), deg)` (3 đối số), `StripPackingSolution(w, items)` (2 đối số), `initial_solution` truyền vào `instance.solve(config, initial_solution=..., overrides=...)` (KHÔNG truyền vào `StripPackingConfig`), và `validate_layout` đòi `L` kiểu `int`. Đã có strict mock test + floor-touching `y_bounds` stress test bảo vệ trong [test_bigjump_v3.py](../experiments/bigjump_v3/test_bigjump_v3.py).
7. **An toàn tiến trình `run_parallel_jobs`:** Khi worker bị lỗi, `run_parallel_jobs` trả `None` — luôn kiểm `if not item: continue` trước khi unpack tuple.
8. **Progressive Concurrency Ramp của tài khoản GitHub Free mới:** Bể chuẩn hiện tại có **11 tài khoản (`192` slot/wave)**: **8 acc full-20** (`lenamkhanhh`, `KenGieth`, `lenamkhanh070820072-cloud`, `thegayaic-cpu`, `user07080403-lab`, `wibulord2k7`, `KhangCloudOps`, `SkyHappyyy`: `max_parallel=20, weight=1.0`) + **3 acc ramp** (`khanhdz36667=11`, `Nhan-cpp=11`, `huypham1042007-alt=10`: `weight=0.50..0.55`) — chạy gọn **`180–192` cặp trong đúng 1 wave ~12–13 phút**!
9. **Không gọi 2 lệnh `dispatch` song song trên laptop:** Push đồng thời 22 pack git dễ gây `HTTP 408` ở đường lên; luôn `dispatch` từng `run_tag` tuần tự (nếu gặp HTTP 408 chỉ cần chạy lại đúng lệnh `dispatch`, orchestrator tự bỏ qua shard đã push).

---

## 5. Nhật ký chiến dịch `v2.1` (thuần BTC, 0 lỗi) & Lộ trình tiếp theo

> **Chính sách dữ liệu Chung kết:** Chỉ đánh giá trên **`BTC60` (`DEV30` + `UNSEEN_BTC30`, giữ nguyên `val` BTC 30 làm holdout)** và **bộ Mini Real-Garment Suite (15–18 bài rập may thật)**. Các bộ test nhân tạo kiểu cũ (NestBench / tập stress tổng hợp) đã **ngừng dùng** vì khác xa phân phối rập may thật.

### A. Tóm tắt toàn bộ các đợt thực nghiệm BTC `v2.1` đã hoàn tất (`780` cặp BTC = `1.560` lượt 300s × 3 CPU)

| Đợt chạy (`run_tag`) | Tập & cấu hình | Cặp | W / T / L (≥−2) | `ΔN` | Đối chứng → Bản thử | `Δcov` · Pair 95% CI (`P>0`) | Ghi chú chính |
|---|---|---:|---:|---:|---:|---:|---|
| **`bolt-z-wp21-ablation`** (`059c8055`) | 5 biến thể `wp2.1` × `DEV30` (seed 42) | 150 | `wp21_multistart`: `5/24/1`, `wp21_cleanfix`: `1/29/0` | `+4` / `+1` | — | **`0/150` lỗi âm thầm** *(từ 218→0)* | **Phá Oracle lần thứ 4**: `set_000155` G2 (`21→22`, `+3,948 pp`). |
| **`bolt-z-wp21-confirm5`** (`6f94ec89`) | `wp21_multistart` (`2×32s` + `rem_tax`) × 5 seed `DEV30` | 150 | `11 / 130 / 9` (`0`) | `+2` | `83,9083% → 83,9421%` | `+0,0338 pp` (`[-0,205; +0,270]`, `60,7%`) | **Bác bỏ `2×32s` + `rem_tax`**: tụt `p1/p2_rho` `−0,31..−0,47 pp`, gây 7/9 thua trên `000153` & `000879`. |
| **`bolt-z-wp21-cleanfix-c6`** (`c3223023`) | **VÔ ĐỊCH `wp21_cleanfix`** (`1×65s` + 3 bản vá) × **6 seed `DEV30`** | **180** | **`15 / 160 / 5` (`0`)** | **`+10`** | **`83,7773% → 84,0732%`** | **`+0,2959 pp` · `[+0,090; +0,534]` (`99,81%`)** | **`0` ca thua trên 29/30 family** (`174` cặp ngoài `set_000153`: `15W/159T/0L`). Trên đúng 5 seed cũ: `+0,2543 pp` (`99,13%`) > `wp2` (`+0,1841 pp`). 3 seed mới: **`+0,4055 pp` (`99,28%`)**. `set_000465` phá Oracle `2/6` seed. |
| **`bolt-z-wp21-dev100`** (`a48d01bf`) | **`wp21_cleanfix` tổng quát hóa `UNSEEN_BTC30` (30 family BTC mới × 3 seed) & `BTC60` (seed 42)** | **120** | **`UNSEEN_BTC30` (90 cặp): `14/74/2` (`0`)** · `BTC60` (60): `6/52/2` | **`+12`** *(unseen)* / `+4` *(BTC60)* | **`83,7698% → 84,3196%`** *(unseen)* · `84,0217% → 84,2975%` *(BTC60)* | **`+0,5497 pp` · `[+0,216; +0,917]` (`99,95%`)** *(unseen)* | **Chứng minh không overfit `DEV30`**: cộng gộp **270 cặp trên 60 family BTC** đạt **`29W / 234T / 7L`, `0` thua nặng, `ΔN = +22`**. |
| **`bolt-bs-wp21-3seed`** (`9556f111`) | **Mode B (`{0°, 180°}`) + Mode S (`{0°}`)**: `wp21_cleanfix` vs `wp21_flat_only` × 3 seed `DEV30` | **180** | **Mode B (90): `7/70/13` (`0`)** · **Mode S (90): `2/86/2` (`0`)** | `−6` *(B)* / `+0` *(S)* | B: `80,5573% → 80,1742%` · S: `76,6473% → 76,6447%` | B: `−0,3831 pp` · S: `−0,0026 pp` · **`ori_ok = 360/360`** | **Chốt ma trận chọn bản theo Mode:** **Mode Z → `wp21_cleanfix`**; **Mode B / Mode S → `wp21_flat_only`**. |

### B. Lộ trình đề xuất làm tiếp NGAY (xem chi tiết tại [docs/CLAUDE_OPUS_RESEARCH_BRIEF.md](CLAUDE_OPUS_RESEARCH_BRIEF.md))

1. **Tạo & kiểm định Mini Real-Garment Suite (15–18 bài rập may thật, 0% data nhân tạo):**
   - Gồm 3 nhóm chuẩn xưởng may (5–6 bài/nhóm): **Quần/Áo dài có canh sợi `0°` (`S/B/Z`)**, **Phối nhiều size (`S–M–L–XL`)**, và **Bộ nhiều mảnh công nghiệp (`20–35` mảnh/bộ)** — đi qua đủ **6 Validation Gate** (Schema, mm vật lý, nhìn bằng mắt qua PNG, smoke baseline `74%–87%`, tách bảng điểm hoàn toàn khỏi `BTC60`).
2. **Đánh giá khả thi & thử nghiệm 3 hướng Big-Jump cấu trúc còn sót lại trên Mode Z (`BTC60`):**
   - **Trục A:** Ghép cặp / cụm siêu mảnh ở góc tương đối liên tục (`NFP-Optimal Pair/Cluster Super-Pieces`) trước khi đưa vào `sparrow` (phá giới hạn lưới 4–8 góc rời rạc của Phase 1–2).
   - **Trục B:** Nâng cấp lõi Rust `sparrow` (`include_long_edge` / lưới góc dày hơn cho mảnh lớn, LNS / Ruin-and-Recreate toàn dải hoặc nới 2 đầu trái–phải, siết `gap` cuối từ `1,007 mm` về sát `1,003–1,004 mm`).
   - **Trục C:** Chữa dứt điểm 7 ca thua trên `BTC60` (đặc biệt `set_000153` chiếm `5/5` trận thua trên `DEV30`, cộng `set_000203` và `set_000138`).
3. **Đột phá riêng cho Mode B (`{0°, 180°}`), Mode S (`{0°}`) & Chung kết đa size:**
   - Khai thác lợi thế **1–2 góc tính NFP nhanh hơn 4–8×** so với 8 góc, ghép cặp đầu-đuôi `0°/180°` trên nền `wp21_flat_only`, và thiết kế **Cross-Size Ratio-Bundle Nesting** khi Chung kết chuyển sang đơn hàng phối nhiều size.

---

## 6. Sơ đồ tệp & Lệnh chạy kiểm chứng cho máy mới

### Cấu trúc mã nguồn cần biết
| Thư mục / Tệp | Vai trò |
|---|---|
| [experiments/wallpaper_router/trial_wallpaper.py](../experiments/wallpaper_router/trial_wallpaper.py) | **Solver vô địch Mode Z (`wp21_cleanfix`) & Mode B/S (`wp21_flat_only`)** |
| [experiments/wallpaper_router/wallpaper_lib.py](../experiments/wallpaper_router/wallpaper_lib.py) | `unroll_p2_optimal_cut` (`φ* ∈ [0, 2P)`), `pinned_core_endcap_flatten_v2` (`expl_pin`), `direct_full_n_solve` |
| [experiments/wallpaper_router/bs_pair_runner.py](../experiments/wallpaper_router/bs_pair_runner.py) | Runner đối chứng Mode B/S kèm bộ kiểm định khóa góc độc lập (`check_orientation_compliance`) |
| [experiments/wallpaper_router/build_wp21_configs.py](../experiments/wallpaper_router/build_wp21_configs.py) | Trình sinh config 11 tài khoản (`192` slot/wave) cho `wp21_ablation`, `confirm5`, `dev100`, `dev_extra`, `mode_bs` |
| [experiments/periodic_x/periodic.rs](../experiments/periodic_x/periodic.rs) | Rust engine `p1` 3-copy Periodic-X (có phục hồi cold-start `LBFBuilder`) + `optimize_pinned_cap` (`free_x_min`) |
| [experiments/bigjump_v3/periodic_p2.rs](../experiments/bigjump_v3/periodic_p2.rs) | Rust engine `p2` **5-copy chính xác** (`m ∈ {-2..+2}`) 180°-Alternating Periodic-X (có phục hồi cold-start) |
| [experiments/bigjump_v3/bigjump_lib.py](../experiments/bigjump_v3/bigjump_lib.py) | `build_p2`/`squeeze_p2` căn tâm `y_mirror = W` & `y_offset = margin_y - HEIGHT_TRIM/2`, `unroll_p2_copies` |
| [experiments/bigjump_v3/patch_spyrrow_bigjump.py](../experiments/bigjump_v3/patch_spyrrow_bigjump.py) | Script vá hợp nhất `spyrrow v0.10.0 + sparrow b8ef0331` (`p1 3-copy + p2 5-copy + pinned_cap`) |
| [experiments/bigjump_v3/repos_9acc.py](../experiments/bigjump_v3/repos_9acc.py) | Nạp danh sách 11 tài khoản `geo-sweeps` có trọng số (`192` slot/wave) |
| [tools/gha_orchestrator/](../tools/gha_orchestrator/) | Bộ điều phối GitHub Actions mã hóa AES-256-CBC (`doctor / prepare / dispatch / status / collect / watch / cancel`) |
| [results/wallpaper_router/](../results/wallpaper_router/) | **9 tệp JSON bằng chứng** của toàn bộ chiến dịch Big-Jump (`v1` + `v2.1`, hơn `1.300` cặp paired) |

### Quy tắc bất biến (KHÔNG ĐƯỢC VI PHẠM)
1. **Không sửa** `checker/checker.py` (`SHA-256: 532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`), `solver/safety.py` (`margin_audit >= 1.0001 mm`), `jagua-rs`, hay `experiments/hybrid_v1/` mặc định vòng loại 120s.
2. **Không mở** `bench/data/locked/` hoặc `test_locked` cho mọi bước tinh chỉnh/so sánh phát triển.
3. **Không chạy benchmark solver trên laptop** — chỉ chạy unit test nhanh tại local; mọi benchmark thật chạy trên GitHub Actions `ubuntu-24.04` (`3 CPU` affinity).
4. **Không in, log hay commit** `MVP_ARTIFACT_KEY` hoặc GitHub PAT.

### Chạy kiểm tra local (< 15 giây) & chạy lại một đợt bench GHA
```bash
# 1. Kiểm toàn bộ 23 unit test tại local
python -m unittest discover -s experiments/periodic_x -p "test_*.py" -v
python -m unittest discover -s experiments/bigjump_v3 -p "test_*.py" -v
python -m unittest discover -s experiments/wallpaper_router -p "test_*.py" -v
python -m unittest discover -s tools/gha_orchestrator/tests -p "test_*.py" -v

# 2. (Tùy chọn trên máy mới) Khai báo danh sách acc geo-sweeps qua env nếu không có pre.py local
# export GEO_SWEEPS_OWNERS="acc1,acc2,..."
# export MVP_ARTIFACT_KEY_FILE="/path/to/artifact.key"

# 3. Sinh config 11 tài khoản (192 slot/wave) -> Chuẩn bị -> Gửi -> Theo dõi & thu kết quả
python experiments/wallpaper_router/build_wp21_configs.py --suite confirm5 --variant wp21_cleanfix --seeds 42 271828 314159 161803 141421 173205 --run-tag my-new-c6
python -m tools.gha_orchestrator prepare --config experiments/wallpaper_router/config_confirm5.json
python -m tools.gha_orchestrator dispatch --config experiments/wallpaper_router/config_confirm5.json
python -m tools.gha_orchestrator watch --config experiments/wallpaper_router/config_confirm5.json --interval 45
```
