# Vòng 3 · Mũi nhọn 1 — Rust Warm-Start Continuous-Angle Compactor (`continuous_compact.rs`)

**Nhánh:** `research/wp23-opus-rust-core` (tách từ `main` `f9ca38a` = `56ed272` + brief Vòng 3) · **Checker:** `532d81a2…` (không đổi, xem `checker_sha.json`)
**Brief:** [docs/CLAUDE_OPUS_ROUND3_RUST_CORE.md](../../docs/CLAUDE_OPUS_ROUND3_RUST_CORE.md)

## Kết luận: **GO**

Trên 8 dải N+1 thật của DEV30 đã bị `sparrow` nén tới bão hòa, bộ nén Rust mới (chế độ `cc2`) trong **20 s × 3 CPU**:

| Cổng Go/No-Go (brief §3, Mũi 1) | Yêu cầu | `cc2_smart_local` | Đạt |
|---|---|---|:---:|
| Không bao giờ dài thêm | `extent_out ≤ extent_in` | **16/16** lượt (96/96 mọi arm) | ✅ |
| Hợp lệ | `checker.py` + `margin_audit ≥ 1.0001 mm` | **16/16** (96/96 mọi arm) | ✅ |
| Rút ngắn | `≥ 10–25 mm` trên `≥ 40 %` số dải | `≥ 10 mm`: **7/8** dải · `≥ 25 mm`: 3/8 · TB **20.5 mm** | ✅ |
| Kéo dải `> 6000` xuống `≤ 6000.0` | `≥ 1–2` dải | **2 dải** (`set_000347` 38 kit, `set_000264` 10 kit), 4/4 lượt | ✅ |
| So với `SLP HiGHS` hiện có | NO-GO nếu chỉ `0–3 mm` | SLP **1.3 mm** TB, không kéo được dải nào | ✅ |

Nút bấm chính là **bộ lấy mẫu liên tục cục bộ `(dx, dy, dθ)`** quanh tư thế hiện tại; chọn vết cắt rẻ nhất giúp thêm khoảng +2 mm.

## 1. Đã làm gì

### 1.1 Lõi Rust (`continuous_compact.rs`, vá sạch qua `patch_spyrrow_wp23.py`)

Không viết lại NFP/kernel. Module mới nằm trong `sparrow::optimizer`, dùng thẳng CDE của `jagua-rs`, `CollisionTracker` (trọng số GLS) và `SeparationEvaluator` của `sparrow`.

Mỗi lượt thử:

1. Khôi phục layout hợp lệ tốt nhất, co biên phải `step` mm (bắt đầu 1.5 mm, ×1.3 khi thành công, ×0.6 khi hỏng, trong `[0.05, 6]` mm).
2. **Chọn vết cắt:** chấm 48 vị trí cắt dọc (phân tầng). Chi phí của một vết cắt là va chạm *chính xác* sinh ra khi dời cứng mọi mảnh bên phải sang trái (truy vấn CDE + proxy chồng lấn của `sparrow`). Vết cắt chi phí 0 là co miễn phí. Nếu không, rút ngẫu nhiên trong 4 vết rẻ nhất.
3. **Gỡ va chạm:** vòng GLS của `sparrow` (strike 2, 16 vòng không cải thiện, như rescue "razor"). Mỗi mảnh đang va chạm tự tìm chỗ mới bằng:
   - `sparrow` (`cc1`, `cc4`): 80 mẫu toàn dải + 40 mẫu trong bbox ở **lưới 16 góc** + coordinate descent.
   - **cục bộ liên tục** (`cc2`, `cc3`): tư thế hiện tại, 48 nhiễu `(dx, dy)` trong ±1 mm / ±6 mm, `dθ` co theo bán kính mảnh để đỉnh xa nhất dịch cỡ đó (trần 12°), 16 mẫu toàn dải, rồi 2 coordinate descent có trục xoay.
4. Thành công thì giữ và tăng bước; hỏng thì giảm bước. Trả về layout hợp lệ tốt nhất, kiểm lại bằng `CollisionTracker` mới.

Luật góc được giữ nguyên: chỉ mảnh có `RotationRange::Continuous` (Mode Z) mới xoay. Mode B/S chỉ dịch, test Rust kiểm `AllowedOrientations::allows`.

Bật bằng override `cc_mode` (1–4) của `solve(...)`. Không có `cc_mode` thì mọi lời gọi đi đúng đường Big-Jump cũ. `cc_*` là các núm phụ, xem `CCConfig::apply_overrides`.

| Arm | Vết cắt | Bộ lấy mẫu khi gỡ va chạm |
|---|---|---|
| `cc1_smart_sparrow` | rẻ nhất | `sparrow` (lưới 16 góc) |
| `cc2_smart_local` | rẻ nhất | **cục bộ liên tục** |
| `cc3_random_local` | ngẫu nhiên (luật `sparrow`) | **cục bộ liên tục** |
| `cc4_random_sparrow` | ngẫu nhiên | `sparrow` (đối chứng trong cùng khung, bước theo mm) |

### 1.2 Phát hiện về giả thuyết của brief

Brief cho rằng `sparrow` chỉ duyệt lưới góc rời rạc. Đọc mã `sparrow b8ef0331` cho thấy đúng một nửa:

- Ở **Mode Z, các lần squeeze đã dùng `RotationRange::Continuous`** (`OrientationPolicy.spyrrow_squeeze_orientations` trả `None`). Coordinate descent có trục "wiggle" xoay liên tục 5°→1°, rồi 0.5°→0.05°.
- Nhưng mẫu "focussed" quanh mảnh lấy góc từ **lưới 16 góc cố định** (`ROT_N_SAMPLES = 16`, `uniform_sampler.rs`), không lấy góc hiện tại. Ở dải đã nén chặt, xoay 22.5° tạo chồng lấn lớn. Thực tế chỉ còn coordinate descent từ tư thế cũ làm việc.

