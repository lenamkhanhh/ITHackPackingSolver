# Chỗ nào còn tiết kiệm được vải trên 10 đơn của Vinh?

[Xem PDF 12 trang, gồm kết quả mới và hình đối chiếu 10 đơn](Vinh_10_don.pdf)

**Ưu tiên xếp lại sơ đồ chính ở 228, V3207-BLUE và 9968.** Dùng 54304 để xem khi nào cần xếp lại cùng tỷ lệ cỡ, 44720 để thử phối cỡ khác và Z80252 để phát hiện trường hợp sửa xong lại tốn vải hơn.

## Kết quả mới trên nhánh của Vinh

Vinh đã [gộp bước chia lại số lớp](https://github.com/lenamkhanhh/ITHackPackingSolver/commit/8091595) và [công bố 120 lượt](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/a200ddb3fb4b353f1b918ee94a427d35ea919532/finals_core/results/gha_replan.json). Đủ 10 đơn × 3 chế độ × 2 seed × 2 cấu hình. Cả 120 lượt hợp lệ, trường `errors` đều bằng 0, lâu nhất 236,7 giây. Bốn lượt bớt tổng cộng **352,893 mm** so với ngay sau nén trong cùng lượt. Không có lượt giảm vải nào trên ba đơn yếu nhất.

| Cấu hình | Độ phủ gộp cả 3 chế độ | Riêng tự do 180° | Số lượt bớt vải | Tổng bớt |
|---|---:|---:|---:|---:|
| Không nhập thêm giới hạn | 86,501% | 87,892% | 1/60 | 23,590 mm |
| 50 lớp, 6 bộ, bàn 8 m | 86,618% | 88,019% | 3/60 | 329,303 mm |

Phần không giới hạn chỉ có PPJ seed 16 ở chế độ tự do. Khi có giới hạn, 54304 tự do bớt 33,592 mm, 232161 cùng hướng theo bộ bớt 259,006 mm và 282626 một chiều bớt 36,705 mm, cả ba ở seed 17. Dữ liệu ghi mức giảm trong cùng lượt. Muốn biết có đáng dành thêm thời gian cho bước này thì cần đo cả chi phí của nó.

**Vì sao ưu tiên ba đơn, nhưng vẫn cần cải thiện cả nhóm kế tiếp?** Trong [20 lượt tự do không giới hạn](replan.csv) ở seed 16–17, diện tích cần bớt để cả mẫu đạt 90% là 480,55 m². Riêng V3207-BLUE (85,10%), 228 (85,16%) và 9968 (86,15%) chiếm 318,95 m², tức 66,4% phần thiếu sau khi bù những đơn vượt mốc. Khi có giới hạn, tỷ trọng là 68,1%. Nếu ba đơn cùng đạt 90% và bảy đơn kia đứng yên, toàn mẫu không giới hạn chỉ lên **89,28%**. Muốn cả mẫu đạt 90% mà chỉ cải thiện ba đơn, nhóm này phải đạt 92,48% gộp. Vì vậy nên kiểm tra tiếp 232161, PPJ và 54304.

## Nguồn tọa độ dùng cho các hình bên dưới

Lô mới có số tổng, không có tọa độ từng mảnh trong JSON đã push. Các hình và phân tích hình học sau đây dùng lô trước khi gộp, seed 0–1. Ba đơn trên cũng đứng cuối ở lô đó và chiếm 63,4% phần diện tích cần bớt. Phối lại các sơ đồ đã lưu chỉ thu hồi 1,13% phần thiếu của riêng ba đơn.

Đọc từ [mã Vinh tại 166195d](https://github.com/lenamkhanhh/ITHackPackingSolver/tree/166195d/finals_core). Đã đối chiếu đủ 21 tệp lõi với lô `cloth26a1` ở `d1d6804`. Các kết quả dưới đây có trước [thử nghiệm chia lại số lớp sau nén](https://github.com/lenamkhanhh/ITHackPackingSolver/commit/d3ac42d1310f81dee1f69d7b7eb75f87613213c3). Toàn bộ phép tính dùng đầu ra đã lưu.

## 1. Nếu chỉ sửa phần cuối thì được bao nhiêu?

![Diện tích trống quy đổi ra mét trên sáu lượt yếu nhất](tail.png)

Ở 228, seed 0, đơn dùng 706,44 m. Muốn đạt 90% phải bớt 40,18 m. Cộng tất cả khe trống trong 30% cuối của từng sơ đồ, nhân với số lớp rồi chia cho khổ vải chỉ được 30,76 m. Ngay cả khi tận dụng được từng khe nhỏ, vẫn thiếu 9,41 m. Do đó cần cho phép chuyển mảnh qua ranh giới 70%, thay số lớp hoặc đổi cách phối cỡ.

Có hai cách kiểm tra nhanh trước khi quyết định sửa đâu. Gọi **I** là tổng diện tích rập cần cắt chia cho khổ vải, **F** là chiều dài vải cả đơn. Để phủ 90%, cần bớt ít nhất **F − I/0,9** mét. Số âm nghĩa là đã vượt mốc.

- **Khóa phần đầu.** Giữ nguyên 70% đầu theo tọa độ x của từng sơ đồ, kể cả phần mảnh cắt qua ranh giới. Giữ nguyên tỷ lệ cỡ và số lớp. Gọi **E** là tổng vải trống trong phần cuối, quy ra mét. Khi đó độ phủ cao nhất có thể đạt là **không quá I/(F − E)**. Với phần cuối dài 10%, 20%, 30%, lần lượt 13, 9, 6 trên 20 lượt vẫn dưới 90% ngay cả ở cận này.
- **Khóa sơ đồ chính.** Xếp các sơ đồ theo chiều dài nhân tổng số lớp. Nếu giữ cả bố cục lẫn số lớp của sơ đồ đầu, gọi **D** là lượng vải trống của riêng nó, quy ra mét. Ngay cả khi phần còn lại xếp kín, độ phủ không vượt **I/(I + D)**. Khóa một sơ đồ thì 5/20 lượt không thể chạm 90%. Khóa hai sơ đồ thì con số này là 11/20.

Hai phép tính trên độc lập. Các cận chỉ đúng khi giữ những điều kiện đã nêu. Chúng không xác định trần hình học của đơn nếu cho phép xếp lại toàn bộ. Một đơn dưới 90% vẫn có thể được bù bằng đơn khác khi tính độ phủ gộp.

## 2. Xem từng đơn

Bấm mã đơn để xem hình rập. Mỗi hình vẽ hai sơ đồ dùng nhiều vải nhất mỗi bên, cùng tỷ lệ trên từng hàng. Vạch nâu đánh dấu đoạn có tỷ lệ trống cao nhất trong mười đoạn dài bằng nhau. Nhiều khe nhỏ cộng lại có thể tạo ra diện tích lớn mà vẫn không đặt vừa một mảnh.

Cột độ phủ lấy trung bình hai lượt tự do 180° của cùng đơn. Hai cột kế tiếp là số mét bớt được khi phối lại những sơ đồ đã có từ ba chế độ cùng seed, cùng góc nền. Chọn lượt bớt được nhiều hơn để minh họa. Dấu — ở 9968 nghĩa là thiếu lượt cùng góc. Hình của đơn này so hai lượt tự do, không tính chênh lệch vào phần tiết kiệm.

| Đơn và hình | Phủ gốc | Seed 0 (m) | Seed 1 (m) | Điều cần xem |
|---|---:|---:|---:|---|
| [228](228.png) | 84,81% | 1,061 | 0,314 | Seed 0 dùng lại sơ đồ sáu bộ, tăng 103 lên 110 lớp. Riêng giữ nguyên 103 lớp đó đã giới hạn cả đơn ở 88,62%. |
| [V3207-BLUE](V3207-BLUE.png) | 85,01% | 0,433 | 0,788 | Giữ sơ đồ chính thì hai lượt chỉ có thể đạt tối đa 88,49% và 88,65%. Seed 1 có nhiều khoảng hở ở đoạn thứ hai. |
| [9968](9968.png) | 85,53% | — | 0,000 | Khổ 1.390 mm. Seed 1 dùng 183 lớp trên sơ đồ chính. Giữ nguyên nó thì cả đơn tối đa 87,43%. Hai lượt khác nhau cả seed và góc, chưa thể kết luận góc nào tốt hơn. |
| [232161](232161.png) | 87,14% | 0,506 | 0,252 | Seed 0 dồn 84,4% vải vào một sơ đồ. Seed 1 chỉ dồn 31,6% mà kết quả vẫn gần nhau. Đừng chọn phương án chỉ vì nó tập trung vải hơn. |
| [PPJ-QJM-002-100CT](PPJ-QJM-002-100CT.png) | 87,56% | 2,125 | 0,000 | Độ phủ sơ đồ chính giảm từ 88,75% xuống 87,87%, nhưng tổng vải cả đơn lại giảm ở seed 0. |
| [54304](54304.png) | 88,16% | 3,055 | 0,195 | Đã thử đúng tỷ lệ sáu bộ. Khi bố cục đủ ngắn, tỷ lệ này thay một phần lớn kế hoạch cũ. |
| [44720](44720.png) | 88,72% | 6,321 | 0,000 | Cần cả sơ đồ S + M ngắn hơn và sơ đồ 8L. Không thấy lợi ở seed 1. |
| [IN51](IN51.png) | 89,23% | 0,391 | 1,960 | Sơ đồ 6L + 1XL chỉ xuất hiện trong nguồn bổ sung ở cả hai seed. Thử xem nó có giúp cắt đủ phần dư khi giữ thời gian cố định. |
| [282626](282626.png) | 89,98% | 4,424 | 0,636 | Seed 0 chuyển sang 105 lớp đủ bốn cỡ, phối thêm sơ đồ 3S và 3L. Đã vượt 90% vẫn còn phương án tốt hơn. |
| [Z80252](Z80252.png) | 90,45% | 1,177 | 2,126 | Cả hai lượt gốc đã vượt mốc. Seed 1 chỉ thay bố cục cùng tỷ lệ cũng bớt được 1,877 m theo phép tính chiều dài. |

## 3. Tách tác dụng của bố cục và cách chia đơn

Có 60 lượt gốc, gồm 10 đơn × 3 chế độ × 2 seed, profile `max`, 4 CPU, 240 giây mỗi lượt, tự chọn góc nền, không nhập giới hạn bổ sung. Lấy 20 lượt `free_180` làm gốc. Trong 19 lượt có đủ nguồn cùng góc, cùng đầu vào và seed, dùng lại các sơ đồ từ `one_way` và `bundle_one_way` được phép dưới luật tự do. Lượt 9968 seed 0 khác góc nên giữ nguyên khi gộp 20 lượt.

| Câu hỏi trên 19 lượt so được | Kết quả |
|---|---:|
| Nếu giữ đúng tỷ lệ và số lớp của từng sơ đồ gốc, chỉ lấy bố cục ngắn nhất cùng tỷ lệ từ ba đầu ra? | 9 lượt bớt vải, tổng 3,980 m |
| Nếu còn được chọn lại sơ đồ và số lớp, vẫn giao đủ từng cỡ? | 16 lượt bớt vải, tổng 25,765 m so với tự do |
| Nếu đã chọn đơn tốt nhất trong ba chế độ trước khi phối lại? | Vẫn bớt thêm 22,344 m so với đơn tốt nhất |

Dòng đầu là phép thay chiều dài giả định trên các bố cục cùng tỷ lệ. Hai dòng sau dùng kết quả phối lại đã lưu và qua cả hai bộ kiểm tra. Cả ba dòng dùng mốc so khác nhau, không cộng lại. Phần chênh 21,785 m giữa hai dòng đầu cho thấy giá trị của việc **cho phép đổi kế hoạch khi xuất hiện bố cục mới**. Chưa thể gán toàn bộ mức này cho việc chia lại số lớp của một lượt.

Trong 16 lượt tốt lên, đối chiếu từng sơ đồ lấy từ chế độ khác với kho `engine.layouts` trước nén cuối của lượt tự do. Có 9 lượt vừa dùng tỷ lệ chưa thấy trong kho vừa dùng bố cục ngắn hơn với tỷ lệ đã có, 3 lượt chỉ có dấu hiệu thứ nhất, 4 lượt chỉ có dấu hiệu thứ hai. Thiếu trong kho có nghĩa là thiếu trong bản ghi được giữ lại. Một tỷ lệ có thể đã được thử nhưng không trả về bố cục dùng được.

Tính theo tổng diện tích rập chia tổng diện tích vải, 20 lượt đi từ **87,618% lên 87,783%** khi tận dụng các kết quả sẵn có. Mốc 90% cần bớt 544,77 m², còn phép phối này bớt 38,65 m². Riêng ba đơn yếu nhất cần bớt 345,12 m² và mới bớt 3,90 m². Khổ của 9968 khác các đơn còn lại nên phải cộng diện tích. Đây là phép chẩn đoán từ nhiều lượt đã chạy, không phải mức tăng của một lượt 240 giây hay bằng chứng đã chạm trần.

## 4. Hai ca để phản biện hướng thử tiếp

**54304, seed 0. Nếu Vinh đã thử đúng tỷ lệ thì có cần sinh thêm?** Tỷ lệ 2S + 2M + 1L + 1XL đã có trong kho, dài 4.106,894 mm. Phương án phối lại dùng bố cục 4.021,070 mm trên 143 lớp và bớt 3,055 m so với cả đơn gốc. Giữ bốn sơ đồ còn lại của phương án mới, sơ đồ này phải ngắn hơn **4.042,437 mm** mới thắng. Vì thế, chỉ cần xem tỷ lệ có xuất hiện trong danh sách là chưa đủ. Cần biết lần xếp đầu còn cách ngưỡng bao xa.

**44720, seed 0. Nếu xếp lại S + M tốt là đủ thì sao?** Kho tự do đã có S + M dài 2.514,464 mm. Bố cục từ lượt một chiều chỉ dài 2.386,287 mm. Trong phương án mới, nó được trải 150 lớp cùng với 8L × 15 lớp, 8XL × 10 lớp và (2S + 2M + 1L + 1XL) × 5 lớp. Ngưỡng hòa cho S + M là **2.428,430 mm** nếu ba phần kia đã có. Kho gốc thiếu 8L. Chỉ tính 128,177 mm nhân 150 rồi báo tiết kiệm 19,23 m sẽ sai, vì phương án gốc không dùng S + M trên 150 lớp. Thực tế cả đơn giảm từ **679,663 xuống 673,342 m**.

Công thức kiểm tra từng sơ đồ trong cách chia đơn thay thế là **chiều dài hòa = chiều dài mới + 1.000 × số mét bớt được của cả đơn / số lớp**. Chỉ thay một chiều dài tại một thời điểm. Đây là cách đọc lại kết quả. Khi chạy thật, chỉ dùng kế hoạch đã dựng được trong chính lượt hiện tại, tuyệt đối không nạp tỷ lệ, tọa độ hay ngưỡng của ca mẫu.

## 5. Vinh nên kiểm tra gì trước?

| Hướng | Lý do thử | Phản biện và cách bác bỏ |
|---|---|---|
| Bảo toàn nghiệm sau nén | Ở [d3ac42d, dòng 805–808](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/d3ac42d1310f81dee1f69d7b7eb75f87613213c3/finals_core/pipeline.py#L805-L808), nếu chia lại lớp trả về `None` thì giữ được nghiệm vừa nén. Nếu ném ngoại lệ, [khối bắt lỗi bên ngoài](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/d3ac42d1310f81dee1f69d7b7eb75f87613213c3/finals_core/pipeline.py#L847-L854) có thể bỏ cả nghiệm này. | Chưa ghi nhận lỗi thực tế. Thử buộc riêng bước chia lớp phát sinh ngoại lệ và xác nhận chương trình trả về đúng nghiệm đã nén, vẫn hợp lệ. |
| Xếp lại cả sơ đồ chính hoặc thay cách phối của hai sơ đồ lớn | Cả 6 lượt khó đều không thể đạt 90% khi khóa 70% đầu. Cũng không thể đạt nếu khóa hai sơ đồ chính. | [Bộ nén hiện tại](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/166195d/finals_core/pipeline.py#L779-L806) đã ưu tiên sơ đồ dùng nhiều vải. Thử **đổi điểm xuất phát** cho một lần xếp chính thay vì chỉ tăng thời gian nén tiếp. Giữ nguyên các sơ đồ khác, đo số mm giảm rồi nhân số lớp. Nếu chưa thắng, kiểm tra thay cặp tỷ lệ trước khi tăng thời gian. |
| Thử lại tỷ lệ gần ngưỡng hòa | [Bộ chọn hiện tại](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/166195d/finals_core/optimizer.py#L338-L415) đã ước lượng mức tiết kiệm của kế hoạch, nhưng độ biến động dùng chung có thể che tỷ lệ ít lần thử. | Tỷ lệ có thể thật sự kém. Chỉ lấy một lượt thử từ ngân sách hiện có khi mức cần rút ngắn phù hợp với biến động quan sát trong lượt đó. So trực tiếp với bộ chọn cũ trên 54304. |
| Thử cặp phối cỡ chính và phần dư | 44720 cần cả S + M lẫn 8L, còn 228 cho thấy chỉ đổi phần phụ thường bớt rất ít. | Liệt kê mọi tổ hợp sẽ giảm số lần xếp sâu. Chỉ thử phương án bù đủ phần còn thiếu của một kế hoạch cạnh tranh. Bỏ nếu tổng vải không giảm sau khi thay chiều dài ước lượng bằng số thực. |

**Thứ tự đo đề xuất.** Giữ bước chia lớp đã gộp, ưu tiên bảo vệ nghiệm hợp lệ. Lần đo kế tiếp ghi thêm số lần gọi, thời gian chia lớp, chiều dài cả đơn trước nén, sau nén, sau chia lớp và khi trả kết quả. Tệp hiện tại cho biết mức giảm, không cho biết thời gian riêng của bước này.

Sau đó thử riêng thay điểm xuất phát trên ba đơn yếu, thử lại tỷ lệ trên 54304 và thử phối phần dư trên 44720. Giữ 282626 và Z80252 làm đối chứng. So cặp trên cùng máy, cùng góc nền trong từng cặp, cùng 4 CPU, 240 giây, seed mới và hai bộ kiểm tra. Chỉ thay một quyết định mỗi lần. So tổng m², số đơn tăng và giảm, mức thua lớn nhất và thời gian. Nếu chỉ thắng khi cộng kết quả nhiều lượt, chưa có cơ sở bật mặc định.

## Dữ liệu để kiểm lại

- [60 lượt gốc](sources.csv) gồm mã lô, seed, góc, thời gian, kết quả kiểm tra và SHA-256 của từng tệp. [20 lượt tự do](orders.csv) gồm số mét cần bớt, cận khi khóa một hoặc hai sơ đồ và cận khi chỉ sửa 10%, 20%, 30% cuối. Các cột tỷ lệ dùng đơn vị %.
- [Từng sơ đồ trước và sau](markers.csv) ghi tỷ lệ cỡ, nguồn, số lớp, chiều dài và vải trống quy đổi ra mét. Dòng `pooled` giữ nguyên đầu ra gốc nếu không có phương án tốt hơn hoặc không có nguồn cùng góc. [Ngưỡng hòa](thresholds.csv) để trống chiều dài cũ nếu kho trước nén không có tỷ lệ đó.
- [Đoạn trống nhất trên từng hình](zones.csv) đánh số 1–10 từ trái sang phải. Tính diện tích giao của từng đa giác với dải đang xét trên tọa độ thật. Đo chiều dài theo đỉnh xa nhất, không dùng hộp bao từng mảnh để tính diện tích rập.
