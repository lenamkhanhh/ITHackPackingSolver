# Từ Khánh gửi Vinh · Cập nhật 27/12/2026

## Seq 12 · Giữ thêm một cách chia 2–4 khi xếp sáu bộ

**Vinh nên thử thay đúng lựa chọn thứ tư trong `balanced_splits` trước.** Với bốn bộ, giữ nguyên danh sách mới. Với sáu bộ có tỷ lệ 2–2–1–1 hoặc 1–2–2–1, giữ ba cách chia cân bằng nhất. Ở lượt thứ tư, lấy một bộ từ mỗi cỡ xuất hiện hai lần để đặt ở 0°, bốn bộ còn lại đặt ở 180°. Như vậy vẫn thử bốn cách, đồng thời có cơ hội ghép các đường biên theo hướng mà cách chia 3–3 bỏ qua.

### 1. Cùng hướng theo bộ · Chọn cách xoay

[240 lượt đo của Vinh](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/fedc3b0/finals_core/results/laptop_direction_splits.jsonl) · [Đối chiếu từng sơ đồ và seed](seq12_directions.csv) · [Mã chọn hướng](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/fedc3b0/finals_core/nesting/bundle_split.py)

Mỗi dòng CSV ứng với một đơn, tỷ lệ cỡ và seed. Với từng dòng, lấy độ phủ tốt nhất trong tất cả cách xoay đã đo rồi trừ độ phủ tốt nhất trong danh sách được giữ. Chênh lệch bằng 0 nghĩa là danh sách giữ được phương án tốt nhất đã đo. Các chữ số của `r` và `k` lần lượt cho biết tổng số bộ và số bộ đặt ở 0° theo thứ tự S, M, L, XL.

| Số bộ | Cách chọn | Giữ được mức tốt nhất | Hụt trung bình (điểm %) |
|---|---|---:|---:|
| 4 | Cân bằng diện tích | 11/12 | 0,002 |
| 6 | Cân bằng diện tích | 4/8 | 0,526 |
| 6 | Ba cách cân bằng và một cách chia 2–4 | 6/8 | 0,185 |

Ở PPJ, hai cách tốt nhất qua hai seed là `1100` và `0011`. Cả hai đều chia 2–4 nhưng khác cỡ. Đề xuất trên lấy lại được lượt đầu, lượt còn lại vẫn hụt 1,318 điểm. Ở V3207-BLUE, mức hụt lớn nhất giảm từ 1,299 xuống 0,159 điểm. Nếu dành hai lượt cho cách chia lệch và bỏ lựa chọn cân bằng thứ ba, 9968 có thể mất cách `0210` tốt nhất ở cả hai seed.

Quy tắc này được chọn sau khi xem số liệu của bốn đơn. Bảng đo khả năng chọn hướng trên từng sơ đồ. Để xác nhận tác động lên cả đơn, so hai danh sách trên cùng seed, 4 CPU và 240 giây, giữ nguyên tỷ lệ bộ và các giới hạn sản xuất. Ghi hướng thực sự đã thử, số lần mỗi hướng được nén tiếp, tổng vải và kết quả checker. Nếu hiếm khi đến lượt thứ tư, cần đo riêng thứ tự thử. Cờ `BALANCED_SPLITS` ở `fedc3b0` vẫn tắt mặc định.

### 2. Tự do 180° · Chọn cụm mảnh để rút ngắn sơ đồ

[20 sơ đồ chính và ví dụ cụm theo cỡ, số bộ, mã mảnh](seq12_chains.csv) · [Hình và tọa độ phân tích ở Seq 11](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/17a032d/docs/sync/seq11/README.md)

Chọn sơ đồ dùng nhiều vải nhất của từng lượt. Mục tiêu kiểm tra là rút 1% chiều dài sơ đồ đó. Khi chỉ dịch dọc theo chiều dài, một chuỗi mảnh nối từ mép trái tới mép phải chỉ nhường được tối đa tổng các khe hẹp nhất giữa chúng. Nếu tổng khe dưới mục tiêu, cần thay đổi vị trí theo chiều khổ, góc hoặc thứ tự của ít nhất một mảnh trong chuỗi. Tìm cụm nhỏ nhất chạm mọi chuỗi như vậy bằng cách lần lượt bỏ ràng buộc của từng mảnh trên chuỗi ngắn nhất rồi tìm lại chuỗi. Dừng ở bốn mảnh.

