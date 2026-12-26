# Cách ghép vào BOLT và quyết định giữ hay bỏ

[Đề BTC](https://docs.google.com/document/d/1BrpsByQTJB5BOQNtbVwdt5wnYKi7borzgIzL2y0qc6k/edit?tab=t.0) · [Bản tóm tắt](README.md) · [Phần thuật toán](01_THUAT_TOAN.md)

## 1. Hai cập nhật thay đổi thứ tự ưu tiên

**Spyrrow biên dịch riêng cần được so đầu tiên.** [Bản `0ea8137`](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/0ea8137cef724e0af6dbb18a379b91542ee9d461/engine/README.md) tự chọn bản đóng gói AVX2 và SIMD trên máy tương thích. Trên GitHub Actions, bản giao thử được **1,90 lần** số vị trí mỗi giây ở hai luồng. Với 80 cặp, 12 giây mỗi sơ đồ S2 M2 L1 XL1, bản giao hơn 0,567 ± 0,125 điểm phần trăm. Dấu ± là sai số chuẩn. Số +0,755 trên 160 cặp thuộc bản SIMD khác chưa vá hàm khởi tạo. Bốn mã thử chỉ có một chiều và tự do. Chưa có kết quả toàn đơn 240 giây ở đây.

Giữ nguyên `0ea8137` cho cả hai bên. Tiến trình A đặt `FINALS_SPYRROW_DIR=pypi`. Tiến trình B bỏ biến để tự chọn. Kiểm `engine_info()["module"]`, đường dẫn tệp thực tế và mã băm. Nếu cả hai cùng dùng PyPI thì phép so vô nghĩa. Python giữ module đã nạp nên cần hai tiến trình riêng. Không dùng tên phiên bản 0.10.0 làm bằng chứng. Bản giao có Windows CPython 3.13, Linux CPython 3.12 và 3.13. Xác nhận CPU phù hợp, nhất là FMA và AVX2. Giữ cấu hình hai lượt xếp đồng thời, mỗi lượt hai luồng khi có bốn CPU. Chỉ thay một yếu tố mỗi lần.

**Claude đã đo các đề xuất cũ.** [Kết quả R3.1/R3.2, `aca6687`](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/aca6687b31fbf327af6643283bc50a27e69b669f/docs/CLAUDE_FINALS_R3.md) có thêm bảng ở giữa file. Phần ý tưởng ở cuối vẫn giữ vài dòng từ trước khi đo. Dùng bảng và JSON làm chuẩn. Tính lại từ diện tích từng hàng được kết quả sau.

| Cấu hình 20 giây | 33 ca gồm mẫu nội bộ | 30 ca BTC | Quyết định |
|---|---:|---:|---|
| R3.1 | 83,3454% | 83,2929% | Mốc nhanh |
| Ép hai kế hoạch rồi giữ một | 83,0975% | 83,0404% | Bỏ, 25/33 trường hợp thua |
| Xếp hạng bằng chiều dài dự phóng | 83,1383% | 83,0847% | Bỏ, 19/33 trường hợp thua |
| Cố định tối đa 6 bộ | 83,2526% | 83,2572% | Giữ giới hạn thích ứng |

Riêng chế độ mỗi bộ một chiều, chỉ tiếp tục từ nghiệm cũ đạt 83,4185% trên 10 mã so với 83,4026% của R3.1. Chênh lệch nhỏ nên không gán lợi thế chắc chắn. Đề xuất thử hướng khác ở **lúc khởi tạo**, giữ các lượt ép sau tiếp tục từ bố cục tốt nhất. Trong 39 sơ đồ của R3.1, 149 lượt khởi tạo ban đầu chỉ thử 82 cách chia hướng khác nhau. Sau khi loại trùng, có thể thử 146 cách với tối đa bốn lượt mỗi sơ đồ. Đếm riêng theo sơ đồ.

**Hướng áp dụng cả ba chế độ sau bản tăng tốc.** [Phân tích hao hụt R3.1](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/aca6687b31fbf327af6643283bc50a27e69b669f/docs/R3_LOSS_ANALYSIS.md) cho thấy sơ đồ lớn nhất gánh khoảng 64% lượng vải, còn sơ đồ tối đa 5 lớp chỉ chiếm 1,5%. Họ ước tính bước ép SLP tiết kiệm khoảng 0,9 m mỗi giây so với 0,3 m cho giây xếp thêm ở cuối. Đây là quan sát từ lịch 20 giây. Khi chuyển sang CPU nhanh và 240 giây, đo lại thay vì ấn định tỷ lệ 3:1.

Dựng đối chứng lịch động như sau. Sau mỗi lần có chiều dài thật, ghi số mét cả đơn giảm và thời gian CPU đã dùng. So trong cùng nhóm thao tác, gồm tạo mới, tiếp tục, ép. Sau một số lượt khởi động, chọn thao tác có mức tiết kiệm trên giây cao nhất theo trung bình có trọng số gần đây. Dành một phần nhỏ để thử lại thao tác ít mẫu. Không để bước ép chen vào khi chưa có kế hoạch hợp lệ. Đo cả thời gian trả nghiệm và kiểm. Nếu chưa có đủ dữ liệu, giữ lịch hiện hành.

### Điểm sửa trong mã

Các vị trí dưới đây theo bản trước khi đổi engine, [finals/bolt-core ở dfee529](https://github.com/lenamkhanhh/ITHackPackingSolver/tree/dfee529c88a310d747807e82e027b55379110f13/finals_core). Trên nhánh này, `solve_order(profile="max")` gọi `_Run.search` rồi `Search.optimise`. Các profile khác đi qua `build → nest_initial → feedback`. Sửa riêng `replan_with_real` hoặc `polish.py` của R3 sẽ không thay đổi phần lớn quyết định của `max`.

| Vị trí trên gốc thử | Cái đang có | Thay đổi nên cô lập |
|---|---|---|
| [pipeline.py, 832–883](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/dfee529c88a310d747807e82e027b55379110f13/finals_core/pipeline.py#L832-L883) | Có hai đường lập kế hoạch và hỗ trợ chọn góc gốc | Khóa hệ tọa độ gốc khi kiểm theo văn bản. Chỉ mở lựa chọn khác nếu quy định được xác nhận và kiểm được trên cùng quy ước. |
| [optimizer.py, 150–220](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/dfee529c88a310d747807e82e027b55379110f13/finals_core/optimizer.py#L150-L220) | Cỡ gần tỷ lệ đơn, cỡ đơn, các lần khởi tạo và lượt tiếp tục | Thử danh sách hướng mới ở lượt khởi tạo. Không làm mất khả năng chạy tiếp seed đang tốt. |
| [optimizer.py, 248–344](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/dfee529c88a310d747807e82e027b55379110f13/finals_core/optimizer.py#L248-L344) | Ridge cập nhật theo đơn, chọn tiếp theo số lớp × chiều dài × dự báo cải thiện. Lấy thêm ứng viên chưa đo đến 65% thời gian tìm | Thêm đề xuất theo cặp, tính chi phí thời gian và ngưỡng hòa vốn của cả đơn. Ghi dự báo trước khi biết kết quả. |
| [cop/milp_planner.py, 58–131](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/dfee529c88a310d747807e82e027b55379110f13/finals_core/cop/milp_planner.py#L58-L131) | Lọc bằng LP rồi chọn số lớp nguyên | Thử mô hình gọn khi chỉ cần tối thiểu vải. Bảo vệ các tỷ lệ của nghiệm hiện tại. Giải lại kho đo thật trước khi trả. |
| [optimizer.py, 345–430](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/dfee529c88a310d747807e82e027b55379110f13/finals_core/optimizer.py#L345-L430) | Xếp theo hàng để có nghiệm sớm. Giữ phương án tốt nhất, sinh thêm phương án ở cuối | Lưu sớm ba phương án đủ đơn, khử trùng theo tỷ lệ và số lớp. Chỉ yêu cầu ba phương án phân biệt khi thực tế có đủ. Không đổi nhãn để giả thêm phương án. |
| [spyrrow_engine.py, 238–346](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/dfee529c88a310d747807e82e027b55379110f13/finals_core/nesting/spyrrow_engine.py#L238-L346) | Nạp nghiệm cũ, giảm khe có kiểm rồi thử lại | Kiểm cách chia hướng, định danh, số lượng và thời gian còn lại trước khi chạy tiếp. Không cấp lại nguyên thời lượng sau một lần lỗi. |
| [pipeline.py, 737–805](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/dfee529c88a310d747807e82e027b55379110f13/finals_core/pipeline.py#L737-L805) | Ép bằng SLP, xét sơ đồ có H×L lớn trước | Thử đồ thị trước SLP, tính chung thời gian. Nếu chỉ tiết kiệm được ít mm trên sơ đồ ít lớp, trả thời gian lại cho nhánh khác. |

**Nơi tận dụng được từ main.** [hybrid.py](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/878b3f3dd738943ed8bae3dbdf3de91735302110/bolt_final_26/hybrid.py) đã có phần dư theo gcd và A+B=C+D. [slate.hpp](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/878b3f3dd738943ed8bae3dbdf3de91735302110/bolt_final_26/slate.hpp) chọn mảnh lớn, xét bảy độ lệch ngang khổ, chốt tối đa sáu cặp. [tighten.hpp](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/878b3f3dd738943ed8bae3dbdf3de91735302110/bolt_final_26/tighten.hpp) đã tính khoảng cách giữa các cạnh khi giữ độ cao. Tái sử dụng phép tính hình học khi chuyển bản thử sang C++, kiểm thêm các lát nhiều đoạn ở hình lõm. Hạn chế thay cả bộ điều phối trong cùng một lần đo.

**Nơi tận dụng từ Claude.** [R3](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/da390e2d0f1179cd0600b2529a1c2b1f37df2e53/docs/CLAUDE_FINALS_R3.md) tập trung thời gian cho phương án dẫn đầu sau lượt dò. Cách đó hiệu quả khi chọn đúng sớm, nhưng ca 44720 mỗi bộ một chiều từng dùng thêm khoảng 17,1 m so với V2. R3.1 đã đo bản sửa và R3.2 đã thử ép hai phương án. Vì tổng giảm, không bật cách ép hai phương án đại trà. [288 lượt thử tham số](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/da390e2d0f1179cd0600b2529a1c2b1f37df2e53/finals_core/results/knobs_r3.md) chưa cho thấy lý do đổi tham số mặc định đại trà.

## 2. Các phép thử đã làm trong thư mục này

### Chiều dài cũ cho biết tiềm năng bao nhiêu?

Dùng 30 trường hợp R3, mỗi trường hợp đặt đúng chế độ và giới hạn R3. Khóa tỷ lệ cũ và số liệu lịch sử. Xét thêm các cột thắng trong V1, stress, V2, R3. Hai cột cùng tỷ lệ có thể khác chiều dài. Kho tương thích được dùng cách xếp có hướng chặt hơn nếu không có góc chỉ định riêng. Cùng lúc cũng lọc theo chiều dài bàn và số bộ, chia lại số lớp để không vượt giới hạn từng bàn.

| Cách dùng kho đã đo | Cùng chế độ, m tiết kiệm | Kể cả hướng chặt hơn, m tiết kiệm |
|---|---:|---:|
| Một lần đổi sang phiên bản ngắn hơn cùng tỷ lệ | 11,48 | 13,71 |
| Thêm lựa chọn đổi hai lớp lấy hai lớp | 19,09 | 31,53 |
| Cho mức thay khác nhau, tối đa hai loại sơ đồ cũ | 25,29 | 38,94 |
| Tổng hệ số mỗi phía ≤ 6, tối đa hai loại phía mới | 25,29 | 42,88 |
| Giải lại cả đơn, thêm tối đa hai lựa chọn mới | 39,18 | 51,54 |
| Giải lại cả đơn, dùng cả kho | 50,63 | 64,58 |

Bốn dòng đầu chỉ nhận tối đa một phép đổi tốt nhất trên mỗi trường hợp. Hai dòng cuối cho phép phân lại toàn bộ lớp. Các dòng là các lựa chọn thay thế, không cộng dồn. Tổng mét minh họa quy mô, còn hiệu suất gộp luôn dùng diện tích. Ở dòng cuối, kho tương thích tiết kiệm 96,53 m². Hiệu suất đi từ 83,0911% lên 83,3383%. Nếu nới số lớp thành số thực, giá trị lý tưởng trong kho là 83,3476%. Khoảng chênh xấp xỉ 0,0093 điểm cho thấy chỉ tìm số lớp kỹ hơn trong kho đó ít hứa hẹn. [Số liệu](trades.csv) · [Nghiệm phân bổ](replay.csv).

### Nếu giấu chiều dài trước lúc chọn thì sao?

Chỉ được đề xuất tối đa hai tỷ lệ chưa có trong phương án R3. Bộ chọn nhìn thấy danh sách tỷ lệ, diện tích, số mảnh, số lượng đặt và chiều dài các cột nền. Sau khi chọn mới mở chiều dài từng ứng viên và giải lại toàn đơn. So cùng 30 trường hợp. Không cho thay bằng bản ngắn hơn của tỷ lệ đã có nên số này khác bảng trên.

| Cách chọn | Giảm trong kho cùng chế độ | Giảm trong kho tương thích | Số trường hợp giảm trên 1 cm, kho tương thích |
|---|---:|---:|---:|
| Gần tỷ lệ đơn nhất | 11,90 m | 16,84 m | 8 |
| Lượng vải có thể tác động lớn nhất | 8,93 m | 10,68 m | 5 |
| Hai lượt chọn riêng | 18,71 m | 16,94 m | 14 |
| Chọn đồng thời hai cột | 19,56 m | 22,87 m | 11 |
| Biết chiều dài từ trước, chọn tốt nhất | 28,73 m | 41,32 m | 21 |

Danh sách ứng viên lấy từ phương án từng thắng trước đây, đã lọc kích thước theo dữ liệu đo. Bộ chọn không biết chiều dài chính xác lúc ra quyết định nhưng danh sách có thiên lệch thuận lợi. Hai cách mỗi lần tối đa hai tỷ lệ có thời gian dự kiến khác nhau, khoảng 1.246 và 1.320 giây cộng dồn theo công thức cấp thời gian của `max`. Đây là thử khả năng chọn, chưa phải đối chứng cùng thời gian.

Trong kho tương thích, chọn cặp hơn chọn riêng **8,84 m²**. Khoảng bootstrap 95% từ −11,16 đến +38,30 m². Bỏ riêng mã 44720 thì kết quả thành **−3,75 m²**. Kho cùng chế độ chênh +1,24 m², khoảng từ −2,25 đến +4,10 m². Lấy mẫu lại 10.000 lần theo mười mã, giữ ba chế độ đi cùng, seed 42. Chỉ nên thử cặp theo tín hiệu bổ trợ, không thay toàn bộ cách chọn. [Bảng chi tiết](blind.csv).

### Kiểm lại trên R3.1

Thay phần nền R3 bằng R3.1, dùng cùng cách chọn, cùng các lượt V1, stress, V2 và lần nền mới. Kho tương thích tiết kiệm 24,8514 m khi chọn riêng và 24,6248 m khi chọn cặp. Chênh lệch diện tích tiết kiệm là −0,34 m², khoảng bootstrap 95% từ −12,55 tới +7,97 m². Nếu biết trước hai cột tốt nhất có thể tiết kiệm 44,91 m. Kho chỉ lấy cùng chế độ cho 22,07 m và 21,89 m. Như vậy hiệu ứng ở R3 không lặp lại rõ khi đổi nền. Đây vẫn là các mã cũ, không phải tập mới độc lập. [Mã tính](latest.py) · [60 hàng](later.csv).

## 3. Đợt chạy kế tiếp

**Mốc thời gian.** 240 giây và 4 CPU là điều kiện của lượt đo trong repo, không phải giới hạn mỗi ca ghi trong đề. Dùng cùng giới hạn đó để dễ đối chiếu và dành thời gian xác nhận lại trên CPU thi thật. Đo cả thời gian khởi tạo, kiểm, lưu và tắt các tác vụ.

| Lượt | Giữ cố định | Chỉ thay | Ca đầu tiên |
|---|---|---|---|
| A/A | `0ea8137` + PyPI, θ=0, seed 0 và 1, 4 CPU | Lặp lại cùng seed để đo nhiễu thời gian | 9968 một chiều, 44720 mỗi bộ một chiều, Z80252 tự do |
| A/B0 | `0ea8137`, 4 CPU, 240 giây, hai tiến trình riêng chạy lần lượt | Bản PyPI và bản giao tối ưu | 9968, 228, V3207-BLUE, PPJ và 44720, đủ ba chế độ |
| A/B0b | Cố định bản Spyrrow thắng, giữ quỹ kiểm | Cấp thời gian theo số mét tiết kiệm được mỗi giây so với lịch cũ | Cùng năm mã, đủ ba chế độ |
| A/B1 | Cùng tỷ lệ, thời gian và ngân sách lượt khởi tạo | Cách chia hướng giữa các bộ | Mười mã, mỗi bộ một chiều |
| A/B2 | Cùng trạng thái kho đo, cùng thời gian còn lại | Sinh cặp theo phần dư và ngưỡng hòa vốn | 44720, 228, 9968, 54304 và Z80252, ba chế độ |
| A/B3 | Cùng bố cục đầy đủ và tọa độ kiểm được | SLP hiện tại so với đồ thị rồi SLP | Ba mã yếu và hai mã mạnh làm đối chứng |
| Xác nhận | Cùng dữ liệu, máy, seed, thời gian, checker gốc | Chỉ ghép các thay đổi qua đối chứng | Mười mã × ba chế độ × hai seed, sau đó tập theo họ rập |

Không xem thời gian chạy thêm là lợi thuật toán. Với hai bản nối tiếp trên cùng CPU, 60 cặp × 2 lượt × 240 giây tương đương tối đa 8 giờ trên một máy nếu mọi lượt chạy hết ngân sách, chưa tính chi phí ngoài bộ giải. Đảo AB và BA giữa seed. Lưu hàm băm input và trạng thái trước điểm tách. A/B3 cần nghiệm thật sau xếp, không thể tái tạo từ chiều dài trong file tổng.

**Dữ liệu bổ sung.** [FinalGarment-100](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/e9de5272958568d9b235f4090742974e0d2a37cb/FinalGarment-100/manifest.json) có 28 nguồn hình, 72/100 ca dưới 14 mảnh mỗi bộ, 100/100 đơn có ước chung là bội của 5. BTC có 14–23 mảnh, 7/10 mã trên 18 mảnh. [Chia đề xuất](cohorts.csv) dành 64 ca thuộc 18 họ để phát triển, 36 ca thuộc 10 họ khác để xác nhận. Không khẳng định đây là dữ liệu chưa ai từng xem. Báo riêng nhóm nhiều mảnh. [Mười đơn bổ sung](odd_orders.csv) giữ nguyên khổ, hình và tổng số sản phẩm, chuyển một ít M sang S để gcd bằng 1. Thử thêm giới hạn 50 lớp, 6 bộ, bàn 8.000 mm. Luôn tách các ca tự tạo khỏi điểm BTC.

**Quyết định.** Loại cấu hình làm mất một ca hợp lệ hoặc sai chế độ. So tổng diện tích vải, số ca giảm, độ giảm tệ nhất, lượng tiết kiệm khi bỏ từng mã và thời gian. Nếu chỉ một mã kéo tổng lên thì thiết kế điều kiện kích hoạt từ hình học hoặc số lượng, rồi kiểm trên họ khác. Nếu không có bằng chứng, giữ bản cũ. Không lấy kết quả tốt nhất từ nhiều seed làm điểm của một lượt.

## 4. Chia việc độc lập

| Người phụ trách | Phần có thể làm riêng | Kết quả cần trả |
|---|---|---|
| 1. Đối chứng | Đóng băng gốc, ghi ba phương án, thời điểm và tọa độ sau mỗi lần có nghiệm mới | Có thể chạy lại cùng trạng thái và xác nhận đủ cỡ |
| 2. Hướng xoay | Hàm chọn k, khử đối xứng, giữ tương thích khi tiếp tục | 494 tỷ lệ kiểm đúng và số liệu A/B1 |
| 3. Kế hoạch | Bộ sinh cặp, ngưỡng hòa vốn, mô hình bốn hàng | Nhật ký lý do thử cặp, số lớp trước và sau, A/B2 |
| 4. Hình học | Khoảng cấm, nén theo đồ thị, mảnh khóa và đường chặn | Thời gian dựng cạnh, chiều dài và các lần phải quay về bố cục cũ |
| 5. Dựng dải | Chọn nhóm mảnh lớn theo khổ, đặt lại toàn bộ mảnh nhỏ | Hiệu quả trên cả sơ đồ, số lần dừng do cận dưới |
| 6. Tích hợp | Một người duy nhất sửa điểm gọi trong `optimizer.py` và `pipeline.py` | Các cờ độc lập mặc định tắt, kết quả cuối đã đọc lại JSON và kiểm bằng bản gốc |

Mỗi lần thử ghi `input_hash, code_sha, mode, limits, workers, seed, elapsed, remaining, ratio, phase_k, method, parent_hash, forecast_mm, measured_mm, target_mm, plies, before_order_mm, after_order_mm, strict_ok, reject_reason`. Dùng đồng hồ đơn điệu cho thời hạn, chừa phần kiểm cuối dựa trên thời gian đã đo. Khi một nhánh trả về chậm hoặc dài hơn, giữ nguyên nghiệm đã kiểm.
