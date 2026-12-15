# Phân tích thoát sớm — BLOCKED, chưa đủ dữ liệu

Mốc: origin/main `40777b41d819c33b1502d0a2eb82d204cafbece0`; nhánh `codex/parallel-1`. Chỉ phân tích kết quả đã lưu; không chạy solver.
Đọc `BTC790_FIX_ROWS.jsonl` và `BTC210_ROWS.jsonl`: đủ1000 dòng parity_i1, tổng18812 bộ, wall TB99,657s. Chỉ dùng metadata của lượt đã được team chạy; không mở input test_locked, không ghi phân tích từng ca khóa.

## Bằng chứng về dữ liệu thiếu

- Kiểm kê12 run BTC790/BTC210 trên6 repo: toàn bộ artifact chỉ mang tên `btc-*`, còn hạn; danh sách đầy đủ trong [artifact_inventory.json](artifact_inventory.json).
- Workflow đúng commit của lượt BTC790/BTC210 chỉ upload `btc_*.jsonl` (dòng149). Batch runner xóa `work_base` sau từng ca; cả `output.metrics.json` và `process.log` không được upload. Xem [retention_proof.json](retention_proof.json), gồm commit/hash/dòng source.
- Artifact mẫu `btc-btc790-b000` tải về chỉ chứa `btc_btc790_b000.jsonl`. Log Actions của run49551502253 có380 dòng tiến độ cho190 cặp, không chứa metrics C2/excess; child stdout đã ghi vào process.log bị xóa. Xem [stdout_retention_check.json](stdout_retention_check.json).
- Rows còn final n/source_stage/c3_ran/timings; thiếu n sau C2 vòng1, excess dải n+1 vòng1, thời điểm đạt final n. `c2_s` là thời lượng, không mã hóa số bộ; final source `c2_blocks` không phân biệt vòng1/vòng2.
- Có590 dòng chứa thời lượng c1_r2; không thể suy rằng r2 thêm0 bộ. Cũng không thể dùng final source C3 để suy chính xác số bộ tăng so với vòng1. Các số vòng nhỏ trong spec không thay cho metrics1000.

## Bảng được yêu cầu

| Excess sau vòng1 | Số ca | Ca cuối tăng | Tổng bộ tăng |
|---|---:|---:|---:|
| ≤0,5% | N/A | N/A | N/A |
| 0,5–1% | N/A | N/A | N/A |
| 1–2% | N/A | N/A | N/A |
| >2% | N/A | N/A | N/A |

| Thoát nếu excess>X | Bộ mất/1000 | Wall TB mới | Ca xong<65s |
|---|---:|---:|---:|
| 0,5% | N/A | N/A | N/A |
| 1% | N/A | N/A | N/A |
| 1,5% | N/A | N/A | N/A |
| 2% | N/A | N/A | N/A |

**Khuyến nghị X: chưa chọn.** Cần bản sao metrics/event log gốc có3 trường n_vòng1/excess/thời điểm, hoặc một nguồn đã lưu tương đương. Không dựng lại bằng chạy BTC1000 vì Việc1 cấm solver và ca khóa không được chạy lại trong giao việc này.
Script [analyze.py](../../experiments/early_exit/analyze.py) kiểm tra schema/đủ1000 dòng/hash và xuất giá trị thiếu thành null trong [analysis.json](analysis.json); không bịa counterfactual hoặc coi N/A là0.
Đã chạy: inventory/read-only API12 run, đọc source workflow/batch runner đúng commit, tải1 artifact rows mẫu và log cũ, `python experiments/early_exit/analyze.py --out results/early_exit/analysis.json`;0 solver/0 Actions mới.
Theo luật spec “Gặp chặn thì dừng và báo”, dừng toàn bộ đợt tại đây. Việc2/Việc3 chưa chạy, không đổi solver/checker/mặc định, không đụng main hoặc robust1.
