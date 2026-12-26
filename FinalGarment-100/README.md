# FinalGarment-100 — 100 Test Chuẩn Đề Chung Kết IT Hackathon 2026

Bộ 100 bài toán kiểm thử mở rộng cho **Vòng Chung kết IT Hackathon 2026** (Cutting Plan + 2D Strip Nesting 4 cỡ `S, M, L, XL`), xây dựng **100% từ 28 ảnh mảnh rập quần áo thật đã kiểm chứng** (`img_01..img_28`) và hiệu chỉnh khớp hoàn toàn theo đặc trưng của 10 bộ dữ liệu chính thức BTC (`dataset-FinalHackathon`).

## Cấu trúc thư mục
- `tests/final_001_*.json` .. `tests/final_100_*.json`: 100 file đầu vào chuẩn tuyệt đối schema BTC (`W`, `order`, `pieces` gồm `id`, `size`, `quantity`, `vertices` — không có trường thừa).
- `manifest.json`: bảng truy xuất nguồn gốc từng test về ảnh rập gốc `#01..#28`, kiểu đơn hàng, hồ sơ nhảy cỡ BTC tham chiếu và mã `SHA-256`.
- `BTC_Finals_10_Feature_Breakdown.png`: biểu đồ phân tích 4 nhóm đặc trưng của 10 bộ test BTC Chung kết.

## Đặc trưng đã căn chuẩn theo 10 test BTC & Kiểm định
- **Khổ vải `W`:** `88` ca `1500 mm` + `12` ca `1390 mm` (khớp tỷ lệ 9/1 của BTC).
- **Đơn hàng `order`:** tổng `545–1.320` sản phẩm (100% bội số của 5), gồm 65 ca thiên `S–M`, 15 ca cân đối, 10 ca thiên `L–XL`, và 10 ca khuyết 1 cỡ (3 cỡ) để kiểm thử quy tắc *"cỡ nào không có trong order thì không cắt"*.
- **Nhảy cỡ dị hướng (`S → M → L → XL`):** áp trực tiếp 10 bộ tỷ lệ `(Δx, Δy)` đo từ 10 file BTC (bề ngang tăng ~`+4,6%`, chiều dài tăng ~`+2,1%` mỗi bậc, `XL/S ≈ 1,24×`), đảm bảo `Area(S) < Area(M) < Area(L) < Area(XL)`.
- **Kiểm định tự động:** **100/100 PASS** (100% đa giác đơn CCW, chuẩn hóa gốc `(0, 0)`, mọi mảnh `< W`, đồng nhất `id` và `quantity` giữa các cỡ, `100` mã `SHA-256` duy nhất).
