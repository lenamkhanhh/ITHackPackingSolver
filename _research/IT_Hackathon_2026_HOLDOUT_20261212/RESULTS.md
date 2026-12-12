# Holdout 12/12/2026: final_solver trên 100 input chưa dùng để tune

GitHub Actions [run 48976795688](https://github.com/lenamkhanhh/ITHackPackingSolver/actions/runs/48976795688), 20 job song song, Ubuntu 24.04, **2 CPU/job**, hard 120 s, checker giữ nguyên. 100 input chọn phân tầng theo diện tích bộ (5 × 20, seed 20261212), loại 40 input đã dùng ở các đợt trước (`PLAN.json`). Dataset BTC commit `74dc598`.

- **100/100 hợp lệ**, lâu nhất 110,5 s. Dùng vải TB **79,86%**.
- So với kết quả 1.000 test đã công bố của repo Vinh (GitHub Actions, khác máy và khác số CPU, nên chỉ để tham khảo): tổng số bộ **1.791 → 1.839**, vải thừa **−9,46%** (CI 95% bootstrap theo ca [−11,67; −7,24]), hơn/bằng/kém **48/50/2**.

| Nhóm diện tích bộ | Số bộ Vinh → mình | Vải thừa | Hơn/bằng/kém |
|---|---|---:|---|
| 0 (bộ nhỏ nhất) | 587 → 601 | −9,08% | 12/8/0 |
| 1 | 418 → 433 | −12,80% | 16/3/1 |
| 2 | 344 → 350 | −6,65% | 7/12/1 |
| 3 | 260 → 269 | −11,80% | 9/11/0 |
| 4 (bộ lớn nhất) | 182 → 186 | −6,94% | 4/16/0 |

Mức dùng vải trên dữ liệu chưa thấy (79,86%) bằng hoặc cao hơn trên 36 ca đã tune (79,34%), nên chưa thấy dấu hiệu overfit. Chưa có bản `current` cũ chạy cùng máy trên 100 input này.
