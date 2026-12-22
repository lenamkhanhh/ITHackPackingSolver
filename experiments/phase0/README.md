# Phase 0 — kế hoạch khảo sát 25 ca BTC

## Trạng thái thực tế

Đã viết phần chọn mẫu, chạy một phương án, ghi log và tổng hợp đủ 125 kết quả.
Chưa gửi job lên Actions. Chưa có kết quả solver của Phase 0.
Bốn phương án mới chưa có entrypoint đã kiểm chứng. Nhánh hybrid-v3 vẫn dùng
cách tìm ô của V1, vì thế không được tính như một phương án mới.

Đây là phần hạ tầng đang làm, chưa phải gói benchmark chạy trọn quy trình.
Runner hiện yêu cầu Linux. Các kiểm tra trên Windows chỉ kiểm logic Python.

## Kế hoạch đã khóa

plan.json chứa 25 ca lấy theo năm nhóm số bộ và năm mức độ lõm trong từng nhóm.
Mỗi nhóm nhỏ lấy ngẫu nhiên một ca, seed lấy mẫu 20261222. Kết quả cũ chỉ dùng
để phân tầng, không chọn ca vì phương án mới thắng. BTC đã được phân tích trước.
Trọng số trong bảng là tỷ lệ ca toàn bộ BTC thuộc nhóm nhỏ tương ứng.

Mỗi ca có năm phương án, seed 42, ba CPU và hạn 1.800 giây tính từ lúc khởi động.
125 lượt tương đương tối đa 62,5 giờ chạy nối tiếp hoặc 187,5 giờ CPU.
owner_slot chia 21/21/21/21/21/20 lượt vào sáu tài khoản. Khi gửi phải giữ
max-parallel 20 mỗi tài khoản, phần dư nằm trong hàng đợi.

| Phương án | Mã cần có trước khi gửi |
|---|---|
| hybrid | V1 với các mốc thời gian chuyển đồng bộ sang 1.800 giây |
| continuous_tile | Ô có pha xoay liên tục, ghi cả lịch seed và kho ô |
| coarse_to_fine | Xếp mảnh lớn, chèn lại đủ mảnh nhỏ, xử lý nhóm tràn |
| columns | Sinh dải theo loại, chọn số lượng bằng tối ưu nguyên, ghép đủ bộ |
| periodic | Tối ưu ảnh lặp rồi trải thành bố cục hữu hạn và kiểm đủ mảnh |

## Chạy và kiểm tra

Từ thư mục repo, chạy kiểm tra logic bằng lệnh sau.

```sh
python -m unittest discover -s experiments/phase0 -p test_phase0.py -v
```

plan.py tạo kế hoạch, từ chối ghi đè kế hoạch đã khóa.
runner.py kiểm hash trước khi chạy, ghim ba CPU, giới hạn tiến trình con,
giữ stdout và kết quả chấm. File cấu hình phải cung cấp grade_command gọi
checker gốc cùng phép kiểm khe 1,0001 mm, không dùng mã chấm thay thế.
Phần chấm độc lập diễn ra sau khi kết thúc đồng hồ solver.

events.py dùng một file riêng cho mỗi tiến trình. Mỗi event có thời gian,
PID, thứ tự, pha và nội dung. Các entrypoint cần phát thêm số bộ hiện có,
extent, pitch, số mảnh, góc, loss, lý do dừng và thời gian còn lại. Việc có
trình ghi log không có nghĩa mã solver đã được gắn đủ điểm ghi log.

analyze.py chỉ cho xuất tổng kết cuối khi có đủ 125 job duy nhất, tính cả
trung bình 25 ca và trung bình có trọng số theo BTC. Một seed trên 25 ca
chỉ là khảo sát, không đo trần tối ưu hay thay thế kết quả BTC1000.

## Phần triển khai còn thiếu

1. Hoàn thiện bốn phương án mới, adapter V1 1.800 giây và gắn log.
2. Tạo config ghim hash mã, input, binary, checker và phép kiểm margin.
3. Smoke trên Actions, đo chi phí ghi log so với không ghi log.
4. Ghép đủ năm phương án của cùng ca trên cùng runner nếu cần kết luận
   tốc độ trực tiếp. Khi đó tăng timeout job quá 150 phút và vẫn giữ từng
   phương án ở 1.800 giây. Kế hoạch 125 lượt cũng hỗ trợ chạy độc lập để
   khảo sát nhanh, nhưng không gọi đó là so cùng runner.
5. Tích hợp sender mã hóa, thu artifact và theo dõi từ hạ tầng hiện có.

Không gửi gói thiếu phương án rồi xem kết quả dự phòng là kết quả của
phương án đó. Không gộp bố cục tốt nhất giữa các lượt thành một điểm chạy.
