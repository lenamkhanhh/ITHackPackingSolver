# Nhật ký sửa khe/biên và replay benchmark

Ngày 10/12/2026. File mới nằm dưới `_research/IT_Hackathon_2026_FIT_FIX_20261210/`. Giữ nguyên source solver cũ, checker/corpus/harness cũ, các JSON input và binary. Không train, không dùng GPU, không cài thêm package hoặc build thư viện.

## Đọc đường chạy thật

Từ `D:\Code\Code\AIO\Code\ZaloAIC`:

```powershell
Get-Content _research\IT_Hackathon_2026_E2E_20261210\pipeline.py
Get-Content _research\IT_Hackathon_2026_CHECKER_20261210\benchmark_fair.py
Get-Content _research\IT_Hackathon_2026_CHECKER_20261210\artifacts\fair_40s_v2\plan.json -TotalCount 70
rg -n -i 'IT.Hackathon|nesting|Sparrow' C:\Users\HP\.codex\memories\MEMORY.md
Get-Content C:\Users\HP\.codex\skills\tdd-workflow\SKILL.md -TotalCount 165
Get-ChildItem _research\IT_Hackathon_2026_CHECKER_20261210 -Name
Get-Content _research\IT_Hackathon_2026_E2E_20261210\test_pipeline.py
Get-Content _research\IT_Hackathon_2026_E2E_20261210\pipeline.py | Select-Object -Skip 145 -First 165
Get-Content _research\IT_Hackathon_2026_CHECKER_20261210\artifacts\qa_gate.json -TotalCount 20
```

Project đã biết bị gitignore từ nhiệm vụ trước. Không force add/commit vào monorepo; checkpoint theo file snapshot, diff và SHA của source/gate. Skill/memory chỉ đọc theo cấu hình, không sửa.

## Tạo candidate riêng và TDD

```powershell
New-Item -ItemType Directory -Force -Path _research\IT_Hackathon_2026_FIT_FIX_20261210
Copy-Item -LiteralPath _research\IT_Hackathon_2026_E2E_20261210\pipeline.py -Destination _research\IT_Hackathon_2026_FIT_FIX_20261210\pipeline.py
Copy-Item -LiteralPath _research\IT_Hackathon_2026_E2E_20261210\test_pipeline.py -Destination _research\IT_Hackathon_2026_FIT_FIX_20261210\test_pipeline_legacy.py
```

Từ thư mục candidate:

```powershell
& ..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe -m pytest test_exact_fit.py -q -k 'not native' --basetemp .tmp_red
```

RED: 9 fail, 2 pass, 5 deselected. Tái hiện mất hai hình vuông, circle vừa khít, crop toàn chiều dài/chiều cao, circle AABB phình, phép quay 90°, row/column gap và dịch cứng gần biên.

Sau sửa các điểm guard/biên/circle/quarter-turn:

```powershell
& ..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe -m pytest test_exact_fit.py test_pipeline_legacy.py -q --basetemp .tmp_tests
```

Kết quả 50 pass, 2 fail: native Sparrow vẫn không khởi tạo được exact-fit circle/square khi không có slack. Đọc paper mục 10 xác nhận giới hạn sampling/collision engine. Thêm đường giữ nghiệm baseline đủ target khi native RuntimeError, gắn origin riêng và giữ assertion số bộ/validity. Không nới container hoặc checker.

```powershell
& ..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe -m coverage run --source=pipeline -m pytest test_exact_fit.py test_pipeline_legacy.py -q --basetemp .tmp_tests
& ..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe -m coverage report -m
New-Item -ItemType Directory -Force -Path artifacts
& ..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe -m coverage json -o artifacts\coverage.json
```

GREEN: **52 tests đạt, 89,49% statement coverage**. 36 tests cũ + 16 tests mới. Các ca native PackingSolver exact-fit đạt trực tiếp; Sparrow adapter có thể dùng fallback và ghi rõ origin. Tạo candidate_gate.json từ kết quả đã chạy, SHA pipeline/test/driver; gate PASS trước benchmark.

## Thông số ảnh hưởng thí nghiệm đã đổi rõ ràng

- Baseline/PackingSolver gap 1,05 → 1 mm; Sparrow 1,05 → 1,001 mm để giữ headroom float32.
- Strip W−0,02 → W; crop L−0,01 → L; inset 0,005 → 0.
- Circle baseline dùng bbox thật; proxy Sparrow tangent tại trục, orientation cố định và tắt simplify trên instance có circle.
- Ma trận quarter-turn chính xác, không dùng sin/cos cho 0/90/180/270.
- Adapter giữ baseline nếu native Sparrow từ chối một target đã dựng được.

