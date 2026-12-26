# Tiến độ nhánh `finals/bolt-core`

Cập nhật: **26/12/2026, 16:55**. Tệp này được cập nhật mỗi khi xong một mốc. Chi tiết phép đo: [nhật ký tối ưu](lab/optimizer.md). Phân chia việc với Khánh: [bảng đồng bộ](sync/FROM_VINH.md).

**Hiệu suất hiện tại:** 86,01 % ở góc 0°, 85,88 % khi tự chọn góc. Đo trên 10 bộ × 3 chế độ, 240 giây, máy 4 CPU, 30/30 hợp lệ.

## Xong

| Phần | Ghi chú |
|---|---|
| Bộ tìm kiếm `max` | Phối cỡ và giác trong cùng một vòng, đúng số lượng từng cỡ |
| Động cơ giác biên dịch riêng | Nhanh gấp ~1,9 lần, tự bật, +0,52 điểm trên cả đơn |
| Máy chủ `finals_api` | Hàng đợi, hủy, dừng sớm vẫn đủ 3 phương án |
| Web nối thuật toán | Tính, chỉnh tay, khóa mảnh rồi giác lại, xuất và mở lại JSON |

## Đang làm

| Việc | Nhánh | Tình trạng |
|---|---|---|
| Dồn thời gian vào ít tỷ lệ cỡ hơn | `finals/bolt-core` | Đang đo trên GitHub Actions |
| Rút ngắn đuôi sơ đồ | `finals/bolt-finisher` | Đang viết, chưa có số |
| Xếp tuần hoàn cho sơ đồ dài | `finals/bolt-periodic` | Đang thử, bỏ nếu không hơn 1 điểm |

## Chưa làm

- So với vòng 3 của Khánh ở cùng máy, cùng 240 giây.
- Ghép với `finals/v1-cop-nesting`. Hai nhánh xung đột ở `pipeline.py`, `spyrrow_engine.py`, `test_nesting.py`.
- Chạy lại trọn bộ kiểm thử trên commit cuối.
- Thử web qua tunnel, và đo lại trên laptop lúc máy rảnh.

## Cần người trong đội quyết hoặc xác nhận

1. **Góc gốc khác 0°:** đề bằng chữ chỉ cho 0° và 180°. Cần BTC xác nhận bằng văn bản, nếu không thì có nguy cơ cả bộ bị tính không đạt.
2. **Tệp biên dịch sẵn trong `engine/`:** đối chiếu Điều 9–10 của thể lệ về mã có sẵn và khai báo AI.
3. **Chọn bộ tìm kiếm chính** giữa `optimizer.py` và vòng 3 của Khánh, sau khi có số so sánh.

## Chạy thử

```powershell
.venv\Scripts\python.exe -m finals_api
```

Mở <http://127.0.0.1:8151/ban-cat.html>. Cách cài lần đầu: [README](../README.md).
