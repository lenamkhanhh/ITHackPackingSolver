# Kế hoạch tối ưu theo tầng

Trước J1–J8, xem [ví dụ 9968 và bản đồ chuyển mã cũ](QUALIFICATION_TO_FINALS.md) cùng [các đối chứng từ quy trình xưởng](FIELD_NOTES.md). Ưu tiên J1 + J2 và kiểm tra warm-start của J5 trước khi sửa Rust.

[Phân công](CODEX.md) · [Nghiên cứu](RESEARCH.md) · [Số đo gốc](../finals_core/REPORT_BENCH.md) · [Kinh nghiệm vòng loại](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/0b1619c513c4eea7411e2758d5acc3956b2c23f5/docs/research/bolt300/E2E_GAP_ANALYSIS.md)

## 1. Điểm xuất phát và thứ tự đầu tư

Tính lại từ [A](../finals_core/results/bench_demo_fast.json) và [B](../finals_core/results/bench_demo_fast__stress.json), ghép theo đơn, chế độ, seed. A dùng giới hạn tự đề xuất, B dùng 50 lớp, 6 bộ và bàn 8 m. Số dương dưới đây là số mét tiết kiệm khi chuyển từ A sang B.

| Chế độ | A (m) | B (m) | A − B (m) |
|---|---:|---:|---:|
| Một chiều | 7.693,22 | 7.657,16 | +36,06 |
| Theo bộ | 7.533,28 | 7.491,13 | +42,15 |
| Tự do 180° | 7.457,96 | 7.324,92 | +133,04 |
| Tổng | 22.684,46 | 22.473,21 | **+211,25** |

B tốt hơn 24 ca, kém hơn 9 ca. `228/free_180` tiết kiệm 26,66 m, `IN51/free_180` tiết kiệm 26,33 m, `228/bundle_one_way` tiết kiệm 24,03 m. Ngược lại `PPJ-QJM-002-100CT/bundle_one_way` tốn thêm 11,50 m, `IN51/one_way` thêm 9,30 m và `54304/bundle_one_way` thêm 7,03 m. Chính IN51 đổi chiều kết quả theo chế độ xoay.

Nếu các giới hạn mới chỉ thu hẹp tập phương án, nghiệm tối ưu lý thuyết không thể tốt lên. Một thuật toán chạy có hạn giờ lại có thể tìm tốt hơn vì tập lựa chọn nhỏ đi hoặc mỗi sơ đồ dễ xếp hơn. Thí nghiệm phải giữ cùng giới hạn hàng thật, chỉ thay phạm vi **tìm kiếm** bên trong. Mức tăng 0,76 điểm phần trăm là quan sát giữa hai cấu hình. Không có bằng chứng cho cam kết tăng 3–6 điểm.

**Ưu tiên** thử đồng thời sơ đồ ngắn và dài trong một thư viện, dùng chiều dài đã đo để phối lại, rồi tối ưu nơi tiết kiệm được nhiều vải. Chỉ xuống Rust khi log chỉ ra thời gian thực sự mất ở kiểm va chạm hoặc không thể tiếp tục từ bố cục đã có.

## 2. Vòng 2 của Claude cần kiểm chứng gì?

Nhánh lõi ở `3464277` đã có lập kế hoạch, xếp, phản hồi và SLP. Bảng này là lịch thử đề xuất cho bản tiếp theo. Thời gian tính theo đồng hồ thực của cả tiến trình.

| Bước | 20 s / 90 s | Công việc |
|---|---|---|
| Thăm dò 30% | 6 / 27 s | Tạo phương án hợp lệ sớm, gom cột trùng của bốn chiến lược chính. Giữ cách tách từng cỡ làm dự phòng và đối chứng. |
| Giải lại | tối đa 0,5 s tổng | Thử một kế hoạch chỉ dùng cột đã đo và một kế hoạch cho phép cột dự đoán. Nếu thiếu thời gian giữ phương án cũ. |
| Xếp lại 55% | 11 / 49,5 s | Chia **chung** cho 1–2 sơ đồ ưu tiên. Cho phép cải thiện cột đã lưu. |
| Dịch chuyển 8% | 1,6 / 7,2 s | SLP giữ hướng. Chỉ thay bố cục khi ngắn hơn, vẫn đúng hình và đủ đơn. |
| Phần còn lại | 0,9 / 5,8 s | Kiểm toàn đơn, ghi, đọc lại và trả kết quả. Tăng dự phòng nếu P95 thực tế cao hơn. |

Đây là trần thử ban đầu. Nếu chưa có phương án hợp lệ thì ưu tiên cứu đơn. Lấy giờ còn lại trước mỗi tác vụ. Hạn 20 và 90 giây là hai cấu hình nội bộ. Lượt A từng có wall tối đa 21,772 s dù ngân sách mục tiêu 20 s. Không dùng cờ `timeout=false` của bộ chạy có hạn ngoài 80 s để chứng minh hoàn tất trong 20 s.

