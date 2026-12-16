# FE-PACE và phân bổ thời gian C1

**16/12/2026 · 120 job · 223 ca · 669 lượt.** Mỗi ca chạy ba cấu hình trên cùng runner, seed 42, 3 CPU, giới hạn 120 giây. Tập dev gồm 200 ID chẵn đầu tiên thuộc BTC790 sau khi loại 133–382. Có 10 ca trùng giữa dev và 33 ca tham chiếu. Mỗi ca trùng chỉ chạy một lần cho từng cấu hình. Không cộng kết quả hai tập.

- A dùng main be1ceda với Sparrow musl, mốc kết thúc C1 ở giây 60.
- C thêm thoát sớm khi dải n+1 dư trên 1% và ghi lại thời điểm FE-PACE đề xuất dừng.
- D như C, chuyển mốc kết thúc C1 đến giây 72. Hạn C3 và hạn hoàn thiện vẫn là 103 và 107 giây.

## 200 ca phát triển

| Bản | Bộ | Hợp lệ | Giây TB | p50 | p99 | Max | Thoát sớm |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 3743 | 200 | 99.86 | 99.39 | 103.46 | 104.38 | 0 |
| C | 3749 | 200 | 68.16 | 59.76 | 103.46 | 104.39 | 160 |
| D | 3752 | 200 | 78.64 | 71.95 | 102.75 | 103.52 | 154 |

| So sánh | Δ bộ | CI 95% | Thắng / hòa / thua | Giây tiết kiệm mỗi ca |
|---|---:|---|---|---:|
| C − A | 6 | [0, 12] | 8 / 190 / 2 | 31.70 |
| D − A | 9 | [2, 16] | 11 / 187 / 2 | 21.22 |
| D − C | 3 | [-3, 9] | 6 / 191 / 3 | -10.48 |

## 33 ca tham chiếu

| Bản | Bộ | Hợp lệ | Giây TB | p50 | p99 | Max | Thoát sớm |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 687 | 33 | 99.84 | 98.73 | 103.45 | 103.46 | 0 |
| C | 690 | 33 | 67.45 | 59.81 | 103.23 | 103.46 | 27 |
| D | 688 | 33 | 78.15 | 71.81 | 103.16 | 103.52 | 26 |

| So sánh | Δ bộ | CI 95% | Thắng / hòa / thua | Giây tiết kiệm mỗi ca |
|---|---:|---|---|---:|
| C − A | 3 | [0, 7] | 3 / 30 / 0 | 32.39 |
| D − A | 1 | [0, 3] | 1 / 32 / 0 | 21.68 |
| D − C | -2 | [-5, 0] | 0 / 31 / 2 | -10.71 |

## Quyết định trên tập dev

Điều kiện so với A gồm Δ ≥ −2 bộ, cận dưới CI ≥ −5, tiết kiệm ≥ 25 giây/ca, p99 ≤ 105 giây, mọi ca hợp lệ. Cần đủ log nén và không có lần dừng nhầm để cân nhắc dừng theo tốc độ. CI lấy mẫu lại theo ca 10.000 lần, seed 0.

- **C đạt**. Đọc được log 40/40 ca chạy C3. Có 17 đề xuất dừng, 0 lần vẫn đạt mục tiêu sau đề xuất. Thời gian giả định 67.83 giây/ca, tiết kiệm thêm 0.33 giây/ca.
- **D chưa đạt**. Đọc được log 46/46 ca chạy C3. Có 32 đề xuất dừng, 0 lần vẫn đạt mục tiêu sau đề xuất. Thời gian giả định 77.81 giây/ca, tiết kiệm thêm 0.83 giây/ca.

FE-PACE chỉ mô phỏng. Log Sparrow ghi theo giây nguyên, nên một lần nén thành công ở giây t được tính từ t+1. Trừ phần đệm hai bên trước khi so với chiều dài tấm. Từ giây thứ 6 của C3, lấy tốc độ trung bình 6 giây gần nhất. Đề xuất dừng khi phần dư vượt (giây còn lại + 3) × max(3, 2 × tốc độ). Thời gian giả định lấy giá trị nhỏ hơn giữa thời gian thật và mốc đề xuất cộng 3 giây hoàn thiện. Việc giảm thời gian thực đo đến từ điều kiện 1%, không thể quy cho FE-PACE.

## Tái kiểm tra

Trên be1ceda, áp dụng `git apply results/fe_pace/pace_shadow.patch` rồi thêm `--early-exit-excess 0.01` để có C. Áp dụng tiếp `git apply results/fe_pace/c1_72.patch` để có D. Các bản vá chưa được áp dụng vào main.

[lenamkhanhh](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49738238335) · [KenGieth](https://github.com/KenGieth/geo-sweeps/actions/runs/49738440713) · [lenamkhanh070820072-cloud](https://github.com/lenamkhanh070820072-cloud/geo-sweeps/actions/runs/49738475002) · [thegayaic-cpu](https://github.com/thegayaic-cpu/geo-sweeps/actions/runs/49738515644) · [user07080403-lab](https://github.com/user07080403-lab/geo-sweeps/actions/runs/49738577676) · [wibulord2k7](https://github.com/wibulord2k7/geo-sweeps/actions/runs/49738754676)

## Đối chiếu với Minh v16

Ở lượt cũ trên 33 ca × 3 lần, đội đạt trung bình 690,33 bộ và Minh đạt 698,67. Xét trung bình từng ca, đội thắng 1, hòa 17 và thua 15. Trong 15 ca đó, 4 ca thua cả ba lần, 3 ca thua hai lần và 8 ca thua một lần. Trên chính nhóm 15 ca này, lượt mới đo A/C/D được 350/353/351 bộ. C tăng một bộ ở mỗi ca 000000, 000325 và 000950 so với A. Trong bốn ca thua cả ba lần, C đạt mốc lịch sử của Minh ở 000325. Ba ca 000125, 000375 và 000825 vẫn thiếu một bộ. D không giúp thêm ở ba ca này. Đây là đối chiếu lịch sử, không phải lượt chạy mới của Minh.

**Khuyến nghị.** Giữ C1 ở mốc 60 giây. C là ứng viên cho ưu tiên tốc độ. Khoảng tin cậy của C − A chạm 0, nên chưa kết luận thoát sớm làm tăng số bộ. Không bật dừng theo tốc độ nén. Không đổi mặc định khi chưa được duyệt.
