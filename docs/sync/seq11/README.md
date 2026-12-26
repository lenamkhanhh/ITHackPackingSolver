# Seq 11 · Mảnh nào đang giữ chiều dài sơ đồ?

[PDF 22 trang](Vinh_seq11.pdf) · [Bảng theo đơn](summary.csv) · [Đối chiếu giới hạn bốn bộ](cap4.csv) · [Seq 10](../seq10/README.md)

**Hai việc nên thử riêng.** Ở chế độ cùng hướng theo bộ, thay hai lựa chọn hướng trùng nhau về hình học bằng hai cách chia hướng khác. Ở chế độ tự do, ưu tiên dịch một nhóm mảnh đang chặn việc rút ngắn sơ đồ. Giữ một bản hợp lệ trước khi thử. Chỉ nhận kết quả nếu cả đơn dùng ít vải hơn và giao đủ từng cỡ.

**Cần phân biệt hai lô.** [Vinh đo seed 21–22](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/a86ce5c/docs/lab/inherit.md) trên 10 đơn, ba chế độ, cùng máy cho mỗi cặp, 4 CPU và 240 giây mỗi lượt. Lô này có số tổng, không có tọa độ trong hai tệp kết quả. Mọi hình rập, phép xoay và mốc thời gian dưới đây đều từ [60 lượt cũ có tọa độ](../seq10/sources.csv), seed 0–1, tự chọn góc, trước khi gộp bước chia lại số lớp. Không có lượt giải mới trong báo cáo này.

## 1. Chọn số bộ và hướng đặt

![Chênh lệch trên từng đơn](caps.png)

Gọi mức thay đổi là độ phủ khi giới hạn bốn bộ trừ độ phủ mặc định, tính bằng điểm phần trăm. Mỗi hàng dưới đây lấy trung bình đều 20 cặp. Cả 120 lượt nguồn đều hợp lệ.

| Chế độ | Mặc định | Tối đa 4 bộ | Chênh | Thắng | V3207-BLUE, seed 21 / 22 |
|---|---:|---:|---:|---:|---:|
| Một chiều | 85,00% | 84,70% | −0,294 | 10/20 | −0,990 / −0,032 |
| Cùng hướng theo bộ | 86,84% | 87,02% | +0,179 | 9/20 | +1,476 / +1,674 |
| Tự do 180° | 88,02% | 88,00% | −0,016 | 8/20 | −0,194 / +0,180 |

**V3207-BLUE đáng thử ở chế độ cùng hướng theo bộ.** Tách riêng đơn này ra, chín đơn còn lại chỉ tăng trung bình 0,024 điểm. Với 9968, hai seed cùng chế độ đổi dấu từ −0,575 sang +2,354. Với 54304, cả sáu cặp đều giảm. Không nên giới hạn bốn bộ cho mọi đơn. Ở chế độ tự do, kể cả biết trước bên thắng ở từng cặp, trung bình cũng chỉ đạt 88,17%.

