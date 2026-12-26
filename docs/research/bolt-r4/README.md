# BOLT | Chọn sơ đồ nào đáng xếp tiếp?

**Chung kết IT Hackathon 2026 · 26/12/2026 · Chỉ xét thuật toán**

**Khuyến nghị cho đội.** Việc đầu tiên là đối chứng hai bản Spyrrow trên **cùng mã `0ea8137`, cùng 240 giây**. Bản đóng gói tối ưu cho CPU đã tăng số vị trí thử mỗi giây lên 1,90 lần với hai luồng, nhưng chưa đo hiệu quả trên cả đơn. Sau đó mới thay cách chọn hướng và thời gian dành cho bước ép. [Bằng chứng mới và kế hoạch](03_DOI_CHUNG.md).

Có một sửa đổi rẻ hơn, có thể thử độc lập ngay. Trong chế độ mỗi bộ một chiều, gộp các cách chia hướng tương đương khi quay cả sơ đồ 180°. Việc này giúp bốn lượt thử tiếp cận nhiều bố cục khác nhau hơn. Chỉ số tăng hiện tại là số cách chia hướng được khảo sát, còn hiệu suất phải đo trên đơn hoàn chỉnh.

[Đọc nhanh qua PDF](output/pdf/BOLT_THUAT_TOAN.pdf) · [Thuật toán và chứng minh](01_THUAT_TOAN.md) · [Paper và mã nguồn](02_PAPERS.md) · [Đối chứng và cách chia việc](03_DOI_CHUNG.md) · [Tái lập kết quả](04_KIEM_TOAN.md)

## 1. Đích cần tối ưu