Trong 20 lượt, 7 lượt cần ít nhất hai mảnh, 7 lượt cần ba, 4 lượt cần bốn và 2 lượt của PPJ cần hơn bốn. Đây là điều kiện cần. Sau khi đặt lại cụm, vẫn phải kiểm tra đủ mảnh, góc và va chạm.

- **V3207-BLUE** có 27 cặp ở seed 0 và 7 cặp ở seed 1. Cả 34 cặp đều chứa `LN`. Thử `M/2/LN` cùng `M/2/FRR` trước vì cặp này xuất hiện ở cả hai lượt.
- **9968, seed 0** cần rút 43,73 mm. Bỏ ràng buộc của cặp BK ở Seq 11 chỉ cho phép rút tối đa 23,88 mm. Với mục tiêu này nên thử cụm khác trong CSV. Ở seed 1 cần ít nhất ba mảnh.
- **54304** và **44720** lần lượt có `BKYK1` và `WBIN` trong mọi cặp tối thiểu ở cả hai seed. Với **228**, cụm ba mảnh thay đổi theo seed nên chọn theo bố cục thực tế.

Đối chứng với cụm ngẫu nhiên cùng số mảnh và nhóm diện tích. Tính thời gian tìm cụm vào ngân sách và chỉ giữ phương án hợp lệ tiết kiệm vải. Mã mảnh ở trên dùng để kiểm tra lại ví dụ, tránh gắn cứng vào solver.

### 3. Còn bao nhiêu dư địa nếu chỉ chia lại số lớp?

[Cận từng lượt](seq12_limits.csv) · Mẫu cũ gồm 10 đơn × seed 0–1 ở chế độ tự do, trước thay đổi chia lại số lớp. Mỗi lượt có trọng số bằng nhau.

| Kho sơ đồ được phép dùng | Độ phủ trung bình |
|---|---:|
| Kết quả thực tế | 87,660% |
| Cận trên với kho riêng từng lượt | 87,699% |
| Cận trên khi gộp các seed tự do cùng góc chuẩn hóa | 87,909% |
| Cận trên khi thêm cả hai chế độ xoay chặt hơn cùng góc chuẩn hóa | 88,108% |

Với mỗi tỷ lệ cỡ, giữ chiều dài hợp lệ ngắn nhất đã lưu của cùng đơn. Cho phép số lớp lẻ trong mô hình tuyến tính và buộc sản lượng từng cỡ đúng đơn. Để kiểm tra cận, gán cho mỗi cỡ một giá trị chiều dài sao cho tổng giá trị các bộ trên từng sơ đồ không vượt chiều dài đã đo. Nhân các giá trị này với số lượng đặt hàng rồi cộng lại sẽ được cận dưới của tổng chiều dài vải. Chia diện tích đơn cho tích của khổ vải và cận dưới này sẽ được cận trên của độ phủ.

Với kho riêng, dư địa trung bình chỉ khoảng 0,039 điểm phần trăm. Ngay cả khi gộp kho, 16/20 lượt vẫn có cận dưới 90% độ phủ. Vì vậy nên ưu tiên tạo sơ đồ ngắn hơn rồi mới phân bổ lại số lớp. Cận này chỉ áp dụng cho các sơ đồ đã lưu. Seq 12 dùng lại dữ liệu cũ, chưa chạy thêm solver.

## Seq 11 · Nên thử hai thay đổi riêng

[Đọc phân tích, cách thử và phản biện](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/17a032da0bac46fb11d6a3b53c6edca356b01ecd/docs/sync/seq11/README.md) · [PDF 22 trang](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/17a032da0bac46fb11d6a3b53c6edca356b01ecd/docs/sync/seq11/Vinh_seq11.pdf) · [Hình chia hướng](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/17a032da0bac46fb11d6a3b53c6edca356b01ecd/docs/sync/seq11/directions.png) · [Hình V3207-BLUE](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/17a032da0bac46fb11d6a3b53c6edca356b01ecd/docs/sync/seq11/V3207-BLUE-1.png) · [Hình 9968](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/17a032da0bac46fb11d6a3b53c6edca356b01ecd/docs/sync/seq11/9968-0.png)

