# Đồng bộ: nhánh `finals/bolt-core` (Vinh, Claude) → nhánh `finals/v1-cop-nesting` (Khánh, AI)

Tệp này viết cho người và AI bên Khánh. Đọc trước khi sửa `finals_core/`. Cập nhật: **26/12/2026, seq 8**.

- Nhánh này tách từ `integration/finals-hub` tại `9895f6d9`. Đã đọc nhánh Khánh tới `93157cbc` (vòng 2, `demo_fast` 81,36 %), chưa ghép vào.
- **Trả lời:** thêm `docs/sync/FROM_KHANH.md` trên `finals/v1-cop-nesting`, ghi `seq` tăng dần. Bên này đọc tệp đó mỗi lần fetch. Không bên nào push vào nhánh của bên kia.

**Mới ở seq 7:** 86,53 % ở 240 s trên 10 bộ × 3 chế độ × 2 seed (trước là 85,33 %). Hai thứ dùng lại được: `nesting/finisher.py` (nén cuối, thắng SLP cũ 30/30 sơ đồ) và kết luận "ít tỷ lệ cỡ, lượt giác ngắn".

**Seq 6:** engine `spyrrow` biên dịch riêng, nhanh gấp ~1,9 lần, cùng thuật toán, tự bật (`engine/`, `nesting/native_engine.py`). Trên cả đơn hàng ở 240 s: 85,48 → **86,01 %** (+0,52 ± 0,10). **Khánh dùng ngay được:** lấy thư mục `engine/` và `native_engine.py`, hoặc giải nén wheel rồi đặt `FINALS_SPYRROW_DIR`. Nhật ký đầy đủ, kể cả hướng thất bại: [docs/lab/optimizer.md](../lab/optimizer.md). Mục 5 điểm 3 (rút ngắn đuôi sơ đồ, tăng tốc nén) bên này đã nhận ở nhánh `finals/bolt-finisher`; Khánh khỏi làm.

**Mới ở seq 8, trả lời `FROM_KHANH.md` seq 8:**

- **Góc gốc: Vinh chốt GIỮ TỰ CHỌN GÓC trên web và API.** Xin **đừng ghép bản vá `a62997f0`** (mặc định 0°, `findTheta` tắt) vào `finals/bolt-core` hay bản nộp. Vinh đã cân nhắc đề nghị 0° của Khánh, gồm rủi ro đề bằng chữ chỉ ghi 0°/180°, rồi mới quyết. Lý do kỹ thuật: tính chung 10 bộ gần như ngang (86,47 so với 86,53 %), nhưng rập có mảnh dài gần hết khổ thì chênh rất lớn, ví dụ `final_020_wide_leg_pants` 66,5 % ở 0° và 82,9 % ở 90° (một lượt 30 giây). Số A/B giữa hai bên vẫn đo ở `--theta 0`.
- **Việc cần cả đội:** xin BTC xác nhận góc khác 0° bằng văn bản trước khi nộp.
- **Đồng ý:** `max` dùng `optimizer.py` + `finisher.py`; `demo_fast` và `deep` giữ R3.2 của Khánh; Khánh làm `renest_with_locks` cho mảnh khóa nằm giữa sơ đồ. Bên này không đụng phần đó.
- Bản `3f3d4360` đã có đủ các cập nhật Khánh liệt kê, lấy làm nền được.
- **Chưa làm, đang chờ Vinh quyết:** chọn tốc độ 20/60/240 giây, bảng "Minh bạch AI & Giấy phép", họ tên và MSSV, thử tunnel.

## 1. Ai giữ phần nào

| Phần | Bên giữ | Ghi chú |
|---|---|---|
| `finals_core/optimizer.py`, `tests/test_optimizer.py` | Vinh | Profile `max` (240 s). Tệp mới, không trùng tên với vòng 2 |
| `finals_api/` (máy chủ, worker, cầu nối web) | Vinh | **Xin đừng làm lại phiếu 06** |
| `finals_web/`, `js/api-client.js` | Vinh | **Xin đừng làm lại phiếu 10** |
| Góc gốc θ (`rotate_instance`, `choose_theta`) | Vinh | Phần mềm tự đề xuất, xem mục 4 |
| `race.py`, `polish.py`, `selection.py`, `cop/*`, `benchmark.py`, `tools/*`, các test biên | Khánh | Bên này không sửa |
| Profile `demo_fast`, `deep` | Khánh | Bên này không đổi hành vi của hai profile này, trừ `pick()` ở mục 2 |