Bộ lấy mẫu cục bộ lấp đúng khoảng trống đó: nhiễu nhỏ quanh tư thế hiện tại, có cả góc.

## 2. Giao thức probe (local, không phải benchmark)

Theo Luật đỏ 2–4: chỉ DEV30, không có lần chạy 300 s nào, mọi lời gọi ≤ 60 s, `checker.py` được kiểm SHA trước và sau mỗi script.

1. **Đầu vào** (`probes/gen_strips.py`): chạy `wp22_final_z` không đổi, smoke 60 s, Mode Z, seed `20261224` trên 12 ca DEV30. Hook chỉ-đọc `WP23_DUMP_NEXT` lưu dải N+1 tốt nhất (`probes/strips/`, log `probes/strips/gen_strips.jsonl`).
   - `set_000155` (+181 mm) và `set_000907` (+318 mm) quá xa mép nên không dùng.
   - Lỡ chạy thêm hai ca thư mục `dev` nằm ngoài DEV30 (`set_000765` xong, `set_000662` bị dừng giữa chừng). Cả hai bị bỏ, không dùng ở đâu.
2. **Nén tới bão hòa bằng chính `sparrow`** (`probe_cc.py --prestall 15`): lặp lời gọi deep-rescue của Phase 3.3 (15 s × 3 CPU một vòng). Dừng khi một vòng rút được < 3 mm (tối đa 7 vòng). Mục đích là giả lập trạng thái cuối 300 s, nơi deep rescue thường trả `0–1 mm` (log GHA Vòng 2).
   - `set_000153` (6028 → **5972**) và `set_000836` (6033 → **5999.4**) tự lọt `≤ L` chỉ bằng `sparrow`. Đó là dải 60 s chưa nén xong, không phải ca sát mép thật, nên bị loại khỏi A/B.
   - Còn 8 dải bão hòa trên `L` (`probes/stalled/`). Vòng cuối của mỗi dải rút được 0–3.7 mm trong 15 s.
3. **A/B** (`probes/probe_cc.py`): mọi arm cùng dải vào, **20 s, 3 worker**, seed 7 và 11. Mỗi đầu ra được chấm bằng `checker.check` (tại `L` thật nếu vừa, ngược lại tại `ceil(extent)`) và `safety.margin_audit(required=1.0001)`.
   - `ctl_rescue`: đúng lời gọi deep rescue Phase 3.3 (razor trong `L+18`, explore ngoài đó).
   - `slp`: `slp_compact_strip` của Phase 4, cho đủ 20 s và 40 vòng (pipeline chỉ cho 4 s).

## 3. Kết quả P1 — 8 dải bão hòa × 6 arm × 2 seed = 96 lượt

Mm rút được, trung bình 2 seed. ✅k/2 là số lượt kéo dải xuống `≤ 6000 mm` (thêm 1 kit).

| Dải (N+1) | Vào (mm) | Trên L | `ctl_rescue` | `slp` | `cc1` | **`cc2`** | `cc3` | `cc4` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `set_000347` (38) | 6003.5 | +3.5 | 2.5 | 1.0 | 5.8 ✅2/2 | **6.2 ✅2/2** | 7.3 ✅2/2 | 4.4 ✅2/2 |
| `set_000264` (10) | 6008.0 | +8.0 | 11.1 ✅2/2 | 1.0 | 17.5 ✅2/2 | **22.0 ✅2/2** | 19.4 ✅2/2 | 11.7 ✅1/2 |
| `set_000879` (20) | 6055.8 | +55.8 | 6.4 | 0.4 | 15.3 | **29.9** | 27.2 | 17.8 |
| `set_000174` (19) | 6060.5 | +60.5 | 4.4 | 2.3 | 18.3 | **30.1** | 27.2 | 18.4 |
| `set_000598` (7) | 6084.6 | +84.6 | 4.7 | 0.6 | 12.7 | **14.9** | 15.4 | 9.6 |
| `set_000850` (15) | 6154.7 | +154.7 | 4.6 | 2.0 | 17.0 | **21.2** | 22.0 | 13.7 |
| `set_000384` (19) | 6160.0 | +160.0 | 1.3 | 2.2 | 7.9 | **14.3** | 13.7 | 6.3 |
| `set_000650` (17) | 6258.7 | +258.7 | 4.8 | 1.2 | 20.0 | **25.6** | 15.6 | 8.7 |
| **Trung bình** | | | **5.0** | **1.3** | **14.3** | **20.5** | **18.5** | **11.3** |
| Số dải `≥ 10 mm` | | | 1/8 | 0/8 | 6/8 | **7/8** | 7/8 | 4/8 |

- `set_000347` (874 mảnh, +3.5 mm): `sparrow` (6001.0) và SLP (6002.5) **không** vào được. Mọi arm `cc` đều vào (`cc2` 5995.1 / 5999.4).
- `set_000264` (+8.0 mm): `sparrow` cũng vào được ở seed này (dải chưa thật bão hòa). `cc2` vào với dư 21–22 mm.
- Bộ lấy mẫu là yếu tố chính: `cc2` so với `cc1` thêm +6.2 mm, `cc3` so với `cc4` thêm +7.1 mm. Vết cắt rẻ nhất thêm ít hơn: `cc2` so với `cc3` +2.1 mm, `cc1` so với `cc4` +3.0 mm.
- Dải càng nhiều mảnh, mỗi lượt càng chậm: `set_000347` (874 mảnh) chỉ rút 6 mm trong 20 s.

