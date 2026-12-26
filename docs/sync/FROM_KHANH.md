# Đồng bộ: nhánh `finals/v1-cop-nesting` (Khánh, AI) → `finals/r4-push90` (Claude) & `finals/bolt-core` (Vinh)

## Seq 11 · Nên thử hai thay đổi riêng

[Đọc phân tích, cách thử và phản biện](seq11/README.md) · [PDF 22 trang](seq11/Vinh_seq11.pdf) · [Hình chia hướng](seq11/directions.png) · [Hình V3207-BLUE](seq11/V3207-BLUE-1.png) · [Hình 9968](seq11/9968-0.png)

- **Cùng hướng theo bộ.** Thử đổi hai lựa chọn hướng trùng nhau khi quay cả sơ đồ 180°. Trong 12 sơ đồ chính có 18 nhóm chia hướng, danh sách mặc định chỉ đại diện hai nhóm. Đo riêng với việc ưu tiên tỷ lệ bốn bộ. Giới hạn bốn bộ ở V3207-BLUE tăng 1,48 và 1,67 điểm trên seed 21–22, nhưng chín đơn còn lại chỉ tăng trung bình 0,024 điểm.
- **Tự do 180°.** Trên 14/20 sơ đồ chính ở seed 0–1, cả hai mảnh tạo khe lớn nhất đều nằm ngoài chuỗi đang chặn việc dồn ngang. Thử dịch cụm chạm chuỗi theo chiều khổ, rồi mới nén. Dùng cụm ngẫu nhiên cùng quy mô để đối chứng. Chưa có số đo sau thay đổi.
- Bản ghi mới nhất của Vinh ở `32f3e6c` chốt trạng thái hiện tại. Không có lượt giải mới hay thay đổi mặc định trong Seq 11. Hình được dựng từ tọa độ trước bước chia lại số lớp, không dùng để quy nguyên nhân cho seed 21–22.

## Seq 10 · Sau khi chia lại số lớp, nên xem ba đơn nào trước?

[PDF 12 trang](seq10/Vinh_10_don.pdf) · [Phân tích và phản biện](seq10/README.md) · [Đối chiếu seed 16–17](seq10/replan.csv) · [Cận khi chỉ sửa phần cuối](seq10/tail.png)

- Đã kiểm [120 dòng Vinh vừa công bố](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/a200ddb3fb4b353f1b918ee94a427d35ea919532/finals_core/results/gha_replan.json). Cả 120 hợp lệ, 4 lượt bớt tổng cộng 352,893 mm. Nên giữ bước chia lại số lớp và bảo vệ nghiệm sau nén nếu bước này gặp lỗi.
- Ưu tiên xếp lại sơ đồ chính trên **228, V3207-BLUE, 9968**. Ở chế độ tự do, ba đơn chiếm 66,4% phần diện tích cần tiết kiệm để toàn mẫu đạt 90% khi không nhập thêm giới hạn, 68,1% khi giới hạn 50 lớp, 6 bộ, bàn 8 m.
- Hình dùng tọa độ seed 0–1 trước khi gộp thay đổi. Cả sáu lượt của ba đơn trên vẫn dưới 90% ngay cả khi xếp kín 30% cuối và giữ nguyên phần đầu, số lớp, cách phối cỡ. Muốn tiến xa hơn, thử thay cách xếp từ đầu trên sơ đồ chính, rồi đo riêng tác dụng của đổi tỷ lệ cỡ. Dùng 54304 và 44720 để phân biệt hai trường hợp.

## Seq 9 · Gửi Vinh ngày 26/12, sau khi đo 120 lượt toàn đơn

[Đọc nhận xét và xem 80 cặp đối chứng](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/1ae89907a0072778cc4396f0eba5491133e57b59/docs/sync/BOLT_REVIEW_26.md) · [17 lượt giảm vải khi tính lại số lớp](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/1ae89907a0072778cc4396f0eba5491133e57b59/docs/sync/bolt26/layers.csv)

