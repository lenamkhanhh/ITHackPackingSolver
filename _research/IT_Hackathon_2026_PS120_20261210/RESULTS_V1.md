# PackingSolver chính — tối ưu controller và benchmark 120 giây

## Thiết kế thí nghiệm

28 input BTC khác nhau: 4 development đã biết, 24 evaluation mới được chọn trước bằng seed 20261210. Tập mới lấy hai input từ mỗi trong 12 phân vị diện tích/bộ, loại toàn bộ sáu input đã benchmark trước. Đây là holdout cho quyết định controller; các input vẫn có thể cùng họ polygon. Không có nhãn tối ưu cho các ca BTC.

Mỗi input chạy PackingSolver reference và adaptive với cùng seed gốc 42 và cùng giới hạn ngoài 120 giây. Tổng cộng 56 lượt solver; checker v1.0.1 và epsilon/khe cũ giữ nguyên hash. Native binary và lõi sửa khe/biên trước đó không đổi.

Bốn nhóm CPU [0,1,2], [4,5,6], [8,9,10], [12,13,14] chạy song song. Trong mỗi input, hai phương án chạy lần lượt trên đúng cùng nhóm. Thứ tự cân bằng ở mức toàn mẫu; trong từng nhóm CPU thứ tự cố định do cách chia nhóm. CPU P/E/SMT, RAM và thermal limit có thể khác nhau; không so thời gian tuyệt đối với bảng 40 giây chạy tuần tự trước. Đây không phải môi trường chấm chính thức của BTC.

Wall time tính cả Python startup, đọc/chuyển input, tìm kiếm, kiểm tra nội bộ và ghi output. Checker độc lập chạy sau, thời gian chấm báo riêng. Lỗi/timeout/mất output/vi phạm hình học bị tính n=0, WA=LW; không cứu output ghi trễ.

## Thay đổi controller

| Thành phần | Reference | Adaptive |
|---|---|---|
| Engine chính | PackingSolver | PackingSolver |
| Target đầu | Khoảng 82% cận diện tích | Baseline + 1 bộ |
| Target sau khi có nghiệm | Tăng từng bộ | Ước lượng từ chiều dài strip, chặn trong cận diện tích |
| Khi chưa có chứng chỉ | Giảm một bộ | Thu khoảng tìm giữa incumbent và target; thử lại lân cận với seed sau |
| Ngân sách native | Tối đa 24s/lượt, bốn lượt | Tỷ lệ phần thời gian còn lại 12%/23%/40%/100%, dự phòng 8s |
| Seed native | 42,43,44,45 | 42,43,44,45 |

Một lần heuristic thất bại không chứng minh target bất khả thi. Controller không warm-start geometry giữa các lượt; chỉ dùng thống kê strip và giữ nghiệm tốt nhất. Thay đổi được đánh giá là cả lựa chọn target lẫn sử dụng thêm thời gian được phép, chưa có ablation để quy công riêng cho một thành phần.

13 unit/integration tests mới đạt; solver statement coverage 85%. Các ca nhỏ có nghiệm tối ưu cũ vẫn đạt đúng. Bản adaptive được khóa sau development bằng FROZEN_MODEL.json trước khi chạy evaluation; không sửa solver theo kết quả evaluation.

## Development — dùng để quyết định khóa phiên bản

| Phương án | Output được nhận | Tổng WA (mm²) | Dùng vải trung bình | Mean / max wall time |
|---|---:|---:|---:|---:|
| reference | 4/4 | 8786498.956 | 75.59% | 99.32s / 100.18s |
| adaptive | 4/4 | 8366464.558 | 76.76% | 111.10s / 112.33s |

Adaptive tăng/hòa/giảm số bộ: **1/3/0**. Mức giảm tổng WA so reference: **4.78%** (âm nghĩa là xấu hơn).

| Input | Nhóm CPU | Reference n | Adaptive n | Chênh n |
|---|---:|---:|---:|---:|
| set_000046 | 2 | 16 | 17 | +1 |
| set_000181 | 1 | 22 | 22 | +0 |
| set_000376 | 0 | 35 | 35 | +0 |
| set_000563 | 3 | 5 | 5 | +0 |

## Evaluation — kết quả chính trên 24 input mới

| Phương án | Output được nhận | Tổng WA (mm²) | Dùng vải trung bình | Mean / max wall time |
|---|---:|---:|---:|---:|
| reference | 24/24 | 49899823.265 | 76.90% | 99.77s / 103.03s |
| adaptive | 24/24 | 50801528.088 | 76.48% | 111.22s / 112.72s |

Adaptive tăng/hòa/giảm số bộ: **1/20/3**. Mức giảm tổng WA so reference: **-1.81%** (âm nghĩa là xấu hơn).

| Input | Nhóm CPU | Reference n | Adaptive n | Chênh n |
|---|---:|---:|---:|---:|
| set_000037 | 1 | 26 | 25 | -1 |
| set_000039 | 2 | 15 | 15 | +0 |
| set_000070 | 1 | 32 | 32 | +0 |
| set_000074 | 1 | 12 | 12 | +0 |
| set_000220 | 2 | 9 | 9 | +0 |
| set_000265 | 1 | 21 | 19 | -2 |
| set_000266 | 1 | 17 | 17 | +0 |
| set_000353 | 3 | 13 | 13 | +0 |
| set_000451 | 2 | 18 | 18 | +0 |
| set_000475 | 3 | 30 | 30 | +0 |
| set_000508 | 0 | 12 | 12 | +0 |
| set_000517 | 2 | 10 | 10 | +0 |
| set_000538 | 0 | 7 | 7 | +0 |
| set_000567 | 3 | 26 | 25 | -1 |
| set_000679 | 0 | 8 | 8 | +0 |
| set_000740 | 2 | 24 | 25 | +1 |
| set_000757 | 3 | 17 | 17 | +0 |
| set_000827 | 2 | 22 | 22 | +0 |
| set_000852 | 0 | 25 | 25 | +0 |
| set_000859 | 0 | 14 | 14 | +0 |
| set_000889 | 3 | 15 | 15 | +0 |
| set_000890 | 0 | 18 | 18 | +0 |
| set_000935 | 1 | 11 | 11 | +0 |
| set_000944 | 3 | 20 | 20 | +0 |

## Quyết định sau benchmark

Chưa thay controller reference bằng adaptive: bản thử chưa cải thiện tổng WA trên evaluation hoặc chưa giữ đủ độ hợp lệ. Reference vẫn là lựa chọn chính.

Quyết định này dựa trên mẫu evaluation hiện tại, không phải chứng minh SOTA hay tối ưu. Chỉ có một seed gốc trên mỗi input, chưa đo peak RSS và chưa chạy hết 1000 input. Không sửa/ngừng các ca xấu để làm đẹp tổng. Đổi thứ tự/cấu hình phần cứng hoặc seed có thể đổi kết quả do wall-time và nhiều luồng.

## Artifact

- dataset_plan.json: selection trước tuning, input SHA, CPU groups và thứ tự cặp.
- FROZEN_MODEL.json: hash source trước evaluation.
- artifacts/development_v1/ và evaluation_frozen_v1/: plan, results JSON/CSV, raw output, metrics, judge và logs.
- verified_summary.json: kết quả đọc lại và chấm lại toàn bộ output; hash/deadline/score đã đối chiếu.
- solver.py: controller mới, tái dùng lõi/binary của bản sửa khe biên.
- COMMANDS.md và artifacts_manifest.json: nhật ký, file và hash.
