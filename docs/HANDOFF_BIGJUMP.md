# Sổ Tay Handoff Nghiên Cứu Big-Jump — `BOLT-Z-WALLPAPER`

> **Mục đích tài liệu này:** Giúp thành viên mới (hoặc agent tiếp nhận) hiểu trọn **bản đồ tư duy, những gì đã chứng minh thắng, những gì đã thử và bác bỏ (KHÔNG làm lại), các bẫy kỹ thuật từng gặp, và chính xác cần làm gì tiếp theo** chỉ trong 5 phút đọc.

- **Bản vô địch hiện tại (`300s × 3 CPU`, Mode Z xoay 360°):** `wp2_router_optcut_explpin` tại [experiments/wallpaper_router/trial_wallpaper.py](../experiments/wallpaper_router/trial_wallpaper.py)
- **Kết quả xác nhận độc lập 5-seed (`150` cặp = `450 CPU-giờ`):** **`10W / 137T / 3L` (`0` thua nặng), `ΔN = +7`, `83,9765% → 84,1606%` (`+0,1841 pp`), Pair 95% CI `[+0,007; +0,385]` (`P>0 = 98,0%`), `0/150` invalid, `0/150` timeout**, vượt **`BOLT-Z Final` tới `+0,3109 pp`** trên cùng 90 cặp 3-seed, và **phá trần Oracle 660-run lịch sử trên 3 family riêng biệt** (`set_000650`: **`90,09%` thực tế!**, `set_000384`, `set_000465`).
- **Tệp kết quả đối chiếu:** [REPORT.md](../experiments/wallpaper_router/REPORT.md) · [report_confirm5_150pairs.json](../results/wallpaper_router/report_confirm5_150pairs.json)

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

### B. 6 Bẫy kỹ thuật xương máu (đã sửa sạch, ĐỪNG phá vỡ khi chỉnh code!)
1. **Rào cứng `free_x_min` trong `PinnedCapEvaluator` (`periodic.rs`):** Nếu thiếu `free_x_min`, mảnh tự do ở nắp biên sẽ nhảy chui qua khe lõm của bản sao khóa vào vùng lõi chưa chạm tới → `0/7` hợp lệ. Giữ nguyên `core_barrier_x` và `free_x_min` → **100% hợp lệ, `0,000 mm` dịch chuyển lõi**.
2. **Tâm đối xứng trục Y của `p2` (`bigjump_lib.py`):** Tuyệt đối **KHÔNG** chuẩn hóa bằng `ty - min_y` như `p1`! Trong `spyrrow`, chiều cao container là `y_mirror + 2 * margin_y`, nên copy lẻ xoay 180° quanh `y_mirror / 2` chỉ khớp khi trừ đúng **`-margin_y`** (giữ nguyên `y_mirror = W - HEIGHT_TRIM`).
3. **Tự va chạm 2 đường seam của `p2` (`periodic_p2.rs`):** Khác với `p1`, mảnh nhỏ đặt gần `x_base` hoặc `x_base + P` ở độ cao `y ≈ W/2` có thể tự đè lên chính bản sao xoay 180° của nó. `P2SepEvaluator` bắt buộc kiểm cả `x_min < x_base` lẫn `x_max > x_base + P`.
4. **Chữ ký API `spyrrow v0.10.0`:** `PlacedItem(id, (x, y), deg)` (3 đối số), `StripPackingSolution(w, items)` (2 đối số), `initial_solution` truyền vào `instance.solve(config, initial_solution=..., overrides=...)` (KHÔNG truyền vào `StripPackingConfig`), và `validate_layout` đòi `L` kiểu `int`. Đã có strict mock test bảo vệ trong [test_bigjump_v3.py](../experiments/bigjump_v3/test_bigjump_v3.py).
5. **An toàn tiến trình `run_parallel_jobs`:** Khi worker bị lỗi, `run_parallel_jobs` trả `None` — luôn kiểm `if not item: continue` trước khi unpack tuple.
6. **Progressive Concurrency Ramp của tài khoản GitHub Free mới:** Acc mới tạo ban đầu bị GitHub giới hạn `5 → 6 → 7` runner đồng thời ở lượt đầu rồi mở dần lên `10–11` (xem đo thực tế `RETRY180`). Bể chuẩn hiện tại có **11 tài khoản (`192` slot/wave)**: **8 acc full-20** (`lenamkhanhh`, `KenGieth`, `lenamkhanh070820072-cloud`, `thegayaic-cpu`, `user07080403-lab`, `wibulord2k7`, `KhangCloudOps`, `SkyHappyyy`: `max_parallel=20, weight=1.0`) + **3 acc ramp** (`khanhdz36667=11`, `Nhan-cpp=11`, `huypham1042007-alt=10`: `weight=0.50..0.55`) — chạy gọn tới **192 cặp trong đúng 1 wave ~12–13 phút**!