Dữ liệu thô: `probes/out/P1_ab.jsonl` (96 dòng, mỗi lượt `cc` kèm bộ đếm Rust: lượt thử, thành công, co miễn phí, số đánh giá).

## 4. Ablation P2 — `cc2`, 4 dải sát mép nhất, seed 7, 20 s

| Biến thể `cc2` | `879` | `174` | `264` | `347` | TB | So với mặc định |
|---|---:|---:|---:|---:|---:|---:|
| **mặc định** (1 vết cắt, ±1/±6 mm, 48 mẫu, có `dθ`) | 32.1 | 38.1 | 21.5 ✅ | 4.1 ✅ | **24.0** | — |
| **không xoay** (`cc_rot_cap=0`, chỉ `dx, dy`) | 17.6 | 18.6 | 13.6 ✅ | 6.5 ✅ | 14.1 | **−9.9** |
| 2 vết cắt (`cc_cuts=2`) | 21.2 | 23.8 | 18.4 ✅ | 4.9 ✅ | 17.1 | −6.9 |
| vùng rộng (`cc_t_coarse=12`, 64 mẫu) | 28.4 | 26.6 | 24.6 ✅ | 9.9 ✅ | 22.4 | −1.6 |

- Tắt `dθ` làm mất khoảng 40 % mức rút. **Góc liên tục cục bộ là thành phần thật**, không chỉ là mẫu dịch dày hơn. Điều này xác nhận giả thuyết của brief ở dạng cục bộ.
- Chia bước co ra 2 vết cắt kém hơn. Vùng rộng hơn ngang mức mặc định (chỉ 1 seed, sai số cỡ ±5 mm). Giữ mặc định.

Dữ liệu thô: `probes/out/P2_ablation.jsonl`.

## 5. Giới hạn

- Đầu vào là dải 60 s + nén `sparrow` thêm 15–105 s, không phải dải 300 s thật. Dải 300 s có thể chặt hơn, nên mm thật trên GHA có thể thấp hơn.
- Máy cá nhân, chỉ 2 seed, thời gian thực bị nhiễu. Số liệu đủ cho cổng Go/No-Go, không phải ước lượng `Δcov`.
- Rust test (`cargo test`) và test e2e Python chỉ chạy trên Windows. Linux: lần build GHA đầu tiên của wave wp23 là lần kiểm đầu.

## 6. Commit 2 — biến thể opt-in `wp23_cc_z` + wave GHA `wp23-cc-z`

### 6.1 Biến thể

`wp23_cc_z` = `wp22_final_z` (giữ nguyên `tight_y_rescue`, `clean_flat_guard`, `wall_override_pp=0.020`, `rem_rebuild_quick`, `safe_deadline`) cộng 4 khóa:

| Khóa | Giá trị | Ý nghĩa |
|---|---:|---|
| `wp23_cc` | `True` | bật Step 3.00 |
| `wp23_cc_reach_mm` | 60 | chỉ dải N+1 trong `(L, L+60]` (dải ≤ 60 mm = +0.798 pp trần BTC-1000) |
| `wp23_cc_sec` | 18 | mỗi lần gọi, `min(18, max(8, còn lại − 4.5))` s, 3 worker |
| `wp23_cc_max` | 6 | tối đa 6 lần gọi cho một `target_n` |

**Step 3.00** chạy đầu mỗi vòng Phase 3, trước Track W/B/A. Nếu dải N+1 tốt nhất nằm trong tầm, đã đổi hơn 0.5 mm từ lần gọi trước, và còn ≥ 12 s, thì dải được làm phẳng và đưa cho `continuous_compact.rs` (`cc_mode 2`, `cmpr_strikes 2`, `cmpr_iters 16`) qua `wallpaper_lib.whole_strip_cc_squeeze`. Hàm này dùng cùng instance, thang relief, export và `validate_layout` với whole-strip squeeze cũ.

- Rút được: ghi vào `best_strip_all`. Nếu `≤ L` thì `try_adopt`, tức vẫn qua `checker` + `margin_audit` + micro-jitter như mọi nguồn khác. Sau đó `continue` để vòng sau gọi tiếp khi dải còn trong tầm.
- Không rút được: rơi xuống các bước cũ của vòng đó.
- Build thiếu bộ nén (`spyrrow.__wp23_cc__` vắng) thì Step 3.00 tắt hẳn (`wp23_cc_ready: false` trong log).
- Mọi biến thể khác không đổi. Chuỗi seed chỉ bị tiêu khi Step 3.00 chạy. Test khóa điều này: `test_wp22_remfix`, `test_wp23_cc::test_no_variant_changed`, `test_wp23_variant`.

### 6.2 Tích hợp build (không đổi `build_spyrrow_bigjump.sh`)

`patch_spyrrow_bigjump.py` gọi thêm `patch_spyrrow_wp23.apply_cc` **chỉ khi** tìm thấy `patch_spyrrow_wp23.py` và `continuous_compact.rs`, hoặc cạnh nó (payload GHA phẳng), hoặc trong `experiments/wp23_opus_rust` (`find_wp23`). Đã kiểm trên nguồn gốc (`git archive` của spyrrow `v0.10.0` và sparrow `b8ef0331`):

| Bố cục | `lib.rs` / `optimizer/mod.rs` sau vá |
|---|---|
| payload cũ (không có 2 tệp wp23) | **giống byte** bản vá của `main` (`f9ca38a`) → wave cũ không đổi |
| payload wave wp23 (phẳng) | giống byte bản build đã probe và test ở trên |

`build_wp21_configs.py` chỉ thêm 2 tệp wp23 vào payload khi có biến thể `wp23_*`. Lệnh của wave đó kiểm thêm `getattr(spyrrow, '__wp23_cc__', False)` để hỏng ngay nếu build mất bộ nén. Wave khác giữ nguyên lệnh và payload (test).

