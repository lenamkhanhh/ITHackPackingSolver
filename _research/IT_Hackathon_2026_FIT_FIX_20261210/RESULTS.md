# So sánh sau sửa khe và biên

## Điều kiện giữ nguyên

Checker v1.0.1, epsilon 1e−6 mm và khe chấm 1 mm được giữ nguyên SHA. Dùng đúng 10 input, lịch 48 lượt, seed 42/43, ba CPU logic [0,1,2], budget 40 giây và binary thư viện của phép so trước. Source solver cũ được giữ nguyên; bản sửa đặt trong thư mục riêng.

Đã đọc lại 48 output bằng checker đóng băng, kiểm tra hash input/output/solver/binary, lịch chạy, điểm và deadline. Đây là so hai pipeline ở hai thời điểm chạy; các thay đổi nhỏ trên test thực có thể chịu dao động multi-thread/wall-time.

## Thay đổi ảnh hưởng nghiệm

| Thành phần | Trước | Sau |
|---|---|---|
| Khe baseline / PackingSolver | 1,05 mm | Đúng 1 mm |
| Khe tìm kiếm Sparrow float32 | 1,05 mm | 1,001 mm; checker vẫn 1 mm |
| Chiều cao strip | W−0,02 | W |
| Cửa sổ và biên xuất | L−0,01; inset 0,005 | L; không inset |
| Circle trong baseline | AABB của polygon ngoại tiếp | AABB giải tích đúng 2r |
| Circle proxy Sparrow | Vertex tại trục làm AABB phình | Cạnh tiếp tuyến tại trục; cố định góc; không simplify khi có circle |
| Quay 0/90/180/270 | sin/cos | Ma trận nguyên chính xác |
| Sparrow từ chối khởi tạo exact-fit | Lỗi worker | Giữ nghiệm baseline nếu nó đặt đủ target, ghi rõ origin fallback |

Không thay controller chọn số bộ, số lượt, seed, reward, objective, bộ dữ liệu hoặc checker. Sparrow vẫn là engine sampling có giới hạn exact-fit; fallback được gắn nhãn, không gọi nghiệm baseline là kết quả native Sparrow.

## Sáu input BTC — seed 42

Mỗi ô là số bộ **trước → sau**.

| Input | Baseline | +PackingSolver | +Sparrow | Portfolio |
|---|---:|---:|---:|---:|
| set_000376 | 28 → 28 | 34 → 35 | 34 → 34 | 34 → 34 |
| set_000181 | 18 → 18 | 21 → 21 | 18 → 18 | 18 → 18 |
| set_000046 | 13 → 13 | 16 → 16 | 16 → 16 | 15 → 16 |
| set_000336 | 9 → 9 | 12 → 12 | 11 → 11 | 12 → 12 |
| set_000563 | 4 → 4 | 5 → 5 | 5 → 5 | 5 → 5 |
| set_000000 | 24 → 24 | 28 → 28 | 28 → 27 | 28 → 27 |

| Cấu hình | Dùng vải trước → sau | Tổng WA trước → sau (mm²) | Tăng/hòa/giảm số bộ | Max thời gian sau |
|---|---:|---:|---:|---:|
| baseline | 61.33% → 61.33% | 20880599.472 → 20880599.472 | 0/6/0 | 0.99s |
| packingsolver | 75.11% → 75.49% | 13438460.566 → 13236942.859 | 1/5/0 | 31.73s |
| sparrow | 72.37% → 71.91% | 14919533.594 → 15170461.905 | 0/5/1 | 32.76s |
| portfolio | 72.65% → 72.96% | 14770601.419 → 14601495.332 | 1/4/1 | 32.71s |

## Ca nhỏ có chứng minh tối ưu

| Ca | Tối ưu | Baseline trước→sau | +PackingSolver trước→sau | +Sparrow trước→sau | Portfolio trước→sau |
|---|---:|---:|---:|---:|---:|
| opt_one_square | 1 | 1→1 | 1→1 | 1→1 | 1→1 |
| opt_two_squares | 2 | 1→2 | 1→2 | 1→2 | 1→2 |
| opt_one_circle | 1 | 0→1 | 0→1 | 0→1 | 0→1 |
| opt_zero_oversize_circle | 0 | 0→0 | 0→0 | 0→0 | 0→0 |

Lượt đạt tối ưu đã biết: **8/16 → 16/16**. Các pipeline đạt cận diện tích ngay từ baseline nên bỏ qua search theo điều kiện dừng đã có từ bản cũ; không có nhận diện tên/hash test trong solver.

## Seed 43 và độ hợp lệ

| Input | Baseline trước→sau | +PackingSolver trước→sau | +Sparrow trước→sau | Portfolio trước→sau |
|---|---:|---:|---:|---:|
| set_000181 | 18→18 | 21→21 | 18→18 | 18→18 |
| set_000336 | 9→9 | 12→12 | 11→11 | 12→12 |

## Đọc trace ca giảm một bộ

Ở set_000000 seed 42, Sparrow/bản ghép trước sửa có một lượt target 28 đạt strip khoảng 5972 mm. Sau sửa, các lượt target 28 đạt khoảng 6021–6116 mm, chưa lọt chiều dài 6000; nghiệm cuối là 27 bộ. Các ứng viên qua kiểm tra hình học, không có bằng chứng checker đã từ chối một bố trí 28 bộ hợp lệ. Thay đổi hình học/guard cũng thay đường tìm kiếm; một cặp chạy wall-time không tách được tác động từng tham số với dao động. Chi tiết lưu regression_trace_000000.json, không sửa hoặc reroll ca này để xóa regression.

Output được nhận sau sửa: **48/48**. Mọi output vẫn chịu checker cũ; lỗi/timeout bị tính n=0 như trước. Hai ca lặp seed không thay thế đánh giá nhiều seed/holdout.

## Kiểm thử và giới hạn

52 tests đạt: gồm 36 tests cũ và 16 ca hồi quy mới; statement coverage solver 89,49%. Native PackingSolver đạt trực tiếp các ca exact-fit được thử. Sparrow adapter giữ nghiệm baseline khi engine từ chối; xem trường origin trong worker payload.

Không chứng minh tối ưu trên dữ liệu BTC. Các solver vẫn là heuristic; circle proxy Sparrow vẫn bảo thủ và còn guard float32 0,001 mm. Giảm guard không tự bảo đảm một lượt search tốt hơn; số đo từng pipeline ở trên là bằng chứng thực tế. Chưa đối chiếu checker BTC.

## Kiểm tra bổ sung ngoài benchmark

54 bố trí rectangle/circle có witness lưới được checker cũ nhận. Baseline đạt mức khả thi dựng được ở 3/54 ca trước sửa, 54/54 ca sau sửa. Đây là lower bound có witness, không phải chứng minh tối ưu chung; không thêm các ca này vào xếp hạng benchmark.