---

## 5. Lộ trình đề xuất để người tiếp nhận làm tiếp NGAY

### Hướng 1 — Tối ưu nhanh trên bài gốc (`+0,2` đến `+0,4 pp`, tiến sát Oracle `84,63%`)
- **Multi-start `p1/p2` trong Phase 1A:** Hiện Phase 1A chạy 1 seed 65s cho `p1` và 1 seed 65s cho `p2`, nên các ca phá trần (`set_000465`, `set_000650`, `set_000384`) mới nổ ở `1/5` seed. Thử chia thành **2 khởi tạo ngắn (`2 × 32s`)** ở Phase 1A (hoặc giữ top-2 tile ở Phase 1B) rồi nén sâu seed tốt nhất ở Phase 2 để nâng tỷ lệ phá trần lên `3–4/5` seed.
- **Sửa 2 ca thua duy nhất trong 150 cặp `confirm5`:** Soi log `set_000153` (thua `2/5` seed) và `set_000879` (thua `1/5` seed) trong `bench/work/wallpaper_router/bolt-z-wallpaper-confirm5/batches/` (hoặc tái lập trên GHA) — chú ý trên `set_000153`, `p2` đã đạt `86,60%` và giải được `n=29` nhưng ở vài seed `p1` lại có `p1_rho` nhỉnh hơn một chút ở Phase 1B nên cướp Phase 2 dù `29 % 2 = 1` chịu thuế mảnh dư! Thêm **penalty mảnh dư ước lượng (`rem_tax`)** vào điểm chọn `sym*` ở Phase 2 có thể gỡ sạch ca thua này.

### Hướng 2 — Sẵn sàng cho vòng Chung kết khóa góc canh sợi (`Mode B` / `Mode S`)
- Code đã hỗ trợ sẵn `BOLT_ORIENTATION_MODE=B` (`0°/180°`) và `S` (`0°/90°/180°/270°`) trong [orientation.py](../experiments/bolt_z300/orientation.py) và `trial_wallpaper.py`.
- Chỉ cần chạy `python experiments/wallpaper_router/build_wallpaper_config.py --mode B --run-tag bolt-b-wallpaper-v1` (và `--mode S`) rồi bench đối chứng trên GHA. Dự kiến `p1 + p2` sẽ thắng `V1` mạnh hơn Mode `Z` vì NFP rời rạc nhanh gấp `3–5×`.

### Hướng 3 — Big-Jump thực thụ nếu đề Chung kết có đa size / đa đơn hàng / lỗi vải
- Khi BTC công bố đề chung kết trộn nhiều cỡ (vd S + M + L trên cùng cuộn vải) hoặc có vùng lỗi cấm đặt mảnh:
  - Mở rộng `periodic.rs` / `periodic_p2.rs` sang **Cross-Size Periodic Super-Tile** (1 chu kỳ gồm tỷ lệ đơn hàng S:M:L để mảnh nhỏ size S lọt thẳng hốc lõm size L).
  - Nếu có lỗi vải cục bộ: dùng chính cơ chế **`Pinned-Core` + `Exterior` obstacles** của `jagua-rs` để khóa vùng lỗi làm vật cản bất động!

---

## 6. Sơ đồ tệp & Lệnh chạy kiểm chứng cho máy mới

