# Handoff E2E cho Claude Opus — Tiếp tục Cải tiến & Tự chạy Bench GitHub Actions (8 Tài khoản)

**Cập nhật:** 2026-12-24 (chiều) · **Nhánh gốc:** `origin/main` (đã merge đầy đủ `research/wp23-opus-rust-core` `fe64d75` + thêm bản sửa vị trí `wp23_cc_p33`)  
**Mục tiêu tối nay:** Hoàn thiện vòng lặp **Cải tiến → Unit test → Bench GHA 300s×3CPU (trên 8 acc sống) → Đánh giá → Chốt bản thắng mạnh nhất** kịp báo cáo tối nay.

---

## 1. Bức tranh E2E đầy đủ đến hiện tại (ĐÃ XÁC THỰC TRÊN `main`)

### 1.1. Bảng điểm chuẩn hiện tại (`checker/checker.py` bất biến `532d81a2...`, `margin_audit ≥ 1.0001 mm`)

| Bản / Chiến dịch (`300s × 3 CPU`, **chỉ `BTC` + `Mini Garment v2`**) | Cặp / Ca | W / T / L (≥−2) | `ΔN` | Base → Trial | `Δcov` · 95% CI (`P>0`) | Bằng chứng JSON |
|---|---:|---:|---:|---:|---|---|
| **VÔ ĐỊCH CHÍNH `wp22_final_z` — Đủ `BTC-1000` (seed 42)** | **1.000** | **`112 / 855 / 33` (`0`)** | **`+79`** *(19.379→19.458)* | **`83,6138% → 83,9298%`** | **`+0,3160 pp`** (`[+0,213; +0,420]`, **`P>0=100,00%`**) · `1.000/1.000` hợp lệ · `0` TO · dương **4/4 split** (`val +0,626 pp`, `locked +0,192 pp`, `other +0,361 pp`) | [report_wp22_final_z_btc1000_s42.json](../results/wallpaper_router/report_wp22_final_z_btc1000_s42.json) |
| **`wp22_final_z` — Đủ `BTC60` × 6 seed** *(3 gốc + 3 mới)* | **359** | **`44 / 305 / 10` (`0`)** | **`+34`** | **`83,7885% → 84,2079%`** | **`+0,4194 pp`** (`P>0=100,00%`, `fP>0=99,96%`, dương 6/6 seed, 0 thua trên 55/60 family) | [report_wp22_final_z_btc60_6seed.json](../results/wallpaper_router/report_wp22_final_z_btc60_6seed.json) |
| **`wp22_final_z` — Rập thật `Mini Garment v2` Mode Z / Mode B khóa 0°** | **108** | Z: `3/51/0` · B: **`7/46/1`** | Z: `+3` · B: **`+6`** | Z: `83,56%` · B: **`81,72%`** | Z: `+0,3780 pp` · B: **`+0,8075 pp`** (`98,88%`, Group C **`6W/0L, +2,29 pp`**) | [report_mg18_v2_suite.json](../results/wallpaper_router/report_mg18_v2_suite.json) |
| **Grainline Tilt `±2°` (`wp22_flat_tilt2`, `safe_deadline`) · `DEV30` S & B** | 180 | S: `27/63/0` · B: `17/71/2` | S: `+27` · B: `+15` | S: `78,03%` · B: `81,07%` | S: **`+1,5021 pp` (`100%`)** · B: **`+0,6815 pp` (`99,98%`)** · `0` TO | [report_wp22_tilt_bs_dev30.json](../results/wallpaper_router/report_wp22_tilt_bs_dev30.json) |
| **Opus Rust Compactor `wp23_cc_z` (Step 3.00, `max=6`, 9 DEV30 × 2 seed mới)** | **36** | H2H vs `wp22`: `0 / 16 / 2` | `−2` | `84,61% → 83,98%` | **Lõi Rust cực mạnh (`19/20` lần gọi rút, TB `−11,8 mm`, max `−57,3 mm`, chốt `3` ca `<6000 mm`, `0` inv/TO)** nhưng Step 3.00 cướp 90 s của `Track W/B` trên `set_000264`! | [report_wp23_cc_z_36pairs.json](../results/wallpaper_router/report_wp23_cc_z_36pairs.json) |

