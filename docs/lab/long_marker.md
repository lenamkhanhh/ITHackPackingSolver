# Sơ đồ dài và sơ đồ ghép từ "viên gạch" tốt

**Kết luận: không thắng, không đưa vào bộ tối ưu.** Trong 90 giây × 4 luồng cho một sơ đồ, dồn hết thời gian vào một sơ đồ 4 bộ vẫn tốt hơn hoặc ngang mọi cách làm sơ đồ dài. Phần vải mất ở hai đầu chỉ đáng khoảng 1,2 điểm, nên hướng này không thể đưa 86,5 % lên 90 %.

## Trần: hai đầu sơ đồ mất bao nhiêu?

Đo trên kế hoạch hoàn chỉnh của 10 bộ × 3 chế độ (góc 0°, một seed). "Mất ở đầu" là vải nằm ngoài đường viền răng cưa của các mảnh ở hai mép, tính theo mét vải của cả đơn.

| Chế độ | Ca | Tăng nếu đầu sơ đồ không mất gì |
|---|---:|---:|
| 1 chiều | 10 | +1,27 ± 0,22 |
| Mỗi bộ 1 chiều | 10 | +1,22 ± 0,10 |
| Tự do | 10 | +1,07 ± 0,16 |
| Gộp | 30 | **+1,19 ± 0,09** (cao nhất 3,03) |

Đây là trần lạc quan: sơ đồ dài vô hạn, chỗ nối khít hoàn hảo. Ghép 2 bản chỉ bỏ được một nửa, 3 bản hai phần ba (khoảng 0,8 điểm). Phần vải còn lại mất ở **giữa** sơ đồ.

## Cách ghép đã thử

1. Giác một viên gạch 4 bộ (mỗi cỡ một bộ).
2. Đặt hai bản cạnh nhau, trượt sát.
3. Các mảnh cách mối nối 350–800 mm được thả tự do. Phần còn lại thành hai "bức tường" cứng, engine rút ngắn đoạn giữa.
4. Dùng cùng mối nối đó cho cả 3 bản, rồi LP chính xác dời mọi mảnh.

## Kết quả, cùng tổng thời gian 90 giây

GitHub 4 CPU, 5 bộ × 2 chế độ × 4 seed = 40 ca ghép cặp. Mọi cách đều được LP cuối như nhau, trừ mục "Lưu ý". "±" là sai số chuẩn.

| So sánh | Ca | 1 chiều | Tự do | Gộp |
|---|---:|---:|---:|---:|
| Ghép 3 bản (60 % giác gạch, 40 % mối nối) − một viên gạch 4 bộ | 40 | −0,24 ± 0,13 | −0,11 ± 0,06 | **−0,18 ± 0,07** |
| Ghép 3 bản (80 % / 20 %) − một viên gạch | 20 | −0,15 ± 0,15 | −0,07 ± 0,08 | −0,11 ± 0,08 |
| Ghép 3 bản − chính viên gạch của nó (ở 60 % thời gian) | 40 | +0,21 ± 0,05 | +0,10 ± 0,03 | +0,16 ± 0,03 |
| Giác thẳng 8 bộ − 4 bộ | 40 | −0,10 ± 0,23 | −0,24 ± 0,20 | −0,17 ± 0,15 |
| Giác thẳng 12 bộ − 4 bộ | 40 | −0,11 ± 0,25 | −0,53 ± 0,28 | −0,32 ± 0,19 |
| Ghép 3 bản − giác thẳng 12 bộ | 40 | −0,14 ± 0,30 | +0,42 ± 0,30 | +0,14 ± 0,21 |

Mối nối có ích thật nhưng rất nhỏ: tốt nhất trung bình 8 mm, trung vị 4,5 mm, trên viên gạch dài 2,6–5,3 m. Bỏ thời gian đó giác tiếp viên gạch thì được nhiều hơn.

Trung bình theo bộ (4 seed, %, sau LP):

| Bộ | Chế độ | 4 bộ | 8 bộ | 12 bộ | Ghép 3 × 4 bộ |
|---|---|---:|---:|---:|---:|
| 228 | 1 chiều | 78,49 | 79,22 | **79,71** | 77,80 |
| 228 | tự do | **85,78** | 85,04 | 84,21 | 85,64 |
| 44720 | 1 chiều | **87,62** | 86,54 | 87,29 | 87,19 |
| 44720 | tự do | 88,17 | 88,20 | **88,78** | 88,23 |
| 9968 | 1 chiều | 76,60 | **76,85** | 76,78 | 76,55 |
| 9968 | tự do | 84,62 | 83,85 | 83,38 | **84,64** |
| PPJ-QJM-002-100CT | 1 chiều | 84,10 | **84,38** | 84,08 | 84,15 |
| PPJ-QJM-002-100CT | tự do | 86,99 | **87,86** | 87,61 | 86,70 |
| V3207-BLUE | 1 chiều | **83,11** | 82,41 | 81,51 | 83,00 |
| V3207-BLUE | tự do | **85,58** | 84,97 | 84,47 | 85,35 |

Số bộ tốt nhất tùy từng đơn, đúng việc bộ lập kế hoạch đang tự dò. Ngoại lệ đáng chú ý: **228 một chiều**, 12 bộ hơn 4 bộ ở cả 4 seed (+0,7 / +1,4 / +1,6 / +1,2), trong khi giới hạn 170 mảnh dừng ở 7 bộ. Ca này được chọn sau khi xem số. Nó dài khoảng 11,5 m nên không vừa bàn 8 m, và so với 8 bộ thì chỉ hơn 0,5 điểm.

## Lưu ý

- Checker nghiêm: cả 40 sơ đồ ghép (và 20 bản chia 80/20) đều hợp lệ.
- Ở 20 ca đầu, engine từ chối nhiều lượt mối nối vì tường có khe mảnh như sợi tóc (137 trong 261 lượt). Sau khi sửa còn 9 trong 143 lượt. Kết luận không đổi: 20 ca sau khi sửa vẫn −0,16 điểm.
- Sơ đồ 12 bộ dài 7,7–16 m. Với bàn 8 m, trong năm bộ này chỉ V3207-BLUE vừa (7 trong 8 lượt).
- Gấp 4 thời gian (360 giây) chỉ có **một** ca trên laptop: 44720 một chiều, 4 bộ 87,15, ghép 87,23, 12 bộ 87,76. Không đủ để kết luận; lượt chạy lớn đã dừng khi giới hạn 5 phút mỗi đơn được chốt.
- Chưa đo: chế độ mỗi bộ 1 chiều, xoay cả viên gạch 180°, ghép hai viên gạch khác nhau, ghép trong cả đơn hàng. Trần ở trên cũng chặn các cách này.

## Chạy lại

    python docs/lab/long_marker/exp.py 228 one_way 3 90 1        # bộ, chế độ, seed, giây, hệ số thời gian
    python docs/lab/long_marker/end_waste.py THU_MUC_OUT_JSON    # trần do hai đầu, tệp tên x__BO__CHE_DO__sN.out.json

Mã ghép: [`joint.py`](long_marker/joint.py). Từng dòng số liệu: [`rows.json`](long_marker/rows.json), mỗi cặp số là hiệu suất trước và sau LP.
