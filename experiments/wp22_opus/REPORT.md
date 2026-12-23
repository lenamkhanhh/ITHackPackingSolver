# WP22 — Research & Validation report (Claude Opus, máy cá nhân, không GHA)

Nhánh: `research/wp22-grain-tilt` (tách từ `main` `42b5dfd2`). Brief: [docs/CLAUDE_OPUS_RESEARCH_BRIEF.md](../../docs/CLAUDE_OPUS_RESEARCH_BRIEF.md).

**Kết luận ngắn**

| Trục | Bằng chứng đo nhanh (BTC60, local) | Δpp dự báo | Quyết định |
|---|---|---:|:---:|
| 1 · Siêu mảnh cặp ở góc liên tục | Góc tối ưu của cặp nằm sát lưới: 28/31 family lệch ≤ 5° (G1) | ~0 | **REJECT** |
| 2a · Lưới góc dày / `include_long_edge` | Build 40 s: không thắng ổn định (E3-Z) | ~0 | **REJECT** |
| 2b · Nắp 2 đầu / Pinned-Window | Đã có sẵn trong `pinned_core_endcap_flatten_v2` | 0 | **REJECT** (trùng) |
| 2c · Siết khe 1.007 → 1.003 mm | Tối đa 0,2–0,36 mm dải; SLP Phase 4 đã nhắm 1,0006 mm | ~0 | **REJECT** |
| 3 · Zero-Loss Router | Cơ chế nghi vấn rõ, nhưng thiếu log từng lượt chạy | ? | **DEFER** (cần log GHA) |
| 3' · Scout-and-Yield Phase 1A (trục mới) | Tiếp nối ấm thua build lạnh 65 s; đoán sai `set_000465` (E4) | < 0 | **REJECT** |
| 4 · B/S: multi-start, direct strip, sampler sâu | E1, E2, E3-BS đều âm hoặc ≈ 0 | ≤ 0 | **REJECT** |
| 4' · B/S: dung sai canh sợi `±tilt` (trục mới) | Mode S **+0,99 pp** mật độ build (3/3 family dương); Mode B +0,03 pp | S: +0,5..+1,0 | **GO có điều kiện luật** → prototype `wp22_flat_tilt{1,2}` |
| 5 · Đa size | Bundle chạy được như 1 kit; giới hạn `k·per_set` tắt p1/p2 khi bundle lớn | phụ thuộc đề | **DEFER** (thiết kế) |

Prototype duy nhất đáng bắn GHA: **`wp22_flat_tilt2` / `wp22_flat_tilt1`** (Mode S/B). Nó chỉ có ý nghĩa nếu luật Chung kết cho phép lệch canh sợi (`± tilt_deg`, đúng như mô hình Mode B/S của brief). Với `tilt_deg = 0` nó trùng khít `wp21_flat_only`.

---

## 1. Phạm vi & tuân thủ 5 Luật Đỏ

- Chỉ đọc `bench/data/dev/set_*.json` (60 family BTC60) và bộ mới `bench/data/mini_garment/`. Không mở `test_locked`, `locked`, `val`. Không dùng `lt_*` / Vinh / NestBench.
- Không sửa `checker/checker.py` (SHA-256 `532d81a2…` kiểm lại trước và sau mỗi mini-smoke), `solver/safety.py`, `jagua-rs`, `solver/solve.py`, `experiments/hybrid_v1/`.
- Không chạy 300 s. Probe = build đơn 10–65 s trên ≤ 3 family; mini-smoke = 60 s/bài trên ≤ 5 bài; Gate 4 = 60 s (Z) / 30 s (B, S).
- Không đẩy `main`, không token/khóa trong code hay log.
- Runtime local: Windows, spyrrow 0.10.0 + sparrow `b8ef0331` vá bằng chính `experiments/bigjump_v3/patch_spyrrow_bigjump.py` (build 24 s, `--release --features simd`).

## 2. Bằng chứng định lượng (script + số liệu trong `experiments/wp22_opus/probes/`)

