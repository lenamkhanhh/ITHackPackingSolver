# Kiến trúc BOLT

[Trang chính](../README.md) · [Thuật toán](THUAT_TOAN.md) · [Số đo](lab/optimizer.md)

## Tổng quan

```mermaid
flowchart LR
  U[Trình duyệt<br/>finals_web] -->|đơn hàng, giới hạn| S[Máy chủ<br/>finals_api]
  S -->|một tiến trình mỗi lượt tính| W[Worker]
  W --> C[Lõi tối ưu<br/>finals_core]
  C -->|giác từng sơ đồ| E[Động cơ giác<br/>engine]
  C -->|chỉ phương án đã kiểm tra| W
  W -->|tiến độ và phương án| S --> U
```

| Thành phần | Nhiệm vụ |
|---|---|
| `finals_web/` | Nhập đơn, xem và so phương án, chỉnh tay, xuất tệp. Trang tĩnh, kiểm tra lại mọi phương án bằng `js/plan.js` |
| `finals_api/` | Phục vụ trang, xếp hàng đợi, chạy và hủy lượt tính, đổi lỗi đầu vào thành thông báo tiếng Việt |
| `finals_core/optimizer.py` | Vòng lặp vừa phối cỡ vừa giác, chọn các phương án |
| `finals_core/pipeline.py` | Chọn góc gốc, giữ thời hạn, nén cuối, chấm và xếp hạng |
| `finals_core/nesting/` | Gọi động cơ, chia hướng, nén bằng quy hoạch tuyến tính, giác lại quanh mảnh khóa |
| `finals_core/cop/` | Quy hoạch nguyên chọn số lớp, đúng số lượng từng cỡ |
| `finals_core/checker.py` | Kiểm tra độc lập mọi điều kiện của kết quả |
| `engine/` | Động cơ `spyrrow`/`sparrow` biên dịch sẵn, kèm bản vá và giấy phép |

## Mô hình

`c[m,s]` là số bộ cỡ `s` trên một lớp của sơ đồ `m`, `H[m]` là tổng số lớp, `L[m]` là chiều dài sơ đồ.

- Đúng đơn hàng: với mỗi cỡ, `Σ H[m] × c[m,s]` bằng số lượng đặt.
- Tổng vải cần nhỏ nhất: `Σ H[m] × L[m]`.
- Số lớp tối đa tính cho **một bàn trải**: sơ đồ cần nhiều lớp hơn được chia thành nhiều bàn.

## Quy ước dữ liệu

| Khái niệm | Quy ước |
|---|---|
| Đơn vị | mm; `x` dọc cây vải, `y` ngang khổ |
| Kết quả | JSON có đúng hai khóa gốc `markers` và `placements` theo đề |
| Góc | Một góc gốc cho cả đơn, mỗi mảnh ở góc gốc hoặc thêm 180° tùy chế độ, không lật |
| Va chạm | Các mảnh được chạm nhau. Lõi kiểm nghiêm hơn dung sai 0,01 mm của đề |

## API

| Yêu cầu | Tác dụng |
|---|---|
| `POST /api/jobs` | Tạo lượt tính, trả `id` |
| `GET /api/jobs/{id}` | Trạng thái, vị trí chờ, kết quả |
| `GET /api/jobs/{id}/best` | Phương án tốt nhất tới lúc này |
| `POST /api/jobs/{id}/finish` | Dừng tìm, giữ phương án tốt nhất |
| `DELETE /api/jobs/{id}` | Hủy lượt tính |

Mỗi lúc chạy một lượt. Lượt của người đã rời trang nhường chỗ cho người đang chờ. Kết quả chỉ giữ trong bộ nhớ, không ghi rập của khách ra đĩa.