### 1.2. Danh sách ĐỎ — ĐÃ BÁC BỎ / ĐÃ CHẠM TRẦN (TUYỆT ĐỐI KHÔNG LÀM LẠI!)
- **Python/Router quanh `sparrow` đã chạm trần:** `wp23_p3smart` (`+0,022 pp` hòa `3W/114T/3L`), `Phase 4 SLP 10s` (`0/180`), `univ_pincap`, `flat_multi_k`, `2×32s multi-start + rem_tax`, `Fixed-Box`, `Direct Full-n`.
- **Mở continuous 360° ngay từ bước dựng `p1/p2` (`wp24_wall_cont`):** **NO-GO mạnh** — tụt mật độ lõi **`−0,93 pp`** (`87,26% → 86,33%`), H2H `1W/55T/4L` vs `wp22_final_z` vì `LBFBuilder` chậm hẳn khi không gian góc quá rộng. Phải giữ **8 góc MBR khi dựng → mở continuous khi nén**.
- **Warm-Start Half-Strip Pinned Squeeze (`wp24_slide_win`):** NO-GO (`1/60` lần kích hoạt, `0 mm` gain).
- **Opus Vòng 1–2 đã bác bỏ:** `Pair Super-Piece`, `include_long_edge`, `wp22_bigfirst` (`−0,17 pp`, `+32,9 mm` dài hơn), `wp22_cavity` (`0/11` sửa được, `−111` đến `−574 mm` dài hơn).

### 1.3. Năm Luật Đỏ Bất Biến (5 Red Laws)
1. **KHÔNG SỬA** `checker/checker.py` (`SHA-256: 532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`), `solver/safety.py` (`margin_audit >= 1.0001 mm`), `solver/solve.py`, `experiments/hybrid_v1/`, `experiments/bolt_z300/*`, hoặc `bench/splits/manifest.jsonl`.
2. **KHÔNG MỞ / KHÔNG TUNING TRÊN** `bench/data/locked/`, `test_locked`, hoặc `bench/data/val/` (holdout). Mọi phát triển & chọn variant **chỉ dùng `DEV30` / `BTC60` (`bench/data/dev/`) và `Mini Garment v2` (`bench/data/mini_garment/`)**.
3. **KHÔNG DÙNG** tập nhân tạo cũ (Vinh `lt_*`, BoundStress, NestBench).
4. **KHÔNG chạy benchmark 300s nặng trên laptop** — local chỉ chạy unit test & micro-probe `≤ 20–60s`; mọi benchmark `300s × 3 CPU` chạy qua `tools.gha_orchestrator` trên 8 acc GHA.
5. **KHÔNG BAO GIỜ in, log hay commit** `MVP_ARTIFACT_KEY` hoặc bất kỳ GitHub PAT/token nào; không đổi global `gh auth` khi đang chạy song song.

---

## 2. Hướng dẫn Điều phối GitHub Actions trên **8 Tài khoản Đang Sống (`142` slot/wave)**

### 2.1. Danh sách 8 acc đang sống (ĐÃ XÁC THỰC SÁNG 24/12) vs 3 acc đang bị khóa
- **8 acc sống (`142` slot đồng thời / wave):**
  - 6 acc gốc full-20 (`120` slot): `lenamkhanhh`, `KenGieth`, `lenamkhanh070820072-cloud`, `thegayaic-cpu`, `user07080403-lab`, `wibulord2k7`
  - 2 acc ramp đã mở lại (`22` slot): `khanhdz36667` (`max_parallel=11`), `Nhan-cpp` (`max_parallel=11`)
