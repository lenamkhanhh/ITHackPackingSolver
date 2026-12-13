# Bước 3 — chỉnh tham số Sparrow: đang xác nhận

Trạng thái: xác nhận độ dài khối đạt; đang chuẩn bị so cả pipeline120s; chưa dùng val.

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

Kết quả dò: 160cặp,148cặp đo được trên37ca; ba ca không dựng được khối ở cả hai nhánh.
Không có lượt trial thất bại khi đối chứng thành công. Đã kiểm lại độc lập320rows trên3repo.
Hồi quy có đủ hạng23; quy tắc chọn đã khóa trước lúc đọc rows.

| Tham số | Mặc định upstream | Cấu hình ghép |
|---|---:|---:|
| proxy epsilon/diameter | 0,01 | 0,005 |
| GLS max/min increment | 2 / 1,2 | 1,602278 / 1,114972 |
| Compression shrink max | 0,0005 | 0,0018803 |
| Exploration focused samples | 25 | 45 |
| Compression patience | 100 | 45 |

Đây là lựa chọn từ DEV, chưa phải bằng chứng cải thiện. Proxy epsilon là tham số hàm tối ưu; checker, khe1mm và margin1,0001mm giữ nguyên.
Xác nhận400cặp khối/seed mới:370cặp đo được trên37ca, không coi400cặp là400ca độc lập.
Giảm2,0588mm/bộ trung bình theo ca; CI95%[-3,6697;-0,7509]; tương đối-0,4995%.
Riêng BTC:280cặp/28ca, giảm2,3188mm/bộ; CI95%[-3,1966;-1,5406]; tương đối-0,5724%.
Không có trial thất bại khi đối chứng thành công.370cặp thắng/hòa/thua233/0/137 theo độ dài, không phải số bộ.
Chưa giữ làm mặc định: phải qua DEV40 cả pipeline và VAL49 một lần.
DEV2 đầu bị thiếu quyền chạy binary:40ca chỉ chạy fallback, không tính là đo thuật toán đã tune. Lưu nguyên rows lỗi; REPAIR1 chỉ sửa quyền thực thi/kiểm tra khởi động, giữ nguyên bảy hash engine/config/checker.

[Thiết kế](./runs/STEP3_SEARCH1_PLAN.json) · [Model](./runs/STEP3_SEARCH1_MODEL.json) · [Quy tắc chọn](./runs/STEP3_SELECTION_RULE.json) · [Rows xác nhận800lượt](./runs/STEP3_CONFIRM_ROWS.jsonl) · [CI/gate](./runs/STEP3_CONFIRM_SUMMARY.json).
