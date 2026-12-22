# Phase 0 — đủ 125 lượt trên 25 ca BTC

## Kết quả và cách đọc

Mỗi ca chạy năm phương án, 1.800 giây mỗi phương án, ba CPU, seed 42. Giữ checker và margin gốc.
Mẫu lấy một ca trong mỗi ô của năm nhóm số bộ và năm phân vị độ lõm. Đủ 25 ID, không chọn lại theo kết quả.
Các phương án chạy trên runner riêng. Đây là khảo sát chất lượng trên cùng ID, chưa phải so tốc độ cùng máy.
Cột phủ trung bình cho mỗi ca trọng số bằng nhau. Cột có trọng số điều chỉnh theo tỷ lệ phân tầng trong BTC1000.

| Phương án | Hợp lệ | Bộ | Δ V1 | Phủ TB | Phủ có trọng số | Thắng / hòa / thua |
|---|---:|---:|---:|---:|---:|---|
| V1 | 25/25 | 514 | +0 | 83.6092% | 83.5520% | 0/25/0 |
| Ô xoay liên tục | 25/25 | 510 | -4 | 82.8244% | 82.7543% | 0/21/4 |
| Tách lớn–nhỏ | 25/25 | 435 | -79 | 73.7056% | 74.8839% | 0/4/21 |
| Dải theo loại | 25/25 | 387 | -127 | 65.2814% | 65.4093% | 0/0/25 |
| Tuần hoàn | 25/25 | 481 | -33 | 78.8783% | 78.8402% | 0/7/18 |

Đã đối chiếu metadata của 125 rows với plan. Thời gian lớn nhất 1786.854 giây. Cận dưới khe nhỏ nhất 1.013564 mm.

Trên đúng 25 ID này, V1 ở lượt 300 giây cũ có 509 bộ. Lượt 1.800 giây có 514, chênh +5. Thắng/hòa/thua theo số bộ là 5/20/0. Phủ TB của cùng mẫu từ 82.9105% lên 83.6092%. Đây là đối chiếu lịch sử trên máy khác. Không dùng độ phủ toàn BTC1000 ở 300 giây làm đối chứng trực tiếp cho mẫu 25 ca. [Chi tiết](V1_300S_1800S.csv).

## Chênh số bộ theo nhóm

| Nhóm số bộ của mẫu gốc | Ca | V1 | Ô liên tục | Tách lớn–nhỏ | Dải theo loại | Tuần hoàn |
|---|---:|---:|---:|---:|---:|---:|
| ≤10 | 5 | 49 | -1 | -3 | -7 | -2 |
| 11–15 | 5 | 64 | +0 | -4 | -11 | -2 |
| 16–20 | 5 | 93 | -1 | -7 | -19 | -5 |
| 21–30 | 5 | 124 | -2 | -14 | -33 | -10 |
| ≥31 | 5 | 184 | +0 | -51 | -57 | -14 |

Bốn cột cuối là chênh so với V1 trên cùng năm ca. [Bảng cả độ phủ từng nhóm](GROUPS.csv).

## Kiểm tra theo độ lõm

Năm mức lõm được chia riêng bên trong mỗi nhóm số bộ, từ thấp tới cao. Mỗi mức gộp năm ca.

| Mức lõm tương đối | V1 | Ô liên tục | Tách lớn–nhỏ | Dải theo loại | Tuần hoàn |
|---|---:|---:|---:|---:|---:|
| 1 | 108 | +0 | -13 | -33 | -7 |
| 2 | 102 | +0 | -20 | -23 | -6 |
| 3 | 103 | -2 | -15 | -28 | -8 |
| 4 | 98 | +0 | -11 | -18 | -4 |
| 5 | 103 | -2 | -20 | -25 | -8 |

## Đọc log các ca giảm

**Ô liên tục.** So với V1, bản thử thay cả tập góc và số CPU dành cho nhánh ô. Trên bốn ca đã giảm ở 24 ca đầu, nhánh ô rời rạc của chính V1 cũng đều đạt số bộ cao hơn. Vì thế thiếu nhánh 2A không giải thích hết chênh lệch. Muốn kiểm tác dụng góc, giữ cùng một ô rồi so nén rời rạc và liên tục trong phần thời gian còn lại. Chưa có bằng chứng chỉ mở xoay tự do sẽ tăng điểm.

**Tách lớn–nhỏ.** Lịch hiện tại bắt đầu từ xếp hàng, tăng từng bộ và dựng lại khung trong tối đa 90 giây mỗi lần. set_000352 đi từ 7 lên 23 qua 16 lần tăng, lần cuối ở giây 1.726, vẫn dưới V1 38 bộ. set_000632 từ 9 lên 27, dưới V1 37, lần cuối ở giây 1.776. Cả hai không báo chèn mảnh nhỏ bị chặn. Đây là hạn chế rõ của lịch em triển khai. Cần dùng dải sẵn có hoặc thu hẹp khoảng mục tiêu để tránh phí ngân sách vào các mức thấp. Điều này chưa chứng minh bố cục ở 38 bộ có thể tạo được.

Trên cả mẫu, có 99 lần không chèn đủ mảnh nhỏ. Lỗi lịch và khó khăn lấp hốc cùng tồn tại. Một số lần cuối dừng do sát deadline. Không gán mọi ca giảm cho một nguyên nhân.

