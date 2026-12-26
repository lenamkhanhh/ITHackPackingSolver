# 9968 một chiều: xếp ống trước, quét mọi phối cỡ

27/12/2026. **Đây là phép dò giới hạn bằng nhiều máy, không phải điểm của một lượt 240 giây.**

GitHub Actions, 40 máy 4 CPU (20 ở VinhTg, 20 ở ChiThanh-07). Mỗi phối cỡ: xếp riêng ống quần nhiều seed, chèn mảnh nhỏ vào khe, giác tiếp, nén. 289 sơ đồ, đều hợp lệ.

| Kế hoạch cho cả đơn 190/240/240/190 | Hiệu suất |
|---|---:|
| Kho sơ đồ một chiều còn lưu tọa độ trước đó, chia lớp tối ưu | 77,67 % |
| Đợt 1: 209 phối từ 1 đến 6 bộ, khoảng 2 phút mỗi phối | 78,84 % |
| Thêm đợt 2: 40 phối tốt nhất, hai lượt mỗi phối, khoảng 7 phút mỗi lượt | 79,11 % |
| Như trên, chỉ 4 sơ đồ (`9968_one_way_best_known.json`) | 79,10 % |
| Lạc quan: chỉ tính ống, coi mọi mảnh nhỏ lọt hết vào khe | 81,57 % |

- Sơ đồ khít nhất: 3S+1M+1L+1XL, 79,40 %. Không sơ đồ nào đạt 80 %.
- Dòng cuối dùng cách xếp ống tìm được, không phải cận chứng minh.
- Đợt 2 tốn nhiều giờ máy hơn đợt 1 mà chỉ thêm 0,27 điểm.
- Chưa đưa vào `optimizer.py`. Mã: `experiments/legs_first/`. Từng dòng: `gha_9968_one_way_ratios.jsonl`.
