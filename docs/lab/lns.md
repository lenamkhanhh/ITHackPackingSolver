# Tìm kiếm khác khi động cơ đã chững: xếp lại từng đoạn, và mảnh lớn trước

26/12/2026. Hàm: `finals_core/nesting/lns.py`, `nest_big_first` (mảnh lớn trước). **Chưa nối vào `optimizer.py`, chưa đo trên cả đơn hàng.**
Góc 0°, khổ gốc, sơ đồ 6 bộ. "±" là sai số chuẩn của chênh lệch ghép cặp (cùng ca, cùng seed, cùng tổng thời gian máy).

## Nhìn hình: vải thừa nằm ở đâu

Ba sơ đồ `one_way` tốn vải nhất trong bộ bố cục đã lưu (một seed).

| Bộ | Hiệu suất | Phần thừa ở 150 mm hai đầu (nếu rải đều) | Ở 60 mm hai mép (nếu rải đều) | Mảnh lớn xếp riêng đã dài bằng |
|---|---:|---:|---:|---:|
| 9968 | 77,3 % | 4 % (4 %) | 18 % (9 %) | 96 % cả sơ đồ |
| 228 | 79,2 % | 4 % (5 %) | 19 % (8 %) | 92 % |
| V3207-BLUE | 80,6 % | 5 % (6 %) | 13 % (8 %) | 83 % |

- Hai đầu không phải vấn đề. Mép vải thừa gấp đôi mức rải đều, nhưng phần lớn vải thừa là khe hình nêm **giữa các ống quần**: cùng một chiều nên đùi không úp vào gấu được.
- 9968 `one_way`: riêng ống quần (82 % diện tích) đã chiếm 96 % chiều dài. Mảnh nhỏ gần như nằm miễn phí trong khe. Với cách xếp ống tìm được trong 15 giây, dù mảnh nhỏ chui lọt hết cũng chỉ tới khoảng 79 %. Đây là ước lượng từ lời giải tìm được, không phải cận chứng minh.

## Ba ý tưởng

1. **Xếp lại một đoạn 2,4 m** (phá và sửa): hai bên đoạn thành hai khối cứng cao bằng khổ vải, động cơ xếp lại phần giữa, phần đuôi trượt sang trái.
2. **Mảnh lớn trước:** động cơ xếp riêng các mảnh ≥ 30 % diện tích mảnh lớn nhất (25 % thời gian), thả mảnh nhỏ vào khe từ trái sang, rồi động cơ chạy tiếp trên tất cả.
3. **Nghiêng góc gốc ±2, 4, 6° và 90°,** thử nhanh chỉ với mảnh lớn (9968, 228 `one_way`, 2 seed): ±2–6° nằm trong nhiễu so với 0°, 90° kém 10–16 điểm. Dừng.

## Kết quả, 2 luồng mỗi sơ đồ, GitHub Actions

So với xếp mới nửa thời gian rồi xếp tiếp (`continue_from`) nửa còn lại. Điểm %.

| Cách | 30 giây | 60 giây |
|---|---|---|
| Xếp mới một mạch | −0,02 ± 0,06 (90 cặp) | −0,41 ± 0,17 (10) |
| Nửa sau là `finish_marker` | −0,06 ± 0,10 (30) | −0,24 ± 0,23 (10) |
| **Xếp lại từng đoạn** | **−0,30 ± 0,10** (30) | −0,14 ± 0,17 (10) |
| Mảnh lớn trước, bản thử | +0,11 ± 0,19 (90) | +0,23 ± 0,81 (10) |
| Đối chứng: như trên nhưng không tách mảnh lớn | −0,37 ± 0,14 (30) | −0,38 ± 0,28 (10) |
| Mảnh lớn trước, hàm giao (`nest_big_first`) | +0,04 ± 0,18 (60) | chưa đo |

Với 100 giây × 4 luồng (5 cặp `one_way`), xếp lại từng đoạn cũng thua: −0,45 ± 0,21.

Mảnh lớn trước, theo nhóm, 30 giây:

| Nhóm | Bản thử | Hàm giao |
|---|---|---|
| 9968 và 228, `one_way` + `bundle_one_way` | **+1,18 ± 0,32** (15/20 thắng) | +1,39 ± 0,64 (6/8) |
| riêng 9968 `one_way` | +1,09 ± 0,52 (4/5) | +0,94 ± 0,70 (2/2) |
| riêng 228 `one_way` | +2,47 ± 0,77 (5/5) | +3,81 ± 1,01 (2/2) |
| V3207-BLUE, hai chế độ đó | +0,36 ± 0,32 (7/10) | +0,47 ± 0,34 (3/4) |
| Mười bộ, `one_way` | | +0,16 ± 0,40 (11/20) |
| Mười bộ, `bundle_one_way` | | +0,16 ± 0,32 (11/20) |
| Mười bộ, `free_180` | | −0,20 ± 0,19 (10/20) |
| IN51, ba chế độ | −2,23 ± 0,99 (1/6) | −1,70 ± 0,76 (1/6) |

9968 `one_way`, 100 giây × 4 luồng: 79,0 và 78,9 % (hai seed); mốc cũ là 77,47 % sau 15 phút.

## Kết luận

- **Xếp lại từng đoạn: không đạt**, đã bỏ mã. Đoạn nào cũng đã chặt, hai ranh giới cứng còn bớt tự do.
- **Mảnh lớn trước không thay được cách hiện tại**: tính chung hòa. Nó dao động mạnh, đôi khi động cơ kẹt và kết quả kém tới 7 điểm.
- **Có lợi ở đúng ca yếu**, nơi ống quần quyết định chiều dài. Nên dùng làm *một trong các lượt xếp đầu* ở `one_way` và `bundle_one_way`, giữ bản ngắn hơn. Ghép 1 lượt thường + 1 lượt này so với 2 lượt thường: +0,15 ± 0,13 trên 30 ô (`one_way` +0,34 ± 0,34).
- Dấu hiệu chọn ca: chiều dài riêng mảnh lớn ≥ 88 % cả sơ đồ thì +0,48 ± 0,31 (27 lượt), dưới mức đó −0,32 ± 0,19 (33 lượt). Ngưỡng này **chọn sau khi xem số**, cần seed mới để xác nhận.

## Chưa làm

Đo cả đơn 240 giây; khổ 1450 mm; góc khác 0; trộn nửa trái và nửa phải của hai bố cục; đổi mảnh giống nhau giữa các cỡ; tìm nguyên nhân kẹt. Cần động cơ biên dịch riêng: bản PyPI không nhận bố cục tự ghép và hàm sẽ xếp mới như thường.

512 lượt GitHub Actions đều hợp lệ. Từng dòng: `finals_core/results/gha_big_first.json` (`lns` = xếp lại từng đoạn, `skel` = bản thử, `final` = hàm giao). Chạy lại: `docs/lab/lns_bench.py`.