| Probe | Câu hỏi | Kết quả chính | File |
|---|---|---|---|
| G1 | Cặp 2 mảnh lớn (top-3 loại/family, 6 cặp) có khít hơn hẳn ở góc tương đối ngoài lưới Mode Z? | Gain ≥ 4 pp: 10/60 family; ≥ 2 pp: 31/60; trung vị trên cả 360 cặp: **0,0 pp**. Ở 31 family có gain ≥ 2 pp, góc tốt nhất cách góc lưới tốt nhất ≤ 2°: 21, ≤ 5°: 28, ≤ 10°: 31 | `out/G1.md`, `out/G1.json` |
| G2 | `include_long_edge` thêm góc cho bao nhiêu mảnh? | 25,7% số loại, 44,5% diện tích bộ; nhưng cạnh dài nhất chỉ 75–100 mm (7–9% chu vi) nên góc này yếu | `out/G2.md` |
| G3 | Mảnh BTC có nằm theo canh sợi không? | Khối diện tích lớn có offset MBR trong ±10°; chỉ 7,6% diện tích có \|offset\| < 1°; proxy AABB@0°/MBR = 1,032 | `out/G3.md` |
| G4 | Bảng router 60 family + ca thua | 3 family thua: `set_000153` (5/6 seed DEV30), `set_000203`, `set_000138` (seed 42 UNSEEN), đều −1 bộ | `out/G4.md` |
| E1 | Mode B/S có hội tụ nhanh hơn Z (để multi-start)? | Không: lời 20→40 s là +0,28 (S), +0,26 (B), +0,33 pp (Z). Best-of-3 × 10 s thua 1 × 40 s: S −0,54, B −0,37 pp | `out/E1.md` |
| E2 | B/S: giải thẳng cả dải N+1 bộ thay vì chuỗi tile? | Không thắng: ±70 mm, 4/6 tệ hơn; không ca nào ≤ 6000 mm | `out/E2.md` |
| E3-Z | Lưới góc build Mode Z: `long_edge` và ±3° cho 3 mảnh lớn | best-of-3 (flat/p1/p2): long_edge −0,24 pp; ±3° −0,02 pp (nhiễu ±0,5 pp) | `out/E3.md` |
| E3-BS | B/S: dung sai `tilt ±2°`; sampler ×3 | **S +0,99 pp** (+0,17 / +0,74 / +2,06); B +0,03 pp. Sampler ×3: S −0,41, B −0,09 pp | `out/E3.md` |
| E4 | Scout 30 s rồi tiếp nối ấm 35 s có bằng build lạnh 65 s? | Ấm − lạnh: p1 −0,14 pp (tệ nhất −0,96), p2 −0,36 pp (tệ nhất −2,16), flat +0,14 pp. Scout 30 s đoán sai `set_000465` seed 12 (p1 sau flat −0,17 pp ở 30 s, nhưng hơn +2,34 pp ở 65 s) | `out/E4.json` |

Chạy lại: `python experiments/wp22_opus/probes/<probe>.py` từ thư mục `probes/`. E1–E4 cần `SPYRROW_PATCHED_DIR` trỏ tới spyrrow đã vá (`experiments/bigjump_v3/build_spyrrow_bigjump.sh`). G1 cần `pyclipper` (đặt qua `PROBE_SITE`). Riêng E3 chạy theo phần: `python e3_angles.py Z 40` rồi `python e3_angles.py BS 40`, tóm tắt bằng `python e3_summary.py`.

## 3. Chấm điểm khả thi từng trục (khung 5 tiêu chí Mục 6)

### Trục 1 · Siêu mảnh cặp ở góc tương đối liên tục — REJECT
1. **Cơ chế:** giả thuyết là lưới 4–8 góc bỏ lỡ cặp khít ở góc lẻ (vd 17° + 197°).
2. **Bằng chứng:** G1 cho thấy góc tốt nhất của cặp nằm sát góc lưới (0°/180° ± vài độ): 28/31 family lệch ≤ 5°. Đoạn lệch nhỏ này chính là việc squeeze xoay liên tục 360° (Phase 1B, Track B, Rescue) đang làm. Không family nào cần góc lạ kiểu 17°/197°. Mật độ MRR của cặp tốt nhất (trung vị 0,843) còn thấp hơn mật độ lõi đang đạt (0,86–0,90).
3. **Chi phí:** quét NFP cặp liên tục mất ~7 s/family cho 6 cặp (pyclipper, không có trong `requirements.lock`). Ghép cứng chỉ bớt 2–6 trong ~26 mảnh/bộ (10–20%), không phải 30–40%.
4. **Rủi ro:** mất linh hoạt tách mảnh, giống lý do `super_piece.py` từng bị loại.
5. **Δpp:** ~0. REJECT.