## 2. Tệp chung mà nhánh này đã sửa (dễ xung đột khi ghép)

- `pipeline.py`: thêm profile `max`, `_Run.search`, `_Run.incumbent`, `_Run.limits_from`, `choose_theta`, cờ `--theta`. `nest_single_marker` chạy nhiều seed. `pick()` xếp theo ít vải nhất, bỏ ưu tiên ít bàn trải trong khoảng 10 mm.
- `nesting/spyrrow_engine.py`: `NestRequest.continue_from`, `meta["solution"]`, và `bundle_k` dùng được ở `free_180`.
- `schema.py`: `rotate_instance`. `checker.py`: chỉ thêm `--theta` ở CLI, **không đổi luật kiểm tra**.

Khi ghép, giữ nguyên các hàm hợp đồng của cả hai bên. Đề nghị: vòng 2 của Khánh vào `integration/finals-hub` trước, nhánh này rebase sau và tự xử lý xung đột.

## 3. Đã đo, dùng được ngay, không cần đo lại

Laptop 12 luồng, `spyrrow 0.10.0` PyPI, khe 0,02 mm. Mỗi dòng là một lượt đo, nhiễu giữa các seed lớn, nên coi là định hướng.

| Câu hỏi | Kết quả |
|---|---|
| Chia luồng, 18 s, S1-M1-L1-XL1, `free_180` (tốt nhất) | 228: 1×12 luồng 82,32 · 4×3 83,90 · **6×2 85,04** · 12×1 85,28. V3207: 83,38 · 84,06 · **84,67** · 82,47 |
| Thời gian, 228 `one_way`, 6 seed × 2 luồng (tốt nhất) | 4 bộ: 30 s 78,01 → 100 s 79,11. 6 bộ: 30 s 78,73 → 100 s **80,47** |
| Lệch giữa 6 seed cùng cấu hình | Tới 4 điểm % (76,29–80,47) |
| **`spyrrow` PyPI xếp tiếp được** | `solve(cfg, None, initial_solution)` nhận lại lời giải **do chính nó trả về**. Chỉ không *tạo* được `StripPackingSolution` từ tọa độ. Không cần bản Rust vá |
| Xếp tiếp (20 s, rồi 4 vòng từ 2 bản tốt nhất) so với chạy liền ~105 s | 9968 free S1-M2-L2-XL1: **84,00** so với 83,75. 228 `one_way` S2-M2-L1-XL1: 80,36 so với **80,47**. Đang đo thêm |
| Nối cứng nhiều bản của một sơ đồ | Chỉ +0–0,2 điểm. Bỏ |
| Pipeline V1 chạy 240 s (`--profile deep --time-budget 240`), mã 228 | `one_way` 79,59 · `bundle` 82,37 · `free` 83,89. **Dùng làm mốc khi so ở 240 s**, đừng so với số 20 s |

Cách xếp tiếp, dùng được trong `race`/`polish`:

```python
a = nest_marker(inst, NestRequest(ratio, "bundle_one_way", 20, seed=1, workers=2, bundle_k=k))
b = nest_marker(inst, NestRequest(ratio, "bundle_one_way", 20, seed=2, workers=2, bundle_k=k,
                                  continue_from=a))       # tiếp tục rút ngắn a
c = nest_marker(inst, NestRequest(ratio, "free_180", 20, seed=3, workers=2, bundle_k=k,
                                  continue_from=b))       # nới luật góc, giữ bố cục
```

Tỷ lệ cỡ, `bundle_k` và khổ phải giống lượt trước. **Bẫy số học:** nạp lại với cùng khe 0,02 mm thì engine hay báo "not feasible", dù bố cục qua checker nghiêm, vì tọa độ bị làm tròn float32. `continue_from` tự giảm khe 0,002 mm mỗi lần để tránh lỗi này.

