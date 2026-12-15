# Thoát sớm sau C2 vòng 1

**Đề xuất thử X = 2% nếu ưu tiên giữ số bộ. Chưa bật mặc định.** Trên 139 lượt I1, ngưỡng này chỉ bỏ r2. Wall trung bình ước giảm từ 101,05 xuống 77,52 s. Không thấy mất ở các lượt đo được, nhưng 77/78 lượt bị cắt thiếu số bộ đầu r2. Chưa thể khẳng định an toàn.

## Mẫu và phương pháp

[Script](../../experiments/early_exit/sample.py) đọc REF33×3 và DEV40 tại `40777b4`, REF33 và DEV40 parity cũ tại `db30f6c`. [Dữ liệu](sample.json) tách từng bảng, ca và seed. REF lặp seed, DEV có cả ca ngoài BTC. Không cộng hai phiên bản hay ngoại suy ra BTC1000.

Với excess > X, ước wall = wall_seconds − timings.c3_s. Pha này đã chứa r2, không trừ hai lần. Ước lượng hơi lạc quan vì bỏ cả thời gian tính excess và giả định chi phí ghi cuối giữ nguyên. Ba lượt thiếu excess mỗi phiên bản giữ nguyên wall và n.

Ở I1, lấy target đầu C3 trừ 1. Target r2 lại được ghi **sau** khi ghép lại nên không dùng để suy n đầu. Với parity cũ dùng r1 cùng r1_plus1 nếu có, giữ baseline khi là nguồn cuối. 37 lượt r2 cũ không thấy tăng theo cách này. Ước điểm I1 giả định 77 lượt chưa biết cũng không tăng. Nếu một lượt trong đó tăng k bộ, cộng k vào mất ở **mọi** X.

| Excess | I1 lượt | Có tăng / bộ thêm quan sát | Chưa rõ | parity cũ lượt | Có tăng / bộ thêm |
|---|---:|---:|---:|---:|---:|
| ≤0,5% |17|9 / 9|0|6|2 / 2|
| (0,5%, 1%] |15|2 / 2|0|16|1 / 2|
| (1%, 2%] |26|1 / 1|0|11|0 / 0|
| >2% |78|0 / 0|77|37|0 / 0|

| X | I1 cắt | Mất ước tính REF99 + DEV40 | Wall TB (s) | <65 s | parity cũ mất / wall TB (s) / <65 s |
|---|---:|---:|---:|---:|---:|
|0,5%|119|1 + 2|63,89|122/139|2 / 59,43 / 68/73|
|1%|104|0 + 1|68,89|107/139|0 / 67,20 / 53/73|
|1,5%|92|0 + 1|72,87|95/139|0 / 69,26 / 49/73|
|2%|78|0 + 0|77,52|81/139|0 / 72,86 / 42/73|

Ở DEV40, `lt_luoi_tron_042` dư 1,5386%, lên 16 → 17. Cắt 1,5% mất bộ này như 1% mà chậm hơn. Nếu giữ r2 và chỉ cắt C3 khi dư >1%, wall I1 ước 92,42 s, mất 1 bộ quan sát. Wall cũ trước cắt 90,57 s trên 73 lượt parity.

## Đề xuất ghi metrics cho lượt sau (chưa cài)

Ghi vào mỗi row trước khi xóa work dir, kèm phiên bản schema, commit, case, seed, budget và trạng thái thoát. Lưu riêng incumbent đã kiểm hợp lệ sau baseline, C2 r1 kể cả plus1, sau r2 và mỗi C3. Mỗi mốc có n, thời gian monotonic từ đầu, margin, source và lý do bỏ qua. Ghi target và excess chưa làm tròn **trước** quyết định r2/C3, thời điểm đầu đạt n cuối, wall thực, thời gian ghi file. Cho giá trị thiếu là null kèm lý do, kiểm schema khi gom shard.

## Vì sao không dùng BTC1000

- Kiểm kê12 run BTC790/BTC210 trên6 repo: toàn bộ artifact chỉ mang tên `btc-*`, còn hạn; danh sách đầy đủ trong [artifact_inventory.json](artifact_inventory.json).
- Workflow đúng commit của lượt BTC790/BTC210 chỉ upload `btc_*.jsonl` (dòng149). Batch runner xóa `work_base` sau từng ca; cả `output.metrics.json` và `process.log` không được upload. Xem [retention_proof.json](retention_proof.json), gồm commit/hash/dòng source.
- Artifact mẫu `btc-btc790-b000` tải về chỉ chứa `btc_btc790_b000.jsonl`. Log Actions của run49551502253 có380 dòng tiến độ cho190 cặp, không chứa metrics C2/excess; child stdout đã ghi vào process.log bị xóa. Xem [stdout_retention_check.json](stdout_retention_check.json).
- Rows còn final n/source_stage/c3_ran/timings; thiếu n sau C2 vòng1, excess dải n+1 vòng1, thời điểm đạt final n. `c2_s` là thời lượng, không mã hóa số bộ; final source `c2_blocks` không phân biệt vòng1/vòng2.
- Có590 dòng chứa thời lượng c1_r2; không thể suy rằng r2 thêm0 bộ. Cũng không thể dùng final source C3 để suy chính xác số bộ tăng so với vòng1. Các số vòng nhỏ trong spec không thay cho metrics1000.