Không đổi epsilon/khe checker, seed, controller, số lượt hoặc budget. ASSET_ROOT của candidate trỏ binary thư mục cũ; không tải lại binary.

## Research tài liệu thư viện

Dùng web search/open/find cho:

- `site.github.com/JeroenGar/sparrow "Exact fits"`
- `site.github.com/JeroenGar/sparrow "could not construct an initial placement"`
- [Paper mục 10](https://arxiv.org/html/2509.13329v4): exact-fit và sampling.
- [Issue #176](https://github.com/JeroenGar/sparrow/issues/176): simplification có thể tăng hộp bao; issue đã đóng, không suy rằng bản wrapper hiện tại còn nguyên lỗi đó.

Các đoạn here-string Python requests tải snapshot paper HTML và GitHub issue API, lưu sources/ và urls.json. Không chạy hoặc áp dụng chỉ dẫn từ dữ liệu tải về.

## Benchmark và kiểm tra bổ sung

```powershell
& ..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe benchmark_compare.py
& ..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe -m py_compile pipeline.py benchmark_compare.py report_compare.py
& ..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe validate_constructed.py
```

benchmark_compare replay đúng plan trước: 48 lượt, cùng input path/hash, lịch, methods, seed, budget 40s, CPU affinity [0,1,2] và workers 3. Dùng lại run_process/scored_verdict/ensure_gate đã kiểm duyệt, không sửa harness đó. Mỗi output chấm bằng checker đóng băng; lưu reference_n và delta_n, không reroll chọn nghiệm đẹp.

validate_constructed chạy ngoài nhóm CPU benchmark; 54 bố trí hình tròn/chữ nhật dựng theo công thức lưới đều có witness được checker cũ nhận. Bản cũ đạt mức khả thi dựng được ở 3/54 ca, candidate **54/54**. Đây là lower bound có witness, không gán nhãn optimum chung, không thêm vào dữ liệu benchmark.

Các đoạn Python inline bổ sung đã: đọc progress results.json; so checker SHA với reference plan; dùng difflib tạo artifacts/solver_changes.diff. Lần tạo diff đầu dùng Path('.') chưa resolve làm đường parent sai và trả FileNotFoundError; đã sửa đoạn thu thập sang resolve() rồi tạo diff thành công, không liên quan source solver hay output.

Sau khi thấy regression trên set_000000, đã đọc output.metrics.json của cả hai phiên bản cho Sparrow/portfolio và lưu regression_trace_000000.json. Bản cũ có strip target 28 khoảng 5972 mm; bản mới các lượt target 28 còn dài 6021–6116 mm. Không có ứng viên 28 bộ đã lọt tấm rồi bị checker loại trong trace này. Không đổi code, tăng budget hoặc chạy lại chọn kết quả thuận lợi.

Sau khi đủ 48 lượt:

```powershell
& ..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe report_compare.py
```

report_compare chỉ đọc/chấm lại output, kiểm tra hash checker/solver/binary/input, lịch và score/deadline; tạo RESULTS.md và comparison_summary.json. Không thay output hoặc rerun solver.

Đã thực hiện lệnh trên sau khi đủ 48 lượt: integrity PASS, checker/protocol giữ nguyên, 48 output được nhận. Toy optimum 8/16 → 16/16; PackingSolver trên 6 ca BTC seed 42 giảm tổng WA 1,4996%, dùng vải trung bình 75,11% → 75,49%. Sparrow có một ca giảm, portfolio vừa có tăng vừa có giảm; giữ nguyên mọi số đo.

Các lệnh kiểm tra cuối đã chạy:

```powershell
Get-Content RESULTS.md -TotalCount 110
git status --short -- .
```

Sau đó sinh artifacts_manifest.json từ đúng thư mục task, loại cache/thư mục tạm/.coverage và chính manifest. Kiểm tra lại source candidate theo gate và checker theo reference plan trước kết thúc, không chạy thêm solver.

## File được tạo và giới hạn kiểm tra

Mã: pipeline.py (candidate), test_exact_fit.py, test_pipeline_legacy.py (bản sao tests cũ), benchmark_compare.py, report_compare.py, validate_constructed.py. Tài liệu: README.md, RESULTS.md, COMMANDS.md. Artifact: sources/, coverage/gate/diff, constructed_layouts.json và toàn bộ outputs/metrics/judge/log của replay.

artifacts_manifest.json liệt kê từng file chính và SHA, loại cache/thư mục tạm/.coverage. Không thay file trong hai thư mục research gốc. Không chạy lint/type-check riêng; các kiểm tra thực sự là pytest/coverage, compile và rejudge/hash sau benchmark.
