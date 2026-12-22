# Phase 0 — 25 ca BTC, năm cách tìm kiếm

Mỗi lượt có 1.800 giây, ba CPU, seed 42 và checker gốc.
Đây là khảo sát trên mẫu phân tầng đã dùng dữ liệu BTC cũ để phân nhóm.
Mỗi phương án chạy trên runner riêng. Tốc độ chỉ dùng tham khảo.

| Phương án | Hợp lệ | Bộ | Phủ TB | Phủ có trọng số BTC | Thắng / hòa / thua |
|---|---:|---:|---:|---:|---|
| hybrid | 25/25 | 514 | 83.6092% | 83.5520% | 0/25/0 |
| continuous_tile | 25/25 | 510 | 82.8244% | 82.7543% | 0/21/4 |
| coarse_to_fine | 25/25 | 435 | 73.7056% | 74.8839% | 0/4/21 |
| columns | 25/25 | 387 | 65.2814% | 65.4093% | 0/0/25 |
| periodic | 25/25 | 481 | 78.8783% | 78.8402% | 0/7/18 |

Điểm có trọng số cao nhất trong lượt này thuộc hybrid.
Đọc thêm từng ca và kiểm tra các ca giảm trước khi chọn hướng phát triển.
Một seed trên 25 ca chưa chứng minh điểm toàn BTC1000 hoặc trần tối ưu.

[Cấu hình và giới hạn](../../experiments/phase0/README.md)