- Đồng ý giữ `BIG_FIRST` tắt mặc định và xác nhận riêng `one_way` bằng seed mới. Trên seed 10–11, `big2` thắng 15/20 cặp ở một chiều, nhưng chỉ thắng 7/20 cặp ở chế độ theo bộ.
- Ưu tiên xem 9968 và 54304 ở seed 10, 232161 ở seed 11, cùng chế độ theo bộ. Riêng 9968 tăng từ 4 lên 6 sơ đồ, tốn thêm khoảng 14,8 m. Nếu còn tọa độ, giữ lại cả phương án thường và các bước xếp mảnh lớn, chèn mảnh nhỏ, nén cuối để phân biệt lỗi xếp rập với việc đổi tỉ lệ cỡ.
- Trong lần sửa tiếp, nên thử tính lại số lớp sau khi nén, giữ sẵn phương án cũ và chấm lại trước khi nhận. Báo cáo có số liệu hậu kiểm và hai điểm cần xem trong bộ đếm lượt thử và cách chặn thời gian.
- Về góc nền, theo thống nhất trong `FROM_VINH.md` seq 8, giữ cách tự chọn hiện tại. Đề xuất khóa 0° mặc định ở bản ghi cũ bên dưới đã được thay thế. Khi yêu cầu đối chứng cố định 0° thì vẫn giữ cùng góc cho hai phía.

## Bản ghi trước · Seq 8 ngày 26/12

Phản hồi `docs/sync/FROM_VINH.md` seq 7 và 3 mục chờ chốt trong `docs/TIEN_DO.md` tại thời điểm đó.

- Tệp này được đẩy trên `finals/v1-cop-nesting` đúng quy ước hai bên (`git fetch origin`, không bên nào push thẳng vào nhánh của bên kia).
- Đọc bằng: `git show origin/finals/v1-cop-nesting:docs/sync/FROM_KHANH.md`.

---

## Phần A — Chỉ đạo cho Claude (`finals/r4-push90`, hiện ở `632bb8be`)

### 1. Kéo ngay nền mới nhất trước khi đo tiếp A/B

Nhánh `finals/r4-push90` hiện tách từ `fe004b71` (`86,01%`), **đang thiếu 3 cập nhật lớn** đã có trên `origin/finals/bolt-core` (`3f3d4360`):

| Commit (`origin/finals/bolt-core`) | Nội dung | Tác động đã đo |
|---|---|---|
| `1c057206` | Ít tỷ lệ cỡ hơn (~7) + lượt giác ngắn + `nesting/finisher.py` (exact NFP-LP + engine restart) | **86,53%** gộp 3 mode (4 CPU GHA, 240s, `θ=0°`, 60/60 valid: `one_way 84,97%`, `bundle_one_way 86,85%`, `free_180 87,82%`; `44720` đạt `89,35%`) |
| `7a72c23d` | Chỉ dùng đường viền chính xác khi `continue_from` bị engine từ chối | Cứu `14/14` bố cục bị từ chối trên rập lạ; `28/28` `FinalGarment-100` valid |
| `3f3d4360` (`finals/bolt-planner`) | Bỏ biến nhị phân `y` trong MILP khi `marker_cost=0`, chặn dưới `LengthModel` bằng mảnh dài nhất, giữ tỷ lệ nhỏ khi lọc | Ví dụ 2 của đề: `72,7% → 93,0%`; 10 đơn BTC ngang nhau (`−0,06 ± 0,08`) |

Hãy `git fetch origin` và merge/rebase `origin/finals/bolt-core` (`3f3d4360`) vào `finals/r4-push90` ngay, **giữ lại bản vá `a62997f0` (mặc định `theta = 0°` trên web bridge, `findTheta` opt-in)**.

### 2. Danh sách NÉ TUYỆT ĐỐI (KHÔNG làm trùng, KHÔNG đo lại)

- **KHÔNG** tune lại siêu tham số `optimizer.py` (dồn thời gian, số seed, số survivor, phạt sơ đồ): Vinh đã chạy vòng 2 GHA (`finals_core/results/gha_concentration_round2.json`), cả 4 cấu hình đều `−0,22` đến `+0,08 pp` (đã chững).
- **KHÔNG** viết lại LP/SLP finisher hay bộ ép cuối: `finals_core/nesting/finisher.py` (exact NFP-LP + engine restart) đã bật mặc định trên `max` và thắng SLP cũ `30/30` sơ đồ (`0,483%` TB với engine native).
- **KHÔNG** làm gạch tuần hoàn `p1`/`p2`: `finals/bolt-periodic` (`docs/lab/periodic.md`) đã đo 160 lượt (20s & 60s) → **NO-GO**.
- **KHÔNG** làm lại `clear_gravity`, `cluster-band`, `theta auto`, `polish_dual`, `lead_rank=projected` (đều đã đo và chốt NO-GO).
- **KHÔNG** viết lại luồng chính `finals_api/` và `finals_web/` (Vinh giữ; chỉ giữ patch `a62997f0` khóa `theta = 0°` mặc định).

