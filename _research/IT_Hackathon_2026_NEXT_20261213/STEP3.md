# Bước 3 — chỉnh tham số Sparrow: chuẩn bị dò

Trạng thái: chưa có kết quả dò; chưa dùng val.

- Engine được giữ vẫn là khối cũ. SIMD, parallel và grow35 đều tắt.
- Patch tự viết trên Sparrow MIT 6186a79 đọc23tham số qua cờ --tune-file; không lấy code/patch/hằng số tối ưu của đối thủ.
- Bản portable và SIMD đã build trên Actions; năm test Rust cấu hình đạt. Thực nghiệm bước3 dùng bản portable.
- Khóa trước kết quả: DEV40, seed42; mỗi ca chọn khối lớn nhất trong lịch k cũ, rồi so mặc định với4cài đặt ngẫu nhiên.
- Có160cài đặt ngẫu nhiên, nhưng chỉ40ca độc lập; mỗi cài đặt được so với mặc định trên cùng runner/3CPU.
- Mỗi native40s; chặn cứng50s mỗi phương pháp,120s toàn cặp, tính cả nạp dữ liệu/kiểm tra/ghi tệp.
- Đây là đo độ dài khối, chưa phải kết quả solver120s. Cả hai nhánh dùng cùng binary đã patch, chỉ khác tham số.
- Xếp các cài đặt thành nhiều job Actions; không chia bớt ba CPU của mỗi phương pháp.
- Sau hồi quy sẽ khóa một cấu hình ghép, xác nhận với binary chỉ sửa deadline trên ít nhất300cặp khối/seed mới.
- Dự kiến xác nhận10seed ×40ca để còn ít nhất300cặp đo được nếu vài ca không dựng được khối; thống kê vẫn bootstrap theo40ca.
- Chỉ khi xác nhận khối tốt mới so cả pipeline120s, rồi mới xem xét dùng val một lần.

[Thiết kế đã khóa](./runs/STEP3_SEARCH1_PLAN.json) · [Build](./runs/TUNED_BUILD.json) · [Nguồn và workflow](./e2e_engine/).