## 3. Danh sách thí nghiệm

### J1 · Tìm tỷ lệ vừa sức bộ xếp

- Sinh ba nhóm ứng viên cùng lúc, ít bộ, trung bình và sát giới hạn cho phép. Thử vùng 6–8 bộ cho 20 s và 10–14 bộ cho 90 s khi người dùng cho phép. Tính số mảnh thực bằng tổng số lượng chi tiết từng cỡ nhân số bộ. Mốc 150–160 mảnh là giả thuyết chi phí, không được dùng để loại phương án khả thi duy nhất.
- Cố định giới hạn ngoài rồi thử lần lượt giới hạn số bộ tìm kiếm, kích thước bàn mục tiêu, cách tách lớp. Giữ cột đơn cỡ để bù số dư. Đo số cột đã xếp được, mét vải, tỷ lệ dùng dự phòng và thời gian đến phương án đủ đơn đầu tiên.
- Xác định riêng ca nào giảm vì chia quá nhiều đoạn cuối. Nếu nhóm nhỏ chỉ thắng khi được cấp thêm thời gian thì bỏ lợi thế đó khỏi kết luận.

### J2 · Chọn lại theo chiều dài thật

- Giữ kho bố cục đã kiểm. Giải bài toán nguyên trên kho đó. Cho một nhánh khám phá cột chưa đo với `L_hi = L_est × η_est / (η_est − 0,025)` khi η tính theo tỷ lệ và lớn hơn 0,025. Đây là phép giảm 2,5 **điểm phần trăm**. So thêm hệ số học từ sai số các cột trước, tránh dùng đáp án ca đang đánh giá.
- Thử phạt `0,002 × ideal_mm` cho mỗi sơ đồ dùng trong `high_eff_ratio`. Bật biến nhị phân cho sơ đồ thực sự được chọn. Dùng chi phí phụ để sinh ứng viên, chấm phương án cuối bằng mét vải thật.
- Sau khi xếp tốt hơn, giải lại nhanh trên kho đã đo nếu còn giờ. Bảo toàn phương án cũ. So ba bước độc lập để biết phần nào giúp.

### J3 · Sinh cột theo giá trị của từng cỡ

Thư giãn số lớp thành số thực để lấy giá trị đối ngẫu π của các phương trình đủ đơn. Với cột c, ước tính `L(c) − Σ π_s c_s`. Cột càng âm càng đáng thử. Dùng cận `diện tích c / W` để sàng ứng viên cho mô hình tuyến tính đơn giản. Chi phí mở sơ đồ và số bàn làm mô hình khác đi nên không dùng điểm này để chứng minh tối ưu nguyên. Xếp vài ứng viên đầu, thêm số đo rồi giải nguyên lại. So với chọn ngẫu nhiên có cùng kích cỡ và cùng số lần gọi engine.

### J4 · Đổi tỷ lệ mà vẫn đủ đơn

Chọn hai sơ đồ cùng chạy được ít nhất h lớp. Rút h lớp khỏi mỗi sơ đồ và thử hai tỷ lệ mới `a′ + b′ = a + b`. Ví dụ `(3S,1M)+(1S,3M)` có thể thay bằng hai lần `(2S,2M)`. Phần lớp chưa rút vẫn giữ nguyên. Tận dụng ước chung hoặc chia nhóm nhỏ khi số lớp khác nhau. Luôn kiểm lại số lần trải, số bộ, hướng, bàn và khóa. Chỉ nhận nếu tổng mét giảm. Hữu ích khi nhiều sơ đồ vụn hoặc đơn lẻ cỡ.

### J5 · Dồn thời gian đúng chỗ

Ở `228/one_way`, cột 3 S, 3 M, 2 L, 2 XL chiếm khoảng 639,50 trên 804,12 m. Xếp ngắn hơn 1% riêng cột này tiết kiệm khoảng 6,4 m. Bắt đầu theo `H × L` rồi so với `H × mức giảm L gần đây / giây`. Chừa một lượt thử cho sơ đồ chưa đo được tốc độ. Cắt sớm khi nhiều khoảng liên tiếp không tiến triển. Nếu API chỉ trả kết quả cuối, dùng các lượt ngắn độc lập và tính cả thời gian khởi động.

Tách khóa của yêu cầu thử (hình, cỡ, mode, góc, khóa, khe, engine, seed, ngân sách) khỏi kho nghiệm tốt nhất có thể dùng chung. Với `workers ≥ 1`, giới hạn số nhánh đồng thời bằng `max(1,min(3,workers//4))`. Nếu có 3 lõi thì quy tắc này chạy tuần tự. So với ba lượt 1 lõi cùng tổng CPU. Tính cả luồng HiGHS và BLAS. Không cho ba nhánh cùng dùng toàn bộ lõi.

