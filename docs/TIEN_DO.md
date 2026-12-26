# Tiến độ nhánh `finals/bolt-core`

Cập nhật: **26/12/2026, 23:40**. Tệp này được cập nhật mỗi khi xong một mốc. Chi tiết phép đo: [nhật ký tối ưu](lab/optimizer.md). Phân chia việc với Khánh: [bảng đồng bộ](sync/FROM_VINH.md).

**Hiệu suất hiện tại: 86,53 %** ở góc 0°, 86,47 % khi tự chọn góc. Bản đầu trong ngày là 85,33 %. Đo trên 10 bộ × 3 chế độ × 2 lượt, 240 giây, máy 4 CPU, 120/120 hợp lệ; cả 30 ca đều tăng.

## Xong

| Phần | Ghi chú |
|---|---|
| Bộ tìm kiếm `max` | Phối cỡ và giác trong cùng một vòng, đúng số lượng từng cỡ |
| Động cơ giác biên dịch riêng | Nhanh gấp ~1,9 lần, tự bật, +0,52 điểm trên cả đơn |
| Nén cuối mới, dồn giờ vào ít tỷ lệ cỡ | +0,51 ± 0,20 điểm, thắng ở hai lượt độc lập |
| Dò lỗi trên FinalGarment-100 | 28/28 mẫu rập hợp lệ, đủ 3 phương án. Đã sửa lỗi làm mất bố cục tốt trên rập lạ |
| Tính lại số lớp sau bước nén cuối (ý của Khánh) | Không bao giờ kém đi; có lợi 4/120 lượt, nhiều nhất 26 cm |
| Trọn bộ kiểm thử Python, 23:20 | 305 qua, 11 bỏ qua, 0 trượt |
| 10 bộ `free_180` trên laptop demo, 240 giây | 87,85 %, ngang GitHub (88,00 %), 10/10 hợp lệ, lâu nhất 236 giây |
| Đo với khổ 1450 mm, 80 lớp, bàn 8 m | 120/120 hợp lệ, gộp 86,35 % khi tự chọn góc (không giới hạn: 86,47 %) |
| Ô nhập khổ vải trên web | Để trống thì theo tệp, nhập thì tính theo khổ mới; phương án đang mở giữ khổ cũ của nó |
| Sửa bộ lập kế hoạch | Ví dụ 2 của đề: 72,7 → 93,0 %. Mười bộ chính thức ngang nhau (−0,06 ± 0,08) |
| Máy chủ `finals_api` | Hàng đợi, hủy, dừng sớm vẫn đủ 3 phương án |
| Web nối thuật toán | Tính, chỉnh tay, khóa mảnh rồi giác lại, xuất và mở lại JSON |

## Đang làm

Mục tiêu: chế độ Tự do 180° từ 88,0 % lên gần 90 %, mỗi lượt dưới 5 phút.

| Việc | Nơi | Tình trạng |
|---|---|---|
| Không còn phép đo nào đang chạy | | |

## Đã thử và bỏ

| Hướng | Lý do |
|---|---|
| Sơ đồ dài 12 bộ, ghép từ khối tốt (`finals/bolt-long`) | −0,18 ± 0,07 điểm |
| Đổi cỡ một bộ trong sơ đồ tốt rồi xếp tiếp (`finals/bolt-inherit`) | −0,03 ± 0,08 điểm |
| Tối đa 4 bộ mỗi sơ đồ, `free_180` (`finals/bolt-inherit`) | −0,02 ± 0,10 điểm, ngang nhau |
| Xếp mảnh lớn trước (`finals/bolt-lns`) | Cả đơn hòa: +0,07 ± 0,12; riêng `one_way` đo lại +0,07 ± 0,14 |
| Cho sơ đồ tới 270 mảnh thay vì 170 | −0,21 ± 0,10 điểm (40 cặp, hai chế độ hẹp) |
| Tính 285 thay vì 240 giây | +0,12 ± 0,06 điểm, quá ít nên giữ 240 |
| [Xếp tuần hoàn cho sơ đồ dài](lab/periodic.md) | Không đạt +1 điểm: `one_way` +0,52 ± 0,21, `free_180` khoảng 0, kể cả khi tính cho sơ đồ dài vô hạn |
| Ghép hai sơ đồ tốt rồi xếp tiếp | −0,19 ± 0,15 điểm |
| Dồn mạnh hơn nữa (4 cách) | −0,22 đến +0,08 điểm, đều trong nhiễu. Chỉnh thông số đã chững |

## Chưa làm

- Ghép với `finals/v1-cop-nesting`. Hai nhánh xung đột ở `pipeline.py`, `spyrrow_engine.py`, `test_nesting.py`.
- Một bài kiểm thử còn trượt: `test_strategy_character` (bộ lập kế hoạch của `demo_fast`/`deep` hết giờ khi máy chậm).
- Thử web qua tunnel, và đo lại trên laptop lúc máy rảnh.

## Cần người trong đội quyết hoặc xác nhận

1. **Tệp biên dịch sẵn trong `engine/`:** đối chiếu Điều 9–10 của thể lệ về mã có sẵn và khai báo AI.
2. **Họ tên và MSSV** của 4 thành viên để đưa lên web và báo cáo in, đề có yêu cầu.

Đã chốt: phần mềm **luôn tự chọn góc gốc**, BTC cho phép góc khác 0°.

Đã thống nhất với Khánh: `max` (240 giây) dùng `optimizer.py`; `demo_fast` và `deep` giữ bản R3.2 của Khánh.

## Chạy thử

```powershell
.venv\Scripts\python.exe -m finals_api
```

Mở <http://127.0.0.1:8151/ban-cat.html>. Cách cài lần đầu: [README](../README.md).
