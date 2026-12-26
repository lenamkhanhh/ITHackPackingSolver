# Tiến độ nhánh `finals/bolt-core`

Cập nhật: **26/12/2026, 18:55**. Tệp này được cập nhật mỗi khi xong một mốc. Chi tiết phép đo: [nhật ký tối ưu](lab/optimizer.md). Phân chia việc với Khánh: [bảng đồng bộ](sync/FROM_VINH.md).

**Hiệu suất hiện tại: 86,53 %** ở góc 0°, 86,47 % khi tự chọn góc. Bản đầu trong ngày là 85,33 %. Đo trên 10 bộ × 3 chế độ × 2 lượt, 240 giây, máy 4 CPU, 120/120 hợp lệ; cả 30 ca đều tăng.

## Xong

| Phần | Ghi chú |
|---|---|
| Bộ tìm kiếm `max` | Phối cỡ và giác trong cùng một vòng, đúng số lượng từng cỡ |
| Động cơ giác biên dịch riêng | Nhanh gấp ~1,9 lần, tự bật, +0,52 điểm trên cả đơn |
| Nén cuối mới, dồn giờ vào ít tỷ lệ cỡ | +0,51 ± 0,20 điểm, thắng ở hai lượt độc lập |
| Dò lỗi trên FinalGarment-100 | 28/28 mẫu rập hợp lệ, đủ 3 phương án. Đã sửa lỗi làm mất bố cục tốt trên rập lạ |
| Máy chủ `finals_api` | Hàng đợi, hủy, dừng sớm vẫn đủ 3 phương án |
| Web nối thuật toán | Tính, chỉnh tay, khóa mảnh rồi giác lại, xuất và mở lại JSON |

## Đang làm

| Việc | Nhánh | Tình trạng |
|---|---|---|
| Sửa bộ lập kế hoạch: giải nhanh hơn, giữ sơ đồ nhỏ để cắt số lẻ | `finals/bolt-planner` | Ví dụ 2 của đề, 60 giây: 76–80 % → 92 %. Đang đo trên 10 bộ, ghép vào `finals/bolt-core` nếu không kém hơn |

**Lỗi đã biết trên `finals/bolt-core`:** đơn có rập rất nhỏ như Ví dụ 2 của đề chỉ đạt 76–80 % (trước khi dồn giờ là 88 %). Kế hoạch vẫn hợp lệ. Nhánh trên sửa lỗi này.

## Đã thử và bỏ

| Hướng | Lý do |
|---|---|
| [Xếp tuần hoàn cho sơ đồ dài](lab/periodic.md) | Không đạt +1 điểm: `one_way` +0,52 ± 0,21, `free_180` khoảng 0, kể cả khi tính cho sơ đồ dài vô hạn |
| Ghép hai sơ đồ tốt rồi xếp tiếp | −0,19 ± 0,15 điểm |
| Dồn mạnh hơn nữa (4 cách) | −0,22 đến +0,08 điểm, đều trong nhiễu. Chỉnh thông số đã chững |

## Chưa làm

- Ghép với `finals/v1-cop-nesting`. Hai nhánh xung đột ở `pipeline.py`, `spyrrow_engine.py`, `test_nesting.py`.
- Hai bài kiểm thử còn trượt trong 336: Ví dụ 2 của đề ở 14 giây, và `test_strategy_character` (bộ lập kế hoạch của `demo_fast`/`deep` hết giờ khi máy chậm).
- Thử web qua tunnel, và đo lại trên laptop lúc máy rảnh.

## Cần người trong đội quyết hoặc xác nhận

1. **Góc gốc khác 0°:** đề bằng chữ chỉ cho 0° và 180°. Cần BTC xác nhận bằng văn bản, nếu không thì có nguy cơ cả bộ bị tính không đạt.
2. **Tệp biên dịch sẵn trong `engine/`:** đối chiếu Điều 9–10 của thể lệ về mã có sẵn và khai báo AI.
3. **Chọn bộ tìm kiếm chính** giữa `optimizer.py` và vòng 3 của Khánh khi ghép nhánh. Phép so trực tiếp đã dừng theo ý Vinh.

## Chạy thử

```powershell
.venv\Scripts\python.exe -m finals_api
```

Mở <http://127.0.0.1:8151/ban-cat.html>. Cách cài lần đầu: [README](../README.md).