- **3 acc ĐANG BỊ GITHUB KHÓA ACTIONS (KHÔNG ĐƯỢC DÙNG cho tới khi chủ acc vào `Settings → Actions` mở lại):** `huypham1042007-alt`, `KhangCloudOps`, `SkyHappyyy`.

### 2.2. Cách chọn đúng 8 acc sống (KHÔNG cần sửa code `repos_9acc.py`!)
`experiments/bigjump_v3/repos_9acc.py` đọc biến môi trường `GEO_SWEEPS_OWNERS` ở mức ưu tiên #1. Trước khi sinh config bằng `build_wp21_configs.py`, chỉ cần set:

```powershell
# PowerShell (Windows)
$env:GEO_SWEEPS_OWNERS = "lenamkhanhh,KenGieth,lenamkhanh070820072-cloud,thegayaic-cpu,user07080403-lab,wibulord2k7,khanhdz36667,Nhan-cpp"
$env:MVP_ARTIFACT_KEY_FILE = "<duong_dan_toi_file_key_local>"   # tuyet doi khong commit file key!
```

```bash
# Bash (Linux / Git Bash)
export GEO_SWEEPS_OWNERS="lenamkhanhh,KenGieth,lenamkhanh070820072-cloud,thegayaic-cpu,user07080403-lab,wibulord2k7,khanhdz36667,Nhan-cpp"
export MVP_ARTIFACT_KEY_FILE="<duong_dan_toi_file_key_local>"
```

> **Lưu ý nếu dùng máy bạn anh (acc GitHub khác):** `gh auth status` phải đang đăng nhập tài khoản có quyền **Write** trên 8 repo `geo-sweeps` (hoặc cấu hình `auth.mode: token_file` cho từng repo trong file override cục bộ — xem [tools/gha_orchestrator/README.md](../tools/gha_orchestrator/README.md)). Kiểm tra quyền trước bằng `doctor`!

### 2.3. Quy trình 5 lệnh chuẩn chạy 1 wave GHA (1 wave `≤ 142` cặp ≈ **11–13 phút**)

```bash
# 1. Sinh plan & config (tự đóng gói patch_spyrrow_wp23.py + continuous_compact.rs khi variant bắt đầu bằng wp23_)
python experiments/wallpaper_router/build_wp21_configs.py --suite confirm5 \
  --run-tag wp23-cc-p33-v1 \
  --cases set_000153 set_000174 set_000264 set_000347 set_000384 set_000650 set_000836 set_000850 set_000879 \
  --variants wp22_final_z wp23_cc_p33 --seeds 112358 924681

# 2. Kiểm tra công cụ, quyền push, secret MVP_ARTIFACT_KEY và phân bổ shard (đảm bảo 8 acc, 0 acc lỗi)
python -m tools.gha_orchestrator doctor --config experiments/wallpaper_router/config_wp23-cc-p33-v1.json

# 3. Đóng băng mã, input và SHA-256 manifest (chưa gửi job)
python -m tools.gha_orchestrator prepare --config experiments/wallpaper_router/config_wp23-cc-p33-v1.json

# 4. Gửi đúng các shard chưa gửi (CHỈ chạy 1 run_tag tại một thời điểm!)
python -m tools.gha_orchestrator dispatch --config experiments/wallpaper_router/config_wp23-cc-p33-v1.json

# 5. Tự theo dõi, thu và giải mã artifact vào bench/work/wallpaper_router/<run_tag>/
python -m tools.gha_orchestrator watch --config experiments/wallpaper_router/config_wp23-cc-p33-v1.json --interval 45
```

