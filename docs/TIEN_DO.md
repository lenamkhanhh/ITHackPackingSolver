# Tiến độ nhánh `finals/bolt-core`

Cập nhật: **27/12/2026, 08:15**. Tệp này được cập nhật mỗi khi xong một mốc. Chi tiết phép đo: [nhật ký tối ưu](lab/optimizer.md). Phân chia việc với Khánh: [bảng đồng bộ](sync/FROM_VINH.md).

**Hiệu suất hiện tại: 86,46 %** khi tự chọn góc (bản `ad480898f`, 10 bộ × 3 chế độ × 4 lượt, 240 giây, máy 4 CPU, 120/120 hợp lệ): một chiều 84,68, mỗi bộ 1 chiều 86,88, tự do 87,87. Từng dòng: `finals_core/results/gha_final_10x3x4.json`. Bản đầu ngày 26/12 là 85,33 %.

## Xong

| Phần | Ghi chú |
|---|---|
| Bộ tìm kiếm `max` | Phối cỡ và giác trong cùng một vòng, đúng số lượng từng cỡ |
| Động cơ giác biên dịch riêng | Nhanh gấp ~1,9 lần, tự bật, +0,52 điểm trên cả đơn |
| Nén cuối mới, dồn giờ vào ít tỷ lệ cỡ | +0,51 ± 0,20 điểm, thắng ở hai lượt độc lập |
| Dò lỗi trên FinalGarment-100 | 28/28 mẫu rập hợp lệ, đủ 3 phương án. Đã sửa lỗi làm mất bố cục tốt trên rập lạ |
| Tính lại số lớp sau bước nén cuối (ý của Khánh) | Không bao giờ kém đi; có lợi 4/120 lượt, nhiều nhất 26 cm |
| Giữ sơ đồ đã nén khi bước tính lại số lớp gặp lỗi (Khánh phát hiện) | Đã sửa, có bài kiểm thử tái hiện lỗi |
| **Hướng trộn, chế độ mỗi bộ 1 chiều** (ý của Khánh, seq 12) | **Đã bật.** +0,216 ± 0,077 điểm, 10 bộ × 8 seed mới, 8/10 bộ tăng. Rập tí hon (trên 16 bộ mỗi sơ đồ) giữ cách cũ. [Chi tiết](lab/mixed_directions.md) |
| Quét góc gốc trên bốn bộ yếu | 340 lượt: không góc nghiêng nào hơn 0° hoặc 90°. [Bảng số](lab/optimizer.md#chọn-góc) |
| Trọn bộ kiểm thử Python, 27/12 00:10 | 306 qua, 11 bỏ qua, 0 trượt |
| 10 bộ `free_180` trên laptop demo, 240 giây | 87,85 %, ngang GitHub (88,00 %), 10/10 hợp lệ, lâu nhất 236 giây |
| Đo với khổ 1450 mm, 80 lớp, bàn 8 m | 120/120 hợp lệ, gộp 86,35 % khi tự chọn góc (không giới hạn: 86,47 %) |
| Ô nhập khổ vải trên web | Để trống thì theo tệp, nhập thì tính theo khổ mới; phương án đang mở giữ khổ cũ của nó |
| Sửa bộ lập kế hoạch | Ví dụ 2 của đề: 72,7 → 93,0 %. Mười bộ chính thức ngang nhau (−0,06 ± 0,08) |
| Đơn kiểu test ẩn: bàn cố định, tối đa 80 lớp, khổ tối đa 1450 mm | 10 đơn ngẫu nhiên, 240 giây: **85,17 %**, 10/10 hợp lệ, đơn nào cũng có ít nhất 3 phương án khác nhau. [Số và cách đo](lab/limits.md) |
| Ba phương án: ít vải nhất, ít sơ đồ, ít lớp vải | Không còn đếm một kế hoạch trước và sau khi nén thành hai |
| Chọn góc gốc theo chiều dài bàn | +0,40 điểm trên 15 đơn ngẫu nhiên, 30 giây mỗi góc |
| Thông báo khi giới hạn không làm được, khóa ô khổ vải theo tệp | Nói rõ mảnh nào vướng, cần tăng gì |
| Máy chủ `finals_api` | Hàng đợi, hủy, dừng sớm vẫn đủ 3 phương án |
| Web nối thuật toán | Tính, chỉnh tay, khóa mảnh rồi giác lại, xuất và mở lại JSON |
| Web: giác trực tiếp và chạy thử xưởng, 27/12 | Bàn cắt đổi theo từng bản tốt hơn lúc đang tính (`GET /api/jobs/ID/best`), tua lại được; diễn cả kế hoạch tới khi đủ đơn; danh sách các lần chạy |

## Đang làm

| Việc | Nơi | Tình trạng |
|---|---|---|
| Ví dụ 2 của đề, tự do, ngân sách 30 giây | chưa có nhánh | Dao động 62–93 % khi laptop bận; 240 giây đạt 93 %. Có sẵn từ trước, chưa rõ nguyên nhân |

Lượt đo mới nhất của bản mặc định, 240 giây, seed 21 và 22: một chiều 85,00 %, mỗi bộ 86,84 %, tự do 88,02 %.

## Bản đồ nhánh

| Nhánh | Là gì | Dùng thế nào |
|---|---|---|
| **`finals/bolt-core`** | **Bản chính: thuật toán, máy chủ, web** | Chạy, demo và nộp từ đây. PR #10 |
| `finals/bolt-engine`, `-finisher`, `-planner`, `-replan`, `finals/web` | Phần đã làm xong | Đã nằm hết trong bản chính, không cần mở |
| `finals/bolt-ship` | Hướng trộn | Đã nằm hết trong bản chính |
| `finals/bolt-directions` | Danh sách cân bằng hoàn toàn | Hòa, đã thay bằng hướng trộn |
| `finals/bolt-loop`, `-mix`, `-tail`, `-columns` | Vòng thử đêm 27/12: ống trước, xen kẽ, cột ống | Không ghép. [Bảng mọi ý đã thử](lab/loop.md) |
| `finals/bolt-refill` | Dời mảnh nhỏ vào khe lúc nén cuối | Hòa, không ghép |
| `finals/bolt-long`, `-lns`, `-inherit`, `-periodic` | Thử nghiệm không lợi | Chỉ để làm bằng chứng, không ghép |
| `finals/v1-cop-nesting` | Bản của Khánh, có mức nhanh 20 và 90 giây | Chưa ghép |
| `finals/r4-push90` | Vòng thử R4 của Khánh | Tự kết luận chỉ động cơ biên dịch riêng thắng rõ, phần đó bản chính đã có |
| `model_chithanh` | Bộ giải khác của Chí Thanh | 85,999 % ở chế độ tự do, 10 bộ, khoảng 294 giây. Đã vào `main` |

## Đã thử và bỏ

| Hướng | Lý do |
|---|---|
| Sơ đồ dài 12 bộ, ghép từ khối tốt (`finals/bolt-long`) | −0,18 ± 0,07 điểm |
| Đổi cỡ một bộ trong sơ đồ tốt rồi xếp tiếp (`finals/bolt-inherit`) | −0,03 ± 0,08 điểm |
| Tối đa 4 bộ mỗi sơ đồ (`finals/bolt-inherit`) | Tự do −0,02 ± 0,10; một chiều −0,29 ± 0,15; mỗi bộ +0,18 ± 0,21. Không chế độ nào đạt ngưỡng +0,3 |
| Dời mảnh nhỏ từ hai đầu vào khe trống (`finals/bolt-refill`) | Chiều dài sơ đồ giảm thêm +0,009 ± 0,046 % (36 cặp): hòa |
| Xếp mảnh lớn trước (`finals/bolt-lns`) | Cả đơn hòa: +0,07 ± 0,12; riêng `one_way` đo lại +0,07 ± 0,14 |
| Cho sơ đồ tới 270 mảnh thay vì 170 | −0,21 ± 0,10 điểm (40 cặp, hai chế độ hẹp) |
| Tính 285 thay vì 240 giây | +0,12 ± 0,06 điểm, quá ít nên giữ 240 |
| [Xếp tuần hoàn cho sơ đồ dài](lab/periodic.md) | Không đạt +1 điểm: `one_way` +0,52 ± 0,21, `free_180` khoảng 0, kể cả khi tính cho sơ đồ dài vô hạn |
| Ghép hai sơ đồ tốt rồi xếp tiếp | −0,19 ± 0,15 điểm |
| Dồn mạnh hơn nữa (4 cách) | −0,22 đến +0,08 điểm, đều trong nhiễu. Chỉnh thông số đã chững |

## Chưa làm

- Ghép với `finals/v1-cop-nesting`. Hai nhánh xung đột ở `pipeline.py`, `spyrrow_engine.py`, `test_nesting.py`.
- Một bài kiểm thử còn trượt: `test_strategy_character` (bộ lập kế hoạch của `demo_fast`/`deep` hết giờ khi máy chậm).
- Đo lại trên laptop lúc máy rảnh. Web đang mở công khai qua ngrok, trỏ vào cổng 8160 của laptop Vinh.

## Cần người trong đội quyết hoặc xác nhận

1. **Tệp biên dịch sẵn trong `engine/`:** đối chiếu Điều 9–10 của thể lệ về mã có sẵn và khai báo AI.
2. ~~Họ tên và MSSV~~ Đã điền vào chân trang và báo cáo in (`finals_web/js/team.js`).

Đã chốt: phần mềm **luôn tự chọn góc gốc**, BTC cho phép góc khác 0°.

Đã thống nhất với Khánh: `max` (240 giây) dùng `optimizer.py`; `demo_fast` và `deep` giữ bản R3.2 của Khánh.

## Chạy thử

```powershell
.venv\Scripts\python.exe -m finals_api
```

Mở <http://127.0.0.1:8151/ban-cat.html>. Cách cài lần đầu: [README](../README.md).