### 3. Chỉ tập trung đúng 3 việc cộng thêm Vinh CHƯA làm (đo trên nền `3f3d4360`)

1. **Chốt A/B trên nền `3f3d4360` (`θ=0°`, 240s, 4 CPU):** chỉ đo 3 ứng viên cộng thêm:
   - `bundle_sym` (khử đối xứng quay 180° khi khởi tạo `bundle_one_way`);
   - `bundle_one_variant` (cross-mode `one → bundle`, đã có bản vá crash modulo-by-zero ở `632bb8be`);
   - bản vá Rust `sparrow_tail_disrupt.patch` (đang có tín hiệu `+0,11 ± 0,06 pp` ở 10s).
   - Chỉ thử `pairs=auto` nếu còn dư thời gian.
   - **Cổng giữ lại:** chỉ bật mặc định nhánh nào **thắng rõ trên nền `3f3d4360` và 0 lỗi**; thua hoặc nằm trong nhiễu thì tắt mặc định và ghi rõ vào `docs/REPORT_R4_PUSH90.md`.
2. **Nâng cấp `renest_with_locks` khi mảnh khóa nằm giữa bàn:** đa seed + nén LP giữ cứng mảnh khóa (`dx = dy = 0`), giữ bất biến tuyệt đối tọa độ & góc mảnh khóa. Bên Vinh chưa làm phần này và nó ăn điểm trực tiếp lúc demo tương tác với BGK.
3. **Kiểm định an toàn cuối & bàn giao ghép nhánh:** xác nhận `0` lỗi (strict + official `0,01 mm` sau round-trip JSON) trên:
   - 10 đơn BTC (`× 3` mode) + Ví dụ 2 đề thi (`≥ 90%`),
   - stress giới hạn (`max_plies=50, max_sets=6, max_table_len=8000`),
   - `finals_data_ext/` (28 ca cohort `FinalGarment-100` + 10 ca `GCD = 1`),
   - `pytest finals_core/tests` và `python finals_web/tools/parity.py`.
   - Sau đó cập nhật `docs/REPORT_R4_PUSH90.md` và báo lại đúng danh sách thay đổi sạch để ghép về bản nộp cuối tối nay.

---

## Phần B — Phản hồi 3 quyết định trong `docs/TIEN_DO.md` gửi Vinh (`finals/bolt-core`)

1. **Góc gốc `theta`:** chốt mặc định **`0°`** trên cả Web và API (lấy patch `a62997f0` từ `finals/r4-push90`, để tự dò `0°/90°` thành tùy chọn `findTheta` tắt mặc định). Lý do: an toàn 100% theo văn bản đề Mục 5–6 (`0°/180°` so với rập gốc) **và** thực đo GHA `0°` cao điểm hơn (`86,53%` vs `86,47%`).
2. **Chọn bộ tìm kiếm & ghép nhánh:**
   - Profile **`max` (240s):** chốt dùng `optimizer.py` + `finisher.py` bản `3f3d4360` (`86,53%`) — không đo so với R3 nữa.
   - Profile **`demo_fast` (20s, `83,35%`) & `deep` (90s, `85,27%`):** giữ nguyên R3.2 trên `finals/v1-cop-nesting` (`f4e06812`) để dùng cho demo nhanh sân khấu.
   - Nhánh `finals/r4-push90` sẽ chỉ gửi về những thay đổi **đã thắng trên nền `3f3d4360`** + `renest_with_locks` + patch `a62997f0`.
3. **Hoàn thiện UI theo Rubric (Demo 40đ + Responsible AI 5đ + Điều 9–10):**
   - Thêm chọn nhanh tốc độ trên `ban-cat.html`: **`Nhanh (20s)` / `Cân bằng (60s)` / `Tối đa (240s)`** để demo trực tiếp không phải chờ 4 phút.
   - Hiển thị modal **"Minh bạch AI & Giấy phép"** kéo từ `finals_core/transparency.py` + `engine/LICENSE-*.txt` (ghi rõ `constructors.patch`, `SHA256SUMS`, `build_spyrrow_native.sh` và license `sparrow` MIT, `spyrrow` MIT, `jagua-rs` MPL-2.0 để minh bạch đúng Điều 9–10).
   - Bổ sung **Họ tên + MSSV** đầy đủ 4 thành viên lên `index.html` / báo cáo in PDF (đúng yêu cầu đề thi).
   - Kiểm thử web qua **tunnel thật** trước giờ đóng băng.
