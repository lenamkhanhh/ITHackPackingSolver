# Random khớp loại/số mảnh: ablation 120s

Trạng thái: đã khóa protocol, đang chờ CPU Kaggle để xác nhận test RED trước khi triển khai. Chưa có kết quả mới.

Thí nghiệm tiếp nối [ablation 108 lượt](../IT_Hackathon_2026_ABLATION_20261211/RESULTS.md). Bản hình học trước xóa 29 needle và 0 strip ở lượt đầu, còn random thường xóa thêm strip. Do vậy chưa tách được ảnh hưởng loại mảnh khỏi vị trí chọn phá.

## Thiết kế đã khóa

- 96 lượt mới: `needles` × 12 root seed × 4 cách; ba input đối chứng × 4 root seed × 4 cách. Data và seed giữ nguyên đợt trước, không augment.
- Cả warm, random thường, random khớp loại, geometry đều chạy lại. Cùng case/root nằm trên cùng VM, chạy tuần tự; thứ tự bốn cách cân bằng trong từng case.
- Hard120 của harness gốc, ba logical CPU, một child timed mỗi VM. Checker/source engine/binary lịch sử giữ byte-identical. Toàn bộ test, solver, rejudge và thống kê trên Kaggle; máy local chỉ soạn source, IO/hash và Git.
- Acc4 bị loại. Hai phiên CPU acc5 đã được gửi, capacity ledger phân biệt QUEUED với runtime thực sự.

## Bản random mới hoạt động thế nào?

Ở mỗi lần tạo khởi tạo, dùng selector hình học đã đóng băng trên **nghiệm hiện tại của chính run đó**. Đếm số mảnh mà nó muốn xóa theo từng native type. Sau đó lấy mẫu đều, không hoàn lại, trong từng type với đúng các số đếm ấy. Các mảnh còn lại giữ nguyên transform trong certificate; native vẫn được di chuyển chúng khi sửa.

Không sao chép nghiệm hay quyết định tương lai của run hình học khác. Khi các quỹ đạo đã phân kỳ, so sánh là hiệu ứng của cả policy thích nghi trên các trạng thái khác nhau. Mỗi event lưu cả chỉ số hình học tham chiếu, chỉ số random thực sự, số đếm từng loại, độ trùng và thời gian chuẩn bị. Cùng loại mảnh cứng có cùng diện tích lý thuyết; không khớp thêm centroid hay số blocker vì đó chính là yếu tố vị trí muốn kiểm tra.

RNG random khớp loại tách khỏi RNG của geometry reference; hạt giống và stream được khóa trong [PROTOCOL.json](./PROTOCOL.json). Geometry reference và mọi overhead đều nằm trong 120s, không chuẩn bị miễn phí ngoài budget. Geometry cũ có ngưỡng chuẩn bị theo thời gian 0,75s; lưu trace để kiểm tra ảnh hưởng này.

## Phân tích

Contrast chính: geometry−matched_random. Các contrast phụ: matched_random−random, matched_random−warm, geometry−warm. 10.000 bootstrap root seed theo cặp, analysis seed 20261211. Không loại run timeout/invalid hoặc chọn lại seed. Ba input đối chứng báo riêng; không gộp 96 run thành 96 input độc lập. Đây là data tổng hợp đã quan sát, chưa phải holdout mới hay bằng chứng tăng chất lượng trên toàn đề.

[DATA_PLAN.json](./DATA_PLAN.json) · [PROTOCOL.json](./PROTOCOL.json) · [JOBS.json](./JOBS.json)
