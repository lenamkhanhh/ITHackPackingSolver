# Bản mặc định 13/12/2026: `solve.py`

PackingSolver (controller `research_search/local_feasible`) + góc `hybrid` (mảnh thẳng trục giữ 0/180 của input, mảnh nghiêng canh theo hộp bao nhỏ nhất) + khe dựng 1,02 mm + xoay cực nhỏ ≤ 1e-6 rad (chống checker website báo sai cạnh song song) + engine 100 s, hậu xử lý 5 s.

```bash
python solve.py --input in.json --output out.json
```

## Đủ 1.000 ca BTC (GitHub Actions, Ubuntu 24.04, 3 CPU ghim/lượt, hạn ngoài 120 s, checker giữ nguyên)

| Chỉ số | Giá trị |
|---|---:|
| Hợp lệ / quá giờ | 1.000 / 0 |
| Tổng số bộ | **18.606** (TB 18,606) |
| Tổng vải thừa | **1,7716e9 mm²** |
| Dùng vải TB | **80,32%** |
| Thời gian TB / lớn nhất | 90,5 s / 92,4 s |
| Khe nhỏ nhất | 1,0196 mm |

So sánh (khác máy, chỉ tham khảo):

| | Tổng số bộ | Tổng vải thừa | Ghi chú |
|---|---:|---:|---|
| **Khánh, bản này** | **18.606** | **1,7716e9** | |
| dpvinh30092005 (tự báo) | 18.374 | 1,8714e9 | 60 s, 4 luồng, Windows |
| Vinh (team) | 17.958 | 2,0282e9 | GitHub Actions; so từng ca: Khánh hơn 598, bằng 402, kém 0 |

## Xác nhận theo cặp trên 100 ca holdout (cùng máy mỗi ca)

Bản này so với `final_solver` cũ (0/180, khe 1,0, 120 s): 1.842 → 1.850 bộ, vải thừa −1,58% (CI 95% [−2,98; −0,31]), hơn/bằng/kém 10/88/2.

Dòng kết quả: `full1000_rows.jsonl`, `confirm100_rows.jsonl`. Code chạy bench: repo `geo-sweeps` (workflow `confirm.yml`).
