# PackingSolver: đối chứng controller với giới hạn 120 giây

**Giữ `reference` làm bản chính.** Xếp hạng theo quy tắc tập B chọn `adaptive`, nhưng quyết định dùng mặc định còn xét độ ổn định trên dữ liệu đã đo. Đây là kết quả mẫu cục bộ, chưa phải kết quả checker chính thức.

Đã chạy **96 lượt trên 40 input BTC riêng biệt**: 4 development, 24 evaluation A, 12 evaluation B. Checker độc lập nhận 96/96 output. Mọi lượt có giới hạn ngoài 120 giây, tính cả startup/IO/tìm kiếm/ghi output.

## Tập B: đối chứng cuối trên 12 input mới

| Bản | Hợp lệ | Tổng WA (mm²) | Dùng vải TB | Wall time TB / max |
|---|---:|---:|---:|---:|
| reference | 12/12 | 23893287.887 | 77.88% | 98.93s / 100.64s |
| adaptive | 12/12 | 23814511.842 | 77.95% | 110.84s / 111.92s |
| frontier | 12/12 | 24109023.640 | 77.68% | 110.68s / 111.40s |

adaptive so reference: tăng/hòa/giảm **1/10/1**; giảm tổng WA **0.33%** (âm là kém hơn).

frontier so reference: tăng/hòa/giảm **0/11/1**; giảm tổng WA **-0.90%** (âm là kém hơn).

| Input | CPU group | Reference n | V1 adaptive n | V2 frontier n |
|---|---:|---:|---:|---:|
| set_000162 | 0 | 10 | 10 | 10 |
| set_000201 | 0 | 17 | 17 | 17 |
| set_000413 | 0 | 33 | 31 | 32 |
| set_000429 | 2 | 25 | 25 | 25 |
| set_000432 | 1 | 28 | 28 | 28 |
| set_000473 | 1 | 23 | 23 | 23 |
| set_000537 | 3 | 8 | 8 | 8 |
| set_000607 | 2 | 13 | 14 | 13 |
| set_000741 | 3 | 12 | 12 | 12 |
| set_000790 | 2 | 14 | 14 | 14 |
| set_000949 | 3 | 15 | 15 | 15 |
| set_000967 | 1 | 20 | 20 | 20 |

## Tập A: giữ đầy đủ thí nghiệm đầu trên 24 input

| Bản | Hợp lệ | Tổng WA (mm²) | Dùng vải TB | Wall time TB / max |
|---|---:|---:|---:|---:|
| reference | 24/24 | 49899823.265 | 76.90% | 99.77s / 103.03s |
| adaptive | 24/24 | 50801528.088 | 76.48% | 111.22s / 112.72s |

adaptive so reference: tăng/hòa/giảm **1/20/3**; giảm tổng WA **-1.81%** (âm là kém hơn).

## Quyết định dùng mặc định sau khi xem độ ổn định

V1 đã khóa trước cả A/B, nên có thể tổng hợp 36 input cho V1/reference: tổng WA reference **73793111.152mm²**, V1 **74616039.931mm²**; V1 tăng vải thừa **1.12%**. Thời gian trung bình tương ứng **99.49s / 111.09s**.

V1 nhỉnh nhẹ trên B nhưng giảm trên A lớn hơn; V2 không thắng reference trên B. Vì vậy chưa có bằng chứng cải thiện đủ ổn định để thay controller reference. Đây là nhận định thận trọng sau benchmark, không phải quy tắc đã đăng ký trước. Xếp hạng theo quy tắc B vẫn giữ nguyên trong SELECTED_SOLVER.json; RECOMMENDED_SOLVER.json ghi bản được khuyến nghị làm mặc định. Không gộp A cho V2 vì V2 được thiết kế sau khi đọc A.

Tập A được khóa trước khi đánh giá V1. Sau khi đọc một phần A, em thiết kế V2; vì vậy A là dữ liệu chẩn đoán cho V2. B loại toàn bộ A, development và sáu input đã benchmark từ đợt trước. Không gộp A/B để quảng cáo mức cải thiện V2.

