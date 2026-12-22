# Phase 0 — đối chiếu 24 ca đã hoàn tất

Đã thu 120/125 lượt, đủ 24/25 ca có cả năm phương án. Ca còn lại là set_000510.
Mọi con số bên dưới chỉ dùng cùng 24 ID hoàn tất, mỗi ca đúng một lần mỗi bản.
Seed 42, ba CPU, 1.800 giây. Các phương án chạy trên runner riêng.
Chưa có kết luận cuối cho 25 ca hoặc BTC1000. Không thay mã giữa đợt đo.

## Năm phương án trên cùng 24 ca

| Phương án | Bộ | Phủ TB | Δ bộ so V1 | Thắng / hòa / thua |
|---|---:|---:|---:|---|
| hybrid | 480 | 83.5411% | +0 | 0/24/0 |
| continuous_tile | 476 | 82.7236% | -4 | 0/20/4 |
| coarse_to_fine | 411 | 74.2695% | -69 | 0/4/20 |
| columns | 361 | 65.2853% | -119 | 0/0/24 |
| periodic | 450 | 78.9264% | -30 | 0/7/17 |

Cả 120 kết quả đều hợp lệ và đạt margin. Khe nhỏ nhất 1.013564 mm, thời gian lớn nhất 1786.85 giây.
Phủ TB cho mỗi ID trọng số bằng nhau. Điểm có trọng số phân tầng được lưu riêng trong PARTIAL_ANALYSIS.json, chuẩn hóa trên phần đã thu. Nhóm cuối hiện chỉ có bốn ca.

## So theo nhóm số bộ

| Nhóm | Ca | V1 | Ô liên tục | Tách lớn–nhỏ | Dải theo loại | Tuần hoàn |
|---|---:|---:|---:|---:|---:|---:|
| ≤10 | 5 | 49 | 48 | 46 | 42 | 47 |
| 11–15 | 5 | 64 | 64 | 60 | 53 | 62 |
| 16–20 | 5 | 93 | 92 | 86 | 74 | 88 |
| 21–30 | 5 | 124 | 122 | 110 | 91 | 114 |
| ≥31 | 4 | 150 | 150 | 109 | 101 | 139 |

## Các ca giảm và nguyên nhân có bằng chứng

**Ô xoay liên tục gần V1 nhất.** Bản này không thắng ca nào, hòa 20 và thua bốn. set_000987 mất 10→9, set_000702 mất 19→18, set_000277 mất 23→22, set_000134 mất 28→27. Trong chính lượt V1, nhánh ô rời rạc đều đã đạt lần lượt 10/19/23/28. Vì vậy chênh lệch không chỉ do thiếu nhánh 2A. Cấu hình mới đồng thời đổi tập góc, số CPU của nhánh ô, lại chạy trên máy khác. Chưa thể quy riêng lỗi cho xoay liên tục. Nên thử rời rạc rồi liên tục từ cùng ô nếu làm đợt mới.

**Tách lớn–nhỏ bị giới hạn rõ bởi lịch dựng.** set_000352 từ xếp hàng bảy bộ lên 23, vẫn kém V1 38. Log ghi 17 lần dựng khung, 16 lần tăng số bộ và không lần nào báo chèn mảnh bị chặn. Lần cuối tăng ở giây 1.726. set_000632 tăng từ chín lên 27, còn V1 đạt 37, có 18 lần tăng và không lần chèn bị chặn. Thuật toán mất gần toàn ngân sách để đi lần lượt từ n thấp lên n cao. Đây là hạn chế của bản thí nghiệm em triển khai. Không dùng mức giảm này làm bằng chứng ý tưởng tách lớn–nhỏ hết tiềm năng. Toàn mẫu vẫn có 99 lần chèn bị chặn, nên cả cách đặt mảnh nhỏ cũng cần xem lại.

**Dải theo loại thua cả 24 ca.** Nặng nhất set_000632 là 37→22, set_000240 là 37→24, set_000382 là 38→27. Ở set_000632 có 148 lần sinh cột. Lần MILP cuối trả status 0 cho mục tiêu 23 nhưng chương trình không nhận thêm bộ. Kho hiện chỉ gồm dải đơn loại và ghép nối tiếp, không có dải hỗn hợp hoặc pricing theo biến đối ngẫu. MILP giải được bài chọn số lượng không có nghĩa các dải ấy ngắn đủ để vừa tấm. Tạm xếp bản này cuối cùng.

**Bộ tối ưu tuần hoàn chưa tạo lần tăng nghiệm nào trên 24 ca.** Log có 285 lần tăng từ bước Sparrow dựng dải nhưng không có event incumbent với stage periodic. Những lần bộ tối ưu có kết quả trung gian vẫn phải trải ra tấm hữu hạn và qua checker. Đến nay không lần nào làm tăng điểm cuối. set_000134 giảm 28→25, ba ca nhiều bộ giảm 37→34, 37→34 và 38→35. Hiện dữ liệu ủng hộ việc đo riêng khả năng tối ưu chu kỳ từ cùng trạng thái trước khi cấp thêm thời gian.

## Hướng đáng đầu tư theo kết quả hiện tại

Giữ V1 làm mốc. Trong bốn bản thử, ưu tiên gần nhất là dựng ô rời rạc rồi cho xoay liên tục từ cùng một ô, vì bản ô liên tục hiện hòa 20/24 dù chưa kết hợp hai pha. Tiếp theo là sửa lịch tìm mục tiêu của tách lớn–nhỏ, tránh phải dựng lại toàn bộ ở mỗi lần tăng một bộ. Chỉ thử khi đã đăng ký một phép so mới. Chưa có hướng nào trong đợt này chứng minh tăng chất lượng so V1.

[Bảng từng ca giảm](PARTIAL_LOSSES.csv) · [Từng nhóm](PARTIAL_GROUPS.csv) · [Số liệu và log đếm lại](PARTIAL_ANALYSIS.json).
Ca cuối còn chạy. Đây là báo cáo tạm, không cộng số tốt nhất của các phương án thành một điểm solver.