### Trục 2a · Lưới góc thông minh — REJECT
- E3-Z (3 family, 2 seed, build 40 s, cả flat/p1/p2): `include_long_edge` cho flat +0,45, p1 −0,09, p2 −0,24 pp. Thêm ±3° cho 3 mảnh lớn (8 → 20–24 góc) cho p1 +0,57, p2 −0,53 pp. Max(flat, p1, p2), thứ router dùng, đổi −0,24 và −0,02 pp. Không có tín hiệu vượt nhiễu (±0,5 pp).

### Trục 2b · Nắp 2 đầu / Pinned-Window — REJECT (đã có)
- `wallpaper_lib.pinned_core_endcap_flatten_v2` đã tối ưu song song **cả nắp trái** (lật 180° thành nắp phải) **và nắp phải**. Brief ghi "chỉ nắp phải" là chưa khớp code.
- Lõi `p1/p2` là các bản sao giống hệt nhau, nên không có "cửa sổ thưa nhất" bên trong lõi. Chỗ nối của chuỗi Flat đã có Track B Seam-Melt.

### Trục 2c · Siết khe cuối — REJECT
- Trên layout thật (`set_000153`, 416 mảnh), một đường ngang cắt trung vị 53, tối đa 90 mảnh. Hạ 0,004 mm/khe tiết kiệm tối đa 0,21–0,36 mm chiều dải. Một bộ chiếm 140–734 mm chiều dải (TB 308 mm), nên xác suất +1 bộ ≤ 0,3%/lượt.
- `slp_compact_strip` Phase 4 đã nhắm `target_gap = 1.0006`, `min_accept_gap = 1.0003` khi dư ≤ 18 mm.

### Trục 3 · Zero-Loss Router — DEFER
- **Dữ liệu có:** 7/270 ca thua đều −1 bộ: `set_000153` thua 5/6 seed DEV30; `set_000203`, `set_000138` thua seed 42.
- **Cơ chế nghi vấn chính:** khi nhánh Wall không chuyển được N+1, Flat của `wp21_cleanfix` yếu hơn một solver thuần Flat. Lý do là Phase 1A/1B đã dành 2/3 CPU (93 s) cho p1/p2. Bằng chứng gián tiếp:
  - Mode B: `wp21_cleanfix` thua `wp21_flat_only` −0,38 pp, và `report_wp21_mode_bs_180pairs.json` ghi `to_wall = 0`. Script tổng hợp ra trường này không có trong repo. Nếu nó đúng là "số lượt định tuyến sang Wall", thì khoản thua là thuế chia CPU thuần. Cùng family thua lặp lại: `set_000836` 3/3, `set_000673` 2/3, `set_000347` 2/3.
  - `set_000153`: E4 đo p1/p2 dày hơn flat +1,5..+3,5 pp ở 65 s, nên cổng Phase 2 chọn Wall. BOLT-Z Final (thuần Flat) hòa V1 2/3 seed; `wp21_cleanfix` thua 5/6. Đây là kiểu "Wall đẹp về mật độ nhưng không chuyển được N+1 (thuế rem/nắp)".
- **Việc cần làm (GHA, không tốn code):** lấy `events.jsonl` của 7 cặp thua. Đọc `phase1b_done` (rho từng nhánh), `phase2_done.mode`, `phase3_track_wall` (`unroll_len`, `pincap_len`), `done.best_source`, `best_next_len`. Chỉ đề xuất luật định tuyến khi đã thấy log.
- **Trục mới thử và loại:** Scout-and-Yield (dừng scout Wall ở 30 s, trả CPU cho Flat nếu Wall không hứa hẹn). E4 bác: tiếp nối ấm thua build lạnh với p2 (−0,36 pp TB) và đoán sai `set_000465` (family phá Oracle). REJECT, cùng bản chất Danh sách Đỏ #3.

