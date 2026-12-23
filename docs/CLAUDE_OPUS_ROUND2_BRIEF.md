# Round 2 Brief cho Claude Opus — Audit Mini Garment v2 + Chẩn đoán GHA thật + Big-Jump Song Song

> **Bối cảnh phối hợp song song (Vòng 2):**  
> Cảm ơn báo cáo Vòng 1 trên nhánh `research/wp22-grain-tilt` (`9a03214`, `970a5ba`) — phần chấm điểm 8 probe (`G1–G4`, `E1–E4`) rất trung thực và có giá trị cao, giúp loại sạch các hướng giả Big-Jump.  
> Trong lúc **đội Benchmark (11 acc GHA)** đang bắn ngay **Wave 1 (`wp22-tilt2-bs-dev30`, 180 cặp)** để đo độc lập prototype `wp22_flat_tilt2` của bạn trên `DEV30`, đội bạn hãy thực hiện **Vòng 2 E2E** gồm 2 mảng song song:
> 1. **Nâng cấp `Mini Real-Garment Suite` lên `v2`** (sửa đúng 3 lỗi thực tiễn vừa audit ra bằng mắt + toán học).
> 2. **Tư duy phản biện độc lập trên dữ liệu log GHA thật vừa trích xuất (`docs/wp21_gha_diagnostics/`)** + đánh giá khả thi và cài đặt E2E các hướng đột phá còn lại (`wp2.2` Zero-Loss + Near-Miss `6001–6050 mm`, `Cavity Ruin-and-Recreate LNS`, và thuật rập thật / Mode B khóa cứng `0°`).

---

## 0. Nguyên tắc làm việc Vòng 2 (Bắt buộc)

1. **Giữ nguyên 5 Luật Đỏ của Vòng 1** (`docs/CLAUDE_OPUS_RESEARCH_BRIEF.md`): không sửa `checker/checker.py`, `solver/safety.py`, `jagua-rs`, `solver/solve.py`, `experiments/hybrid_v1/`, `bench/splits/manifest.jsonl`; không mở `val`/`test_locked`; không dùng Vinh/`lt_*`/NestBench; không chạy bench nặng `300s` ở local; không push thẳng `main`.
2. **Chủ động phản biện lại cả giả thuyết của chúng tôi dưới đây!** Đừng mặc định giả thuyết nào trong file này là đúng — hãy kiểm chứng bằng log thật trong `docs/wp21_gha_diagnostics/` và probe nhanh tại local. Hướng nào đo ra **REJECT** thì bác bỏ thẳng thắn bằng số liệu, chỉ code E2E hướng có tín hiệu thật ở mini-smoke.
3. **Tạo nhánh sạch mới** (hoặc tiếp tục trên nhánh feature tách từ `main` mới nhất) cho Vòng 2:
   - Có thể tách 2 commit gọn giống Vòng 1: Commit 1 = `Mini Real-Garment Suite v2` (để đội GHA kéo về bắn wave `mg18-v2` ngay lập tức!), Commit 2 = `wp2.2` / Big-Jump Round 2 prototype + mini-smoke.

---

## 1. Mảng 1 — Audit độc lập `Mini Real-Garment Suite v1` & Yêu cầu nâng cấp lên `v2`

Chúng tôi đã trích và **soi trực tiếp bằng mắt các ảnh PNG preview** (`mg_A01`, `mg_A03`, `mg_B01`, `mg_C03`, `mg_C03_smokeZ`) + kiểm số liệu 18 bài trong `bench/splits/mini_garment_manifest.jsonl`.

### Điểm rất tốt ở `v1` (giữ nguyên)
- Nguồn **GarmentCode (MIT)** thật 100%, 0% random polygon.
- Hình rập quần tây (`mg_A01_trousers_f`) và áo dài tay (`mg_A03_shirt_ls_f`) cực đẹp, đúng tỷ lệ công nghiệp (`987–1009 mm` ống quần có ly mông & đáy quần, `621–623 mm` thân áo, canh sợi chuẩn `0° → X`).
- Quy trình `build_mini_garment.py` (`--from-source`), `validate_mini_garment.py` (6 Gate), 36 PNG preview và metric `d_next_len_mm` rất chuyên nghiệp.