- Xem trạng thái nhanh: `python -m tools.gha_orchestrator status --config ...`
- Thu nốt artifact bị trễ upload: `python -m tools.gha_orchestrator collect --config ...`
- Hủy đúng đợt chạy hiện tại nếu có bug: `python -m tools.gha_orchestrator cancel --config ...`
- **QUY TẮC BẢO VỆ 8 ACC KHÔNG BỊ ANTI-ABUSE FLAG:**
  - Chạy **tuần tự từng đợt một** (`1 run_tag` xong hoàn toàn mới dispatch đợt tiếp theo).
  - Với đợt thăm dò nhỏ (`18–36` cặp), ưu tiên chỉ dùng **6 acc gốc** (`lenamkhanhh..wibulord2k7`, `120` slot) để giữ 2 acc ramp mới mở (`khanhdz36667`, `Nhan-cpp`) nghỉ nhẹ nhàng; chỉ bật đủ 8 acc (`142` slot) cho đợt xác nhận lớn (`120–142` cặp).
  - Không dispatch quá 6–8 wave liên tiếp không nghỉ; luôn kiểm local unit test + `doctor` trước khi dispatch!

---

## 3. Lộ trình E2E cho Claude Opus làm tiếp NGAY chiều/tối nay

### Bước 1 (Ưu tiên #1 — Làm NGAY, 11 phút GHA): Kiểm chứng bản sửa vị trí **`wp23_cc_p33`** (ĐÃ CÀI SẴN TRÊN `main`!)

**Bối cảnh từ wave `wp23-cc-z` vừa chạy:**
- Lõi Rust `continuous_compact.rs` **chạy cực ngon trên GHA Linux**: `19/20` lần gọi đều rút ngắn dải (`TB −11,8 mm`, `max −57,3 mm`), chốt thẳng `3` ca xuống `< 6000 mm` (`set_000836` × 2, `set_000347`), `0` invalid, `0` timeout.
- Nguyên nhân duy nhất khiến `wp23_cc_z` thua `wp22_final_z` (`0W/16T/2L`): đặt ở **Step 3.00** (trước `Track W/B`) với `max=6` làm `set_000264 s=112358` gọi `cc` **5 lần liên tiếp = 90 giây**, bỏ đói hoàn toàn `Track W (ExplPin)` + `Track B`.
- **Đã cài sẵn `wp23_cc_p33` trên `main` (`trial_wallpaper.py`):** giữ nguyên `Track W` + `Track B`, bỏ `Track A` thừa (`smart_track_a=True`), và đặt `continuous_compact.rs` tại **Step 3.3 (SAU Track W/B, thay `deep_rescue`)**, `reach = 50 mm`, `sec = 18`, `max = 2`.

**Việc Opus cần làm ở Bước 1:**
1. Chạy ngay wave `wp23-cc-p33-v1` (`36` cặp = 9 ca DEV30 × 2 seed `112358, 924681` × `{wp22_final_z, wp23_cc_p33}`, lệnh ở §2.3) trên 6 acc gốc (`11 phút`).
2. So H2H `wp23_cc_p33` vs `wp22_final_z` trên 18 cặp (và kiểm tra event `wp23_cc` với `stage="step33"`):
   - **Nếu `ΔN(wp23_cc_p33 − wp22) ≥ +1` và không hồi quy `set_000264`:** Chạy ngay wave xác nhận **`BTC60 × 2 seed` (`120` cặp)** trên 6–8 acc (`11 phút`), so trực tiếp với `wp22_final_z`!