## Development (không tính vào kết quả chính)

| Bản | Hợp lệ | Tổng WA (mm²) | Dùng vải TB | Wall time TB / max |
|---|---:|---:|---:|---:|
| reference | 4/4 | 8786498.956 | 75.59% | 99.32s / 100.18s |
| adaptive | 4/4 | 8366464.558 | 76.76% | 111.10s / 112.33s |

adaptive so reference: tăng/hòa/giảm **1/3/0**; giảm tổng WA **4.78%** (âm là kém hơn).

| Bản | Hợp lệ | Tổng WA (mm²) | Dùng vải TB | Wall time TB / max |
|---|---:|---:|---:|---:|
| frontier | 4/4 | 8164946.852 | 77.32% | 111.14s / 112.26s |

## Các thay đổi thực sự

- Engine duy nhất là PackingSolver native, binary đã có sẵn; không cài/build lại. Dùng lõi chuyển đổi polygon/circle và sửa khe biên cũ nguyên SHA.
- Reference: bốn lần tìm tối đa 24s, seed 42–45; target ban đầu dựa cận diện tích. Chạy trong cùng hạn ngoài 120s; không bắt buộc dùng hết thời gian.
- V1 adaptive: bắt đầu baseline+1, dùng độ dài strip đã tìm được để chọn target; bốn lượt thời gian tăng dần, seed 42–45. Giữ incumbent hợp lệ.
- V2 frontier: giữ chính sách target của V1, tăng tối đa sáu lượt; năm lượt đầu tối đa 12s và lượt cuối dùng phần còn lại sau dự phòng. Seed 42–47, có thêm seed 46/47 so reference.
- Hai bản mới chừa 8s để kiểm tra/ghi kết quả; harness ngoài vẫn chặn thật ở 120s và tính output trễ là thất bại. Mỗi thay đổi gồm cả chính sách tìm và phân phối thời gian; chưa có ablation riêng.
- `workers=3` giữ tương thích CLI/metadata; không sửa số thread mặc định native. Harness ghim tiến trình và con vào ba logical CPU.

## Kiểm tra và giới hạn của bằng chứng

Checker v1.0.1 giữ nguyên SHA `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`; epsilon 1e-6mm, khe 1mm, không nới biên. Gate corpus/QA: `d650f82b5d28bab60ce2db05acbf1858a8b4e93a92ca5d902b189ba4bb5dc356`.

13 test V1 đạt (85% statement coverage) và 8 test V2 đạt (100%). Tái chấm mọi output bằng checker cũ, đối chiếu SHA source/input/output, đủ lịch chạy, deadline và điểm. Không thay dữ liệu khó hay dừng ca xấu.

Hai tập chọn có seed cố định và phân tầng theo 12 phân vị diện tích/bộ từ 1000 file train đã audit. Không có nhãn tối ưu; có thể còn cùng họ hình. Mới dùng một seed gốc/input, chưa đo peak RSS và chưa kiểm hết 1000 file ở 120s.

Bốn nhóm CPU [0,1,2], [4,5,6], [8,9,10], [12,13,14] chạy song song; trong mỗi input các phương án lần lượt cùng nhóm. CPU P/E/SMT và tài nguyên nhiệt/RAM dùng chung nên còn nhiễu wall-time. A cân bằng thứ tự toàn mẫu nhưng cố định trong nhóm; B cân bằng cả vị trí phương án trong từng nhóm. Không so thời gian tuyệt đối với đợt 40s trước.

## Chạy lại và artifact

Xem README.md cho lệnh chạy solver được chọn, COMMANDS.md cho nhật ký và file đã tạo. SELECTED_SOLVER.json lưu người thắng theo quy tắc B, RECOMMENDED_SOLVER.json lưu khuyến nghị dùng mặc định; cả hai trỏ đúng entrypoint đã bench. FROZEN_MODEL.json/FROZEN_FRONTIER.json lưu khóa trước mỗi evaluation. results.json/csv, output.json, metrics, judge và native logs nằm trong từng thư mục artifacts. artifacts_manifest.json ghi hash toàn bộ artifact bền vững.