### 3 lỗi thực tiễn bắt buộc sửa ở `v2` (trước khi bắn wave GHA `mg18-v2`)

1. **Lỗi 1 — Khóa trần lượng tử quá thô ở Group A & C (`n = 6` trên bàn `6000 mm`):**
   - Toàn bộ `6/6` bài Group A có `kit % = 13.23%–14.48%` → `ub = 6` hoặc `7`, và ngay ở smoke 60s **cả `6/6` bài đều đã đạt `n = 6`** (`mg_A03`, `mg_A05` chạm luôn `n = 6 = ub`, không thuật nào có thể hơn thêm 1 bộ!). Cả `6/6` bài Group C cũng `n = 6` (`kit % = 12.44%–13.68%`).
   - **Hệ quả:** Đem lên GHA 300s sẽ hòa `n = 6 vs 6` hàng loạt, không đo được phân tách thực tế theo số bộ `N` (chỉ còn `d_next_len_mm`).
2. **Lỗi 2 — Áo Group B bị bóp ngắn phi thực tế (`25–26 cm`) để ép vừa bàn `6 m`:**
   - Soi ảnh `mg_B01_tee_SMMLx.png`: thân áo thun size L (`L_left_ftorso`) chỉ dài **`264 × 305 mm`** (ngắn hơn cả chiều ngang, cỡ áo búp bê/croptop siêu ngắn!) vì cố nén cụm `4` áo `1S+2M+1L` xuống `15.38%` tấm `6 m`.
3. **Lỗi 3 — Group C lặp 1 mẫu váy tầng vòng cung cả `6/6` bài:**
   - `mg_C01..C06` đều cùng cấu trúc *"áo + váy tầng vòng cung (`levels skirt`)"*. Cần đa dạng hóa thêm 2–3 mẫu công nghiệp khác (vd jumpsuit / áo khoác dài + quần / đầm nhiều mảnh / áo sơ mi cổ ve + măng sét + túi/cạp không dùng váy vòng cung) để tránh overfit vào hình vành khuyên.

### Đặc tả nghiệm thu `Mini Real-Garment Suite v2` (thêm Gate 2b & Gate 4b!)
- **Dùng chiều dài bàn cắt chuẩn xưởng may thực tế cho rập người lớn (`L = 12.000 mm` hoặc `15.000 mm`, giữ khổ vải `W = 1500 mm`)**:
  - **Group A (`6` bài Quần/Áo dài canh sợi `0°`):** giữ nguyên hình rập thật `950–1100 mm` / `600–750 mm`, đặt trên bàn **`L = 12.000 mm`** → `1 bộ ≈ 6.5%–7.5%`, **`ub = 13–15` bộ** (hết hoàn toàn tình trạng `n = 6 = ub`!).
  - **Group B (`6` bài Phối nhiều size `S–M–L`):** **KHÔI PHỤC chiều dài áo/quần người lớn thật ngoài đời** (áo thun/sơ mi thân `580–720 mm`, quần short `420–550 mm`, váy `550–750 mm`, **cấm bóp thành `26 cm`!**). Đặt trên bàn **`L = 12.000–15.000 mm`** (hoặc dùng cụm `1×S + 1×M + 1×L` trên `12–15 m`) sao cho **`ub >= 8–12`** và vẫn giữ hình dáng quần áo thật 100% khi nhìn ảnh PNG!
  - **Group C (`6` bài Công nghiệp phức hợp `20–35` mảnh/bộ):** đặt trên bàn **`L = 12.000 mm`** (`ub = 13–16` bộ), giữ lại `3` bài váy tầng vòng cung lõm sâu tốt nhất và **thay `3` bài còn lại bằng cấu trúc rập khác** (không lặp `levels skirt` 6/6).
- **Thêm 2 cổng kiểm tự động mới vào `scripts/validate_mini_garment.py`:**
  - **Gate 2b (Resolution & Realism):** Group A & C bắt buộc **`ub >= 11`** (Group B `ub >= 7`), chiều dài thân áo người lớn trong Group A/B không được `< 450 mm` (trừ mẫu ghi rõ là `croptop` / `shorts` / `tank`).
  - **Gate 4b (Non-Saturation):** Bắt buộc **`smoke_Z_n < ub`** trên mọi bài (bài nào mới chạy 60s đã chạm trần `n == ub` phải bị reject/tăng `L` ngay!), và Mode Z coverage vẫn nằm trong dải **`75%–88%`**.
