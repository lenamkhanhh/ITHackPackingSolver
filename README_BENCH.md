# README BENCH · BOLT Wallpaper 2.6 Hybrid

**Hiệu suất gộp 85,9990% trên 10 đơn hàng chung kết.** Cả 10 đơn đều có 3 phương án qua trình kiểm tra của nhóm và hoàn tất trong 300 giây. Bảng dưới dùng phương án tốt nhất của từng đơn.

[GitHub Actions #51918592352](https://github.com/ChiThanh-07/IT-Hackathon-2026/actions/runs/51918592352) · [Mã nguồn 78e935d](https://github.com/ChiThanh-07/IT-Hackathon-2026/tree/78e935debd67bbba9d7a5ed04b72de115db4685f/bolt_final_26) · [Dữ liệu BTC](https://github.com/miqua2308/dataset-FinalHackathon/tree/988dae4f34e2b957d261f9e8d6a05b55343dd400) · [CSV gốc](bolt_final_26/benchmark_51918592352/summary.csv)

## Tổng hợp

| Chỉ số | Kết quả |
|---|---:|
| Đơn hợp lệ theo checker của nhóm | 10/10 |
| Hiệu suất gộp theo diện tích | **85,9990%** |
| Trung bình cộng hiệu suất từng đơn | 86,0693% |
| Trung vị | 86,098% |
| Đơn đạt ít nhất 85% | 7/10 |
| Tổng chiều dài vải đã dùng | 7.047,813 m |
| Vải thừa quy đổi theo khổ từng đơn | 988,926 m |
| Thời gian trung bình mỗi đơn | 294,465 giây |
| Thời gian dài nhất | 295,022 giây |
| Chỉ có nghiệm tạm khi hết giờ | 0/10 |

## Kết quả theo đơn hàng

| Mã hàng | Khổ (mm) | Sơ đồ | Bàn trải | Vải dùng (m) | Thừa (m) | Hiệu suất | Giây |
|---|---:|---:|---:|---:|---:|---:|---:|
| Z80252 | 1500 | 5 | 5 | 668,031 | 66,276 | **90,079%** | 295,022 |
| 282626 | 1500 | 5 | 5 | 676,012 | 74,688 | **88,952%** | 294,160 |
| IN51 | 1500 | 7 | 7 | 688,477 | 84,281 | **87,758%** | 294,434 |
| 44720 | 1500 | 5 | 5 | 688,874 | 86,214 | **87,485%** | 294,993 |
| 54304 | 1500 | 6 | 6 | 692,639 | 94,789 | **86,315%** | 294,006 |
| PPJ-QJM-002-100CT | 1500 | 3 | 3 | 696,836 | 98,385 | **85,881%** | 294,206 |
| 232161 | 1500 | 6 | 6 | 703,560 | 104,517 | **85,145%** | 295,016 |
| 228 | 1500 | 2 | 2 | 711,757 | 112,120 | **84,247%** | 294,130 |
| V3207-BLUE | 1500 | 6 | 6 | 727,421 | 126,943 | **82,549%** | 294,473 |
| 9968 | 1390 | 2 | 2 | 794,207 | 140,714 | **82,282%** | 294,207 |

## Đọc kết quả

- Z80252 đạt cao nhất với 90,079%. Hai đơn nên ưu tiên nghiên cứu là 9968 và V3207-BLUE vì hiệu suất thấp nhất và lượng vải thừa lớn nhất.
- Diện tích chi tiết toàn bộ đơn hàng là 9.016,446 m². Diện tích vải đã dùng là 10.484,357 m². Chia hai tổng này rồi nhân 100 để tính hiệu suất gộp. Mã 9968 có khổ 1.390 mm, chín mã còn lại có khổ 1.500 mm.
- Đã đối chiếu diện tích đa giác gốc nhân quantity và số lượng đặt từng cỡ với phần trăm của cả 10 dòng CSV. Kết quả hợp lệ được xác định bằng check.py của nhóm. Phép kiểm tra độ chồng lấn trong ngưỡng 0,01 mm là xấp xỉ. Đây là số liệu thực nghiệm nội bộ, chưa có xác nhận của BGK.
- Mỗi đơn có ba file phương án. CSV không thể hiện cả ba có khác nhau về tỷ lệ phối cỡ hay chỉ khác cách chia bàn. Xem distinct_layer_plans trong report.json của từng đơn.
- Lượt chạy chỉ xét free, mỗi mảnh được chọn 0° hoặc 180°. Chưa có kết quả cho fixed và set, cũng chưa có lượt đối chứng BOLT gốc trên cùng cấu hình.

## Tái lập

Mở [workflow](https://github.com/ChiThanh-07/IT-Hackathon-2026/actions/workflows/bolt_final.yml), chọn Run workflow trên main và chọn free. Để đối chiếu đúng phiên bản, dùng commit và dữ liệu đã liên kết ở đầu trang. Workflow dùng 10 máy Ubuntu song song, Python 3.12, seed 42, BOLT_THREADS=4. Không nhập trần số lớp, số bộ hoặc chiều dài bàn. Bỏ qua file phát triển dev3-105-pcs.json.

Mỗi tiến trình có tối đa 300 giây, dành 6 giây cuối cho hoàn tất và lưu nghiệm. Thời gian bảng đo tiến trình giải, không bao gồm cài đặt, biên dịch hay chấm độc lập sau khi kết thúc. Toàn workflow mất 5 phút 46 giây. Kết quả có thể thay đổi theo máy và lịch chạy đa luồng.

Trong Artifacts, tải bolt26-summary để lấy CSV và bảng tổng hợp. Các gói bolt26-btc-0 đến bolt26-btc-9 chứa plan_1.json, plan_2.json, plan_3.json, report.json và result.json.
