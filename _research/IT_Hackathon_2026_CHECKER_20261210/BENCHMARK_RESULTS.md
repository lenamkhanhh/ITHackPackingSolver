# Benchmark với checker độc lập

Chỉ dùng run hoàn tất `artifacts/fair_40s_v2`. Không trộn lượt fair_40s bị hủy hoặc số đo từ nghiên cứu trước.

## Kiểm duyệt hoàn tất trước khi benchmark

- 61/61 ca chuẩn khớp giữa expectation thiết kế, GEOS/SVD, exhaustive pairs và oracle scalar nhỏ.
- 86 tests đạt; statement coverage checker 96.34%.
- 200 proper rotations, 200 reflections và 200 scale mutations, seed 20261210.
- 1000/1000 input BTC qua kiểm tra schema/hình học; đây không phải chạy 1000 lần solver.
- Gate gắn SHA của checker/corpus/test/harness. Benchmark kiểm tra gate trước mỗi lượt.

Kiểm duyệt cục bộ bởi agent, có oracle đối chiếu và chứng minh cho các ca nhỏ; chưa được BTC hay người kiểm định bên ngoài chứng nhận.

## Giao thức dùng chung

48 lượt = 6 input BTC × 4 phương án ở seed 42, 4 ca có nghiệm tối ưu biết trước × 4 phương án, và hai input BTC × 4 phương án lặp seed 43. Cả bốn cách đều dùng cùng input và seed trong mỗi nhóm.

Ngân sách **40 giây wall time** mỗi lượt; CPU affinity **[0, 1, 2]** (ba CPU logic, không đồng nghĩa ba core vật lý), chạy tuần tự và xáo trộn thứ tự theo lịch đã khóa. Sparrow đặt ba worker; PackingSolver giữ thread mặc định nhưng bị cùng affinity. Không dùng GPU.

Wall time tính cả Python startup, đọc/chuyển dữ liệu, tìm kiếm, checker nội bộ và ghi output. Thời gian checker độc lập báo riêng. Timeout/nonzero exit/missing output/invalid output ⇒ n=0, WA=LW. Không cứu output ghi trễ. Baseline được kết thúc sớm.

Các tên `packingsolver`/`sparrow`/`portfolio` là **pipeline có cùng baseline dự phòng và controller cũ**, không phải solver nguyên bản được tune tối ưu riêng. Source solver được giữ nguyên hash trong plan.

## Dữ liệu BTC — seed 42

| Input | Baseline | +PackingSolver | +Sparrow | Portfolio |
|---|---:|---:|---:|---:|
| set_000376 | 28 | 34 | 34 | 34 |
| set_000181 | 18 | 21 | 18 | 18 |
| set_000046 | 13 | 16 | 16 | 15 |
| set_000336 | 9 | 12 | 11 | 12 |
| set_000563 | 4 | 5 | 5 | 5 |
| set_000000 | 24 | 28 | 28 | 28 |

| Phương án | Output được nhận | Tổng WA (mm²) | Dùng vải trung bình | Tổng thời gian (s) | Max thời gian (s) |
|---|---:|---:|---:|---:|---:|
| baseline | 6/6 | 20880599.472 | 61.33% | 5.19 | 1.28 |
| packingsolver | 6/6 | 13438460.566 | 75.11% | 189.25 | 31.97 |
| sparrow | 6/6 | 14919533.594 | 72.37% | 193.99 | 32.79 |
| portfolio | 6/6 | 14770601.419 | 72.65% | 194.03 | 32.76 |

Trong sáu ca development ở seed 42, cấu hình đứng đầu theo WA và tiebreak thời gian là **packingsolver**. Nếu tổng WA chênh dưới 0,01 mm² thì so thời gian; không suy ra thứ hạng test ẩn hoặc ưu thế thống kê từ mẫu nhỏ.

## Lặp seed 43 trên hai ca đã chọn trước

| Input | Baseline 42→43 | +PackingSolver 42→43 | +Sparrow 42→43 | Portfolio 42→43 |
|---|---:|---:|---:|---:|
| set_000181 | 18→18 | 21→21 | 18→18 | 18→18 |
| set_000336 | 9→9 | 12→12 | 11→11 | 12→12 |

Seed được giữ cố định theo nhóm nhưng wall-time và multi-thread không bảo đảm bit-for-bit. Hai ca lặp chưa đủ để tính confidence interval đáng tin hoặc kết luận độ ổn định trên toàn bộ dataset.

## Bốn ca có chứng minh tối ưu

| Ca | n tối ưu | Baseline | +PackingSolver | +Sparrow | Portfolio |
|---|---:|---:|---:|---:|---:|
| opt_one_square | 1 | 1 | 1 | 1 | 1 |
| opt_two_squares | 2 | 1 | 1 | 1 | 1 |
| opt_one_circle | 1 | 0 | 0 | 0 | 0 |
| opt_zero_oversize_circle | 0 | 0 | 0 | 0 | 0 |

Chứng minh ở CORPUS_REVIEW.md: cận diện tích + bố trí đạt cận cho ba ca; circle quá lớn không lọt tấm cho ca tối ưu 0. Ca toy dùng tấm nhỏ để kiểm thử, không phải phân bố test BTC.

Có ca output hợp lệ nhưng **không đạt tối ưu đã biết**. Các ca exact-fit phơi bày guard bảo thủ của solver cũ (khe 1,05 mm, chiều cao W−0,02, biên/circle ngoại tiếp). Đây là vấn đề chất lượng solver, không hạ chuẩn checker để cho qua. Đã giữ nguyên tham số và mã solver trong phép so này; cần thí nghiệm cải tiến riêng.

## Tính hợp lệ và lỗi chạy

- Output được nhận: **48/48**.
- Output hình học/schema hợp lệ: **48/48** (tách khỏi trạng thái chạy).
- Lượt không được nhận do lỗi chạy/timeout/invalid: **0**.
- Empty output đúng được tính valid nhưng vẫn n=0; chỉ tối ưu khi có chứng minh n tối ưu bằng 0.

## Giới hạn và verdict

Checker và pipeline benchmark hoạt động, có bộ đúng/sai và gate kiểm duyệt trước chạy. Có thể dùng lại để đánh giá các cải tiến kế tiếp. Chưa đối chiếu checker BTC, chưa benchmark đủ 1000 file, chưa đo peak RSS, chưa thử nhiều seed rộng và chưa có holdout độc lập. Sáu ca BTC đều đã quan sát trong vòng nghiên cứu trước. Không gọi bảng này là SOTA hay điểm chính thức.

Không so trực tiếp thời gian/chất lượng với bảng cũ dùng toàn bộ CPU khác; chỉ so các cấu hình trong plan hiện tại.

## File kết quả

- artifacts/fair_40s_v2/plan.json: protocol và hash trước chạy.
- results.json/results.csv: output score, thời gian và hash từng lượt.
- Mỗi case/method_seed: output.json, judge.json, process.log và trace.
- artifacts/corpus_audit.json, qa_gate.json, pytest.xml, coverage.json: bằng chứng checker.
- artifacts/fair_40s/ABORTED.json: vòng đầu bị hủy, không dùng để xếp hạng.
