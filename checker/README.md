# Checker độc lập và benchmark dùng chung

Đọc [đặc tả](SPEC.md), [kiểm duyệt từng ca](CORPUS_REVIEW.md) và [kết quả benchmark](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/7f06be0c3970ec7e5c3c691ac558ce9ccb83ae04/_research/IT_Hackathon_2026_CHECKER_20261210/BENCHMARK_RESULTS.md).

Mã ở đây dùng lại Shapely/GEOS, NumPy và psutil. Hai solver mạnh và binary đã tải ở thư mục research trước được dùng nguyên trạng. Không import checker cũ để chấm kết quả.

## Kiểm tra output bất kỳ

Từ thư mục này, chạy PowerShell:

```powershell
python checker.py `
  --input ..\IT_Hackathon_2026_20261205\sources\ITHackathon\train\set_000000.json `
  --output ..\IT_Hackathon_2026_E2E_20261210\artifacts\paired_40s_v2\sparrow\set_000000.json `
  --report artifacts\my_verdict.json
```

Thêm `--exhaustive` để xét mọi cặp thay vì dùng spatial index. Exit 0: output hợp lệ; 1: output sai; 2: input hoặc lời gọi lỗi. Checker không tự sửa tọa độ, bỏ mảnh sai hoặc cứu bộ dở dang.

Để thử ngay bằng một ca chuẩn:

```powershell
python checker.py --input corpus\files\circle_gap_exact\input.json --output corpus\files\circle_gap_exact\output.json
python checker.py --input corpus\files\circle_touch\input.json --output corpus\files\circle_touch\output.json
```

Ca đầu phải hợp lệ; ca thứ hai phải báo GAP và exit 1. Mỗi thư mục có expected.json giải thích đáp án. Một số output.json cố tình sai cú pháp/NaN để kiểm tra parser; đọc nhãn trước khi dùng.

## Kiểm duyệt lại trước benchmark

```powershell
python build_corpus.py
python qualify.py
python export_corpus.py
```

Corpus nguồn ở `corpus/cases.json`; bản có dấu kiểm duyệt ở `corpus/reviewed_cases.json` và CSV. `qualify.py` chạy đối chiếu oracle, pytest, coverage, rồi xuất `artifacts/qa_gate.json`. Benchmark từ chối chạy nếu checker, corpus hoặc mã harness thay đổi sau bước kiểm duyệt.

`export_corpus.py` xuất 61 bộ input/output/expected riêng ở corpus/files và đọc lại từng file để xác minh; index và hash ở corpus/file_index.json.

## Chạy benchmark

```powershell
python benchmark_fair.py --budget 40 --name my_fair_run
```

Mỗi tên thư mục phải mới; không ghi đè kết quả cũ. Kế hoạch được lưu trước khi chạy, cùng SHA input/checker/solver/binary, CPU affinity, version package và lịch phương pháp. Chạy tuần tự, cùng ba CPU logic, cùng budget 40s và cùng seed trong mỗi nhóm so sánh. Baseline được phép kết thúc sớm.

48 lượt: 6 ca BTC × 4 cách ở seed 42; 4 ca nhỏ có chứng minh tối ưu × 4 cách; hai ca BTC × 4 cách lặp seed 43. Sáu ca BTC là tập development đã quan sát từ nghiên cứu trước, không phải holdout/test ẩn.

Tên cấu hình cần đọc chính xác:

- `baseline`: baseline xếp hộp bao cũ.
- `packingsolver`: cùng baseline + controller tối đa 4 lượt PackingSolver.
- `sparrow`: cùng baseline + controller tối đa 4 lượt Sparrow.
- `portfolio`: cùng baseline + 1 PackingSolver và tối đa 3 Sparrow.

Đây là benchmark các pipeline đã ghép, không phải so hai thư viện nguyên bản ở cấu hình tối ưu của từng tác giả. Sparrow được đặt 3 worker; mọi tiến trình cùng giới hạn CPU affinity. Số thread mặc định nội bộ PackingSolver chưa bị sửa.

## Đọc artifact

- `artifacts/fair_40s_v2/plan.json`: dữ liệu/cấu hình/phiên bản đã khóa trước chạy.
- `results.json`, `results.csv`: điểm đã chấm độc lập, thời gian solver và thời gian chấm riêng.
- Từng case/method/seed: `output.json`, `judge.json`, `process.log` và trace solver.
- `COMPLETED.json`: chỉ có khi lịch chạy kết thúc đầy đủ.
- `artifacts/corpus_audit.json`, `qa_gate.json`, `pytest.xml`, `coverage.json`: bằng chứng kiểm duyệt trước benchmark.
- `artifacts/dataset_audit.json`: kiểm tra toàn bộ 1000 input, không phải chạy tất cả 1000 input qua solver.

Lượt khởi đầu `fair_40s` được giữ riêng và đánh dấu ABORTED sau khi bổ sung quy tắc JSON integer-valued numbers. Không trộn lượt này vào kết quả v2. Không sửa solver, seed hay thông số khe để làm đẹp bảng kết quả.

## Giới hạn

Đây là checker cục bộ theo đề, chưa đối chiếu checker BTC. Các test lớn chưa có nhãn tối ưu; kết quả solver chỉ là best-known của lần chạy, với provenance. Bốn ca nhỏ có chứng minh tối ưu riêng. Peak RAM không được đo. Seed cố định vẫn có thể cho kết quả khác do nhiều luồng và dừng theo thời gian.

Môi trường hiện tại có sẵn NumPy 2.3.5, Shapely 2.1.2, psutil 7.2.2, pytest 9.1.1, coverage 7.15.2. Solver dùng venv cũ có spyrrow 0.10.0; manifest môi trường nằm trong plan. Không cài thêm package hay tải lại binary trong nhiệm vụ này.
