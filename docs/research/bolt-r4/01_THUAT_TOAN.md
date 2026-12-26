# Từ đơn hàng đến sơ đồ cần xếp tiếp

[Trở về tổng quan](README.md) · [Cách đo](03_DOI_CHUNG.md) · [Tài liệu nền](02_PAPERS.md)

## 1. Tách đúng hai bài toán

Giả sử xưởng đặt 60 S, 30 M. Một sơ đồ có 2 S và 1 M, trải 30 lớp là đủ. Nếu sơ đồ dài 1.840 mm thì cả đơn dùng 55,2 m. Sơ đồ thứ hai ngắn hơn, chỉ dài 1.400 mm, nhưng có 1 S và 1 M. Trải 30 lớp xong vẫn còn thiếu 30 S. Muốn so công bằng phải tính cả số vải để cắt 30 S còn lại. Nếu mỗi lớp bổ sung 1 S thì sơ đồ S phải ngắn hơn 440 mm mới tiết kiệm. Đây là ví dụ số học để giải thích ngưỡng hòa vốn.

Gọi **D** là vector số lượng đặt theo thứ tự S, M, L, XL. Một **cột** trong bài toán lập kế hoạch gồm tỷ lệ **a**, hình xếp thật, chiều dài **L** và quy tắc xoay đã kiểm. Với cột j, **hⱼ** là tổng số lớp sử dụng cột ấy.

- Ràng buộc đúng đơn là **Σ hⱼ aⱼ = D** với hⱼ nguyên không âm. Mỗi sơ đồ đã phải đủ chi tiết theo `quantity` và đúng hướng.
- Mục tiêu của một đơn là **min Σ hⱼ Lⱼ**. Khi có nhiều khổ, lượng tiết kiệm để so cả tập là **Σ Wᵢ ΔFᵢ**. Tránh cộng mét vải khổ 1.390 và 1.500 rồi coi như diện tích bằng nhau.
- Nếu mỗi bàn tối đa P lớp, một cột h lớp cần ít nhất ⌈h/P⌉ bàn. Chia đều h cho số bàn này bằng thương và số dư. Không ép h ≤ P. Nếu P do người dùng đặt thì phải giữ nguyên.
- Cùng tỷ lệ, cùng ràng buộc, nếu chỉ xét hiệu suất thì bố cục ngắn hơn luôn thay thế được bố cục dài hơn. Giữ thêm các bố cục có cấu trúc khác để tiếp tục tìm kiếm, tránh tính chúng thành các kế hoạch khác nhau chỉ vì thay số thứ tự.