### Trục 4 · Mode B/S — multi-start / direct / sampler: REJECT; dung sai canh sợi: GO có điều kiện
- E1 bác giả thuyết "B/S hội tụ nhanh 4–8× nên multi-start được". E2 bác "giải thẳng cả dải". E3-BS bác "tìm sâu hơn mỗi bước" (sampler ×3).
- G3: mảnh BTC lớn lệch MBR 0–10° so với trục. Khi khóa đúng 0° (S), chúng không được "nắn thẳng" và không lồng khít kiểu ±vài độ mà G1 thấy ở Mode Z.
- **E3-BS:** cho lệch ±2° (lưới rời rạc −2, −1, 0, +1, +2°) thì **Mode S +0,99 pp mật độ build** (3/3 family dương, tới +2,06 pp). Mode B gần như 0 vì lật 180° đã cho phần lớn lợi ích lồng cặp.
- Dung sai canh sợi (`tilt`) là thông lệ ngành may (marker CAD cho "tilt" vài độ) và đã có trong mô hình Mode B/S của brief (`± tilt_deg`). Nhưng `trial_wallpaper.py` chưa bao giờ bật nó.
- **Chi phí:** S có 5 góc/mảnh thay vì 1; E3-BS đo ở cùng 40 s nên đã tính chi phí NFP. **Rủi ro:** 0 khi `tilt = 0`. Kiểm khóa góc độc lập được mở rộng thành `± tilt` và có test.
- **Δpp dự báo:** Mode S +0,5..+1,0 pp nếu luật cho ±2° (±1° chưa đo ở build, xem mini-smoke). Mode B ≈ 0.

### Trục 5 · Đa size — DEFER (thiết kế)
- Một bundle `S:1, M:2, L:1` chạy được ngay như 1 kit (mảnh mỗi size là 1 loại riêng). Group B của Mini Garment Suite (6 bundle, 6–24 loại mảnh) chạy hợp lệ ở cả Z/B/S trong Gate 4.
- **Giới hạn cứng:** `choose_p1_k` trả `None` khi `k·per_set > 68`; `choose_p2_k` cần `10 ≤ k·per_set ≤ 56`. Bundle > 56 mảnh mất p2, > 68 mảnh mất cả p1, nên router lặng lẽ thành Flat.
- **Thuế lượng tử:** bundle chiếm 8–18% khổ thì thuế TB ~4–9 pp. Điểm số gần như do số bundle quyết định, ít do chất lượng xếp.
- Nếu đề chuyển sang "đơn hàng cố định, tối thiểu chiều dài" (Cut-Order Planning), cần hàm mục tiêu khác: LP master chọn số bàn/tỷ lệ size + nesting con tối thiểu L. Kiến trúc tile/kit hiện tại không áp thẳng được. Cần luật đề trước khi code.

## 4. Mini Real-Garment Suite (18 bài, đủ 6 Gate)

- **Nguồn (Gate 0):** GarmentCode commit `3b3c23c` (Korosteleva et al., ETH Zurich, MIT). Đây là bộ sinh rập tham số đứng sau GarmentCodeData v2. Thân người: `mean_female` / `mean_male` / `mean_all`. Nhảy size S–M–L–XL: ±4 cm vòng ngực/eo/hông mỗi size (kiểu EN 13402-3 / ASTM D5585), ghi trong `metadata`.
- **Quy đổi:** cm × 10 → mm; đường may 10 mm (buffer mitre); cong phẳng hóa ≤ 0,45 mm rồi gọn ≤ 0,05 mm. 0° = canh sợi = trục X của tấm (mảnh thân: trục dọc cơ thể; tay: trục dài tay; cạp/măng sét/cổ: trục dài). Không lật gương: trái/phải là 2 loại.
- **Nhóm:** A = 6 quần/áo dài tay/váy (ống quần 980–1009 mm, thân áo 621–627 mm). B = 6 bundle đa size (1S+2M+1L hoặc 1S+1M+1L, 10–19% tấm). C = 6 bộ 24–26 mảnh, `convexity_min` 0,24–0,46, chênh diện tích 15–19×.
- **Kết quả gate:** `python scripts/validate_mini_garment.py` → `problems: 18 failing: 0`. Gate 4 (`wp21_flat_only`, seed 42, Z 60 s, B/S 30 s): Mode Z 74,6–86,9%; mọi lượt qua checker + `margin_audit` (gap ≥ 1,0006 mm) + khóa góc. Bảng đầy đủ và nhận xét bằng mắt từng ảnh: [`bench/data/mini_garment/VALIDATION.md`](../../bench/data/mini_garment/VALIDATION.md). Ảnh: `bench/data/mini_garment/previews/<id>.png` và `<id>_smokeZ.png`.
- **Tách biệt (Gate 5):** chỉ `bench/data/mini_garment/*.json` + `bench/splits/mini_garment_manifest.jsonl` (sha256 từng file). Không đụng `bench/splits/manifest.jsonl`, không trộn điểm với BTC60.
- **Kiểm lại độc lập:** chạy lại validator và 9 unit test; xóa 2 bài nháp không nằm trong manifest; tự xem ảnh A01, B01, C03 và layout smoke C01.