### J6 · Hướng xoay và khởi tạo

- Một chiều thử seed gốc, +17 và +37. Theo bộ gọi `phase_variants`, thử chia cân bằng và xen kẽ hai điểm bắt đầu. Thêm toàn 0° khi hợp lệ. Loại mẫu trùng trước khi phân giờ.
- Tự do thử hai seed độc lập và một cách chia theo bộ. Một bố cục theo bộ có thể dùng ở chế độ tự do nếu thỏa cả góc do người dùng ấn định, khóa, cùng đơn và cùng giới hạn. Không lấy kết quả của lượt chấm khác làm đầu vào miễn phí.
- So từng nhánh tại cùng tổng thời gian. Đếm lần thắng của từng cách và mức thiệt do chia CPU. Đã kiểm tra bản cài 0.10.0 tạo được cấu hình 7 s khám phá và 3 s nén. Cần so 70/30 với lịch gốc ở cùng tổng thời gian trước khi áp dụng.

### J7 · Ghép biên và rút ngắn có kiểm soát

Tạo tập cặp cạnh bổ trợ theo độ dài song song, khoảng hở và phần diện tích hộp bao giảm được. Thử dịch hai mảnh tới tiếp xúc ở hướng hợp lệ. Giữ vài cụm khác nhau để đặt đầu dải, sau đó cho tháo cụm. Nếu chiều dài do 1–3 mảnh nhô ra quyết định, lấy các mảnh đó cùng láng giềng gần nhất ra, khóa phần còn lại, đặt lại trong dải ngắn hơn và thử SLP. So với lấy ngẫu nhiên đúng số mảnh cùng loại. Trả nguyên bố cục nếu không đặt lại đủ. Không ép đối xứng, không đảo thứ tự đỉnh. Thử `sep_mm` 0,02 và 0,005 riêng. Mức 0 chỉ khảo sát nếu vẫn qua kiểm nghiêm sau tuần tự hóa.

### J8 · Khi nào đáng sửa Rust hoặc học máy?

Đo thời gian dựng hình, sao chép, dò va chạm, giải MILP và kiểm kết quả trên từng ca. Nếu dựng lại từ đầu chiếm nhiều giờ tính, thử API nhận bố cục cũ và deadline, giữ nghiệm tốt nhất qua mỗi lần cải thiện. Nếu kiểm cặp chiếm phần lớn, thử chỉ cập nhật các cặp quanh mảnh vừa di chuyển. So cùng input, seed, CPU, thời gian, bản build và phép kiểm. Chưa nên huấn luyện mạng trên 11 mã hàng. Có thể thử mô hình nhỏ dự đoán sai số chiều dài từ số mảnh, độ lõm, khổ và hướng. Chia tập theo mã hàng gốc, so với trung vị sai số và tính cả thời gian dự đoán.

## 4. Quy trình ra quyết định

1. Cố định commit, máy, CPU, phiên bản, seed, mode, giới hạn từng ca và checker. Thử ví dụ đề, đơn một cỡ, số lớp lẻ, khóa và bàn không vừa trước.
2. Sàng bằng 228, IN51, PPJ, 9968 và V3207-BLUE trên cả ba mode. Đối chứng từng thay đổi riêng. Sau đó mới ghép J1+J2, J5+J6 và bản kết hợp. Dùng cùng số giây tính cả dự phòng.
3. Khi được duyệt chạy, đo 11 × 3 cho cả A và B tại cùng giới hạn mỗi cặp, đảo thứ tự chạy. So `demo_fast` riêng với `demo_fast`, `deep` riêng với `deep`. Lặp seed 0, 17, 37 cho hướng còn triển vọng. Báo riêng 10 mẫu và dev3. Các ca đã xem là dữ liệu phát triển.
4. Ghi hash input/output, thời gian wall và CPU, RAM đỉnh, thời điểm đủ đơn, số phương án thực sự khác, F, η, số sơ đồ/bàn, nguyên nhân dừng và lỗi checker. Ghi từng cột với tỷ lệ, H, chiều dài ước và thật, góc, seed, thời gian từng pha. Đối chiếu đúng tập khóa, không bỏ ca lỗi.
5. Chặn nếu mất tính hợp lệ, sai khóa hoặc quá hạn đã thống nhất. Xét tổng vải, độ phủ gộp, số ca thắng/hòa/thua, P95 thời gian và ca tốn thêm nhiều nhất. Với 11 đơn, bootstrap 10.000 lần theo **đơn**, giữ mọi mode và seed của cùng đơn đi chung, tính lại tỷ lệ gộp. Nếu khoảng chứa 0 thì ghi chưa kết luận được. Không tự nâng bản mặc định.
