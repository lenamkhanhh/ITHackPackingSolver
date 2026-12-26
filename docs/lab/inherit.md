# Thừa kế cách xếp giữa các tỷ lệ cỡ

**Kết luận: không giữ.** Trên 26 cặp đo, chênh **−0,03 ± 0,08** điểm so với cách nén tiếp hiện tại. Ba bộ khó: +0,16 ± 0,14 (12 cặp), dưới ngưỡng +0,5 đặt trước khi đo. `finals_core/nesting/inherit.py` không được gọi ở đâu trong thuật toán.

## Ý tưởng

Các cỡ là cùng một mảnh phóng to dần. Đổi cỡ một bộ trong sơ đồ tốt, tách chỗ chồng bằng quy hoạch tuyến tính, rồi cho động cơ xếp tiếp. Kỳ vọng: thoát chỗ kẹt và dùng chung bố cục tốt cho mọi tỷ lệ.

## Phép đo

GitHub Actions, 4 CPU, `free_180`, sơ đồ 4 bộ (35 tỷ lệ), 9968 ở góc 90°, các bộ khác 0°. Hai cách xuất phát từ cùng một kho sơ đồ, mỗi cách 40 lượt × 8 giây. Hiệu suất cả đơn tính theo bài toán **chưa làm tròn số lớp**, nên không so ngang với số của profile `max`.

| Bộ | Nén tiếp | Thừa kế | Chênh từng lượt | Đổi cỡ hỏng |
|---|---:|---:|---|---:|
| 228 | 84,82 | 85,10 | 0,00 · −0,04 · +1,12 · +0,05 | 13/160 |
| V3207-BLUE | 85,36 | 85,38 | +0,78 · −0,16 · −0,54 · −0,01 | 56/160 |
| 9968 | 85,90 | 86,07 | +0,48 · +0,04 · +0,55 · −0,38 | 4/160 |
| 232161 | 87,18 | 87,20 | +0,12 · −0,08 | 4/80 |
| 282626 | 90,32 | 90,26 | −0,05 · −0,07 | 3/80 |
| 44720 | 88,71 | 88,38 | −0,92 · +0,27 | 42/80 |
| 54304 | 88,26 | 88,11 | −0,41 · +0,10 | 50/80 |
| IN51 | 89,46 | 89,04 | −0,39 · −0,45 | 6/80 |
| PPJ-QJM-002-100CT | 86,98 | 86,63 | −0,29 · −0,40 | 1/80 |
| Z80252 | 90,60 | 90,59 | −0,07 · +0,04 | 6/80 |

Lượt hỏng trả về sớm nên nhánh thừa kế dùng ít giờ hơn ở 44720, 54304 và V3207-BLUE. Bảy bộ ít hỏng cũng không cho thấy lợi ích chung, nên chưa sửa lỗi này.

Từng dòng: `finals_core/results/gha_inherit.json`. Mã đo: `experiments/inherit/ab_inherit.py`.

## Quét góc gốc (laptop, sơ đồ 1/1/1/1)

Mỗi 5° từ 0 đến 175 trên 228, V3207-BLUE, 9968, 232161, PPJ; ba góc tốt nhất cùng 0° và 90° chạy lại với 6 seed mới, 10 giây. Góc xiên đều kém. Chỉ 9968 có thể lợi ở 85° so với 90° (83,35 so với 82,82, sai số chuẩn 0,26 và 0,20).

## Tối đa 4 bộ mỗi sơ đồ, cả đơn hàng

GitHub Actions, 4 CPU, profile `max`, 240 giây, `free_180`, 10 bộ × 2 seed mới (21, 22), hai bản chạy trên cùng máy, 40/40 hợp lệ ở checker nghiêm. 9968 ở góc 90°, các bộ khác 0°.

| Bản | Trung bình |
|---|---:|
| Mặc định | 88,02 |
| `--max-sets 4` | 88,00 |

Chênh **−0,02 ± 0,10**, thắng 8/20. Dưới ngưỡng +0,3 đặt trước, nên giữ mặc định. Chọn bản tốt hơn ở mỗi cặp cũng chỉ đạt 88,17, dù phải tính gấp đôi. Mặt khác, giới hạn 4 bộ gần như không làm mất hiệu suất ở C.

Từng dòng: `finals_core/results/gha_max_sets_4.json`. Mã đo: `experiments/inherit/sets4.py`.

### Chế độ A và B

Cùng cách đo, góc 0°, 10 bộ × 2 seed (21, 22), 80/80 hợp lệ ở checker nghiêm.

| Chế độ | Mặc định | `--max-sets 4` | Chênh | Thắng |
|---|---:|---:|---:|---:|
| `one_way` | 85,00 | 84,70 | −0,29 ± 0,15 | 10/20 |
| `bundle_one_way` | 86,84 | 87,02 | +0,18 ± 0,21 | 9/20 |

Không chế độ nào đạt ngưỡng +0,3, nên giữ mặc định. V3207-BLUE `bundle_one_way` tăng ở cả hai seed (+1,48, +1,67) nhưng được để ý sau khi xem số, chưa xác nhận bằng seed mới. Từng dòng: `finals_core/results/gha_max_sets_4_modes_ab.json`.