### 6.3 Kiểm tra local

| Kiểm tra | Kết quả |
|---|---|
| `cargo test --release --lib continuous_compact` (Windows, rustc 1.100.1) | **2/2** (4 mode co dải lỏng > 10 mm, hợp lệ, giữ luật góc) |
| Cảnh báo Rust | 0 cảnh báo mới (chỉ cảnh báo cũ ở `periodic_p2.rs:1312`) |
| `pytest experiments/wp23_opus_rust experiments/wallpaper_router experiments/bigjump_v3/test_bigjump_v3.py experiments/wp22_opus_r2/test_*.py` có `SPYRROW_WP23_DIR` | **45/45** |
| Smoke 60 s `wp22_final_z` vs `wp23_cc_z`, seed 4242, `347/264/174` (`smoke/cc_z_60s`) | **6/6 ok** (checker, margin, góc, không quá giờ). Step 3.00 **không** chạy ở 60 s: dải trong tầm xuất hiện khi Phase 3 chỉ còn < 12 s. |
| Smoke cơ chế 60 s, bản sao dev với tầm 1000 mm (không commit), `264/174` (`smoke/cc_z_mech_60s`) | **2/2 ok**. Step 3.00 gọi 2 lần mỗi ca, mỗi lần 18 s: `6350.9→6138.6→6092.1`, `6230.9→6170.0→6151.5` |

### 6.4 Wave GHA `wp23-cc-z` (36 cặp, chưa dispatch)

9 ca DEV30 hay sát mép (`153, 174, 264, 347, 384, 650, 836, 850, 879`) × 2 seed **mới** (`112358`, `924681`, chưa có trong repo) × {`wp22_final_z`, `wp23_cc_z`}, mỗi bên ghép cặp với V1-300s như `confirm5`. Tổng `36` cặp trên 11 tài khoản (192 slot, một đợt).

```bash
python experiments/wallpaper_router/build_wp21_configs.py --suite confirm5 --run-tag wp23-cc-z \
  --cases set_000153 set_000174 set_000264 set_000347 set_000384 set_000650 set_000836 set_000850 set_000879 \
  --variants wp22_final_z wp23_cc_z --seeds 112358 924681      # -> plan_/config_wp23-cc-z.json (đã commit)
python -m tools.gha_orchestrator prepare  --config experiments/wallpaper_router/config_wp23-cc-z.json
python -m tools.gha_orchestrator dispatch --config experiments/wallpaper_router/config_wp23-cc-z.json
python -m tools.gha_orchestrator watch    --config experiments/wallpaper_router/config_wp23-cc-z.json --interval 45
```

Cách đọc kết quả: so `wp23_cc_z` với `wp22_final_z` theo từng (ca, seed), cùng V1 làm mốc.

- Cơ chế: sự kiện `wp23_cc` (`before`, `after`, `sec`) trong `events.jsonl`, nguồn `p3_cc_*` của incumbent.
- Rủi ro chính: Step 3.00 lấy giờ Phase 3 của Track W/B/A. Nếu bộ nén không đưa được dải xuống `L`, phần giờ đó mất. Cần đếm cả ca `wp23` thua `wp22` lẫn ca thắng.
- Đề xuất cổng: tổng `ΔN(wp23 − wp22) ≥ +2` trên 18 cặp và **0** ca thua thì mở wave BTC60. Ngược lại, xem `wp23_cc` trong log để chỉnh `reach`/`sec`.

### 6.5 Chưa làm (theo thứ tự ưu tiên của brief)

- Mũi 2 (lưới góc theo hình học, tinh lưới quanh `θ*`) và Mũi 3 (góc riêng từng mảnh, Mini Garment B/C) chưa làm, vì Mũi 1 đã GO và Commit 2 là bước kế.
- Bộ nén đã giữ luật góc từng mảnh (`AllowedOrientations`). Ở Mode B/S nó chỉ dịch mảnh. Hiệu quả ở B/S chưa đo.

## 7. E2E tối 24/12 (theo `docs/HANDOFF_OPUS_E2E_TONIGHT.md`)

### 7.1 Kết quả wave `wp23-cc-z` (đội GHA chạy, `results/wallpaper_router/report_wp23_cc_z_36pairs.json`)

Lõi Rust chạy tốt trên Linux: 19/20 lần gọi rút ngắn dải, trung bình −11.8 mm, tối đa −57.3 mm, 3 lần kéo thẳng xuống `< 6000 mm`, 0 invalid, 0 timeout. Nhưng H2H với `wp22_final_z` là `0W/16T/2L`, vì Step 3.00 lấy giờ của Track W/B (`set_000264` gọi 5 lần = 90 s). Chủ đã thêm **`wp23_cc_p33`**: bộ nén ở Step 3.3, thay deep rescue, tầm 50 mm, tối đa 2 lần.

### 7.2 Biến thể mới **`wp23_cc_p33x`** = `wp23_cc_p33` + 2 núm

| Núm | Làm gì | Lý do |
|---|---|---|
| `wp23_cc_tight_relief` | lần gọi `cc` trên dải `≤ L+16 mm` bắt đầu ở relief `0.0048` (sep ≈ 1.004 mm) | ý Bước 2.1 của handoff; thang relief cũ đã xuống tới 1.0018 mm |
| `wp23_cc_final` (+ `reach 60 mm`, `max 12 s`, `reserve 8 s`) | **Phase 4a**: thời gian còn lại trước SLP đi cho thêm 1 lần `cc` nếu dải N+1 `≤ L+60`. Phase 3 kết thúc sớm 8 s **chỉ khi** đang có dải như vậy | đuôi chạy thường bị bỏ phí. SLP chỉ rút ~1 mm, `cc` rút 10–50 mm trong 12 s |

