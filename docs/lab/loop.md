# Vòng lặp đề xuất, phản biện, đo: đêm 26 rạng 27/12/2026

Ba phiên cùng làm. Trừ khi ghi khác: cả đơn, 240 giây, 4 CPU, GitHub Actions, hai bản chạy trên cùng một máy, checker nghiêm. "±" là sai số chuẩn. Nhận một ý khi nó thắng hơn 2 lần sai số trên seed chưa dùng.

| Ý | Chế độ | Kết quả | Quyết định |
|---|---|---|---|
| **Hướng trộn** (Khánh, seq 12) | theo bộ | +0,167 ± 0,082 (seed 55–62), rồi **+0,216 ± 0,077** (seed 81–88), 10 mã | **Nhận** |
| Hướng trộn | tự do | 0,00 ± 0,10 | Không dùng |
| Hướng cân bằng hoàn toàn | theo bộ | +0,06 ± 0,10; +0,10 ± 0,09 | Bỏ |
| Xen kẽ giác thường và ống trước | một chiều, 5 mã quần | +0,32 ± 0,12; +0,39 ± 0,11; **+0,10 ± 0,11** (seed 101–108) | Chưa nhận: không lặp lại |
| Như trên, bản sửa lỗi | một chiều | −0,15 ± 0,16 | Bỏ |
| Luôn ống trước | theo bộ, 5 mã quần | +0,20 ± 0,25; riêng 9968 +2,10 và +1,90 (8/8), PPJ −0,99 | Không bật chung |
| Đua một cặp rồi chọn | theo bộ | +0,10 ± 0,15 so với hướng trộn | Bỏ |
| Cạp cao xếp cùng ống | một chiều | +0,25 ± 0,13, không hơn bản không có cạp | Bỏ |
| Chọn khung ống sau khi chèn | từng sơ đồ | +0,06 ± 0,07; −0,05 ± 0,06 | Bỏ |
| Khung gồm cả mảnh hay dồn đuôi | từng sơ đồ | −0,40 ± 0,10; −0,18 ± 0,12 | Bỏ |
| Cột ống dựng sẵn (`finals/bolt-columns`) | từng sơ đồ, một chiều | Khung ngang engine, chỉ 228 ngắn hơn; 44720 không hơn ống trước thường | Bỏ |
| Dời mảnh nhỏ (`finals/bolt-refill`) | từng sơ đồ | +0,009 ± 0,046 % chiều dài | Bỏ |
| Chọn phối cỡ theo chiều dài khung | | Tương quan hạng −0,08 với sơ đồ cuối | Bỏ |
| Lấp lòng khoét V3207, 54304; dải nằm ngang; thả chồng lên khe | | Trần dưới 0,3 điểm, hoặc engine từ chối | Bỏ |

- Chiều dài khung ống, trước hay sau khi chèn, không dự đoán được chiều dài cuối (tương quan −0,17 đến 0,19).
- Phần còn lấy lại được nằm ở chất lượng từng sơ đồ: +0,56 (tự do) và +0,80 (theo bộ) nếu mọi sơ đồ may mắn như bản tốt nhất; thêm phối cỡ chưa thử chỉ +0,11 và +0,26.
- Quần ngoài 10 mã, theo bộ, luôn ống trước, từng sơ đồ 16 giây, laptop: +0,14 ± 0,18 trên 8 mẫu FinalGarment-100.
- Mười mã BTC đã được dùng để chọn ý. FinalGarment-100 là tập giữ riêng: không chỉnh thông số theo nó, không đưa ra repo công khai.

Từng dòng và mã đo nằm trên nhánh `finals/bolt-loop`: `finals_core/results/gha_loop_orders.jsonl`, `gha_loop_markers.jsonl`, `experiments/loop/`.