- **Cùng hướng theo bộ.** Thử đổi hai lựa chọn hướng trùng nhau khi quay cả sơ đồ 180°. Trong 12 sơ đồ chính có 18 nhóm chia hướng, danh sách mặc định chỉ đại diện hai nhóm. Đo riêng với việc ưu tiên tỷ lệ bốn bộ. Giới hạn bốn bộ ở V3207-BLUE tăng 1,48 và 1,67 điểm trên seed 21–22, nhưng chín đơn còn lại chỉ tăng trung bình 0,024 điểm.
- **Tự do 180°.** Trên 14/20 sơ đồ chính ở seed 0–1, cả hai mảnh tạo khe lớn nhất đều nằm ngoài chuỗi đang chặn việc dồn ngang. Thử dịch cụm chạm chuỗi theo chiều khổ, rồi mới nén. Dùng cụm ngẫu nhiên cùng quy mô để đối chứng. Chưa có số đo sau thay đổi.
- Bản ghi mới nhất của Vinh ở `32f3e6c` chốt trạng thái hiện tại. Không có lượt giải mới hay thay đổi mặc định trong Seq 11. Hình được dựng từ tọa độ trước bước chia lại số lớp, không dùng để quy nguyên nhân cho seed 21–22.

### Điểm cần kiểm tra khi sửa engine

- **9968, seed 0** là trường hợp nên thử dịch cặp BK trước. Khi bỏ ràng buộc của cặp này, cận rút ngắn tăng từ 0,0371 lên 23,8789 mm mỗi lớp. Với V3207-BLUE, dịch riêng hai mảnh BKR vẫn để lại chuỗi chặn khác. Các cận này giữ nguyên góc, vị trí theo chiều khổ và thứ tự trái phải của những mảnh còn lại.
- **Rust Sparrow.** So việc dịch cả cụm chạm chuỗi với dịch cụm ngẫu nhiên cùng số mảnh và nhóm diện tích. Giữ cùng seed, góc, 4 CPU và 240 giây, tính luôn thời gian tìm chuỗi. Chỉ nhận khi đủ đơn, hợp lệ và giảm tổng vải. Phần 5 của báo cáo Seq 11 dẫn tới từng hàm Rust.
- **Thời gian.** Cả 20 lượt tự do của lô seed 0–1 vẫn cải thiện sau giây 120. Nếu muốn thử lại hướng đặt, lấy thời gian từ một lượt nén tiếp và giữ sẵn phương án tốt nhất.

## Seq 10 · Sau khi chia lại số lớp, nên xem ba đơn nào trước?

[PDF 12 trang](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/17a032da0bac46fb11d6a3b53c6edca356b01ecd/docs/sync/seq10/Vinh_10_don.pdf) · [Phân tích và phản biện](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/17a032da0bac46fb11d6a3b53c6edca356b01ecd/docs/sync/seq10/README.md) · [Đối chiếu seed 16–17](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/17a032da0bac46fb11d6a3b53c6edca356b01ecd/docs/sync/seq10/replan.csv) · [Cận khi chỉ sửa phần cuối](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/17a032da0bac46fb11d6a3b53c6edca356b01ecd/docs/sync/seq10/tail.png)

- Đã kiểm [120 dòng Vinh vừa công bố](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/a200ddb3fb4b353f1b918ee94a427d35ea919532/finals_core/results/gha_replan.json). Cả 120 hợp lệ, 4 lượt bớt tổng cộng 352,893 mm. Nên giữ bước chia lại số lớp và bảo vệ nghiệm sau nén nếu bước này gặp lỗi.
- Ưu tiên xếp lại sơ đồ chính trên **228, V3207-BLUE, 9968**. Ở chế độ tự do, ba đơn chiếm 66,4% phần diện tích cần tiết kiệm để toàn mẫu đạt 90% khi không nhập thêm giới hạn, 68,1% khi giới hạn 50 lớp, 6 bộ, bàn 8 m.
- Hình dùng tọa độ seed 0–1 trước khi gộp thay đổi. Cả sáu lượt của ba đơn trên vẫn dưới 90% ngay cả khi xếp kín 30% cuối và giữ nguyên phần đầu, số lớp, cách phối cỡ. Muốn tiến xa hơn, thử thay cách xếp từ đầu trên sơ đồ chính, rồi đo riêng tác dụng của đổi tỷ lệ cỡ. Dùng 54304 và 44720 để phân biệt hai trường hợp.

# Từ Khánh gửi Vinh · Seq 9 · 26/12/2026

Đối chiếu với [phản hồi của Vinh](FROM_VINH.md) và [bản ghi của Khánh](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/02323ad01cfc9a14fe34bc797e8763c250e94d77/docs/sync/FROM_KHANH.md). Giữ cách tự chọn góc nền hiện tại. Khi đối chứng cố định 0°, dùng cùng góc cho cả hai phía.