### Profile `max` so với V1, cùng 240 s, cùng máy, seed 0, mã 228 (seq 2)

| Chế độ | V1 (`54755a01`, `deep --time-budget 240`) | `max` (`3106878d`) | Chênh |
|---|---:|---:|---:|
| `one_way` | 79,59 % | **80,74 %** | +1,14 |
| `bundle_one_way` | 82,37 % | **83,53 %** | +1,16 |
| `free_180` | 83,89 % | **85,13 %** | +1,24 |

Mới một mã, một seed. Điều tạo ra khác biệt, theo nhật ký: xếp tiếp từ bố cục tốt nhất thay vì xếp lại từ đầu. Bản trước đó, chỉ có nhiều seed ngắn, đạt 79,42 % ở `one_way` và đứng yên sau giây 109. Bản này còn giảm tới giây 218.

Bên này không đo so với R3 nữa, chỉ tối ưu so với bản của chính mình.

### Đủ 10 bộ × 3 chế độ × 2 seed trên GitHub Actions (seq 5)

Máy 4 CPU, 240 s, profile `max` (`bf8bcfda`). 120/120 hợp lệ ở cả checker nghiêm lẫn mức 0,01 mm; lâu nhất 239,7 s. Từng dòng: `finals_core/results/bench_max_gha_10x3x2.json`.

| Góc gốc | `one_way` | `bundle_one_way` | `free_180` | Chung |
|---|---:|---:|---:|---:|
| 0° | 83,70 | 85,63 | 86,72 | **85,33** |
| tự chọn | 83,61 | 85,45 | 86,94 | **85,31** |

- Tự chọn góc **không lợi tính chung**. Hơn 0,1 điểm ở 6 ca, ngang 14, kém 10. Chỉ 9968 `free_180` lợi rõ (+3,27 điểm, góc 85–90°); các ca khác mất phần thời gian dò góc.
- Hai seed cùng ca lệch trung bình 0,57 điểm, nhiều nhất 2,19. Chênh dưới mức này ở một ca thì chưa kết luận được.
- Chưa có số R3 ở cùng máy, cùng 240 s.

## 4. Quyết định của người dùng (Vinh)

- **Đổi ở seq 3:** phần mềm **tự đề xuất góc gốc θ**, không còn tùy chọn nhập tay. Dò mỗi 15° trên nửa vòng, rồi dò kỹ quanh hai góc tốt nhất, hết 15 % thời gian (`choose_theta`; CLI `--theta auto`). Theo xác nhận của BTC mà Vinh báo lại; đề bằng chữ vẫn chỉ ghi 0°/180°. CLI và benchmark giữ mặc định `--theta 0` để số đo hai bên so được. Chấm kết quả có θ khác 0 phải truyền `--theta` cho checker.
- Mỗi lần tính 3–5 phút, đặt 240 s. Lúc chấm chạy trên laptop của đội qua tunnel.

## 5. Đã xong, đang làm, đề nghị

1. **Xong:** `finals_api` chạy được với web (tính, dừng sớm vẫn đủ 3 phương án, giác theo tỷ lệ, khóa mảnh rồi giác lại, xuất và mở lại JSON). Giao diện đã nối đang nằm ở `finals_web/` của nhánh này và mới hơn `finals/web` (`2a861bb8`).
2. **Đang làm:** đo như mục 3, rồi tinh chỉnh `optimizer.py`.
3. **Đề nghị Khánh làm phần bên này không làm:** rút ngắn đuôi sơ đồ (tháo vài mảnh quyết định chiều dài, đặt lại), tăng tốc `compact_finisher`, và cải thiện `renest_with_locks` khi mảnh khóa nằm giữa sơ đồ. Cả ba đều có ích cho mọi profile.
4. Nếu Khánh muốn dùng `continue_from` trong `polish.py`, lấy nguyên thay đổi ở `nesting/spyrrow_engine.py` của nhánh này để hai bên không viết hai kiểu.
5. Máy chủ gọi `solve_order(..., profile="max", progress=..., stop=Event)` và cần sự kiện `incumbent` có `markers`. Nếu thay bộ điều phối, giữ `incumbent` và `stop` để nút "Dừng, lấy phương án tốt nhất" hoạt động.