**Giới hạn quan trọng (đo được):** kit rập thật chiếm 10–19% tấm 6000 × 1500, nên số bộ ở Mode Z gần như cố định. 15/18 bài cần > 90% mật độ mới thêm được 1 bộ (A03, A04, A05 cần > 100%). Mode S còn chỗ: 12/18 bài chỉ cần ≤ 87%. Vì vậy bộ này phân định chủ yếu ở Mode B/S. Khi `n` hòa, cần so `best_next_len`; `bs_pair_runner.py` nay ghi trường này cho mỗi lượt và `d_next_len_mm` cho mỗi cặp. Hàm ý cho Chung kết: nếu đề dùng rập thật trên tấm 6 m, cuộc đua quyết định ở Mode B/S và ở vài ca sát ngưỡng, không ở mật độ lõi Mode Z.

**Thỏa hiệp đã ghi rõ:** Group B dùng áo/váy ngắn (crop tee, tank, strapless, váy xòe, quần short) để bundle 3–4 cái vừa giới hạn 22% trên tấm 6 m. Bundle áo dài đủ cần biến thể L = 6000–9000 mm của brief. Group C là bộ trang phục GarmentCode (áo + tay/măng sét/cổ hoặc mũ + cạp + váy tầng hình vành khuyên). GarmentCode không có nẹp, túi, lót. Một số chiều dài được chỉnh trong dải thiết kế của GarmentCode để Mode Z rơi vào 74–87%.

Lệnh:

```bash
python scripts/build_mini_garment.py --from-source      # dựng lại từ spec đã lưu, không cần GarmentCode
python scripts/validate_mini_garment.py                 # Gate 1-3 (+ render preview)
python scripts/validate_mini_garment.py --gates 1,2,3 --gate4 --spyrrow <patched_spyrrow_dir> --budget-z 60 --budget-bs 30 --jobs 2
python -m unittest discover -s scripts -p "test_*.py" -v
```

## 5. Prototype `wp22_flat_tilt1` / `wp22_flat_tilt2` (Mode B/S, dung sai canh sợi)

**Cơ chế.** Hiện Mode S khóa mỗi mảnh đúng 0°, Mode B đúng {0°, 180°}. `OrientationPolicy` đã có sẵn `tilt_deg` (lưới −t, −t/2, 0, +t/2, +t quanh mỗi góc gốc), nhưng `trial_wallpaper.py` chưa bao giờ truyền nó. Hai variant mới = `wp21_flat_only` + `tilt_deg` 1° hoặc 2°, áp cho mọi build và squeeze ở B/S. Mode Z bỏ qua tilt. `tilt_deg = 0` thì trùng khít `wp21_flat_only`.

**Thay đổi code** (không đụng checker, safety, jagua-rs, solve.py, hybrid_v1):

