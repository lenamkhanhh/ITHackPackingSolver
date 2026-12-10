# Kết quả chạy E2E

Ngày 10/12/2026. CPU Intel Core i5-12500H; Python 3.14.10 Windows. Sparrow dùng ba worker; seed gốc 42; mỗi cấu hình có ngân sách yêu cầu 40 giây, gồm cả xử lý và vùng dự phòng. Chạy CLI tuần tự; không dùng GPU, không huấn luyện.

## Phép so sánh đã hoàn tất

Mẫu chọn theo phân vị diện tích một bộ: min, 25%, 50%, 75%, max; cộng case smoke 000000 đã dùng trước. Không phải sáu test ngẫu nhiên độc lập hay test ẩn. Kế hoạch được lưu trước khi chạy. Từng JSON được đọc lại và kiểm tra độc lập sau khi CLI thoát.

| Input | Mảnh/bộ | Baseline | Sparrow | Portfolio | Dùng vải Sparrow / portfolio | Wall time S / P |
|---|---:|---:|---:|---:|---:|---:|
| set_000376.json | 14 | 28 | 33 | 33 | 73.89% / 73.89% | 32.61s / 32.93s |
| set_000181.json | 30 | 18 | 18 | 18 | 60.81% / 60.81% | 33.12s / 32.95s |
| set_000046.json | 34 | 13 | 15 | 15 | 70.01% / 70.01% | 33.12s / 33.14s |
| set_000336.json | 35 | 9 | 11 | 12 | 69.54% / 75.86% | 32.82s / 33.10s |
| set_000563.json | 31 | 4 | 5 | 5 | 75.01% / 75.01% | 32.78s / 32.10s |
| set_000000.json | 12 | 24 | 27 | 27 | 75.28% / 75.28% | 32.74s / 32.96s |

- Hợp lệ theo checker cục bộ: **12/12 output**.
- Wall time lớn nhất: **33.14 giây**, so với ngân sách yêu cầu 40 giây và giới hạn đề 120 giây.
- Bảng dùng vải tính theo diện tích mảnh gốc của các bộ đủ, không tính diện tích hộp bao hay mảnh bị bỏ.
- sparrow: cải thiện baseline 5/6 ca; tổng WA 15792014.009 mm²; trung bình mức dùng vải 70.76%.
- portfolio: cải thiện baseline 5/6 ca; tổng WA 15223047.436 mm²; trung bình mức dùng vải 71.81%.

Portfolio thắng về số bộ 1 ca, Sparrow thắng 0 ca, hòa 5 ca. Một lượt chạy mỗi cấu hình chưa đủ để tách chênh lệch do controller, backend và dao động wall-time; không khẳng định ưu thế tổng quát.

## Thử thêm ngân sách gần giới hạn đề

Case set_000181 chạy portfolio với budget 110 giây: **18 bộ**, dùng vải **60.81%**, thời gian trong pipeline **102.43 giây**. Output đã được CLI check mở lại và xác minh hợp lệ. Chỉ số thời gian này đo từ đầu solve đến sau kiểm tra cuối, không bao gồm startup Python và ghi hai file cuối như wall time toàn CLI ở bảng trên.

Không cải thiện baseline 18 bộ: target lần lượt 24 (PackingSolver không có chứng chỉ), 23 và 22 (strip còn dài hơn tấm), 21 (bị chặn deadline). Vì vậy cần thử chiến lược chọn n tốt hơn hoặc ngưỡng bắt đầu thấp hơn; tăng thời gian một mình chưa giải quyết được ca này. Đây là chẩn đoán từ trace, chưa có thí nghiệm chứng minh một controller thay thế sẽ tốt hơn.

## Lỗi trung gian và fallback

Có 7 lượt con lỗi/hết hạn; 4 lượt PackingSolver trả chứng chỉ null; 0 ứng viên bị checker loại. Các trường hợp này không được tính là output lỗi cuối: pipeline giữ nghiệm hợp lệ tốt nhất. Chi tiết nằm trong trace và intermediate_failures.json.

Bản thử đầu dừng vì adapter chưa xử lý chứng chỉ null. Đã tái hiện bằng test, sửa và chạy lại toàn bộ phép so sánh ở thư mục v2. Kết quả cũ được giữ ở paired_40s, không gộp vào bảng này.

## Kiểm thử

36 tests đạt; statement coverage pipeline 90% (301/335 statements được thực thi). Bao gồm phép quay 37°, cấm lật/scale/đổi thứ tự, sai số biên, khe, hình tròn, mảnh nằm trong hõm đa giác lõm, thiếu/thừa bộ, đầu vào lỗi, CLI thật, hai adapter thật, chứng chỉ null và solver lỗi/timeout. Độ phủ này không thay thế checker chính thức.

## Giới hạn và cách đọc kết quả

Đây là E2E từ input BTC → solve → xuất JSON → mở lại → checker cục bộ. Chưa chạy checker BTC, chưa đo peak RAM, chưa đánh giá nhiều seed hoặc toàn bộ 1000 file. Cận trên diện tích trong metrics không phải nghiệm tối ưu. Không gọi kết quả là điểm chính thức hoặc SOTA của cuộc thi.

Các bộ giải dùng nhiều luồng và ngân sách thời gian nên cùng seed vẫn có thể khác nghiệm. Cần so nhiều seed và work budget cố định trước khi kết luận một thay đổi nhỏ tốt hơn.

## Artifact

- plan.json: cách chọn case, môi trường và hash mã trước chạy.
- results.json/results.csv: số đo toàn CLI, số bộ/WA/hash input-output.
- Mỗi backend: JSON kết quả, .metrics.json, .cli.log và thư mục _work.
- ../coverage.json: độ phủ kiểm thử.
- layout_comparison.png: hình bố trí thật cho case 000000.