- **Lưu ý tương thích solver/runner:** Kiểm tra nhanh xem `trial_wallpaper.py`, `bs_pair_runner.py`, `build_wp21_configs.py`, và `checker/checker.py` có chỗ nào hardcode `6000` hay `9000000.0` (như `saved_mm2 = 9000000.0 * ...` trong `bs_pair_runner.py`!) khi `L = 12000`/`15000` không — nếu có hãy sửa sạch sang dùng `L * W` từ input JSON + thêm unit test!

---

## 2. Mảng 2 — Chẩn đoán từ Log GHA Thật (`docs/wp21_gha_diagnostics/`)

Chúng tôi đã trích sẵn **4 tệp bằng chứng GHA thật** từ `bolt-z-wp21-cleanfix-c6` (`180` cặp), `bolt-z-wp21-dev100` (`90` cặp), và `bolt-bs-wp21-3seed` (`180` cặp) ngay trong repo:

| Tệp chẩn đoán trên repo | Nội dung & phát hiện nổi bật ban đầu (hãy đọc kỹ và phản biện!) |
|---|---|
| `docs/wp21_gha_diagnostics/btc60_7losses_events.json` | Đủ `events.jsonl` chi tiết của **7 ca thua Mode Z trên `BTC60`** (`set_000153 × 5`, `set_000138/s42`, `set_000203/s42`) + `4` lượt không thua trên đúng 3 family đó để đối chứng trực tiếp. |
| `docs/wp21_gha_diagnostics/btc60_nearmiss_summary.json` | Bảng đầy đủ **`90` lượt sát mép `6000..6100 mm`** trên `270` cặp `BTC60`: có tới **`16` lượt chỉ dư `<= 20 mm`** và **`35` lượt dư `<= 50 mm`**! |
| `docs/wp21_gha_diagnostics/btc60_top_nearmiss_events.json` | Đủ `events.jsonl` chi tiết của **9 ca sát mép nhất (`+1.47 mm` đến `+5.50 mm`)**, trong đó cả `phase3_deep_rescue` lẫn `phase4_slp_compact` đều đã chạy nhưng vẫn kẹt ngay trước `6000 mm`! |
| `docs/wp21_gha_diagnostics/modeB_diagnostics.json` | Đủ **`13` ca thua & `7` ca thắng Mode B** (`wp21_cleanfix` vs `wp21_flat_only`). |

### 3 Phát hiện lớn từ Log Thật (nhờ Claude Opus mổ sâu & phản biện!)

#### Phát hiện A — **16/270 ca `BTC60` kẹt trong `<= 20 mm` (tới `+1.47 mm`!) và 35/270 trong `<= 50 mm`**
- Xem `btc60_top_nearmiss_events.json`:
  - `set_000765` (s271828): **`+1.47 mm`** (`p2 = 89.29%`)
  - `set_000836` (s271828): **`+1.51 mm`** (`p2 = 87.47%`, nhưng routed vào `flat_champion`!)
  - **`set_000650` (s271828):** **`+1.96 mm`** (**`p2 = 90.52%`**, vậy mà Phase 2 lại chọn **`flat_champion`** thay vì `wallpaper_champion_p2`!!)
  - `set_000384` (s271828): **`+1.97 mm`**, `set_000662` (s42): **`+2.43 mm`** (`p2 = 90.08%`)
  - `set_000203` (s42, **CA THUA!**): **`+7.77 mm`** (`p1 = 87.52%`)
  - `set_000138` (s42, **CA THUA!**): **`+11.10 mm`** (`p2 = 88.72%`)
  - `set_000153` (s141421, **CA THUA!**): **`+15.92 mm`**