| File | Thay đổi |
|---|---|
| `experiments/wallpaper_router/trial_wallpaper.py` | +2 profile `wp22_flat_tilt1/2`; `variant_tilt_deg()`; policy dựng với `tilt_deg` (= 0 cho mọi `wp21_*` và Mode Z); event `start` ghi `tilt_deg` |
| `experiments/wallpaper_router/bs_pair_runner.py` | `check_orientation_compliance(..., tilt_deg=0.0)`: chấm theo ±tilt (mặc định khóa đúng như cũ); spec `tilt_deg`; mỗi lượt ghi `best_next_len`, mỗi cặp ghi `d_next_len_mm` khi `n` hòa |
| `experiments/wallpaper_router/build_wp21_configs.py` | `mode_bs` ghi `tilt_deg` vào job; thêm `--base-variant`, `--modes`; suite mới `mini_garment` (đọc `mini_garment_manifest.jsonl`, kiểm sha256, `input_dir = bench/data/mini_garment`) |
| `experiments/wallpaper_router/test_wp22_tilt.py` | 5 test: control `wp21_cleanfix`/`wp21_flat_only` không đổi; variant chỉ khác ở `tilt_deg`; lưới góc nằm trong ±t, Z bỏ qua; bộ kiểm khóa nhận ±t và từ chối ngoài dải; bảng tilt của plan builder khớp profile |
| `experiments/wp22_opus/mini_smoke.py`, `smoke_summary.py` | Runner mini-smoke local (chặn ngân sách ngoài 15–60 s, > 6 bài, input `locked`/`val`/`lt_*`) và bảng tổng hợp |

Tương thích ngược: dựng lại đúng plan `mode_bs` đã commit (`bolt-bs-wp21-3seed`) cho ra cùng 180 job, chỉ thêm khóa `tilt_deg = 0.0`; config giống hệt.

**Unit test (local, < 10 s):** `periodic_x` 5/5, `bigjump_v3` 4/4, `wallpaper_router` 9/9 (4 cũ + 5 mới), `scripts` 9/9. `tools/gha_orchestrator/tests` 9/10 khi có `openssl` của Git trên PATH. Test còn lại cần `gh` CLI, máy này không có; không liên quan thay đổi.

**Mini-smoke local** (60 s, seed 42, tuần tự, `experiments/wp22_opus/smoke/SUMMARY.md`):

| Bài | Mode | `wp21_flat_only` | `wp22_flat_tilt2` | `wp22_flat_tilt1` |
|---|---|---|---|---|
| `set_000836` (DEV30) | S | n = 28 (74,30%) | **n = 29 (76,95%)** | — |
| `set_000673` (DEV30) | S | n = 8, bộ thứ 9 cần 6321,8 mm | n = 8, cần **6147,1 mm** (−174,7) | — |
| `mg_A01_trousers_f` | S | n = 6, cần 7004,3 mm | n = 6, 7004,4 | n = 6, 7005,0 |
| `mg_A03_shirt_ls_f` | S | n = 6 = ub | n = 6 = ub | n = 6 = ub |
| `mg_A05_pants_bootcut` | S | n = 6 = ub | n = 6 = ub | n = 6 = ub |
| `mg_A02_jeans_slim` | B | n = 6, cần 6896,3 mm | n = 6, cần **6704,7 mm** (−191,6) | — |
| `set_000836` (DEV30) | B | n = 31, cần 6141,5 mm | n = 31, cần **6102,8 mm** (−38,7) | — |

- **(a) Cơ chế kích hoạt:** mọi lời giải tilt có góc lệch khỏi 0°/180° (khóa đúng = False) và vẫn nằm trong ±t (khóa ±t = True).
- **(b) Ổn định:** 0 crash, 0 timeout, thời gian như baseline.
- **(c) Hợp lệ:** 17/17 lượt qua checker + `margin_audit` (gap ≥ 1,0088 mm) + kiểm khóa góc.
- **(d) Tín hiệu:** không lượt nào mất bộ; +1 bộ ở `set_000836` S; bộ kế tiếp gần hơn 39–192 mm ở 3/4 ca hòa `n` còn chỗ. Bài quần/áo Group A ở Mode S bị khóa lượng tử (n = ub hoặc bộ kế cần 98%), nên không phân định được.
- Một seed, 60 s: đây là tín hiệu cơ chế, không phải bằng chứng thống kê. Thống kê để đội GHA đo.

## 6. Lệnh cho đội Benchmark (11 acc GHA, `300 s × 3 CPU`)