### Bước 2 (Nếu Bước 1 có tín hiệu mạnh — Nâng cấp sâu `continuous_compact.rs`):
Nếu `wp23_cc_p33` thắng hoặc rút mạnh nhưng vẫn kẹt sát `6001–6010 mm`:
1. **Hạ biên an toàn có kiểm soát trong `whole_strip_cc_squeeze` khi dải lố `≤ 15 mm`:** Hiện `gap_min = 1,0078 mm` (còn dư `~0,007 mm` so với ngưỡng `1,0001 mm`). Khi `cur_len <= length + 15.0` ở lượt `cc` thứ 2 (`idx >= 1`), nâng `min_start_relief = 0.0048` (`sep ≈ 1,0034 mm`, vẫn gấp 34× ngưỡng `margin_audit`, và `validate_layout` vẫn chấm chặt `checker.py` + `margin_audit ≥ 1,0001 mm`!).
2. **Thử tăng ngân sách `wp23_cc_sec` (`18s → 24s`, `max=2`) hoặc dùng `cc` kết hợp `180° flip`** (lật ngược dải ở lượt 2 để ép từ đầu trái sang) — chỉ giữ nếu vượt qua đối chứng `DEV30` / `BTC60` rõ ràng!
3. **Kiểm chứng trên rập may thật `Mini Garment v2`** (`--suite mini_garment --variant wp23_cc_p33 --base-variant wp21_flat_only --modes Z B`, `108` cặp = 1 wave `11 phút`) để chắc chắn thắng cả trên rập thật lẫn `BTC60`.

### Bước 3 (Nếu Bước 1–2 hòa hoặc còn thời gian tối nay):
1. **Mũi nhọn 2 (Brief Vòng 3 §3):** Geometry-Aware / Adaptive Angle Refinement trong `sparrow` (lưới góc theo cạnh dài nhất + tinh lưới cục bộ quanh `θ*` ở Phase 2 — nhớ bài học `wp24_wall_cont`: **tuyệt đối không mở continuous 360° ngay ở Phase 1A build**, chỉ tinh lưới có chọn lọc ở Phase 2!).
2. **Mũi nhọn 3 (Sẵn sàng Chung kết thực tế):**
   - Hỗ trợ **luật góc riêng từng mảnh (`per-piece orientation`)** sạch từ đầu đến cuối (`OrientationPolicy` → `p1`/`p2` → `continuous_compact.rs` → `bs_pair_runner.py`).
   - Hỗ trợ chế độ **Strip Packing (`min L_used` cho `N` bộ cố định)** trong trường hợp thể lệ Chung kết chấm theo chiều dài vải thực dùng thay vì `max N` trên tấm `L` cố định.

---

## 4. Checklist Nghiệm Thu Cuối Tối Nay (Bắt buộc trước khi merge `main`)

1. Chạy sạch **toàn bộ unit test local (< 15 giây)**:
   ```bash
   python -m unittest discover -s experiments/periodic_x -p "test_*.py"
   python -m unittest discover -s experiments/bigjump_v3 -p "test_*.py"
   python -m unittest discover -s experiments/wallpaper_router -p "test_*.py"
   python -m unittest discover -s scripts -p "test_*.py"
   python -m unittest discover -s experiments/wp22_opus_r2 -p "test_*.py"
   python -m pytest -q experiments/wp22_opus_r2/cavity/test_cavity_lns.py experiments/wp23_opus_rust/test_wp23_cc.py experiments/wp23_opus_rust/test_wp23_variant.py
   python -m unittest discover -s tools/gha_orchestrator/tests -p "test_*.py"
   ```
2. Xác nhận `checker/checker.py` SHA-256 == `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b` và `git diff` trống trên mọi đường dẫn khóa (Red Law #1).
3. Lưu tệp JSON bằng chứng vào `results/wallpaper_router/`, xóa toàn bộ file `config_*.json` / `plan_*.json` tạm sinh khi chạy, cập nhật `README.md` Mục 15.5, và **quét `git diff` đảm bảo 0 lộ khóa/token**.
4. Nếu có bản mới thắng thuyết phục `wp22_final_z` trên `BTC60` (`ΔN > 0`, `0` invalid, `0` timeout, `0` thua nặng) → cập nhật bảng chọn bản chốt Chung kết; nếu chưa vượt rõ → giữ nguyên **`wp22_final_z`** làm bản vô địch chính (`83,9298%` / `19.458` bộ trên `BTC-1000`, `P>0 = 100,00%`) và lưu bản mới dạng opt-in kèm báo cáo trung thực.