- **Câu hỏi phản biện cốt lõi:** Tại sao cả `phase3_deep_rescue` lẫn `phase4_slp_compact` đều đã chạy trên 9 ca `+1.47..+5.50 mm` này mà vẫn không kéo qua được `6000.0 mm`?
  - Là do **SLP Phase 4 (`290–294.5s`) bị kẹt ràng buộc hình học/thiếu bước xoay**, hay **Phase 3 hết giờ / chia giờ chưa tối ưu giữa Track W / B / A / Razor**, hay **cổng `flat_guard = 6020 mm` trong Phase 2 đã đẩy nhầm `set_000650` (`p2 = 90.52%`) và `set_000836` (`p2 = 87.47%`) về `flat_champion`**?

#### Phát hiện B — **Nguyên nhân `set_000153` thua `5/6` seed không đơn giản như ta tưởng!**
- Trong 5 lần thua của `set_000153`: **`2` lần rơi vào `flat_champion`** (`141421`, `161803`, kẹt ở `6015.9 mm` và `6053.9 mm`) và **`3` lần rơi vào `wallpaper_champion_p1/p2`** (`173205`, `271828`, `42`, kẹt ở `6027.8–6053.8 mm`)!
- Giả thuyết cần kiểm chứng (và phản biện!): `wp21_cleanfix` chỉ dành **1 CPU duy nhất cho Flat (`guess`)** trong Phase 1A/1B (trong khi `V1-300s` dùng cả 3 CPU quét 3 cỡ tile khác nhau `k_small, k_mid, k_large`!). Khi `set_000153` (hoặc Mode B `set_000836`) fallback về `flat_champion`, kho tile Flat bị yếu hơn `V1`? Hay vấn đề nằm ở `k` được chọn hoặc cách nối seam trong Phase 3? Đọc `btc60_7losses_events.json` (có đủ `v1_events_tail` và `trial_events` của cả 5 lần thua lẫn 2 lần hòa!) sẽ cho câu trả lời chính xác 100%!

#### Phát hiện C — **Nghịch lý Mode B (`set_000347`: `p2 = 87.68%` thắng Flat `67.6%` tới `+20 pp` mà vẫn thua `36 vs 37`!)**
- Xem `modeB_diagnostics.json`:
  - `6/13` ca thua Mode B nằm ở `flat_champion` (vd `set_000836` thua `3/3` seed vì `flat_only` có 3 CPU dò 3 cỡ tile Flat, còn `wp21_cleanfix` chỉ có 1 CPU Flat!).
  - `6/13` ca thua Mode B nằm ở `wallpaper_champion_p2` — đặc biệt `set_000347`: `p2` đạt mật độ lõi **`87.68%`** (hơn Flat `67.6%` tới `+20 pp`), nhưng khi trải ra vẫn kẹt ở `6093–6115 mm` vì `ExplPin` không có xoay 360° để làm phẳng phần nhô răng cưa của `p2`!

---

## 3. Mảng 3 — Nghiên cứu & Cài đặt E2E các Hướng Đột Phá Còn Lại (Chưa Từng Thử)

Hãy chấm điểm khả thi bằng bằng chứng thực nghiệm (Go / No-Go) và cài đặt E2E **những hướng đạt GO** (tách thành variant mới, giữ nguyên `wp21_cleanfix` & `wp21_flat_only`):

1. **Hướng 1 · `wp2.2` Zero-Loss Router + Near-Miss Conversion (`Mode Z` — độ chắc chắn cao nhất):**
   - Từ việc mổ sạch `btc60_7losses_events.json` và `btc60_top_nearmiss_events.json`:
     - Tìm chính xác **nguyên nhân gốc** của 7 ca thua và 16 ca sát mép `<= 20 mm` (kiểm cả `flat_guard`, cách chọn `k`, phân bổ thời gian Phase 3, `Razor Rescue`, và `Phase 4 SLP`).
     - Thiết kế bản sửa **tổng quát, không hardcode tên file**, kiểm chứng bằng mini-smoke cục bộ trên nhóm ca thua & sát mép (`set_000153`, `set_000203`, `set_000138`, `set_000765`, `set_000650`, `set_000836`) + 2 ca thắng cũ (`set_000465`, `set_000155`) để chắc chắn không làm mất trận thắng nào!

