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

## 6. Tái lập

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
