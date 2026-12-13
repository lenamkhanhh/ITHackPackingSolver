# Bước 1 — dành riêng thời gian nén n+1

Trạng thái: đã viết controller và protocol; chưa có kết quả benchmark.

- DEV40 khóa trước khi lấy điểm: 28 BTC, 12 bổ sung, seed 42, 40 family khác nhau; loại ca tham chiếu.
- So cặp `control90` nguyên bản với `grow35`, cùng runner/3 CPU, giới hạn ngoài 120 s, trong 105 s.
- Trừ ngược 35 s nén, 2 s trượt, 3 s điều phối, 6 s kiểm tra cuối; tìm nghiệm dự phòng 8 s tính trong budget.
- Dải n+1 dư >4%: không nén, dùng phần thời gian còn lại xếp lại khối đóng góp lớn nhất.
- Adaptive k4 tắt. Giữ checker SHA-256 `532d81a2…38270f2b` và margin 1,0001 mm.
- Đã chạy 19 test nhanh bằng giả lập; riêng controller 82% line coverage. Không chạy solver trên laptop.
- Bản mặc định chưa đổi; chưa đọc input val/test_locked hoặc chạy 40 ca tham chiếu.

Cổng dành ≥30 s cho ≥90% ca được tính trên thời gian thực tế, kể cả các ca bỏ nén hoặc dừng sớm.
Chưa kết luận tăng chất lượng; chờ kiểm tra độc lập toàn bộ đầu ra trên Actions.

Mã: [e2e_engine](./e2e_engine/). Trạng thái, hash, receipt: [runs](./runs/).