2. **Hướng 2 · Engine-Level `Cavity Ruin-and-Recreate (LNS)` trong Rust `sparrow` (Big-Jump cấu trúc duy nhất còn sót lại cho cả Mode Z lẫn Mode B/S khóa cứng `0°`):**
   - `sparrow` hiện là GLS dịch chuyển **1 mảnh đơn lẻ mỗi bước** → khi 4–6 mảnh lớn kẹt vào topo xấu ở `+2..+30 mm` trên `6000 mm`, single-item GLS rất khó thoát basin.
   - **Câu hỏi nghiên cứu & probe nhanh cho Claude Opus:**
     - Nếu viết một bộ **Cavity Ruin-and-Recreate** (ở Python trên lời giải `StripPackingSolution` hoặc thẳng trong Rust `periodic.rs` / `sparrow`): xác định vùng rỗng lớn nhất / cụm đè cao nhất (hoặc cửa sổ `x ∈ [x_0, x_0 + W_win]` có mật độ thấp nhất trên băng `N` bộ), **rút đồng thời `15%–25%` mảnh trong vùng đó**, xáo lại thứ tự/góc hợp lệ (tôn trọng đúng `OrientationPolicy` của Mode Z/B/S!), rồi nhét lại bằng `LBF` + `separate` — liệu nó có phá được những ca kẹt ở `+1.5..+25 mm` mà `Razor` + `SLP` bó tay không?
     - **Kiểm chứng nhanh trước khi code Rust nặng:** thử một prototype nhẹ (hoặc `Pinned-Window` tận dụng ngay `PinnedCapEvaluator` đã có trong `periodic.rs` nhưng mở khóa 1 đoạn cửa sổ giữa `[x_a, x_b]` thay vì chỉ đầu phải!) trên 3–4 ca sát mép nhất trong `btc60_top_nearmiss_events.json` để đo xem nó cắt được thêm bao nhiêu `mm`! Nếu không thắng `Razor`, **REJECT thẳng thắn**.

3. **Hướng 3 · Đột phá riêng cho Rập May Thật & Mode B/S khóa cứng `0°` (sau khi xong `Mini Garment v2`):**
   - **3a. Two-Stage Big-First + Small-Pocket-Filler:** Trên các bộ rập công nghiệp có `area_ratio > 15×` (Group C v2), so sánh xếp 1 lượt tất cả mảnh vs xếp các mảnh thân/váy lớn trước rồi nhét mảnh phụ nhỏ (cổ, măng sét, cạp) vào hốc lõm.
   - **3b. Mode B (`{0°, 180°}` khóa cứng `0°`) — Giải nghịch lý `set_000347`:** Vì sao `p2` đạt `87.68%` mà vẫn thua `flat_only` ở Mode B? Nếu chạy **nắp cuối rời rạc `{0°, 180°}` sâu hơn (2 bộ ở đuôi)** hoặc **chỉ kích hoạt `p2` ở Mode B khi mật độ vượt mạnh và không cướp tài nguyên Flat**, liệu có đánh bại `wp21_flat_only` ở Mode B khóa cứng `0°` không?

---

## 4. Hợp đồng bàn giao Vòng 2 cho đội Benchmark (11 acc GHA)

1. **Commit 1 — `Mini Real-Garment Suite v2`:**
   - Cập nhật `bench/data/mini_garment/`, `bench/splits/mini_garment_manifest.jsonl`, `bench/data/mini_garment/VALIDATION.md`, `previews/*.png`, `scripts/validate_mini_garment.py` (kèm Gate 2b `ub >= 11` & Gate 4b `smoke_Z_n < ub`), và sửa mọi chỗ hardcode `L = 6000` / `9000000` trong `bs_pair_runner.py` / `build_wp21_configs.py`.
2. **Commit 2 — `experiments/wp22_opus_r2/REPORT.md` + Prototype đạt GO:**
   - Phân tích rõ từng phát hiện trong `docs/wp21_gha_diagnostics/` (kể cả chỗ phản biện lại giả thuyết của chúng tôi!).
   - Bảng Go/No-Go cho Hướng 1, 2, 3.
   - Mã nguồn variant mới sạch (`wp22_*`) + unit test pass 100% + mini-smoke cục bộ + danh sách lệnh GHA để đội bên này bắn ngay trên 11 tài khoản!