**Điểm dễ hiểu nhầm.** Hạ giới hạn còn bốn bộ đồng thời thay kho tỷ lệ, [thứ tự thử ban đầu](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/a200ddb/finals_core/optimizer.py#L209-L241) và số lượt có thể xếp trong cùng thời gian. Chưa có bằng chứng riêng về nguyên nhân tăng. Muốn tách ba yếu tố, giữ nguyên giới hạn gốc, chỉ đưa tỷ lệ bốn bộ lên đầu rồi so với bản gốc và bản ép tối đa bốn bộ. Ghi số lần thử mới, số lần nén tiếp và tỷ lệ thực sự được dùng.

### Vì sao bốn cách chia hướng chưa chắc cho bốn cơ hội khác nhau?

![Hai cặp trùng hướng khi quay toàn sơ đồ](directions.png)

Giả sử mỗi lớp có hai bộ S, hai M, một L và một XL. Với từng cỡ, ta đếm số bộ hướng 0°, phần còn lại hướng 180°. Có 3 × 3 × 2 × 2 = 36 cách. Nếu quay cả sơ đồ nửa vòng, mỗi bộ đổi hướng nhưng độ phủ giữ nguyên. Chẳng hạn **1/1/0/0** và **1/1/1/1** là một cặp như vậy. Đổi tên hai bộ cùng cỡ không thay đổi hình học.

Với số bộ từng cỡ là c và số bộ hướng 0° là k, ghép k với c − k. Giữ một đại diện cho mỗi cặp, kể cả trường hợp k tự trùng khi mọi cỡ đều có số bộ chẵn. Quy tắc này áp dụng khi được quay toàn sơ đồ và không có khóa riêng hay mảnh cố định.

[Hàm tạo hướng](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/a200ddb/finals_core/nesting/bundle_split.py#L50-L100) loại các k giống hệt nhau. [Bộ chọn](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/a200ddb/finals_core/optimizer.py#L262-L281) lấy tối đa bốn lựa chọn. Trên 20 sơ đồ chính ở chế độ theo bộ, 19 danh sách chỉ đại diện hai nhóm hình học, một danh sách có ba. Riêng 12 trường hợp có 18 nhóm thì danh sách chỉ chạm hai nhóm. Đây là phân tích danh sách ứng viên theo tỷ lệ cuối, không phải nhật ký xác nhận chương trình đã chạy đủ bốn lựa chọn. [Chi tiết 112 sơ đồ](bundle.csv).

**Thử A.** Giữ lựa chọn khởi đầu. Hai lượt sau ưu tiên cách chia khác nhóm, đa dạng theo tổng diện tích rập hướng 0° và cách ghép cỡ lớn với cỡ nhỏ. Giữ một lượt lặp seed nếu nhóm đầu tốt. Chạy cùng số lần và thời gian như cũ. Hai nhóm tương đương vẫn có thể dẫn đến hai kết quả khác nhau do thứ tự khởi tạo. Nếu thay lượt lặp khiến số mét vải tăng, giữ lịch cũ. Không áp ràng buộc theo bộ cho chế độ tự do.

## 2. Khe hở lớn và chỗ cần dịch là hai câu hỏi khác nhau

![V3207-BLUE, seed 1](V3207-BLUE-1.png)

**V3207-BLUE, seed 1.** Hai mảnh BKR cỡ XL và M để lại 350,74 cm² mỗi lớp. Nhân 199 lớp rồi chia cho khổ vải, diện tích này tương đương 4,65 m. Cả hai đều nằm ngoài chuỗi màu xanh ở hình B. Dù bỏ qua hai mảnh ấy, chuỗi còn lại vẫn giới hạn mức rút ngắn ở khoảng 0,0201 mm mỗi lớp nếu chỉ trượt ngang. Seed 0 cũng có BKR đối diện BKR, với khe tương đương 2,80 m. Cả mười mảnh BKR trên hai sơ đồ chính đều va mảnh khác nếu quay tại chỗ. Muốn tận dụng khoảng trống, cần dịch thêm mảnh nằm trên chuỗi hoặc đổi cách bố trí xung quanh.

**9968, seed 0 là ví dụ ngược lại.** [Hai mảnh BK cỡ M và L](9968-0.png) vừa tạo khe lớn nhất vừa nằm trên chuỗi. Bỏ hai mảnh khỏi tập ràng buộc làm cận tăng từ 0,0371 lên 23,8789 mm mỗi lớp. Đây là mức nới của cận. Hai mảnh vẫn phải được xếp lại đủ, nên chưa thể tính 23,8789 mm là phần tiết kiệm thực tế. Lượt này có góc nền 90°, khác seed 1.

### Cách đọc cận và kiểm tra lại

1. Quét ngang tại từng khoảng giữa hai tọa độ y liên tiếp của các đỉnh. Với mỗi khoảng trống, ghi hai mảnh sát nó, hoặc mép vải. Hai cạnh thẳng tạo thành hình thang, nên tính được diện tích từ độ hở ở hai đầu lát cắt. Cộng theo cặp mảnh, tách riêng khoảng lõm của cùng một mảnh. Đối chiếu tổng với diện tích vải trừ diện tích rập trên cả 323 sơ đồ.
2. Giữ nguyên y, góc xoay và thứ tự trái phải trên từng lát cắt. Nếu A ở trái B và khe ngang nhỏ nhất là g, B không thể dịch trái nhiều hơn A quá g. Nối các mảnh từ mép trái đến mép phải rồi cộng các g dọc chuỗi. Tổng nhỏ nhất là cận trên của mức có thể rút ngắn. Vẫn đúng nếu tính tới các khe ở hai mép. Các số là ước lượng hình học từ tọa độ xuất, có làm tròn. Dịch dọc khổ, đổi hướng hoặc thay thứ tự có thể phá cận.
3. Bỏ các ràng buộc liên quan đến cặp có tổng khe lớn nhất. Nếu vẫn còn đường nối với tổng khe nhỏ thì sửa riêng hai mảnh đó không đủ. Phép kiểm này chỉ nới ràng buộc, không xóa chi tiết khỏi sản phẩm. Trong **14/20** sơ đồ chính tự do, cả hai mảnh đều ngoài chuỗi đã tìm. Trong **19/20**, sau khi bỏ cặp đó vẫn có một chuỗi chặn với tổng khe dưới 0,06 mm mỗi lớp.
4. Cộng cận của mọi sơ đồ theo số lớp. Trên 20 lượt tự do, mức có thể rút bằng trượt ngang thuần túy sau khi đã nén chỉ khoảng **1,49–7,15 mm cho cả đơn**. Đây là giới hạn của một thao tác trên bố cục cuối, không phải giới hạn của Sparrow hay của dữ liệu.

**Thử B.** Tìm một chuỗi đang chặn và tìm thêm đường nối khi bỏ qua chuỗi đó. Ưu tiên cụm nằm gần vùng trống, có mảnh thuộc chuỗi, đồng thời xét đường nối khác. Dịch cụm theo chiều khổ hoặc đổi vị trí hai mảnh, sau đó mới nén dọc chiều dài. Nếu đường nối khác vẫn chặn, chuyển cụm thay vì cố lấp một khe. So với chọn cụm ngẫu nhiên cùng số mảnh, cùng nhóm diện tích, cùng thời gian. Chấm cả đơn sau khi xếp lại đủ và kiểm tra.

## 3. Hình cho từng đơn

Mỗi dòng trỏ tới sơ đồ dùng nhiều vải nhất của hai lượt tự do. Hai mã ở cột giữa chỉ cặp có tổng diện tích khe ngang lớn nhất ở seed 0. Cột cuối là việc nên kiểm tra, chưa phải kết luận về cách sửa.

| Đơn | Seed 0 | Seed 1 | Cặp ở seed 0 | Kiểm tra tiếp |
|---|---|---|---|---|
| V3207-BLUE | [0](V3207-BLUE-0.png) | [1](V3207-BLUE-1.png) | BKR / BKR | So sánh dịch riêng cặp với dịch cụm chạm chuỗi. Tách phép thử giới hạn bốn bộ ở chế độ theo bộ. |
| 228 | [0](228-0.png) | [1](228-1.png) | FRT / FRT | Cả hai lượt đều có FRT cạnh khe lớn. Xem chuỗi nào còn giữ hai đầu sau khi dịch FRT. |
| 9968 | [0](9968-0.png) | [1](9968-1.png) | BK / BK | Đối chứng cùng góc nền trước khi đánh giá việc đổi cụm. |
| 232161 | [0](232161-0.png) | [1](232161-1.png) | BK20 / FR | So sánh sơ đồ 6 bộ với sơ đồ chỉ dùng cỡ S theo tổng vải cả đơn. |
| PPJ-QJM-002-100CT | [0](PPJ-QJM-002-100CT-0.png) | [1](PPJ-QJM-002-100CT-1.png) | FP / YOKE | Hướng đặt của sơ đồ 2/2/2/2 có 41 nhóm, danh sách mặc định có hai nhóm. |
| 54304 | [0](54304-0.png) | [1](54304-1.png) | BKYK1 / BK | Cả hai thuộc chuỗi ở seed 0 nhưng còn đường khác với 0,0324 mm. Kiểm tra cụm lân cận. |
| 44720 | [0](44720-0.png) | [1](44720-1.png) | BK / BK | 9,24% vải trống thuộc hốc cùng mảnh khi quét ngang. Thử đổi phối cỡ S + M cùng phần dư 8L như [Seq 10](../seq10/README.md). |
| IN51 | [0](IN51-0.png) | [1](IN51-1.png) | SLV / SLV | So hai chuỗi khi cặp lớn nhất đổi thành SLV / BK. |
| 282626 | [0](282626-0.png) | [1](282626-1.png) | BKTR / BKTR | Giữ làm đối chứng, theo dõi có tăng số sơ đồ mà không giảm vải không. |
| Z80252 | [0](Z80252-0.png) | [1](Z80252-1.png) | TUISAU / TST | Theo dõi rủi ro mất nghiệm tốt khi dành thêm giờ cho đổi hướng. |

## 4. Góc, đối xứng và cận độc lập

**Quay mảnh.** Trên 2.117 mảnh của 20 sơ đồ chính tự do, 1.102 mảnh đã quay thêm 180° so với góc nền. Thử hình học bằng cách quay từng mảnh nửa vòng quanh tâm hộp bao, giữ nguyên các mảnh còn lại. Có 260 mảnh gần như giữ nguyên hình, 1.443 mảnh chồng diện tích và 414 mảnh không phát hiện chồng diện tích. Riêng 225 mảnh trên chuỗi, chỉ 5 mảnh đổi hình và không phát hiện chồng, 40 giữ nguyên hình và 180 bị chồng. Vì vậy nếu cần đổi hướng một mảnh đang chặn, nên cho phép dịch cả hàng xóm. Phép thử tại chỗ dùng ngưỡng diện tích chồng 0,00001 mm² và sai khác hình 0,001 mm², không xét khe an toàn hay xác nhận lợi ích. Không suy ra hướng tối ưu toàn cục từ tần suất quay.

**Đối xứng và lặp mẫu.** Quay toàn sơ đồ giữ nguyên độ phủ. Lặp một mẫu lại phụ thuộc độ khớp giữa hai đầu mẫu và số lượng từng cỡ. [Vinh đã thử mẫu tuần hoàn](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/32f3e6c/docs/lab/periodic.md) trên bản engine khác. Ở 60 giây, chế độ tự do và bốn bộ, lặp thẳng tăng 0,05 điểm, lặp đảo tăng 0,14 điểm theo trung bình tám cặp từng cách, chưa tính đầy đủ hai đầu hữu hạn. Không dùng kết quả này để khẳng định cả đơn tốt hơn. Nếu thử lại, chỉ dùng mẫu như điểm khởi đầu rồi đo cả hai đầu, phần dư và tổng vải.

**Cận không dùng tọa độ đầu ra.** Với mỗi góc nền 0° hoặc 90°, chỉ cho quay thêm 180°. Cắt các đa giác bằng các đường thẳng song song, tính tổng chiều cao rập phải đi qua từng lát. Nếu hai đoạn cùng cao quá nửa khổ, chúng không thể nằm chung một lát. Mở rộng ý này bằng cách gán trọng số theo ngưỡng chiều cao, sao cho mọi tổ hợp vừa khổ có tổng trọng số tối đa là một. Tích phân trọng số cho cận dưới chiều dài, từ đó suy ra cận trên độ phủ. Đã kiểm lại các trọng số bằng quy hoạch động số nguyên và đối chiếu diện tích trên cả hai góc của 10 đơn. [Chứng cứ theo góc](certificates.csv).

Ở 90°, cận của 282626 là **75,22%**, 44720 là **78,24%**, PPJ là **85,27%**, 228 là **96,19%**. Sáu đơn còn lại và cả mười đơn ở 0° đều chỉ có cận 100%. Vì được chọn góc nền, cận chung vẫn là 100% cho từng đơn. Cận này chưa đủ để kết luận đơn nào đã tối ưu. Chỉ được bỏ một góc khi đã có nghiệm hợp lệ tốt hơn cận của góc đó, đúng quy tắc xoay và có biên cho sai số.

## 5. Từ log đến Rust Sparrow

Vinh dùng [Spyrrow 0.10.0 và Sparrow b8ef033](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/32f3e6c/engine/README.md). Bản biên dịch thêm hàm tạo nghiệm ban đầu và tối ưu CPU. Đọc đúng mã Rust tại commit này cho thấy ba điểm có thể can thiệp.

| Đoạn chạy | Điều đang xảy ra | Đề xuất và phản biện |
|---|---|---|
| [Đổi bố cục](https://github.com/JeroenGar/sparrow/blob/b8ef03312b7a195895f6c5332c6674dd78420ede/src/optimizer/explore.rs#L102-L172) | Khi cần đổi bố cục, engine chọn mảnh lớn theo diện tích bao lồi để hoán đổi. | Thử đưa một mảnh thuộc chuỗi vào cặp đổi. Chọn một mảnh chỉ vì nó lớn có thể bỏ qua mảnh nhỏ chặn giữa chuỗi. Đối chứng với cặp cùng diện tích. |
| [Nén](https://github.com/JeroenGar/sparrow/blob/b8ef03312b7a195895f6c5332c6674dd78420ede/src/optimizer/compress.rs#L64-L81) | Vị trí thu ngắn dải được lấy ngẫu nhiên, sau đó giải chồng lấn. | Thử xen kẽ vị trí gần đoạn có thể dịch ngang khổ với vị trí ngẫu nhiên. Nếu luôn nhắm một vị trí sẽ lặp lại ngõ cụt. Giữ số lượt và đo cả chi phí tìm chuỗi. |
| [Dời mảnh](https://github.com/JeroenGar/sparrow/blob/b8ef03312b7a195895f6c5332c6674dd78420ede/src/optimizer/worker.rs#L34-L65) và [tìm vị trí](https://github.com/JeroenGar/sparrow/blob/b8ef03312b7a195895f6c5332c6674dd78420ede/src/sample/search.rs#L20-L77) | Mỗi lượt xử lý các mảnh đang gây va chạm, thứ tự ngẫu nhiên. Tìm quanh vị trí cũ và trên cả dải. | Một mảnh kề bên có thể không va chạm nhưng cần nhường chỗ. Thử cho nó dịch cùng mảnh đang kẹt sau vài lần giải chồng không tiến triển. Nếu thêm chi phí mà chiều dài không giảm, quay lại bản thường. |

**Hai chỗ ở lớp điều phối nên xử lý trước khi thay Rust.** [Bộ đếm](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/32f3e6c/finals_core/optimizer.py#L244-L281) tăng trước khi chọn biến thể. Với hai biến thể, điều kiện nhỏ hơn 4 chỉ buộc luân phiên ba lượt đầu. Lượt thứ tư có thể chọn lại bên vừa thử. Thêm nữa, một lượt có thể chuyển sang nén tiếp, còn [điểm xếp hạng](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/32f3e6c/finals_core/optimizer.py#L310-L327) chỉ ghi khi khởi tạo mới. Nếu chủ đích là so hai lần mỗi bên, đếm kết quả khởi tạo mới thành công của từng bên và cả số lượt đang chạy. Ghi riêng kết quả bị loại khi kiểm tra. Chưa có log đủ để gán một ca thua cụ thể cho bộ đếm.

[Lớp chia lại số lớp](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/32f3e6c/finals_core/pipeline.py#L802-L854) có thể làm mất nghiệm vừa nén nếu phát sinh ngoại lệ bên trong lời gọi replan. Cần kiểm thử ngoại lệ riêng và bảo toàn phương án đã qua kiểm tra. Không có lỗi như vậy trong báo cáo 120 lượt của Seq 10.

## 6. Giữ thời gian ở đâu?

Trong 20 lượt tự do, giá trị tốt nhất ghi trong giai đoạn tìm kiếm vẫn giảm sau giây 120 ở **20/20** lượt, trung vị 3,126 m. Sau giây 150 còn **15/20** lượt cải thiện. Có 12 lượt cập nhật lần cuối sau giây 180. Từ lần ghi nhận cuối đến kết quả trả về giảm thêm khoảng 48,49 m cộng toàn bộ 20 lượt. Khoảng cuối bao gồm cả chọn kế hoạch và nén, không thể quy riêng cho một bước. Nhật ký làm tròn tới 0,001 m. [Chi tiết thời gian](timing.csv).

Không cắt đồng loạt ở 120 giây. [Bộ chọn hiện tại](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/32f3e6c/finals_core/optimizer.py#L384-L415) đã dùng số lớp, chiều dài và mức có thể rút, đồng thời ngừng mở tỷ lệ mới sau 65% thời gian tìm kiếm. Thử đổi **một lượt nén tiếp** thành một lần dựng lại khi chiều dài gần ngưỡng hòa của cả đơn và chuỗi cũ lặp lại. Lưu tỷ lệ, nhóm hướng, seed, thời gian, chiều dài trước và sau, số lớp và sơ đồ cuối. Mức tiết kiệm ước tính trên giây dùng để xếp thứ tự, còn quyết định nhận phải so toàn đơn đã kiểm tra.

### Kế hoạch để Vinh quyết định

1. **A, thay cách chia hướng.** Cùng hướng theo bộ, đo V3207-BLUE, 9968, 228 và PPJ. Giữ nguyên giới hạn gốc và số lượt. Chạy thử thay thứ tự tỷ lệ bốn bộ riêng để tránh trộn hai tác động.
2. **B, đổi cụm đang chặn.** Tự do 180°, so 9968, V3207-BLUE, 228 và 54304 với cách chọn cụm ngẫu nhiên tương đương. Giữ 282626 và Z80252 làm đối chứng. Nếu chuỗi được phá mà tổng vải không giảm, xem lại phần dư trước khi tăng thời gian nén.
3. **Chỉ kết hợp sau khi tách được tác dụng.** So trên cùng máy, 4 CPU, cùng góc và seed trong từng cặp, 240 giây tính cả chẩn đoán. Dùng seed mới chưa chọn theo kết quả. Ghi cả số mét giảm lớn nhất và tăng lớn nhất, số ca thắng/hòa/thua, tổng diện tích vải và thời gian. Xác nhận lại trên 10 đơn với góc tự chọn. Không dùng mã đơn để quyết định chiến lược trong thuật toán.
4. **Mốc 90%.** Trung bình đều độ phủ tự do seed 21–22 là 88,02%. Nếu lấy tổng diện tích rập chia tổng diện tích vải, ước từ số làm tròn trong JSON được 87,98%. Với cách gộp thứ hai cần bớt khoảng 2,24% lượng vải hiện tại. Báo song song cả hai, chỉ so với kết quả khác khi cùng đơn, chế độ, giới hạn và công thức.

### Tệp kiểm tra

- [60 lượt theo đơn](orders.csv), [323 sơ đồ](markers.csv), [tổng hợp 10 đơn tự do](summary.csv). Các cột kết thúc bằng `_m` dùng mét sau khi nhân số lớp, `_mm` dùng milimét, `_pct` dùng phần trăm.
- [Năm cặp có khe lớn nhất trên mỗi sơ đồ chính](pairs.csv), [từng bước của chuỗi](chains.csv), [chuỗi còn lại khi bỏ cặp hoặc bỏ chuỗi đầu](bypass.csv). Ô trống trong bảng sau cùng nghĩa là không tìm thấy đường nối trong các ràng buộc còn lại. Số thứ tự mảnh tính từ 1 theo thứ tự xuất trong sơ đồ. Tên ghép theo cỡ / mã bộ / mã mảnh.
- [Góc và phép quay tại chỗ](angles.csv) dùng `same` cho hình trùng, `hit` cho chồng diện tích và `clear` cho chưa phát hiện chồng. [Kết quả lần trước](../seq10/README.md) giải thích cách phối lại sơ đồ giữa các lượt và lý do chưa thể cộng lợi ích đó vào một lượt thi.
