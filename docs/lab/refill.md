# Dời mảnh nhỏ vào khe trống lúc nén cuối

**Kết luận: hòa, không giữ.** 36 cặp: chiều dài giảm thêm +0,009 ± 0,046 % so với nén cuối thường. `finisher.REFILL` mặc định tắt, không chỉnh thêm thông số.

## Ý tưởng

Mảnh nhỏ hay dồn cụm ở hai đầu sơ đồ trong khi khe ở giữa còn trống. LP và engine chỉ trượt mảnh nên không tự đưa chúng qua ống quần. `finals_core/nesting/refill.py` nhấc mảnh nhỏ (dưới 30 % diện tích mảnh lớn nhất) đang giữ chiều dài hoặc nằm ở 12 % hai đầu, đặt vào khe khít nhất tìm trên lưới 3 mm, kiểm chồng lấn chính xác, chạy LP, rồi engine xếp tiếp.

## Phép đo

Laptop, 4 luồng, hai việc cùng lúc. Sáu bộ × ba chế độ × hai seed, sơ đồ dùng nhiều vải nhất. Hai bản xuất phát từ cùng một sơ đồ đã nén 10 giây, mỗi bản 15 giây kể cả bước dời. Tất cả hợp lệ, không lỗi.

| Nhóm | Số cặp | Ngắn thêm, % | Thắng / hòa / thua |
|---|---:|---:|---:|
| Một chiều | 12 | −0,042 ± 0,119 | 3 / 5 / 4 |
| Mỗi bộ 1 chiều | 12 | +0,078 ± 0,071 | 7 / 2 / 3 |
| Tự do | 12 | −0,008 ± 0,012 | 3 / 6 / 3 |
| **Tất cả** | 36 | **+0,009 ± 0,046** | 13 / 13 / 10 |

- Trung bình dời 6,9 mảnh mỗi sơ đồ; 4 trong 36 lượt không tìm được khe.
- Dời xong mà chỉ chạy LP thì chiều dài gần như không đổi: thứ giữ chiều dài thường là mảnh lớn.
- 15 giây nén cuối chỉ rút thêm khoảng 0,24 % ở cả hai bản, nên bước này có ít chỗ để lợi.

Từng dòng: `finals_core/results/laptop_refill_pairs.jsonl`. Mã đo: `experiments/refill/pairs.py`.
