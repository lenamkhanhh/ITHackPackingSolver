# Nhật ký và phạm vi thay đổi

Thư mục làm việc: `D:\Code\Code\AIO\Code\ZaloAIC\_research\IT_Hackathon_2026_PS120_20261210`.
Mọi code/artifact mới nằm trong thư mục này. Không sửa checker, corpus, engine binary, pipeline reference hoặc benchmark cũ. Không cài package, không chạy GPU, không push/commit.
`git status --short --` được giới hạn ba đường dẫn liên quan; `git check-ignore` xác nhận thư mục research đang bị Git ignore. Không force-add. Các freeze/manifest SHA là checkpoint cục bộ, không phải commit Git.

## File nguồn và cấu hình đã tạo

- `solver.py`, `test_solver.py`: controller adaptive V1 và 13 test; khóa nguyên SHA từ trước evaluation A.
- `prepare_plan.py`, `dataset_plan.json`, `benchmark120.py`, `FROZEN_MODEL.json`: chọn/khóa 4 development +24 evaluation A và chạy cặp reference/V1.
- `summarize120.py`: tái chấm/kiểm chứng thí nghiệm V1; báo cáo lưu riêng tại `RESULTS_V1.md` và `artifacts/final_summary_v1.json`.
- `solver_frontier.py`, `test_frontier.py`: controller V2 tối đa sáu lượt và 8 test.
- `prepare_final_plan.py`, `final_plan.json`, `benchmark_final.py`, `freeze_frontier.py`, `FROZEN_FRONTIER.json`: thêm 12 input B chưa dùng, cân bằng thứ tự ba phương án trong từng nhóm CPU; V2 development riêng trên 4 input cũ.
- `summarize_final.py`: tái chấm tất cả output, kiểm tra hash/đủ lịch/deadline/điểm; chọn entrypoint và xuất `RESULTS.md`, `SELECTED_SOLVER.json`, `artifacts/final_summary.json`.
- `RECOMMENDED_SOLVER.json`: nhận định dùng mặc định sau benchmark, tách với người thắng theo quy tắc B. V1 đã khóa trước A/B nên tổng hợp 36 input cho kiểm tra độ ổn định; không gộp A cho V2. Không thay quy tắc xếp hạng B sau khi xem kết quả.
- `README.md`, `COMMANDS.md`: hướng dẫn và nhật ký; `artifacts_manifest.json`: hash artifact bền vững cuối đợt.
- `finalize_artifacts.py`: kiểm tra freeze và ghi manifest SHA cuối đợt.
- `inputs/`: 40 bản sao input byte-identical có SHA và nguồn trong các plan.
- `artifacts/`: qualification, coverage, plan, kết quả JSON/CSV, output, judge, metrics, log và chứng chỉ native; `.coverage*`, `.tmp*`, cache là file kiểm thử tạm.

## Lệnh thực thi chính

Các lệnh dưới chạy từ thư mục trên, trong PowerShell. `python` bên dưới là đúng interpreter có sẵn:

```powershell
$ps120Python = '..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe'
& $ps120Python -m pytest test_solver.py -q --basetemp .tmp_tests
& $ps120Python -m coverage run --source=solver -m pytest test_solver.py -q --basetemp .tmp_tests
& $ps120Python -m coverage json -o artifacts/coverage.json
& $ps120Python prepare_plan.py
& $ps120Python benchmark120.py --phase development --name development_v1
# FROZEN_MODEL.json được ghi sau development, trước evaluation A.
& $ps120Python benchmark120.py --phase evaluation --name evaluation_frozen_v1
& $ps120Python summarize120.py
& $ps120Python -m coverage run --data-file=.coverage_frontier --source=solver_frontier -m pytest test_frontier.py -q --basetemp .tmp_frontier
& $ps120Python -m coverage json --data-file=.coverage_frontier -o artifacts/frontier_coverage.json
& $ps120Python prepare_final_plan.py
& $ps120Python -m py_compile benchmark_final.py summarize_final.py prepare_final_plan.py freeze_frontier.py
& $ps120Python benchmark_final.py --phase development --name development_frontier
& $ps120Python freeze_frontier.py
& $ps120Python benchmark_final.py --phase evaluation --name final_evaluation_frontier
& $ps120Python summarize_final.py
& $ps120Python finalize_artifacts.py
```

Các selector từ chối ghi đè plan; harness từ chối ghi đè thư mục run. Muốn chạy lặp hãy chọn tên run mới và giữ nguyên nguồn/plan đã khóa. Không chạy lại các lệnh tạo plan/freeze trên artifact đã tồn tại.

## Các kiểm tra phụ đã thực hiện

- Đọc có giới hạn `MEMORY.md` để khôi phục bối cảnh; kiểm chứng lại bằng artifact hiện tại. Không cập nhật memory.
- `rg`/`Get-Content`/Python đọc source, AGENTS, tài liệu, native logs và các plan/hashes để truy vết đường chạy trước khi chỉnh. Đọc JSON kiểm tra số ca, strata, CPU group và tiến độ; không đổi input/seed giữa đợt.
- Python đọc kết quả/trace development và chẩn đoán evaluation A; không sửa source V1 sau khóa.
- Qualification V1: 13 test đạt, statement coverage 84.78%; V2: 8 test đạt, statement coverage 100%. Có chạy RED trước khi thêm module rồi GREEN. Native e2e nằm trong các đợt development/evaluation, không dùng mock để tính điểm benchmark.
- Mỗi run lưu nguyên command thực tế tại `results.json`, có cả đường input/output, seed, worker, budget; stdout/stderr tại `process.log`; native command/log/instance/certificate tại `work/`.
- Sau hoàn tất: tái chấm mọi output bằng checker cũ; đối chiếu SHA code/input/output/plan/results/freeze, đủ số lượt, CPU group, thứ tự cân bằng B, không trùng input A/B và thời gian.
- Manifest cuối tạo bằng Python SHA256, bỏ cache/temporary coverage và bỏ chính manifest để tránh tự tham chiếu. Không xóa artifact cũ.

## Cấu hình ảnh hưởng thí nghiệm

Tất cả có hard wall 120s/input, seed gốc 42, ba logical CPU được ghim. Reference/V1 dùng tối đa 4 seed 42–45; V2 thêm 46/47, tối đa 6 lượt. V1 chia thời gian tăng dần; V2 năm lượt đầu tối đa 12s, lượt cuối dùng phần còn lại. Hai bản mới chừa 8s. Chỉ đổi controller; khoảng cách, biên, hình học, checker và engine không đổi.

4 nhóm chạy song song trên máy cá nhân, mỗi input dùng cùng nhóm cho các phương án chạy lần lượt; nhiễu CPU P/E/SMT, RAM/thermal còn tồn tại. Dataset selection seed A=20261210, B=20261212. Không dùng optimum label và không tuyên bố kết quả chính thức.