Payload không đổi (`trial.py` = `trial_wallpaper.py`, `bs_pair_runner.py` đã nằm trong payload). Chạy tuần tự từng `run_tag` (bẫy #9 trong HANDOFF).

```bash
# 1) Mode S + B trên DEV30, 3 seed: wp22_flat_tilt2 vs wp21_flat_only (180 cặp, 1 wave)
python experiments/wallpaper_router/build_wp21_configs.py --suite mode_bs --variant wp22_flat_tilt2 \
    --seeds 42 271828 314159 --run-tag wp22-tilt2-bs-dev30
python -m tools.gha_orchestrator prepare  --config experiments/wallpaper_router/config_mode_bs.json
python -m tools.gha_orchestrator dispatch --config experiments/wallpaper_router/config_mode_bs.json
python -m tools.gha_orchestrator watch    --config experiments/wallpaper_router/config_mode_bs.json --interval 45

# 2) Cùng như trên với ±1° (nếu luật chỉ cho 1°)
python experiments/wallpaper_router/build_wp21_configs.py --suite mode_bs --variant wp22_flat_tilt1 \
    --seeds 42 271828 314159 --run-tag wp22-tilt1-bs-dev30

# 3) Hiệu chuẩn Mini Garment: wp21_cleanfix vs wp21_flat_only ở Z/B/S (18 x 3 mode x 3 seed = 162 cặp)
python experiments/wallpaper_router/build_wp21_configs.py --suite mini_garment --variant wp21_cleanfix \
    --base-variant wp21_flat_only --modes Z B S --seeds 42 271828 314159 --run-tag mg18-calib-3seed
#    (sau đó prepare / dispatch / watch với config_mini_garment.json)

# 4) Mini Garment, tilt ở B/S (18 x 2 x 3 = 108 cặp)
python experiments/wallpaper_router/build_wp21_configs.py --suite mini_garment --variant wp22_flat_tilt2 \
    --modes B S --seeds 42 271828 314159 --run-tag mg18-tilt2-bs-3seed
```

**Tiêu chí chốt merge** (chỉ merge như variant tùy chọn; chỉ bật ở Chung kết nếu luật cho lệch canh sợi ≥ tilt của variant; không bao giờ bật ở Mode Z vì vô hiệu):

1. Mode S, DEV30 (90 cặp): `Δcov > 0` và cận dưới pair 95% CI > 0; 0 invalid, 0 timeout; `ori_ok` (±tilt) 90/90; 0 cặp thua nặng (≤ −2 bộ).
2. Mode B, DEV30: không thua (`Δcov ≥ −0,05 pp`). Nếu thua thì chỉ dùng tilt cho Mode S.
3. Mini Garment B/S: số cặp thắng `n` ≥ số cặp thua; ở cặp hòa `n`, trung bình `d_next_len_mm < 0`.
4. Thêm cho trục 3 (không tốn code): tải về `events.jsonl` của 7 cặp thua Mode Z (`set_000153` × 5, `set_000203`/s42, `set_000138`/s42) để chẩn đoán trước khi viết luật định tuyến.

## 7. Việc còn mở và rủi ro

- **Phụ thuộc luật:** nếu đề Chung kết khóa canh sợi tuyệt đối (0°), `wp22_flat_tilt*` vô dụng. Khi đó Mode B/S vẫn dùng `wp21_flat_only`.
- **Mẫu nhỏ:** E3-BS 3 family; mini-smoke 1 seed. Hiệu ứng thật có thể nhỏ hơn +0,99 pp.
- **Môi trường local:** Windows + 2 tiến trình solver song song làm kết quả Gate 4 dao động (vd `mg_C03` Mode Z 82,1% hai lần, 68,4% một lần). GHA 3 CPU riêng sẽ ổn định hơn.
- **Tái lập trên máy khác:** build spyrrow đã vá bằng `experiments/bigjump_v3/build_spyrrow_bigjump.sh`, rồi đặt `SPYRROW_PATCHED_DIR` (probes) hoặc truyền `--spyrrow` (mini-smoke, Gate 4). Kết quả local là Windows; số tuyệt đối trên `ubuntu-24.04` sẽ khác, so sánh cặp mới là thứ cần đo.
