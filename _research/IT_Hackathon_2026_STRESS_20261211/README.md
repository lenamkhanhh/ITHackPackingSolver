# Stress riêng · kết quả 120s

**Hoàn tất: 12 input × 2 seed × 2 cách = 48 lượt hợp lệ.** Corpus chuẩn là **[v2](./v2/DATA_PLAN.json)**. Input v1 ở thư mục gốc được giữ làm lịch sử; không dùng nguyên bộ đó để bench mới. Không sửa train, checker hoặc hai solver.

Geometry thắng 2 cặp, hòa 22, thua 0; tổng WA giảm **1,4281%**. Hai lần thắng đều ở `needles`: **68 so với 63 bộ**, WA giảm **33,9669%**. Chưa đủ để thay current mặc định. [Kết quả](./RESULTS.md).

## Corpus và QA trước bench

Mọi tấm 6000 × 1500 mm, khe 1 mm; được quay, cấm lật. Stress tổng hợp riêng, không phải augment train hay nhãn BTC.

| Input | Nội dung | Tối ưu đã chứng minh | Witness |
|---|---|---:|---:|
| gap_exact | Hai chữ nhật toàn chiều rộng, vừa khe 1 mm | 1 | 1 |
| gap_impossible | Hai nửa tấm không còn khe | 0 | 0 |
| circle_boundary | Tròn bán kính 750, tâm cùng một hàng | 3 | 3 |
| circle_oversize | Đường kính 1502 mm | 0 | 0 |
| mixed_curves | Tròn và polygon lõm | chưa biết | 2 |
| star128 | Sao lõm 128 đỉnh | chưa biết | 2 |
| star256 | Sao lõm 256 đỉnh | chưa biết | 2 |
| concave | Mảnh L/U | chưa biết | 1 |
| rotated_chiral | Mảnh L không đối xứng, quay hệ tọa độ 37° | 1 | 1 |
| needles | Mảnh dài mỏng | chưa biết | 2 |
| demand_skew | Một lớn và 39 nhỏ/bộ | chưa biết | 1 |
| max30_40 | 30 loại, 40 mảnh/bộ | chưa biết | 1 |

[QA v2](./v2/CORPUS_QA.json): 12 witness + output rỗng, 13 output sai có loại lỗi kỳ vọng, 5 input cấu trúc sai. Reviewer riêng kiểm cấu trúc, diện tích, biến đổi cứng và khoảng cách mọi cặp; checker gốc chạy cả indexed/exhaustive. Thêm một input 7 chữ số thập phân: parser cũ chấp nhận nhưng gate định dạng riêng từ chối. Cả 12 input v2 qua gate tối đa 6 chữ số.

Review nội bộ có bằng chứng, không phải chứng nhận BTC/người kiểm duyệt bên ngoài. Một phần dùng chung GEOS nên không hoàn toàn độc lập về thư viện. Bảy tối ưu vẫn `null`; witness chỉ là cận dưới và không đưa vào solver.

## Đính chính v1

Sau 48 lượt v1, đối chiếu đề phát hiện ba input `star128`, `star256`, `rotated_chiral` quá 6 chữ số thập phân. [QUARANTINE](./QUARANTINE.json) loại **toàn bộ 12 lượt** của chúng bất kể điểm. V2 làm tròn hai sao và dựng lại L với inset 0,001 mm tránh lỗi sát biên; review/khóa hash trước khi chạy bù đủ 12 lượt, cùng host/seed/budget/cách.

Chín input còn lại giữ đúng bytes nên dùng lại đủ 36 lượt. Tập chính = **36 giữ nguyên + 12 chạy bù**; tổng thực thi timed 60, có 12 v1 bị loại vẫn giữ raw. [Lineage](./remote_reports/final_analysis/LINEAGE.json) ghi nguồn từng hàng. Không gộp 60 lượt thành điểm chính.

## Công bằng và bằng chứng

- Hard120, ba logical CPU `[0,1,2]`, roots `42,314159`. Không đổi tham số/controller, dự phòng thời gian vẫn giữ nguyên.
- Bốn lượt mỗi input tuần tự cùng VM, xoay thứ tự phương pháp. acc5 CPU Xeon 2,00 GHz; acc1 CPU draft Xeon 2,20 GHz. Cùng Python 3.13.16 và package pins. Không so tốc độ tuyệt đối giữa host.
- Checker SHA256: `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`.
- Freeze solver/binary/harness/input/QA trước chạy. Timeout/lỗi vẫn là thất bại, không cứu output bằng witness hoặc sửa sau deadline.
- Verify SHA toàn bộ 7 raw collection; chấm lại 48 output với input v2 bằng indexed và exhaustive. [Xác minh](./FINAL_VERIFICATION.json).
- RED/GREEN trên Kaggle: **10 test pass**, 303 statements / 4 uncovered (**98,68%**). Laptop chỉ sửa source/docs, copy/hash/API/Git, không solver/test/build.

## Tìm file / chạy lại

- `v2/`: corpus hiện tại, witness/negative/QA/plan/freeze.
- `artifacts/stress120_shard0..3`: 48 raw v1, 12 hàng bị loại ghi rõ trong lineage.
- `artifacts/stress_v2_*`: 12 raw chạy bù.
- `remote_reports/final_analysis`: SUMMARY/ROWS, lineage, 48 verdict cuối, seal/manifest phân tích. Đây là bản mỏng; canonical manifest mô tả cả cây tái tạo chứ không phải mọi file nằm tại đây.
- Raw thật ở `artifacts/{origin_shard}/{origin_run}` theo ROWS. `finalize_v2.py` tái tạo canonical/chấm lại từ 7 raw collection; `analyze.py` thống kê, không gọi solver.
- [Lệnh/kiểm tra](./COMMANDS.md), [ledger](./JOBS.json), [spec và đính chính](./REVIEW_SPEC.md).

Chỉ 12 hình dạng tổng hợp có chủ đích và hai seed; không dùng tỷ lệ này như kết quả toàn train, test ẩn hoặc tuyên bố SOTA.