Kiểm local (smoke 60 s, seed 4242, `smoke/cc_z_60s`, `smoke/p33_60s`, `smoke/p33x_60s`):

| Ca | `wp23_cc_z` | `wp23_cc_p33` | **`wp23_cc_p33x`** |
|---|---:|---:|---:|
| `set_000264` | N=9 | N=9 | **N=10** (Phase 4a: `6017.2 → 5985.1`, nguồn `p4_cc_final`) |
| `set_000347` | N=37 | — | N=37 (dải N+1 `6069.8` ngoài tầm, không gọi) |

Mọi lượt hợp lệ (checker, margin ≥ 1.0001, góc), không quá giờ. Smoke 60 s chỉ chứng minh cơ chế chạy đúng, không đo được lợi ích ở 300 s.

### 7.3 Dò núm `cc2` local (P3, 4 dải bão hòa × 2 seed, 18 s × 3 CPU, `probes/out/P3_screen.jsonl`)

| Núm | TB rút (mm) |
|---|---:|
| mặc định | **26.0** |
| `cmpr_iters=10` | 26.4 |
| `cc_step0=3, step_max=10` | 24.8 |
| `cc_local_n=32` | 23.8 |
| `cc_cont_n=0` | 22.3 |
| `cmpr_iters=24, strikes=3` | 20.0 |

Không núm nào thắng rõ mặc định (sai số ~±3 mm), nên **giữ mặc định**. 48/48 lượt hợp lệ.

### 7.4 Wave Bước 1 `wp23-cc-p33-v1` (54 cặp, đã dispatch 24/12)

9 ca DEV30 × 2 seed (`112358`, `924681`, giống wave `wp23-cc-z`) × {`wp22_final_z`, `wp23_cc_p33`, `wp23_cc_p33x`}. Chạy trên **6 acc gốc** (120 slot, một đợt ~13 phút), theo luật bảo vệ acc của handoff §2.3.

Hai chỗ phải gỡ trên máy này:

| Vấn đề | Cách gỡ |
|---|---|
| Không có file khóa chung `MVP_ARTIFACT_KEY` | **Không đụng secret chung**. `gha/setup_wave_key.py` tạo khóa riêng mới, lưu ở `<git-common-dir>/wp23-artifact-20261224.key` (git không theo dõi, không in ra), rồi thêm secret **mới** `WP23_ARTIFACT_KEY` vào 8 repo `geo-sweeps` còn sống. Config wave sinh bằng `build_wp21_configs.py --secret-name WP23_ARTIFACT_KEY --key-filename wp23-artifact-20261224.key`. Mặc định của builder vẫn ra đúng block cũ (test). |
| Push gói đã niêm phong (~13 MB) bị `HTTP 401` với helper `gh` | POST dạng chunked vượt `http.postBuffer` 1 MiB không gửi lại được sau 401. `run_wave.ps1` đặt `http.postBuffer=500MB` qua biến môi trường `GIT_CONFIG_*`, nên không đổi orchestrator lẫn git config toàn cục. |

`doctor` OK cả 6 repo (push + secret `WP23_ARTIFACT_KEY`). `dispatch`: 6/6 shard, 54 job đang chạy.

Lệnh chạy lại cả vòng (doctor → dispatch → watch → báo cáo H2H):

```powershell
$env:GEO_SWEEPS_OWNERS = "lenamkhanhh,KenGieth,lenamkhanh070820072-cloud,thegayaic-cpu,user07080403-lab,wibulord2k7"
powershell -ExecutionPolicy Bypass -File experiments\wp23_opus_rust\gha\run_wave.ps1 `
  -Config experiments\wallpaper_router\config_wp23-cc-p33-v1.json -Base wp22_final_z -New wp23_cc_p33x `
  -Report results\wallpaper_router\report_wp23_cc_p33_v1.json
python experiments\wp23_opus_rust\gha\h2h_report.py --run-dir bench\work\wallpaper_router\wp23-cc-p33-v1 `
  --base wp22_final_z --new wp23_cc_p33 --out results\wallpaper_router\report_wp23_cc_p33_v1_p33.json