Theo [đề chính thức, mục 1, 3, 4, 6 và 7](https://docs.google.com/document/d/1BrpsByQTJB5BOQNtbVwdt5wnYKi7borzgIzL2y0qc6k/edit?tab=t.0), ưu tiên đầu tiên là số bài bị loại ít nhất. Trong số các bài đạt, ban giám khảo cộng diện tích chi tiết và diện tích vải trước khi chia. Khi tổng lượng vải chênh không quá 1 cm, thời gian xử lý quyết định thứ hạng. Với cùng một đơn và khổ cố định, mỗi milimét rút ngắn trên sơ đồ trải 190 lớp tiết kiệm được 190 mm vải.

Một sơ đồ là cách đặt đủ chi tiết của một số sản phẩm lên **một lớp**. Tỷ lệ (2, 1, 0, 1) nghĩa là mỗi lớp cắt được 2 S, 1 M và 1 XL. Nếu cần 42 lớp mà một bàn chỉ cho 30 lớp, có thể trải hai bàn 21 và 21. Chiều dài tính phí vẫn là 42 lần chiều dài sơ đồ. Vì vậy, có thể quyết định tổng số lớp trước rồi chia bàn sau. Điều này đúng khi không có chi phí hay giới hạn tổng số bàn riêng.

## 2. Chọn đúng mốc

| Dòng thuật toán | Điều đã biết | Quyết định |
|---|---|---|
| [Vinh, nhánh bolt-core](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/dfee529c88a310d747807e82e027b55379110f13/finals_core/optimizer.py#L125) | Lập kế hoạch lại sau khi đo từng sơ đồ. Bản đo `bf8bcfd` ở góc gốc 0°, 4 CPU, 240 giây, 10 mã × 3 chế độ × 2 seed đạt **85,3298%**. | Đổi điều kiện dừng ở `dfee529`. [Bản mới `0ea8137`](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/0ea8137cef724e0af6dbb18a379b91542ee9d461/engine/README.md) tự chọn bản tối ưu cho CPU. |
| [Claude, nhánh R3](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/da390e2d0f1179cd0600b2529a1c2b1f37df2e53/docs/CLAUDE_FINALS_R3.md) | Sau khi dò nhanh, tiếp tục xếp trên nghiệm đã có. Bản `fc1ab7f`, 20 giây, 33 ca gồm 3 ca nội bộ đạt **83,1447%**. Riêng 30 ca BTC đạt **83,0911%**. | [R3.1](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/aca6687b31fbf327af6643283bc50a27e69b669f/docs/CLAUDE_FINALS_R3.md) đạt 83,3454% trên 33 ca, 83,2929% trên 30 ca BTC. Hai cách đổi thứ tự ưu tiên của R3.2 đều thua. |
| [Thành, BOLT 2.6 trên main](https://github.com/lenamkhanhh/ITHackPackingSolver/tree/878b3f3dd738943ed8bae3dbdf3de91735302110/bolt_final_26) | Sinh sơ đồ bù phần đơn còn lại, đổi cặp, ghép mảnh và ép ngang C++. 10 mã tự do, 300 giây, seed 42, cách kiểm riêng. | Mượn ý tưởng sinh cặp và xử lý đuôi. Cần đưa nghiệm qua cùng checker. |

Trên lịch sử `max` với góc gốc 0°, chế độ một chiều đạt **83,6951%**, mỗi bộ một chiều **85,6331%**, tự do **86,7163%**. Chênh lệch giữa các chế độ cho biết mức ảnh hưởng của quyền xoay. Người dùng chọn chế độ nên bộ giải phải tối ưu trong đúng chế độ được giao. [Dữ liệu từng mã](ten.csv) · [Lượt đo gốc](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/79c0849a10c8a122d27ea6ba829c220c208723c5/finals_core/results/bench_max_gha_10x3x2.json).

![Hiệu suất theo mã và chế độ](figures/efficiency.png)

## 3. Ba quyết định có căn cứ

**Chọn theo cả đơn.** Mã 44720 có hai tỷ lệ mới. Thử riêng từng tỷ lệ đều không thể dùng được với ba sơ đồ cũ vì sẽ thừa S hoặc M. Dùng cùng nhau lại khớp từng cỡ và giảm **8,103 m** theo chiều dài đã đo. Từ ví dụ này có thể viết quy tắc tìm hai cột bù nhau mà không cần nhận dạng mã hàng. Xem [phép tính từng lớp](01_THUAT_TOAN.md#doi-cap).

**Đừng dành hết thời gian cho việc đổi tỷ lệ.** Khi cho bộ lập kế hoạch dùng lại mọi sơ đồ thắng tương thích của bốn lượt R3 và các đời trước, hiệu suất tính lại trên mẫu R3 đi từ 83,0911% lên 83,3383%. Đây là mức tăng **0,2471 điểm phần trăm trong kho cũ**. Muốn tiến xa hơn, cần tạo bố cục mới hoặc cải thiện chiều dài thật của các bố cục được dùng nhiều lớp.

**Đo độ dài sau khi xếp đủ mảnh.** Có 196 nhóm bốn mảnh lồng vừa khổ dù hộp bao bị tràn. Khi yêu cầu xếp đủ tám mảnh lớn của hai bộ, chỉ 10/60 cặp cỡ ngắn hơn cách chia hàng tối ưu dùng hộp bao. Còn lại nhiều mảnh nhỏ. Chỉ khi từng bộ đầy đủ và cả đơn tiết kiệm vải mới nhận kết quả. [Kiểm tra các bước](sanity.csv).

## 4. Thứ tự làm

| Ưu tiên | Việc nên làm | Khi nào giữ |
|---|---|---|
| P0 | Dùng tọa độ gốc, giữ ít nhất ba kế hoạch thực sự khác nhau khi có thể, kiểm lại sau khi xuất và đọc JSON. Chốt nghiệm hợp lệ trước khi thử thêm. | Không mất ca hợp lệ nào, kể cả khi bị dừng hoặc bị giới hạn bàn. |
| P0 | So PyPI với bản đóng gói `0ea8137` trên toàn đơn. | Dùng hai tiến trình riêng, ghi đường dẫn module thật, đo 4 CPU × 240 giây. |
| P1 | Đổi cách chia hướng theo đối xứng. Chạy riêng trên chế độ mỗi bộ một chiều. | Cùng số lượt và cùng thời gian mà tổng diện tích vải giảm, hiệu quả không chỉ do một mã. |
| P2 | Tìm cặp tỷ lệ bù số lượng, đánh giá ngưỡng hòa vốn và số mét tiết kiệm kỳ vọng mỗi giây. | Ưu tiên khi có phương án khớp đơn cụ thể. Đo cả trường hợp mở cặp thứ hai vô ích. |
| P1 | Cấp thêm thời gian cho bước ép khi mức tiết kiệm mỗi giây đang cao hơn lượt xếp tiếp. | So với lịch mặc định trên cùng bản Spyrrow và cùng thời gian. |
| P2 | Dùng đồ thị để tìm chuỗi mảnh chặn đuôi rồi thử thay vị trí của ít mảnh nhất. | Chỉ giữ khi thắng bước ép hiện tại sau khi tính cả thời gian kiểm. |
| P3 | Dựng dải mảnh lớn xuyên nhiều bộ, sau đó lấp mảnh nhỏ và mở lại đường nối. | Chỉ thử trên mã có bằng chứng đáng làm. Dừng sớm nếu tám mảnh lớn đã dài quá ngưỡng. |

**Nếu thời gian gấp**, kiểm bản Spyrrow đóng gói trên CPU thi trước. Kế tiếp là khử trùng hướng khi khởi tạo và thử phân thời gian theo số mét giảm mỗi giây. Chỉ ưu tiên thử cặp khi có dấu hiệu bù số lượng. [Tính lại trên R3.1](later.csv) cho thấy chọn cặp tiết kiệm 24,62 m, gần ngang chọn riêng 24,85 m. Chưa có kết quả đủ để thay mặc định.

## 5. Khoảng cách đến mục tiêu

Mẫu chuẩn hóa gồm 30 tổ hợp mã và chế độ, lấy trung bình lượng vải của hai seed. Tổng diện tích chi tiết là 27.049,34 m² trên 31.699,77 m² vải. Các dòng dưới là lượng cần tiết kiệm, không phải dự báo.

| Hiệu suất mong muốn | Giảm diện tích vải so với 85,3298% | Diện tích cần tiết kiệm |
|---|---:|---:|
| 85,5% | 0,199% | 63,11 m² |
| 86% | 0,779% | 247,05 m² |
| 87% | 1,920% | 608,57 m² |
| 88% | 3,034% | 961,88 m² |
| 89% | 4,124% | 1.307,25 m² |

Ba mã 9968, 228 và V3207-BLUE chiếm 31,34% diện tích vải dùng và 38,93% vải thừa trong mẫu này. Nếu ba mã cùng tiết kiệm 2,5% vải ở cả ba chế độ và phần còn lại giữ nguyên thì tổng đạt xấp xỉ 86,00%. Nếu chỉ hai mã yếu nhất ở chế độ một chiều cùng tiết kiệm 3% thì tổng chỉ tăng khoảng 0,19 điểm phần trăm. Vì thế nên coi **86% là đích thử gần**, còn 88–89% cần một thay đổi cải thiện được nhiều mã cùng lúc.
