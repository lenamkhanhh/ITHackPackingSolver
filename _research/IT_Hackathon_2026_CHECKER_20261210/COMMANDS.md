# Nhật ký nhiệm vụ checker và benchmark

Mọi file mới dưới `D:\Code\Code\AIO\Code\ZaloAIC\_research\IT_Hackathon_2026_CHECKER_20261210`. Source solver, binary, bộ dữ liệu và hai báo cáo nghiên cứu trước chỉ được đọc/chạy, không sửa. Không train, không dùng GPU, không liên hệ/nộp kết quả ra ngoài.

## 1. Đọc và khảo sát ban đầu

Từ root dự án:

```powershell
Get-Content C:\Users\HP\.codex\skills\tdd-workflow\SKILL.md
Get-Content C:\Users\HP\.codex\skills\verification-loop\SKILL.md
rg -n -i "IT.Hackathon|Sparrow|nesting|packing" C:\Users\HP\.codex\memories\MEMORY.md
Get-ChildItem _research\IT_Hackathon_2026_E2E_20261210 -Name
Get-Content _research\IT_Hackathon_2026_E2E_20261210\pipeline.py
Get-Content _research\IT_Hackathon_2026_E2E_20261210\benchmark.py
Get-Content _research\IT_Hackathon_2026_20261205\sources\02_problem.txt
Get-Content _research\IT_Hackathon_2026_E2E_20261210\pipeline.py | Select-Object -Skip 300 -First 115
Get-Content _research\IT_Hackathon_2026_E2E_20261210\environment.json -TotalCount 25
Get-Content _research\IT_Hackathon_2026_E2E_20261210\artifacts\paired_40s_v2\plan.json -TotalCount 70
git check-ignore _research/IT_Hackathon_2026_CHECKER_20261210
Get-ChildItem _research -Directory | Where-Object Name -Match 'CHECKER|BENCH'
python -c "import importlib.util; print({m: bool(importlib.util.find_spec(m)) for m in ['hypothesis','jsonschema','shapely','numpy','pytest','coverage']})"
Get-Content C:\Users\HP\.codex\skills\documentation-lookup\SKILL.md -TotalCount 130
```

Project path bị gitignore, giống đợt trước. Không force add/commit vào monorepo; dùng source hash và manifest của task để khóa checkpoint. Không tìm hoặc sửa file ngoài phạm vi dự án; skill/memory là tài liệu cấu hình bắt buộc đọc, không bị sửa.

## 2. Tận dụng thư viện và nguồn có sẵn

```powershell
New-Item -ItemType Directory -Force -Path _research\IT_Hackathon_2026_CHECKER_20261210\sources,_research\IT_Hackathon_2026_CHECKER_20261210\artifacts
python -c "import psutil; print(psutil.__version__); print(psutil.Process().cpu_affinity())"
Get-ChildItem ..\IT_Hackathon_2026_E2E_20261210\external\packingsolver\packingsolver-windows-x64 -Name
Get-Content sources\cgshop24_src_cgshop2024_pyutils_verify.py -TotalCount 160
Get-Content sources\reuse_sources.json
```

Dùng web search/open cho docs chính thức; URL và truy vấn trong sources/urls.json, search_queries.json, reuse_sources.json. Dùng các đoạn PowerShell here-string `@' ... '@ | python -` để gọi requests và lưu snapshot:

- Shapely 2.1.2 distance/STRtree; NumPy 2.3 SVD; psutil; JSON Schema numeric; GEOS FAQ.
- GitHub API cho CG-SHOP/cgshop2024-pyutils ban đầu 404; tìm được CG-SHOP/pyutils24 đúng, tải README, recursive tree và verify.py.
- Không cài package mới, không build C++/CGAL, không tải lại Sparrow/PackingSolver. Không sao chép checker CG:SHOP vào engine của task.

## 3. TDD và audit trước benchmark

Từ thư mục research mới:

```powershell
python build_corpus.py
python -m pytest test_checker.py -q --basetemp .tmp_tests
python audit_corpus.py
python -m coverage run --source=checker -m pytest test_checker.py -q --basetemp .tmp_tests
python -m coverage report -m
python -m coverage json -o artifacts\checker_coverage.json
```

- RED: test tham chiếu module checker chưa có; đã chạy và quan sát lỗi thiếu implementation.
- GREEN đầu: 73 tests đạt trên 59 ca thiết kế và các ca input sai.
- Audit đầu: 59/59 expectation khớp oracle scalar và checker indexed/exhaustive.
- Sau bổ sung file/CLI, 600 metamorphic checks và extreme finite coordinates: 76 tests đạt.

```powershell
python -m pytest test_benchmark.py -q --basetemp .tmp_bench_tests
python qualify.py
```

- RED của harness: module benchmark_fair chưa có.
- GREEN đầu: 84 tests, checker coverage 96,22%; timeout test xác nhận cây tiến trình con đã dừng; chất lượng checker được khóa trước khi khởi chạy vòng đầu.

Một đoạn Python độc lập đã duyệt toàn bộ train qua parse_instance, lưu 1000 input hợp lệ (29,2s ở lần đọc nguội); sau đó đọc 12 output cũ và check bằng checker độc lập: 12/12 hợp lệ. Dữ liệu nguồn không đổi.

## 4. Sửa quy tắc JSON integer-valued number trước vòng definitive

Đối chiếu docs JSON Schema xác nhận 1 và 1.0 là cùng giá trị nguyên, không nên phân loại theo kiểu int của Python. Thêm hai ca kỳ vọng đúng trước khi sửa:

```powershell
python build_corpus.py
python -m pytest test_checker.py -q -k integer_valued --basetemp .tmp_integer
```