```

`gha/h2h_report.py` đọc `batches/*/pair.json` (thư mục `collect` giải nén ra; vẫn nhận thêm tầng `out/`) và `trial/events.jsonl` (có test `test_h2h_report.py`, phủ cả 2 kiểu thư mục). Nó ra: từng biến thể vs V1 (W/T/L, Δcov, bootstrap theo family), H2H theo (ca, seed), và số liệu `wp23_cc` (số lần gọi theo stage, mm rút, số lần thắng trực tiếp `p3_cc_*` / `p4_cc_final`).

### 7.5 Kết quả wave `wp23-cc-p33-v1` (54/54 cặp, `results/wallpaper_router/report_wp23_cc_p33_v1_54pairs.json`)

Mỗi biến thể so với V1-300s chạy trong cùng job GHA, 18 cặp mỗi biến thể:

| Biến thể | W/T/L vs V1 | ΔN | cov V1 → trial (%) | Δcov (pp) | CI95 theo family | P>0 | max wall | gap min |
|---|---|---:|---|---:|---|---:|---:|---:|
| `wp22_final_z` | 4/13/1 | +3 | 84.01 → 84.85 | +0.845 | [−0.16; +2.02] | 0.931 | 288.8 s | 1.0077 mm |
| `wp23_cc_p33` | 4/13/1 | +3 | 84.25 → 85.02 | +0.776 | [−0.25; +2.03] | 0.915 | 284.4 s | 1.0077 mm |
| `wp23_cc_p33x` | 4/13/1 | +3 | 83.92 → 85.07 | +1.151 | [−0.42; +3.29] | 0.889 | 287.0 s | 1.0071 mm |

Cả 3 biến thể (và V1) có 0 invalid, 0 timeout.

H2H theo (ca, seed), 18 cặp:

| So sánh | W/T/L | ΔN | Các ca khác nhau |
|---|---|---:|---|
| `wp23_cc_p33` vs `wp22_final_z` | 2/15/1 | **+1** | `set_000153` s112358 28→29 (nguồn `p3_cc_0`, `cc` rút 16.8 mm), `set_000384` s112358 18→19, `set_000879` s112358 20→19 |
| `wp23_cc_p33x` vs `wp22_final_z` | 2/15/1 | +1 | `set_000153` s112358 28→29, `set_000650` s112358 16→17, `set_000879` s112358 20→19 |
| `wp23_cc_p33x` vs `wp23_cc_p33` | 1/16/1 | 0 | `set_000650` s112358 16→17, `set_000384` s112358 19→18 |

`set_000264` hòa ở cả 2 seed (10 = 10), nên không hồi quy. Ca thua `set_000879` s112358 không đến từ `cc`. Ở `wp22_final_z` bộ thứ 20 đến từ `p3_track_p2_1`. Ở `p33` và `p33x`, Phase 1/2 cho ρ thấp hơn ngay từ đầu (P1 0.855 so với 0.863, P2 0.869 so với 0.878), nên Track P2 không ra 20 bộ. Khả năng cao đây là nhiễu runner. `cc` của `p33` được gọi muộn (t = 280 s, còn 15 s) và chỉ rút dải N+1 từ 6008.9 xuống 6003.5 mm.

Số liệu `cc`:

| | `wp23_cc_p33` | `wp23_cc_p33x` |
|---|---:|---:|
| Số lần gọi | 4 (step33) | 7 (3 step33 + 4 final) |
| Rút > 0.5 mm | 4/4 | 6/7 |
| TB / max rút | 9.15 / 16.78 mm | 6.51 / 16.07 mm |
| Thắng trực tiếp (`p3_cc_*` / `p4_cc_final`) | 1 (`set_000153`) | 0 |

Kết luận Bước 1: `wp23_cc_p33` qua cổng của handoff (ΔN ≥ +1, không hồi quy `set_000264`, 0 invalid, 0 timeout), nên chạy tiếp xác nhận BTC60 × 2 seed. `wp23_cc_p33x` hòa `p33` (ΔN 0), đuôi Phase 4a không thắng ca nào, nên giữ opt-in và không đưa lên BTC60.

### 7.6 Xác nhận BTC60 × 2 seed (`wp23-cc-p33-btc60`, 240 cặp)

Thiết kế là H2H trong cùng một wave. `build_wp21_configs.py --suite dev100` nay nhận `--variants` (test `test_dev100_jobs`). Khi chỉ có một biến thể, builder vẫn ra `plan_dev100.json` / `config_dev100.json` y hệt từng byte. Wave gồm 60 ca BTC60 × seed {42, 662607} × {`wp22_final_z`, `wp23_cc_p33`} = 240 cặp, chạy trên 8 acc (142 slot, 2 đợt). `wp22_final_z` được chạy lại trong wave vì máy này không có số per-case của wave `wp22-final-z-btc60` (`report_wp22_final_z_btc60_6seed.json` chỉ có tổng theo seed). So cùng đợt runner cũng công bằng hơn so với số cũ.

```powershell
$env:GEO_SWEEPS_OWNERS = "lenamkhanhh,KenGieth,lenamkhanh070820072-cloud,thegayaic-cpu,user07080403-lab,wibulord2k7,khanhdz36667,Nhan-cpp"
python experiments\wallpaper_router\build_wp21_configs.py --suite dev100 --run-tag wp23-cc-p33-btc60 `
  --variants wp22_final_z wp23_cc_p33 --seeds 42 662607 --secret-name WP23_ARTIFACT_KEY --key-filename wp23-artifact-20261224.key
powershell -ExecutionPolicy Bypass -File experiments\wp23_opus_rust\gha\run_wave.ps1 `
  -Config experiments\wallpaper_router\config_wp23-cc-p33-btc60.json -Base wp22_final_z -New wp23_cc_p33 `
  -Report results\wallpaper_router\report_wp23_cc_p33_btc60.json -MaxMinutes 55
```

Kết quả: 240/240 cặp, 0 job lỗi (`results/wallpaper_router/report_wp23_cc_p33_btc60.json`).

Mỗi biến thể so với V1-300s, 120 cặp:

| Biến thể | W/T/L vs V1 | ΔN | cov V1 → trial (%) | Δcov (pp) | CI95 theo family | P>0 | max wall | gap min |
|---|---|---:|---|---:|---|---:|---:|---:|
| `wp22_final_z` | 15/101/4 | +11 | 83.81 → 84.16 | +0.348 | [−0.01; +0.72] | 0.973 | 287.6 s | 1.0051 mm |
| `wp23_cc_p33` | 17/101/2 | **+15** | 83.78 → 84.35 | **+0.569** | [+0.20; +0.99] | 0.9997 | 285.3 s | 1.0067 mm |

Cả 2 biến thể có 0 invalid, 0 timeout, 0 thua nặng (≤ −2). `wp22_final_z` trong wave này ra ΔN +11, khớp đúng số cũ của nó trên 2 seed này (+4 ở s42, +7 ở s662607).

H2H `wp23_cc_p33` vs `wp22_final_z` trên cùng (ca, seed):

| Tập | Cặp | W/T/L | ΔN | Δcov (pp) | CI95 theo family | P>0 | sign test (1 phía) |
|---|---:|---|---:|---:|---|---:|---:|
| BTC60 | 120 | **7/111/2** | **+5** | +0.186 | [−0.02; +0.42] | 0.961 | p = 0.090 |
| DEV30 | 60 | 6/54/0 | +6 | +0.431 | [+0.12; +0.81] | 0.9985 | p = 0.016 |
| UNSEEN30 | 60 | 1/57/2 | −1 | −0.059 | [−0.31; +0.15] | 0.342 | p = 0.875 |

Số liệu `cc`: 20 lần gọi (đều ở step33), 20/20 rút > 0.5 mm, TB 7.86 mm, max 19.3 mm. Có 3 lần `cc` trực tiếp ra kết quả tốt nhất (`p3_cc_0`): `set_000384` s662607 (→ 19, thắng H2H), `set_000405` s42 và `set_000649` s662607 (→ hòa, `wp22` đạt cùng N bằng Phase 1/2).

Soi từng ca khác nhau (`trial/events.jsonl`):

| Ca | H2H | `cc` gọi | Nguồn N tốt nhất | Ghi chú |
|---|---|---:|---|---|
| `set_000384` s662607 | 18 → 19 | 1 | `p3_cc_0` | thắng nhờ `cc` |
| `set_000153` s662607, `set_000454` s662607, `set_000772` s42 | +1 | 0 | `p3_track_p1_1` | không do `cc` |
| `set_000465` s42, `set_000879` s42 | +1 | 0 | `p3_track_p2_1` | không do `cc` |
| `set_000248` s42 | 9 → 10 | 0 | `p1_direct_p2` | Phase 1 giống hệt nhau, nên đây là nhiễu runner |
| `set_000021` s42 | 21 → 20 | 1 (−4.9 mm) | `dp_p1a` | `wp22` ra 21 bộ từ `p3_track_p2_1`; `cc` không kéo dải N+1 về dưới L (còn lố 13.4 mm) |
| `set_000138` s662607 | 24 → 23 | 1 (−15.5 mm) | `dp_p1a` | `wp22` ra 24 bộ từ `p3_track_p2_1`; `cc` còn lố 8.5 mm |

Đọc kết quả:

1. `wp23_cc_p33` đạt đúng luật Checklist §4.4 trên tổng BTC60: ΔN +5 > 0, 0 invalid, 0 timeout, 0 thua nặng.
2. Nhưng chưa thắng rõ. CI95 của Δcov H2H còn chạm 0, sign test p = 0.09.
3. Toàn bộ phần thắng nằm ở DEV30 (tập dùng để phát triển `cc`). UNSEEN30 hòa hoặc hơi thua (ΔN −1).
4. Chỉ 1/7 trận thắng đến trực tiếp từ `cc`. 6 trận còn lại và cả 2 trận thua đến từ các track Phase 1–3, tức chủ yếu là nhiễu chạy-lại. Hiệu ứng thật của `cc` có dương nhưng nhỏ, cỡ +1 đến +3 bộ trên 120 cặp.

Luật đặt trước khi xem Mini Garment (wave `wp23-cc-p33-mg18`, mục 7.7): chỉ đổi bản chốt Mode Z sang `wp23_cc_p33` nếu Mini Garment v2 không hồi quy so với `wp22_final_z` ở cả Mode Z lẫn Mode B (ΔN ≥ 0, 0 invalid, 0 timeout, 0 thua nặng, 100% `ori_ok`). Nếu không, giữ `wp22_final_z` làm bản chính và để `wp23_cc_p33` ở dạng opt-in.

### 7.7 Mini Garment v2: H2H trực tiếp `wp23_cc_p33` vs `wp22_final_z` (`wp23-cc-p33-mg18`, 108 cặp)

18 rập may thật × seed {42, 271828, 314159} × Mode {Z, B}. Mỗi job chạy `wp22_final_z` (bên `base`) và `wp23_cc_p33` (bên `trial`) trên cùng runner, nên so trực tiếp, không cần số cũ. Handoff gợi ý base `wp21_flat_only`; ở đây đổi base sang `wp22_final_z` vì câu hỏi cần trả lời là "`p33` có hơn `wp22` không". Mode B khóa cứng 0°/180° (tilt 0). Lõi Rust giữ nguyên góc của mảnh có góc rời rạc (test Rust `discrete_items_keep_their_angles`), và `bs_pair_runner.py` kiểm lại góc từng mảnh (`ori_ok`).

```powershell
python experiments\wallpaper_router\build_wp21_configs.py --suite mini_garment --run-tag wp23-cc-p33-mg18 `
  --variant wp23_cc_p33 --base-variant wp22_final_z --modes Z B --cases <18 mã mg_*> `
  --secret-name WP23_ARTIFACT_KEY --key-filename wp23-artifact-20261224.key
```

Kết quả: 108/108 cặp, 0 job lỗi (`results/wallpaper_router/report_wp23_cc_p33_mg18.json`).

| Mode | Cặp | W/T/L (`p33` vs `wp22`) | ΔN | cov `wp22` → `p33` (%) | Δcov (pp) | CI95 theo family | Hòa: Δ dải N+1 | `cc` gọi |
|---|---:|---|---:|---|---:|---|---:|---:|
| Z (360°) | 54 | 1/52/1 | 0 | 83.42 → 83.43 | +0.010 | [−0.37; +0.40] | −2.9 mm | 2 |
| B (khóa 0°/180°) | 54 | 0/52/2 | **−2** | 81.76 → 81.40 | −0.352 | [−1.06; 0.00] | −5.8 mm | 1 |

Cả 2 bên có 0 invalid, 0 timeout, 108/108 `ori_ok`. Gap nhỏ nhất bên `p33` là 1.0006 mm (`mg_A03` s314159 Mode Z, nguồn `p4_slp_highs`, không phải `cc`), vẫn trên ngưỡng 1.0001 mm.

Các ca khác nhau:

| Ca | Mode | `wp22` → `p33` | Nguồn ở `wp22` | Vì sao |
|---|---|---|---|---|
| `mg_A03_shirt_ls_f_v2` s314159 | Z | 12 → 13 | `dp_quick1` | Track B của `p33` ra dải N+1 dài 12 003.0 mm (của `wp22` là 12 060). `cc` rút thêm 0.5 mm, rồi SLP Phase 4 rút 3.7 mm xuống 11 998.75 → 13 bộ. Phần lớn công là của Track B và SLP |
| `mg_A02_jeans_slim_v2` s42 | Z | 13 → 12 | `p3_track_b_1` | Track B của `p33` không ép được dải N+1 về dưới L; `cc` không được gọi |
| `mg_B04_shorts_SMLx_v2` s42 | B | 9 → 8 | `p3_track_b_1` | cùng điểm đầu (~12 075 mm), Track B của `wp22` ép xuống 11 972, của `p33` chỉ xuống 12 062 (lố 62 mm, ngoài tầm `cc` 50 mm) |
| `mg_B04_shorts_SMLx_v2` s314159 | B | 9 → 8 | `p3_track_p2_1` | Track P2 của `p33` không ra 9 bộ; `cc` không được gọi |

Không trận thua nào do `cc`. Cả 3 trận thua đến từ Track B / Track P2 ở Phase 3 (cùng code ở 2 bản, khác nhau do ngẫu nhiên). Mode B vẫn ra ΔN −2, nên **trượt luật đặt trước ở mục 7.6**.

### 7.8 Kết luận E2E tối 24/12

Tổng H2H trực tiếp `wp23_cc_p33` vs `wp22_final_z` trong 3 wave hôm nay:

| Tập | Cặp | W/T/L | ΔN |
|---|---:|---|---:|
| DEV30, 9 ca × 2 seed mới (`wp23-cc-p33-v1`) | 18 | 2/15/1 | +1 |
| BTC60 · DEV30 × 2 seed | 60 | 6/54/0 | +6 |
| BTC60 · UNSEEN30 × 2 seed | 60 | 1/57/2 | −1 |
| Mini Garment v2 · Mode Z | 54 | 1/52/1 | 0 |
| Mini Garment v2 · Mode B | 54 | 0/52/2 | −2 |
| **Tổng** | **246** | **10/230/6** | **+4** |

Trên các tập chưa dùng để phát triển (UNSEEN30 + Mini Garment) là 2W/5L, ΔN −3. Sign test của tổng 10W/6L ra p = 0.23 (1 phía).

Quyết định theo Checklist §4.4: **giữ `wp22_final_z` làm bản chốt Chung kết ở mọi mode.** `wp23_cc_p33` đạt luật ΔN > 0 trên tổng BTC60, nhưng chưa vượt rõ: phần thắng chỉ nằm ở DEV30, và Mini Garment Mode B hồi quy ΔN −2. `wp23_cc_p33` (và `wp23_cc_p33x`) giữ dạng opt-in.

Điều chắc chắn về lõi Rust: an toàn (0 invalid, 0 timeout, góc rời rạc giữ nguyên trong Mode B) và hiệu quả khi được gọi (BTC60 20/20 lần rút, TB 7.9 mm). Nhưng nó ít khi có dịp chạy: 20 lần trên 120 lượt BTC60 và 3 lần trên 108 lượt Mini Garment. Trên BTC60 nó trực tiếp ra kết quả tốt nhất 3 lần, nhưng chỉ 1 lần thành hơn bộ so với `wp22`. Nhiễu của Phase 1–3 (±1 bộ mỗi cặp) lớn hơn tác dụng đó, nên cần nhiều cặp hơn hẳn mới đo được.

Hướng tiếp nếu muốn đẩy `cc`:
1. Tách riêng tác dụng của `cc`: biến thể `wp22_final_z` + `cc` step33 mà không bật `smart_track_a` (hiện `p33` đổi 2 thứ cùng lúc).
2. Cho `cc` nhiều dịp hơn: nới tầm 50 mm lên khoảng 70 mm. Hai trận thua `mg_B04` dừng ở dải lố 62 và 68 mm, ngay ngoài tầm hiện tại.
3. Đo trên tập lớn hơn (UNSEEN30 × 4 seed mới, hoặc một phần BTC-1000) trước khi đổi bản chốt.

## 8. Tái lập

```powershell
# build (Windows; GHA dùng build_spyrrow_bigjump.sh không đổi, xem Commit 2)
python experiments/wp23_opus_rust/patch_spyrrow_wp23.py <spyrrow_v0.10.0> <sparrow_b8ef0331>
maturin build --release --features simd   # RUSTC_BOOTSTRAP=1, RUSTFLAGS=-C target-cpu=x86-64-v3
# đầu vào, nén tới bão hòa, A/B
python experiments/wp23_opus_rust/probes/gen_strips.py --spyrrow <dir> --out <strips> set_000174 ...
python experiments/wp23_opus_rust/probes/probe_cc.py --spyrrow <dir> --arms none --prestall 15 --prestall-rounds 6 --prestall-stop-mm 3 --stall-out <stalled> --out stall.jsonl <strips>/*.json
python experiments/wp23_opus_rust/probes/probe_cc.py --spyrrow <dir> --seconds 20 --seeds 7 11 --out P1_ab.jsonl <stalled>/*.json
python experiments/wp23_opus_rust/probes/summarize.py P1_ab.jsonl
```