### Cấu trúc mã nguồn cần biết
| Thư mục / Tệp | Vai trò |
|---|---|
| [experiments/wallpaper_router/trial_wallpaper.py](../experiments/wallpaper_router/trial_wallpaper.py) | **Solver vô địch `BOLT-Z-WALLPAPER`** (`wp2_router_optcut_explpin`) |
| [experiments/wallpaper_router/wallpaper_lib.py](../experiments/wallpaper_router/wallpaper_lib.py) | `unroll_p2_optimal_cut` (`φ* ∈ [0, 2P)`), `pinned_core_endcap_flatten_v2` (`expl_pin`), `direct_full_n_solve` |
| [experiments/periodic_x/periodic.rs](../experiments/periodic_x/periodic.rs) | Rust engine `p1` 3-copy Periodic-X + `optimize_pinned_cap` (`free_x_min`) |
| [experiments/bigjump_v3/periodic_p2.rs](../experiments/bigjump_v3/periodic_p2.rs) | Rust engine `p2` 180°-Alternating 3-copy Periodic-X |
| [experiments/bigjump_v3/patch_spyrrow_bigjump.py](../experiments/bigjump_v3/patch_spyrrow_bigjump.py) | Script vá hợp nhất `spyrrow v0.10.0 + sparrow b8ef0331` (`p1 + p2 + pinned_cap`) |
| [experiments/bigjump_v3/repos_9acc.py](../experiments/bigjump_v3/repos_9acc.py) | Nạp danh sách tài khoản `geo-sweeps` động (hỗ trợ env `GEO_SWEEPS_OWNERS`, `GEO_SWEEPS_PRE_PY`, hoặc danh sách mặc định) |
| [tools/gha_orchestrator/](../tools/gha_orchestrator/) | Bộ điều phối GitHub Actions mã hóa AES-256-CBC (`prepare / dispatch / status / collect / watch / cancel`) |
| [results/wallpaper_router/](../results/wallpaper_router/) | 4 tệp JSON bằng chứng của toàn bộ chiến dịch Big-Jump |

### Quy tắc bất biến (KHÔNG ĐƯỢC VI PHẠM)
1. **Không sửa** `checker/checker.py` (`SHA-256: 532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`), `solver/safety.py` (`margin_audit >= 1.0001 mm`), hay `experiments/hybrid_v1/` mặc định vòng loại 120s.
2. **Không mở** `bench/data/locked/` hoặc `test_locked` cho mọi bước tinh chỉnh/so sánh phát triển.
3. **Không chạy benchmark solver trên laptop** — chỉ chạy unit test nhanh tại local; mọi benchmark thật chạy trên GitHub Actions `ubuntu-24.04` (`3 CPU` affinity).
4. **Không in, log hay commit** `MVP_ARTIFACT_KEY` hoặc GitHub PAT.

### Chạy kiểm tra local (< 15 giây) & chạy lại một đợt bench GHA
```bash
# 1. Kiểm toàn bộ 21 unit test tại local
python -m unittest discover -s experiments/periodic_x -p "test_*.py" -v
python -m unittest discover -s experiments/bigjump_v3 -p "test_*.py" -v
python -m unittest discover -s experiments/wallpaper_router -p "test_*.py" -v
python -m unittest discover -s tools/gha_orchestrator/tests -p "test_*.py" -v

# 2. (Tùy chọn trên máy mới) Khai báo danh sách acc geo-sweeps qua env nếu không có pre.py local
# export GEO_SWEEPS_OWNERS="acc1,acc2,..."
# export MVP_ARTIFACT_KEY_FILE="/path/to/artifact.key"

# 3. Chuẩn bị -> Gửi -> Theo dõi & thu kết quả trên GitHub Actions
python experiments/wallpaper_router/build_wallpaper_config.py --run-tag my-new-sweep
python -m tools.gha_orchestrator prepare --config experiments/wallpaper_router/config_wallpaper_dev30.json
python -m tools.gha_orchestrator dispatch --config experiments/wallpaper_router/config_wallpaper_dev30.json
python -m tools.gha_orchestrator watch --config experiments/wallpaper_router/config_wallpaper_dev30.json --interval 30
```
