# Codex parallel — DỪNG DO CHẶN

Nhánh `codex/parallel-1` từ origin/main `40777b41d819c33b1502d0a2eb82d204cafbece0`; đã đọc README mới và spec trên máy, không commit spec hoặc docs/research/*.md chưa track.

| Việc | Trạng thái | Kết quả |
|---|---|---|
|1: thoát sớm từ BTC1000 | BLOCKED | Có1000 rows cuối (18812 bộ); thiếu metrics vòng1/excess/thời điểm đạt nghiệm |
|2: E0/E1/E2,30 dải T1 | CHƯA CHẠY | Dừng theo luật gặp chặn, không dựng lại dải |
|3: glibc/container/static | CHƯA CHẠY | Dừng theo luật gặp chặn, không build hay chạy binary |

Kiểm kê12 run trên6 geo-sweeps: chỉ artifact btc-*. Kiểm source đúng commit: runner xóa work mỗi ca và workflow chỉ upload rows, không giữ output.metrics.json/process.log. Tải artifact mẫu và log cũ xác nhận thiếu dữ liệu; không có metrics để ghép bảng excess hay mô phỏng X đáng tin cậy.
Không chọn X, không suy r2 vô ích từ final source, không giả định bộ mất=0. Chi tiết: [early_exit/ANALYSIS.md](../../results/early_exit/ANALYSIS.md), script và chứng cứ JSON kèm theo.
Cần metrics/event log gốc (n C2 vòng1, excess n+1, thời điểm đạt n cuối) từ một bản lưu khác để làm tiếp Việc1. Không tự chạy lại1000 ca hoặc mở input locked để bù dữ liệu.
Xác nhận:0 solver chạy laptop,0 solver mới trên Actions,0 build,0 workflow mới dispatch; không sửa solver/,checker/, main hay robust1; không commit .tmp_publish hoặc file spec chưa track; commit không attribution/co-author.
Đợt **chưa hoàn thành3 việc**, vì vậy không ghi dòng xác nhận “CODEX PARALLEL XONG” như thể đã hoàn tất. Đã dừng theo quy tắc chặn trong spec.
