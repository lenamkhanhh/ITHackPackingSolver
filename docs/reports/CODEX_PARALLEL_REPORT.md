# Codex Parallel 1 · 16/12/2026

Nhánh `codex/parallel-1` từ `40777b4`. Không sửa solver, checker, mặc định, main hoặc robust1. Không đọc input locked, không chạy lại BTC1000. Tất cả lượt native chạy trên Actions.

## 1. [Thoát sớm](../../results/early_exit/ANALYSIS.md) · 11c877c

139 lượt I1 và 73 lượt parity cũ. Ở I1, X = 1% mất ít nhất 1 bộ đã thấy trên DEV40. X = 2% ước giảm wall TB 101,05 → 77,52 s nếu bỏ r2.
77 lượt chưa biết số bộ trước r2. Không xác nhận mất 0 bộ và không suy ra số trên BTC1000. Đã đề xuất lưu incumbent, excess và mốc thời gian theo pha, chưa cài.

## 2. [Nén C3](../../results/c3_exact/SUMMARY.md) · 83c8ef9

E0/E1/E2 vừa 4/6/7 trên nhóm 19, 4/6/8 trên toàn bộ 30 dải. Mỗi bản hợp lệ 26/30, trượt cổng 95% toàn mẫu. CI 95% của cả hai chênh lệch mm chứa 0.
Chỉ 1 trong 8 ca vừa của E2 dùng hình chính xác. Không đủ bằng chứng để quy mức tăng cho restart.
Loạt đầu có 3 job ghi JSON dở nên đo lại trọn bộ. Dùng wall nén như T1, tối đa 44,59 s. Nếu tính cả chấm, tối đa 46,09 s.

## 3. [Binary portable](../../results/portable_bin/SUMMARY.md) · 9daa149

Ubuntu 20.04, main rơi về shelf 24/20 bộ, portable lên C2 30/23. Sparrow tĩnh musl, hai binary PS giảm yêu cầu symbol glibc 2.38 → 2.25.
36/36 lượt qua checker và margin. Mười cặp trên Ubuntu 24.04 đều trong ±1 bộ, tổng 209 → 209. Chỉ lưu binary mới ở [artifact mã hóa](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49605705908).

## Vận hành

Sáu repo geo-sweeps. Lượt đầu trên lenamkhanhh có 8 job C3 chồng 1 job build từ 17:44:09 đến 17:46:13 UTC ngày 15/12, vượt giới hạn tổng một job. Đợt sau giảm C3 xuống 7 và chờ đủ chỗ trước khi gửi matrix.
[Hướng dẫn tái lập](../../experiments/portable_bin/README.md) và [danh sách thay đổi](https://github.com/lenamkhanhh/ITHackPackingSolver/compare/40777b4...codex/parallel-1). Không đưa input rõ lên repo public.

CODEX PARALLEL XONG
