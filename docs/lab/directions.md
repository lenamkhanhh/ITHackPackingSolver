# Chia hướng các bộ cho cân bằng, chế độ mỗi bộ 1 chiều

**Kết luận: không bật chung.** Lô quyết định trên seed mới hòa: +0,06 ± 0,10 điểm (40 cặp). `optimizer.BALANCED_SPLITS` mặc định tắt. Phiên điều phối đang kiểm tra riêng nhóm ống thuôn trên seed 55–58.

## Ý tưởng

Từ seq 11 của Khánh: quay cả sơ đồ 180° thì chiều dài không đổi, nên danh sách cũ có các cách trùng nhau. Sơ đồ 1/1/1/1 có 4 lựa chọn nhưng chỉ 2 cách khác nhau, và một trong hai là mọi bộ cùng một chiều.

Quét mọi cách chia trên bốn bộ yếu (240 lượt, laptop, `laptop_direction_splits.jsonl`): cách cân bằng diện tích tốt nhất hơn cách mọi bộ cùng chiều 2,8 đến 7,2 điểm ở sơ đồ 1/1/1/1. Danh sách mới (`bundle_split.balanced_splits`) chỉ giữ các cách khác nhau và gần cân bằng.

## Cả đơn, 240 giây, ghép cặp, hai bản chạy cùng lúc

| Lô | Số cặp | Chênh | Thắng |
|---|---:|---:|---:|
| Laptop, bốn bộ yếu, seed 41–43 | 12 | +0,49 ± 0,30 | 8 |
| Laptop, sáu bộ còn lại, seed 41–42 | 12 | +0,02 ± 0,22 | 7 |
| Laptop, tất cả | 24 | +0,26 ± 0,19 | 15 |
| **GitHub, 10 bộ, seed 51–54 (lô quyết định, phiên điều phối đo)** | 40 | **+0,06 ± 0,10** | 23 |

Hai lô để riêng, không gộp. Lô laptop hợp lệ hết, lượt lâu nhất 240,6 giây. Từng dòng: `laptop_direction_orders.jsonl`.

- Trên laptop có việc khác chạy chung khoảng 01:02–01:13 và 01:43–01:45 (seed 43 của 228, PPJ, V3207-BLUE và vài cặp của sáu bộ còn lại). Hai bản của một cặp chậm như nhau nên chênh lệch dùng được, hiệu suất tuyệt đối thì không.
- Cách giải thích hợp lý, chưa đo riêng: trong 240 giây bản cũ có đủ lượt để bỏ các cách xấu rồi nén tiếp từ cách tốt.

## Đề xuất của Khánh ở seq 12

Sơ đồ 6 bộ: giữ ba cách cân bằng và một cách chia 2–4. Tính lại trên cùng số quét, có trừ nhiễu giữa hai seed (0,87 điểm), kết quả tốt nhất kỳ vọng sau sáu lượt là 83,65 so với 83,62 %: ngang nhau.

Mã đo: `experiments/directions/`.