**Rút gọn cho đường tìm nghiệm tốt nhất.** Khi không tính phí mở sơ đồ, không có giới hạn tổng số sơ đồ và không ép số lớp tối thiểu ngoài 1, chỉ cần một biến nguyên mỗi cột, tối đa bốn hàng đẳng thức và cận trên Uⱼ = min theo các cỡ xuất hiện của ⌊Dₛ / aⱼₛ⌋. Nhánh có phí mở sơ đồ vẫn cần biến chỉ báo. Phí đó chỉ giúp sinh phương án thay thế. Khi so kết quả cuối, trở lại số mét thật. [Mô hình hiện có](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/dfee529c88a310d747807e82e027b55379110f13/finals_core/cop/milp_planner.py#L77-L131) đã dùng ràng buộc đúng đơn và có bước lọc theo chi phí giảm. Phần cần thử là tách đường giải gọn, giữ các cột đang thắng khi lọc, và giải lại toàn kho đã đo ở cuối.

Một khoảng dừng tương đối 10⁻⁴ tương ứng 75 mm trên đơn 750 m, lớn hơn ngưỡng hòa 10 mm của đề. Đây là mức chênh lý thuyết solver có thể cho phép, không phải số vải chắc chắn bị mất. Đợt giải cuối nên dùng chi phí thật, bỏ phạt phụ và giảm sai số dừng nếu còn thời gian. Luôn so trực tiếp với nghiệm đã giữ.

## 2. Chọn hướng xoay bằng đối xứng

Trong chế độ mỗi bộ một chiều, rₛ là số bộ cỡ s trên một lớp. Chỉ cần biết kₛ bộ giữ nguyên hướng, còn rₛ − kₛ bộ quay 180°. Các bộ cùng cỡ có thể đổi số thứ tự cho nhau khi không có khóa riêng.

**Chứng minh.** Lấy sơ đồ trong [0,L] × [0,W] và quay toàn bộ quanh tâm. Mỗi đỉnh (x,y) thành (L−x,W−y). Đây là phép quay 180° giữ đúng hình, thứ tự đỉnh, khoảng cách và khổ. Sau khi chuẩn hóa sát trái, chiều dài tối ưu của hai lớp hướng k và r−k bằng nhau. Phép quay ngược chính là phép quay này. Khi xếp còn lề thừa, trước hết chuẩn hóa sát trái.

Vì thế có thể đại diện mỗi cặp bằng `min(k, r-k)` theo thứ tự từ điển. Có ∏(rₛ+1) tổ hợp đếm ban đầu. Cộng 1 nếu mọi rₛ chẵn rồi chia 2 là số lớp đối xứng. Với r=(2,2,1,1), số lớp là 18. Bốn cấu hình floor, hai kiểu xen kẽ và ceil thực ra tạo hai lớp. Từ lớp cân bằng, thử thêm lớp cùng hướng rồi chọn các lớp xa nhất theo khoảng cách Manhattan tối thiểu tới cả k và r−k đã thử.

| Đếm theo từng sơ đồ R3 ở chế độ mỗi bộ một chiều | Kết quả |
|---|---:|
| Sơ đồ khảo sát | 40 |
| Số cấu hình trong danh sách tối đa bốn lượt của bản hiện tại | 158 |
| Số lớp khác nhau trong danh sách đó | 83 |
| Số lớp khi chọn đa dạng, vẫn tối đa bốn lượt mỗi sơ đồ | 157 |
| Sơ đồ có thể thử thêm lớp khác | 39/40 |
| Sơ đồ chưa có lớp cùng hướng trong bốn lựa chọn cũ | 22/40 |

Đây là **đếm lựa chọn tiềm năng** của hàm [phase_variants](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/dfee529c88a310d747807e82e027b55379110f13/finals_core/nesting/bundle_split.py#L51), áp trên tỷ lệ lưu từ R3. Nhật ký không chứng minh cả bốn lựa chọn đều được chạy. Hai lần thử cùng lớp vẫn có thể hữu ích vì thuật toán có seed và ưu tiên trái/phải. Giữ ít nhất một lượt lặp seed trong đối chứng riêng nếu cần đo nhiễu.

Không áp dụng đối xứng này khi có mảnh bị khóa, góc được ấn định, hướng một chiều cố định hoặc điều kiện nào khác phân biệt đầu và cuối tấm. Bộ sinh chỉ đổi lựa chọn cho lượt mới. Một lượt tiếp tục nghiệm cũ vẫn phải giữ đúng định danh vật thể và cách chia hướng. [Mã](orbits.py) · [40 hàng](orbits.csv).

<a id="doi-cap"></a>
## 3. Đổi tỷ lệ cỡ theo nhóm

**Ví dụ 44720, tự do.** Xưởng đặt D=(160,160,125,85). Bảng dùng chiều dài đã ghi trong các lượt lịch sử, làm tròn đến 0,001 mm. Mọi cột đều nằm trong giới hạn của lần R3 tương ứng.

| Sơ đồ | (S,M,L,XL) | Dài mỗi lớp (m) | Lớp cũ | Lớp mới |
|---|---|---:|---:|---:|
| A | (2,2,1,0) | 6,398502 | 80 | 38 |
| B | (0,0,0,5) | 7,754257 | 14 | 0 |
| C | (0,0,3,1) | 5,879399 | 15 | 1 |
| D₁ | (0,1,2,1) | 5,499260 | 0 | 42 |
| E | (2,1,0,1) | 5,250868 | 0 | 42 |

Ba cột cũ luôn cho S = M. Thêm D₁ thì thừa M, thêm E thì thừa S. Vì vậy một thuật toán chỉ nhận từng cột khi cột ấy giúp ngay có thể bỏ cả hai. Nếu đưa chúng vào cùng lúc, ta có đẳng thức **3A + B + C = 3D₁ + 3E = (6,6,6,6)**. Đổi 14 lần, số sản phẩm từng cỡ vẫn như cũ. Mỗi cặp D₁ + E phải ngắn hơn 10,943054 m. Chiều dài thực 10,750128 m tiết kiệm 0,192926 m mỗi cặp, nhân 42 thành **8,102892 m**. Đơn từ 708,630743 m xuống 700,527851 m.

D₁ lấy từ R3 một chiều, E từ V2 mỗi bộ một chiều. Chế độ tự do của phép phân tích không gắn góc riêng. Đây là phép ghép lại số đo khác lượt, dùng để chứng minh tính bổ trợ của hai tỷ lệ. Kết quả không cho biết máy có tìm được cả hai trong 240 giây hay không. Nếu được chọn một cột khác bất kỳ trong cùng kho mở rộng thì lựa chọn đơn tốt nhất cũng tiết kiệm được 3,683109 m. [Bảng tính](replay.csv) · [Ngưỡng](pairs.csv).

### Tìm cặp mà không duyệt mọi đơn hàng

1. Chọn vài sơ đồ của phương án tốt nhất. Thử rút mỗi loại một số lớp để được vector v, tổng số lớp rút ban đầu không quá 6. Lưu chi phí đã rút và số lần tối đa có thể lặp lại phép đổi.
2. Chọn tỷ lệ q và số lớp c. Phần còn thiếu là u = v − cq. Nếu có thành phần âm, bỏ. Nếu u = 0 đã khớp. Nếu cần thêm đúng một loại sơ đồ p với d lớp thì **d phải chia hết mọi thành phần của u**, tức d là ước của gcd(u).
3. Với từng d hợp lệ, p=u/d. Đối chiếu giới hạn số bộ, giới hạn chiều dài từng sơ đồ, diện tích tối thiểu và dữ liệu cỡ. Có thể kiểm từ bảng băm. Phải xét cả các bội của tỷ lệ nguyên thủy vì xếp chung có thể bớt khoảng trống cuối dải.
4. Nhân số lần lặp hợp lệ. Nếu thay x lớp của A và y lớp của B, số lần lặp tối đa là min(⌊h_A/x⌋,⌊h_B/y⌋). Dùng ngưỡng hòa vốn xL_A + yL_B > cL_q + dL_p. Sau khi đo được q, suy ra chiều dài tối đa đáng thử cho p. Nếu ngay cả cận diện tích của p đã vượt ngưỡng thì bỏ riêng phép đổi này.
5. Lưu tất cả nghiệm hợp lệ vừa tìm được rồi giải lại bài toán số lớp nguyên. Chỉ nhận kết quả thật khi vượt checker và tốn ít vải hơn. Cột không giúp lần đổi hiện tại vẫn có thể giúp lần khác.

Với m sơ đồ cũ và tổng hệ số tối đa b, số vector rút trước khi lọc là C(m+b,b)−1. Nếu m=5, b=6 thì có 461 cách. Khi xét kho đã đo nhỏ, có thể lập bảng tổng hai cột theo vector, chi phí O(n²b²) với n tỷ lệ cho phía thay. Khi có hàng nghìn tỷ lệ, dùng cách sinh phần bù theo ước thay vì lập bảng mọi cặp. Tập số lớp còn lại là số nguyên. Lời giải thực của LP chỉ dùng để chọn ứng viên.

**Phát hiện trường hợp cần cặp.** Nếu có trọng số w sao cho w·a=0 cho mọi cột trong nhóm đang dùng và w·D=0, thì một cột q với w·q khác 0 không thể tham gia một mình trong nhóm ấy. Muốn thử q, tìm p có dấu ngược và chọn c,d sao cho c(w·q)+d(w·p)=0 bằng cách rút gọn theo gcd. Trên 44720, w=(1,−1,0,0). Đây là điều kiện cần. Còn phải kiểm đủ bốn phương trình. Nếu thêm cột đơn cỡ dự phòng thì quan hệ có thể biến mất, nên chỉ dùng để tạo đề xuất.

[Mã sinh cặp](trades.py) · [Đổi theo cặp cùng độ sâu trên main](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/878b3f3dd738943ed8bae3dbdf3de91735302110/bolt_final_26/hybrid.py#L8-L86) · [Lượt tính lại](trades.csv).

## 4. Đặt giá cho một sơ đồ trước khi xếp

Gọi F là chiều dài phương án đang giữ. Với tỷ lệ q mới, đặt G(k) là số vải ít nhất để đáp ứng **D − kq** bằng các cột đã đo. Bỏ k nếu phần dư không thể hoàn tất. Sơ đồ q chỉ đáng đưa vào một mình nếu có k ≥ 1 thỏa **G(k) + kL(q) < F**. Ngưỡng hòa vốn là **τ(q) = maxₖ (F − G(k))/k**.

Có thể tìm τ bằng cách lặp. Chọn giá t rồi giải bài toán nguyên với cột q giá t và bắt buộc sử dụng ít nhất một lớp. Nếu nghiệm dùng k lớp, cập nhật t = (F − G(k))/k. Khi tổng chi phí tối ưu tại t bằng F thì đã đến ngưỡng. Đây là dạng tham số của tối ưu phân thức. Trong [mã kiểm tra](margins.py), từng bài con phải được giải xong. Khi giới hạn thời gian khiến solver chỉ có một nghiệm khả thi, nghiệm đó chỉ chứng minh một cách hoàn đơn, không được dùng nó để loại mọi phương án khác.

**Thứ tự thử trong bản chạy thật**

- Cột đã có trong kế hoạch được ưu tiên theo số lớp × mức giảm chiều dài gần đây trên mỗi giây máy. Tách riêng thứ hạng của lượt tạo mới và lượt tiếp tục.
- Với cột chưa đo, dùng mô hình Ridge sẵn có cho chiều dài dự kiến. Từ các sai số dự đoán của chính đơn này, lấy vài kịch bản dài/ngắn. Chấm mỗi phép đổi bằng trung bình phần tiết kiệm dương chia cho tổng thời gian máy dự kiến. Khi có ít mẫu, dùng prior hiện có. Chừa chỗ cho ứng viên chưa chắc chắn.
- Với cặp, xét cả hai chiều dài trong một bất đẳng thức. Đo trước cột có thể dùng lại ở nhiều phép đổi hoặc rẻ hơn. Dừng cặp khi cận dưới của cột còn lại làm mục tiêu bất khả thi. Nếu hai cột bổ trợ, không buộc cột đầu phải tự thắng.
- Mỗi khi có chiều dài thật, cập nhật kho, giải lại số lớp, kiểm đầu ra rồi mới thay phương án đang giữ. Tránh tính hai lần phần tiết kiệm của hai đề xuất cùng rút từ một sơ đồ.

Dùng giá đối ngẫu π của bài toán LP để sàng lọc nhanh theo L(q)−π·q. Trong kho quá nhỏ, π có thể không duy nhất. Hơn nữa, một cột được LP ưa thích chưa chắc khớp đơn theo số lớp nguyên. Phải giữ nghiệm hiện tại, các cột dự phòng và một số cặp bù ngay cả khi danh sách rút gọn chỉ còn 80 cột.

## 5. Hình học một chiều và điều kiện để bỏ sớm

**Câu hỏi.** Hai bộ có tám mảnh lớn. Liệu đặt bốn mảnh mỗi dải có thật sự tiết kiệm sau khi xếp đủ tám mảnh?

1. Chọn hai cỡ khác nhau. Mỗi cỡ lấy một bản của bốn loại có diện tích lớn nhất. Chọn hai trong bốn ở mỗi cỡ để tạo nhóm bốn mảnh. Có 10 × 6 × 6 × 6 = 2.160 nhóm. Tất cả giữ hướng 0°.
2. Giới hạn chiều dài dải bằng độ dài mảnh dài nhất. Căn trái, giữa hoặc phải, làm tròn xuống theo bước 1 mm. Trong từng lát dọc 1 mm, tính cả hai đầu của mỗi đoạn cạnh để lấy biên trên và dưới bao trọn phần mảnh trong lát. Với mảnh i nằm dưới j, cần yⱼ ≥ yᵢ + maxₓ(trênᵢ(x) − dướiⱼ(x)) + 0,03 mm trên phần chiếu chung. Khoảng này theo trục y. Nó không đảm bảo khoảng cách Euclid 0,03 mm.
3. Thử 24 thứ tự dưới lên trên. Với mỗi thứ tự, ràng buộc tới **mọi** mảnh nằm trước tạo đồ thị có hướng không chu trình. Đường dài nhất cho tọa độ thấp nhất theo thứ tự đó. Kiểm lại đa giác thật bằng GEOS qua Shapely.
4. Mã hóa tám mảnh bằng 8 bit. Với mặt nạ M, lấy bit đầu i còn thiếu, thử mọi dải B chứa i và nằm trong M. Công thức **dp[M] = min(L(B) + dp[M bỏ B])**, dp[0]=0. Bắt buộc chứa i giúp mỗi cách chia không bị tính lại theo hoán vị dải. Độ phức tạp O(3ⁿ) cho cách duyệt tập con, chỉ dùng n nhỏ. Tối ưu chính xác trong thư viện dải đã sinh.
5. So với cách chia cùng tám mảnh thành các hàng bằng hộp bao, xét mọi tập con vừa khổ. Sau đó mới thêm dải lồng biên. Khi có hai dải, thử dịch tương đối năm mức theo y và hai thứ tự trái phải, dùng khoảng cấm để tìm vị trí x sớm nhất.

| Lần thu hẹp | Kết quả đo được |
|---|---|
| Hộp bao tràn khổ khi đặt bốn mảnh chồng theo chiều ngang | 1.348 / 2.160 nhóm |
| Có cách lồng vừa mà không kéo dài dải | 196 / 1.348, gồm 148 cách chỉ cần căn trái và 48 cách cần lựa chọn căn khác trong phép thử |
| Cặp cỡ có ít nhất một nhóm mới | 25 / 60 |
| Cặp cỡ giảm chiều dài tám mảnh so với chia hàng hộp bao | 10 / 60 |
| Dịch hai dải còn rút thêm được | 8 / 10, lớn nhất 35,84 mm |
| Ép tiếp bằng ràng buộc dịch chuyển | 9 / 10, lớn nhất 4,82 mm |
| Gỡ tối đa hai mảnh để giảm thêm ít nhất 5 mm | 1 / 10, giảm 9,39 mm trên 228 S+M. Ba trường hợp hết hạn mức 450 vị trí y. |

Các dòng sau chỉ xét tập đã qua bước trước khi ghi rõ. Hai phép ép và phép gỡ đều được áp dụng cho cả 10 ví dụ, có giữ nghiệm cũ. Đây là các nhóm được dựng để thử hình học. Bản `max` không lưu tọa độ từng mảnh trong 120 dòng được dùng, nên không thể suy ra có 10 ca thực tế mà Sparrow đã bỏ lỡ.

**Ví dụ cần loại sớm.** 9968 S+M có 40 mảnh. Tám mảnh lớn trong bố cục thử đã chiếm 1.880,92 mm sau ép. Nếu muốn riêng tỷ lệ này đạt mức 76,62% của cả đơn một chiều thì toàn bộ 40 mảnh phải vừa trong 1.832,61 mm. Ngay cả khi 32 mảnh còn lại nằm trọn trong lỗ trống vẫn thiếu 48,31 mm. Đây là lý do phải mở lại cấu trúc dải hoặc chọn cặp cỡ khác. Trong quyết định thực tế hãy dùng ngưỡng τ từ kế hoạch. Một sơ đồ dưới hiệu suất trung bình vẫn có thể rất đáng dùng nếu nó giải quyết phần đơn còn thừa.

![Tám mảnh thật và mức tham chiếu](figures/geometry.png)

[Mã dựng dải](bands.py) · [Chia nhóm bằng tập con](cover.py) · [Từng phép dịch](seams.csv) · [Mảnh gỡ](repair.csv).

## 6. Ép ngang bằng đường đi ngắn nhất

### Tính khoảng dịch bị cấm

Giữ nguyên hướng và độ cao của hai đa giác A, B. Ở một đường ngang y, một đoạn bên trong A là (a,b), bên trong B là (c,d). Dịch B theo x một lượng t thì hai đoạn chồng diện tích trong vùng lân cận nếu **a−d < t < b−c** ở một lát có bề dày dương. Với mảnh lõm có thể có nhiều đoạn, cần xét mọi cặp đoạn.

Chia trục y ở mọi cao độ đỉnh của hai đa giác. Trong từng khoảng mở, thứ tự cạnh của mỗi đa giác đơn không đổi. Ghép các giao điểm xen kẽ để lấy đoạn bên trong. Hai đầu khoảng dịch là hàm bậc nhất nên cực trị đạt ở giới hạn hai đầu khoảng y. Hợp các khoảng dịch cấm trên tất cả lát. Giữ khoảng mở vì đề cho chạm biên. Hai khoảng chỉ chạm tại một đầu có thể để lại đúng một vị trí hợp lệ. Kiểm hình học độc lập sau khi tính bằng số thực.

### Vì sao một lần Dijkstra ép được cả chuỗi

Gọi dᵢ ≥ 0 là độ dịch trái của i. Ta chỉ xét phần liên thông quanh vị trí hiện tại khi giữ y cố định. Nếu j có thể tiến sang trái thêm gᵢⱼ trước khi chạm i đứng yên thì **dⱼ ≤ dᵢ + gᵢⱼ**. Dựng cạnh i → j có trọng số gᵢⱼ. Thêm đỉnh nguồn với cạnh tới i dài x nhỏ nhất của i, hoặc 0 nếu mảnh bị khóa. Với mảnh lõm, hai chiều đều có thể bị chặn.

Mọi đường từ nguồn đến j cho một cận trên của dⱼ. Lấy đường ngắn nhất sẽ cho cận chặt nhất. Chính vector khoảng cách này thỏa mọi bất đẳng thức nhờ bất đẳng thức tam giác. Vì mọi trọng số không âm, Dijkstra tìm được một phép dịch đồng thời xa nhất cho từng mảnh trong miền đang xét. Với n đỉnh, e cạnh, phần đường đi mất O((n+e) log n). Xây khoảng cấm có thể đắt hơn rất nhiều. Cần lọc theo khoảng y, lưu kết quả theo cặp hình và độ lệch y, rồi chỉ tính lại các cặp bị ảnh hưởng.

**Giới hạn của chứng minh.** Khi giữ thêm 0,002 mm dự trữ thì nghiệm là tốt nhất cho hệ đã thu hẹp. Không thể suy ra tối ưu toàn cục khi được thay y, đổi hướng hay luồn qua một khoảng cấm. Trong [mã thử](compact.py), đã so vector dịch với LP trên cùng đồ thị. Phép kiểm va chạm độc lập dùng đa giác ban đầu và cả 1.500 vị trí dịch lấy mẫu.

### Chọn mảnh để tháo

Đặt mục tiêu L*. Nếu mảnh j vẫn vượt L* sau khi ép tối đa, lần theo đường ngắn nhất từ nguồn tới j. Khi mọi mảnh trên đường đó còn giữ y và quan hệ ngang cũ, chuỗi bất đẳng thức vẫn chặn mục tiêu. Mọi cách sửa trong mô hình này phải đụng ít nhất một mảnh của đường. Phân nhánh trên các mảnh không khóa, bỏ tạm từng mảnh, tính lại đường rồi lặp. Ghi nhớ tập mảnh đã bỏ để tránh xét lại. Nếu còn một đường chỉ gồm mảnh khóa thì dừng nhánh.

Đây là cận dưới về số mảnh cần được phép đổi quan hệ. Một nhóm phá hết các đường chặn chưa chắc đặt lại được. Với 9968 S+M, muốn rút 48,31 mm phải cho ít nhất hai mảnh thay đổi quan hệ. Hai cặp nhỏ nhất là M.BK đi với M.BK4 hoặc S.BK4 đi với M.BK4. Phép thử đặt lại hữu hạn chưa thành công. Đã kiểm kết quả tìm nhóm bằng liệt kê độc lập ở 23 mục tiêu trên tám mảnh.

[Khoảng cấm](slices.py) · [Đường chặn](critical.py) · [Đặt lại](repair.py). Khi áp dụng cho sơ đồ lớn, chỉ cho thay đổi vài mảnh trong cửa sổ cục bộ và đưa đầy đủ phần biên có thể va vào cửa sổ làm chướng ngại cố định. Luôn khôi phục đủ mảnh, giữ nguyên cỡ, thứ tự đỉnh, hướng và khóa. Nếu quá giờ, trả lại nghiệm đã kiểm.