**Dải theo loại.** Bản thử chỉ sinh dải đơn loại rồi ghép nối tiếp. Có 3688 lần chọn cột, thời gian MILP trung bình 0.0025 giây. Ở set_000632, MILP cuối trả lời giải cho 23 bộ nhưng nghiệm cuối vẫn chỉ có 22. Log chưa ghi giá trị mục tiêu và lý do loại sau mỗi lần giải, nên chưa phân biệt được lần ấy bị loại do chiều dài, kiểm tra hình học hay sát hạn. Kho dải và cách ghép đang bị giới hạn, trong khi chi phí MILP rất nhỏ. Muốn thử tiếp cần dải hỗn hợp và tính đường nối thật. Không lặp lại nguyên cách dựng đơn loại.

**Tuần hoàn.** Có 1011 lần gọi, 4,210,860 lượt đánh giá native, 194 lần có chiều dài hữu hạn và 0 lỗi native được ghi. Số lần trực tiếp tăng nghiệm qua stage periodic là 0. Một kết quả rút ngắn chu kỳ có thể mất lợi ích khi trải đủ số mảnh và tính hai đầu tấm. Cần kiểm từ cùng trạng thái và đúng số bộ V1+1 trước khi đầu tư thêm thời gian tối ưu chu kỳ.

### Những ca mất nhiều bộ nhất ở từng phương án

| Phương án | Ca | Nhóm | V1 → bản thử | Δ phủ, điểm % |
|---|---|---|---:|---:|
| Ô xoay liên tục | set_000987 | ≤10 | 10 → 9 | -8.333 |
| Ô xoay liên tục | set_000702 | 16–20 | 19 → 18 | -4.489 |
| Ô xoay liên tục | set_000277 | 21–30 | 23 → 22 | -3.777 |
| Ô xoay liên tục | set_000134 | 21–30 | 28 → 27 | -3.022 |
| Tách lớn–nhỏ | set_000352 | ≥31 | 38 → 23 | -34.163 |
| Tách lớn–nhỏ | set_000632 | ≥31 | 37 → 27 | -23.549 |
| Tách lớn–nhỏ | set_000382 | ≥31 | 38 → 28 | -22.706 |
| Tách lớn–nhỏ | set_000510 | ≥31 | 34 → 24 | -25.072 |
| Tách lớn–nhỏ | set_000240 | ≥31 | 37 → 31 | -14.375 |
| Dải theo loại | set_000632 | ≥31 | 37 → 22 | -35.324 |
| Dải theo loại | set_000240 | ≥31 | 37 → 24 | -31.145 |
| Dải theo loại | set_000382 | ≥31 | 38 → 27 | -24.976 |
| Dải theo loại | set_000013 | 21–30 | 29 → 19 | -29.545 |
| Dải theo loại | set_000352 | ≥31 | 38 → 28 | -22.775 |
| Tuần hoàn | set_000134 | 21–30 | 28 → 25 | -9.065 |
| Tuần hoàn | set_000240 | ≥31 | 37 → 34 | -7.187 |
| Tuần hoàn | set_000632 | ≥31 | 37 → 34 | -7.065 |
| Tuần hoàn | set_000382 | ≥31 | 38 → 35 | -6.812 |
| Tuần hoàn | set_000510 | ≥31 | 34 → 31 | -7.522 |

[Danh sách toàn bộ ca giảm](LOSSES.csv) · [Mọi cặp](PAIRS.csv) · [Thống kê log](DETAILS.json).

## Chốt hướng sửa tiếp

1. **Giữ V1 làm mốc.** Chọn ô liên tục làm hướng gần nhất để sửa tiếp về chất lượng, bằng phép thử hai pha rời rạc rồi liên tục trên cùng ô. Giữ riêng ảnh hưởng của số CPU và thời gian.
2. **Sửa lịch tìm mục tiêu của tách lớn–nhỏ trước khi đánh giá lại ý tưởng.** Đây là sửa thiết kế thí nghiệm có bằng chứng rõ nhất từ các ca vẫn tăng bộ sát hạn. Nếu cần nghiệm V1 làm điểm đầu, phải chạy và tính thời gian tạo nghiệm ấy trong cùng ngân sách.
3. **Tạm dừng tăng quy mô dải đơn loại và tuần hoàn hiện tại.** Chỉ thử lại khi có thay đổi rõ về kho mẫu hoặc khi chứng minh được chiều dài hữu hạn đủ bộ tốt hơn từ cùng đầu vào.

Các bản khảo sát này chưa triển khai đủ toàn bộ đề xuất trong E2E_GAP_ANALYSIS. Dải theo loại chưa có pricing theo biến đối ngẫu, tách lớn–nhỏ chưa có nén sau khi chèn, tuần hoàn chưa có đối xứng p2. Kết quả dùng để chọn bước sửa cụ thể, không bác bỏ toàn bộ các họ phương pháp.
Một seed trên 25 ca đã được phân tích không chứng minh trần tối ưu hoặc điểm BTC1000. Không ghép best-of giữa các lượt thành một kết quả solver mới.

## Tái lập phần phân tích

Chỉ đọc artifact đã lưu. Đối chiếu đủ 125 job duy nhất, input SHA, seed, budget, CPU, checker, trạng thái, số bộ được chấm và tổng trọng số 1. Không chạy lại solver hay sửa mặc định.
[Cấu hình](../../experiments/phase0/README.md) · [Kế hoạch](../../experiments/phase0/plan.json) · [Mã tính](../../experiments/phase0/final_audit.py) · [Rows](rows.jsonl) · [Tổng hợp JSON](summary.json).