RED: hai ca integer_valued_set_id và integer_valued_input_fields đều thất bại như mong đợi. Sau sửa checker và oracle scalar:

```powershell
python qualify.py
```

GREEN: **61/61 corpus audit, 86 tests đạt, checker statement coverage 96,34%**. Hash QA và corpus được ghi vào gate trước vòng fair_40s_v2. Boolean và fractional values vẫn bị từ chối.

Vòng đầu fair_40s bị dừng có kiểm soát: đoạn psutil tìm đúng command-line `benchmark_fair.py --name fair_40s`, lấy descendants, kill/wait riêng cây tiến trình này. Không tìm/kill theo tên process chung. Artifact vòng này giữ nguyên và có ABORTED.json, không gộp vào điểm v2.

## 5. Benchmark cùng dữ liệu và budget

```powershell
python benchmark_fair.py --budget 40 --name fair_40s
python benchmark_fair.py --budget 40 --name fair_40s_v2
```

Lệnh đầu là vòng bị hủy nêu trên; lệnh thứ hai là vòng definitive gồm 48 lượt. benchmark_fair.py gọi source pipeline cũ bằng đúng venv cũ. Command đầy đủ từng lượt lưu trong results.json. Mọi command có cùng input, budget 40, seed theo nhóm và workers 3; affinity [0,1,2]. Thứ tự đã shuffle và khóa trong plan trước khi chạy.

Trong lúc chạy, chỉ đọc progress bằng đoạn Python tải results.json và qua các lần poll session của công cụ; không sửa checker/harness/solver hoặc rerun chọn nghiệm tốt nhất. Không cộng kết quả aborted vào bảng. Bốn ca toy có nhãn tối ưu đã nằm trong corpus trước lần gọi solver.

```powershell
python audit_dataset.py
```

Audit input bằng checker cuối v1.0.1: **1000/1000 PASS**, 1,94s khi file đã ở cache. Script chạy trên CPU khác nhóm [0,1,2] để giảm tranh tài nguyên với solver; ghi checker SHA trong dataset_audit.json. Đây chỉ là audit input, không phải 1000 lần benchmark solver.

## 6. Kiểm tra tĩnh, dependency và báo cáo

```powershell
python -m py_compile checker.py audit_corpus.py build_corpus.py benchmark_fair.py qualify.py test_checker.py test_benchmark.py
python -m py_compile report_results.py verify_results.py
python -m py_compile report_results.py verify_results.py audit_dataset.py
python export_corpus.py
```

Đã chạy đoạn AST liệt kê import, lưu import_audit.json: checker không import pipeline/spyrrow/solver checker cũ. Đã sinh CSV và Markdown từ reviewed_cases.json, không thay expectation theo kết quả solver. Environment và requirements được ghi từ package version thực tế.

export_corpus.py xuất 61 ca thành các thư mục input/output/expected riêng và xác minh file I/O: 61/61 đạt expectation; file_index.json ghi hash. Các ca parser có output JSON cố tình không hợp lệ được giữ nguyên theo nhãn.

Sau khi vòng benchmark hoàn tất đã chạy:

```powershell
python verify_results.py
python report_results.py
```

verify_results đọc lại output, kiểm tra score/deadline/hash độc lập và gate; report_results từ chối tạo bảng hoàn tất nếu chưa có COMPLETED.json. Các bước này không rerun solver hoặc đổi nghiệm.

Kết quả cuối: **48 output được đọc lại và chấm lại; hash, lịch chạy, dữ liệu nguồn, binary, score và deadline đều khớp**. 48/48 output được nhận. Trên 6 ca BTC seed 42, baseline+PackingSolver có tổng WA thấp nhất 13.438.460,566 mm²; dùng vải trung bình 75,11%. Bốn ca toy phát hiện 8 lượt hợp lệ nhưng không đạt tối ưu đã biết. Hai ca lặp seed 43 có cùng số bộ như seed 42.

Các lệnh cuối:

```powershell
git status --short -- _research/IT_Hackathon_2026_CHECKER_20261210 _research/IT_Hackathon_2026_E2E_20261210
Get-ChildItem _research\IT_Hackathon_2026_CHECKER_20261210 -Name
```

Đã sinh artifacts_manifest.json bằng đoạn Python duyệt đúng thư mục task, hash SHA-256 từng file, loại cache/thư mục tạm và chính manifest. Sau đó đối chiếu lại gate checker và solver hash trước kết thúc. Không chạy thêm solver khi các bước kiểm tra cuối đã đạt.

## 7. File được tạo

Mã chính: checker.py, build_corpus.py, audit_corpus.py, audit_dataset.py, export_corpus.py, qualify.py, benchmark_fair.py, report_results.py, verify_results.py, test_checker.py, test_benchmark.py.

Tài liệu: README.md, SPEC.md, REUSE.md, CORPUS_REVIEW.md, BENCHMARK_RESULTS.md, COMMANDS.md, requirements.txt, environment.json.

Artifact: corpus JSON/CSV; sources snapshots; artifacts audit/QA/XML/coverage; hai run benchmark (một bị hủy); mỗi lượt có raw output/judge/log/trace. .tmp_tests/.tmp_qa/.tmp_integer/.tmp_bench_tests, .coverage và __pycache__ là file phụ của kiểm thử. artifacts_manifest.json sẽ liệt kê từng file chính cùng SHA, loại cache/thư mục tạm.

Không chạm file solver/binary/data cũ; hash solver và exe được kiểm tra với plan. Không thay seed, tham số solver hoặc epsilon checker giữa các lượt definitive. Chưa chạy lint/type-check tool riêng; AST/compile và pytest là kiểm tra đã thực sự thực hiện.