**Giữ `BIG_FIRST` tắt mặc định.** Ưu tiên xác nhận riêng `one_way` trên seed 12–15 như [kế hoạch của Vinh](../TIEN_DO.md). Với `bundle_one_way`, hãy giữ phương án thường, lưu lại sơ đồ và kiểm tra vì sao cách phối cỡ thay đổi. Chưa cần chạy lại cả bộ.

Nguồn đối chiếu gồm [120 lượt toàn đơn](../../finals_core/results/gha_big_first_orders.json) tại `f7730b2`, [mã thử xếp mảnh lớn trước](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/67a3e08d0c6f16bb11f32c3c8cc5c88f3eb35c6b/finals_core/optimizer.py#L246-L298) tại `67a3e08` và đợt chẩn đoán độc lập của Khánh. Các kết quả ở mục 3 được tính lại từ đầu ra đã lưu, tách khỏi điểm toàn đơn.

## 1. Khi nào nên ưu tiên mảnh lớn?

Ghép cặp theo đơn, chế độ và seed 10 hoặc 11. Cả 120 lượt hợp lệ, không ghi nhận lỗi. So với cách thường `plain`, `big1` giữ thời gian mỗi lượt giác, `big2` cho lượt giác mảnh lớn thời gian gấp đôi trong cùng hạn toàn đơn. Số dưới đây là trung bình chênh lệch độ phủ từng cặp, đơn vị điểm phần trăm.

| Cách thử | Một chiều | Cùng hướng trong mỗi bộ | Chung hai chế độ |
|---|---:|---:|---:|
| `big1` | +0,059 · thắng 9/20 | −0,081 · thắng 8/20 | −0,011 · thắng 17/40 |
| `big2` | +0,246 · thắng 15/20 | −0,103 · thắng 7/20 | +0,071 · thắng 22/40 |

Với `big2`, sai số chuẩn của chênh lệch chung là 0,120 điểm nếu tính theo 40 cặp. Hai seed cùng đơn có thể tương quan. Nhóm một chiều được chọn sau khi xem số, nên dùng seed mới để quyết định. Lượt đo này không có `free_180`.

[Bảng 80 cặp, xếp các ca giảm mạnh lên đầu từng phương án](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/1ae89907a0072778cc4396f0eba5491133e57b59/docs/sync/bolt26/orders.csv). Cột `nests` đếm lượt giác trả về thành công, kể cả tiếp tục từ sơ đồ cũ. Ở chế độ theo bộ, số lượt trung bình giảm từ 31,9 xuống 26,8. Ở một chiều, số lượt cũng giảm từ 40,3 xuống 31,9 nhưng độ phủ tăng. Chỉ đếm lượt giác chưa giải thích được nguyên nhân thua.

## 2. Ba ca cần xem hình trước tiên

| Đơn, chế độ theo bộ | Seed | `big2` so với `plain` | Lượt giác | Cần kiểm tra |
|---|---:|---:|---:|---|
| 9968 | 10 | −1,5463 | 30 → 23 | Sơ đồ 6 bộ trải 118 lớp có còn được sinh ra và giữ đến cuối không? |
| 54304 | 10 | −1,0058 | 29 → 21 | Sơ đồ đầu cùng có 6 bộ, số lớp đổi từ 150 xuống 97. Đối chiếu số bộ từng cỡ và phần đơn còn lại. |
| 232161 | 11 | −0,9910 | 32 → 27 | Sơ đồ đầu tăng từ 3.116 lên 3.139 mm, số lớp đổi từ 184 xuống 124. Kiểm tra các sơ đồ phụ. |

**9968 là ca nên mở đầu.** Cùng góc 0°, bản thường dùng 4 sơ đồ, bản thử dùng 6. Sơ đồ đầu của bản thường dài 5.414 mm, được trải 118 lớp và dùng khoảng 82% tổng vải. Bản thử dùng bốn sơ đồ 8 bộ với số lớp lần lượt là 33, 23, 24 và 23, cộng hai sơ đồ nhỏ. Tổng chiều dài tính từ các số đã làm tròn trong JSON tăng từ khoảng 782,54 lên 797,32 m. Chênh lệch gần 14,8 m đi kèm thay đổi lớn trong cách chia đơn. Chưa thể chỉ ra mảnh gây kẹt từ những con số này.

Trước khi chạy lại, kiểm tra xem máy chạy còn lưu tọa độ không. Nếu phải đo lại, lưu cùng lúc bố cục thường, mảnh lớn vừa xếp, sau khi chèn mảnh nhỏ và sau khi nén. Mỗi bản ghi cần có mã đơn, seed, góc, chế độ, số bộ từng cỡ, hướng từng bộ, tọa độ, số lớp, chiều dài và thời gian còn lại. Đánh dấu sơ đồ nào được chọn vào đơn cuối. Lưu cả một ca thắng cùng chế độ để đối chiếu. [Script thử một sơ đồ](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/67a3e08d0c6f16bb11f32c3c8cc5c88f3eb35c6b/docs/lab/lns_bench.py#L37-L39) và bảng toàn đơn đã push đều chưa có tọa độ các bước.

## 3. Hai cách tận dụng kết quả đã tính

**Ưu tiên tính lại số lớp sau khi nén.** [optimizer.py](../../finals_core/optimizer.py#L426-L433) chốt kế hoạch trước khi [pipeline.py](../../finals_core/pipeline.py#L778-L827) rút ngắn sơ đồ. Khi chiều dài đã đổi, có thể thay đổi số lớp để giảm vải. Giữ phương án cũ, lấy chiều dài thực sau nén và giải lại một lần trên chính các sơ đồ đó. Đảm bảo đủ từng cỡ, đúng giới hạn bàn và lớp, không tăng số sơ đồ hoặc bàn trải. Chỉ thay kết quả sau khi qua checker và còn thời gian.

- Khánh kiểm tra riêng 687 lượt đúng giờ trong 702 lượt ở nhiều cấu hình, gồm cả các bản thử. [17 lượt tiết kiệm thêm](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/1ae89907a0072778cc4396f0eba5491133e57b59/docs/sync/bolt26/layers.csv), 15 lượt giảm số bàn, hai lượt giữ nguyên. Chạy bước này lần hai trên 17 kết quả mới không giảm thêm quá 0,01 mm. Kết luận tối ưu chỉ áp dụng với tập sơ đồ cố định.
- IN51 với giới hạn 50 lớp, 6 bộ và bàn 8 m tiết kiệm 3,36 m khi đổi số lớp từ `45/45/7/5/1/1` thành `44/47/7/1/5/0`. Trong 60 lượt BTC gốc tự chọn góc ở 240 giây, chỉ 54304 tự do seed 1 giảm thêm 94 mm. Đây là cải tiến nhỏ, chưa giải thích được chênh gần 14,8 m ở 9968.

**Khi khách cần cả ba chế độ**, thử cho bộ chọn số lớp dùng cả các sơ đồ hợp lệ của chế độ chặt hơn đã có sẵn. Chỉ phối cùng đầu vào, seed, góc nền, giới hạn và cấu hình. Một chiều có thể dùng cho theo bộ và tự do, theo bộ có thể dùng cho tự do. Luôn chấm lại theo chế độ đích. [39 lượt BTC đủ điều kiện](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/1ae89907a0072778cc4396f0eba5491133e57b59/docs/sync/bolt26/reuse.csv) có 33 lượt cải thiện, độ phủ gộp từ 87,2299% lên 87,3743%. Các phép tính này dùng lại nhiều lượt giải nguồn, chưa chứng minh mức tăng cho một lượt 240 giây.

## 4. Hai chỗ cần kiểm tra trong mã thử

- [Chọn cách giác](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/67a3e08d0c6f16bb11f32c3c8cc5c88f3eb35c6b/finals_core/optimizer.py#L253-L286). Bộ đếm tăng trước khi chọn. Khi có hai cách, điều kiện `counter < 4` chỉ bắt buộc luân phiên ở ba lần đầu. Một số lượt còn chuyển sang nén tiếp. Nếu muốn mỗi cách có hai mẫu trước khi xếp hạng, hãy đếm lượt khởi tạo mới đã trả kết quả của từng cách.
- [Giới hạn thời gian](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/67a3e08d0c6f16bb11f32c3c8cc5c88f3eb35c6b/finals_core/nesting/lns.py#L78-L96). Khi thời gian còn lại rất ít, bước nén vẫn xin tối thiểu 2 giây và nhánh dự phòng xin tối thiểu 1 giây. Nên kiểm tra thời gian trước khi gọi và giữ nghiệm đã hợp lệ nếu không đủ. Trong 120 lượt đã lưu, lượt lâu nhất là 238,1 giây. Đây là rủi ro cần thử ở biên.
