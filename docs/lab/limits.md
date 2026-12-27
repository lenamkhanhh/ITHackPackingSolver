# Đơn có giới hạn, kiểu test ẩn

Chiều dài bàn cho trước, tối đa 80 lớp, khổ tối đa 1450 mm. 27/12/2026.

## Bản cũ và bản mới

GitHub Actions, 4 CPU, 240 giây, 10 đơn ngẫu nhiên (khổ 1300–1450 mm, bàn 3–6,75 m), một seed, mỗi bản một máy. 20/20 lượt hợp lệ, lâu nhất 236 giây.

| | Hiệu suất gộp |
|---|---:|
| Bản cũ (`624d3ee48`) | 85,11 % |
| Bản mới | 85,17 % (+0,05 ± 0,22 theo đơn: ngang nhau) |

Bản cũ có hai đơn chỉ được 2 phương án khác nhau; bản mới đơn nào cũng từ 3 trở lên. Từng dòng: `gha_random_limits.jsonl`.

## Chọn góc theo chiều dài bàn

15 đơn ngẫu nhiên (khổ 1200–1450 mm, bàn 2–8 m), hiệu suất của góc được chọn khi giải 30 giây: 82,69 % → 83,09 %; luôn chọn đúng góc là 83,42 %. Phần lợi ở 2/15 đơn, lớn nhất 44720 `one_way` khổ 1200 mm: 80,0 → 85,3 %. Từng dòng: `laptop_angle_with_table.jsonl`.

## Bớt sơ đồ mất bao nhiêu

Trên các sơ đồ một lượt đã giác, bớt một sơ đồ thường mất 0,01 đến 0,2 điểm, bớt tiếp thì 0,5 đến 4 điểm. Từng dòng: `laptop_limits_tradeoff.jsonl` (laptop chạy chung việc khác, hiệu suất tuyệt đối thấp hơn bình thường).

## Còn cách trần bao xa

- Chia đơn: 9/9 kế hoạch trùng nghiệm tối ưu trên các sơ đồ đã giác.
- Sơ đồ phụ kém sơ đồ khít nhất: trung bình 0,66 điểm trên 10 đơn trên.
- Cách lồng mảnh: chưa tới trần. Chưa đo được bằng lượt dài khi có giới hạn; khi không giới hạn, 20 phút hơn 240 giây 0,47 đến 0,72 điểm. Không có cận chứng minh.
