# Nhật ký thực thi và file thay đổi

Ngày 10/12/2026. Mọi mã nguồn và artifact mới của nhiệm vụ nằm dưới `_research/IT_Hackathon_2026_E2E_20261210/`. Hai thư mục nghiên cứu cũ và 1000 file dữ liệu chỉ được đọc. Không sửa simulator/reward/baseline có sẵn, không train, không gọi GPU, không nộp kết quả hoặc gửi tin nhắn.

## Kiểm tra ngữ cảnh và công cụ

Các lệnh đọc đã chạy từ `D:\Code\Code\AIO\Code\ZaloAIC` (mỗi nhóm là các lệnh độc lập):

```powershell
Get-Content C:\Users\HP\.codex\skills\competitive-gap-research\SKILL.md
Get-Content C:\Users\HP\.codex\skills\deep-research\SKILL.md
Get-Content C:\Users\HP\.codex\skills\tdd-workflow\SKILL.md
rg -n -i "IT.Hackathon|Sparrow|nesting|packing" C:\Users\HP\.codex\memories\MEMORY.md
Get-Content _research\IT_Hackathon_2026_SOTA_20261206\SOTA_RESEARCH.md
Get-Content _research\IT_Hackathon_2026_20261205\BAO_CAO_RESEARCH.md
Get-ChildItem -Name
Get-ChildItem _research\IT_Hackathon_2026_SOTA_20261206 -Name
Get-Command python,cargo,rustc,cmake -ErrorAction SilentlyContinue
git status --short -- .
Get-ChildItem _research\IT_Hackathon_2026_20261205\sources -Name
rg -n 'placements|set_id|"n"|output|đầu ra' _research\IT_Hackathon_2026_20261205\sources -g '*.txt'
python -c "import sys,importlib.util; print(sys.version); print({m: bool(importlib.util.find_spec(m)) for m in ['shapely','numpy','pytest','matplotlib','spyrrow','coverage']})"
Get-Content _research\IT_Hackathon_2026_20261205\sources\02_problem.txt
Get-Content _research\IT_Hackathon_2026_20261205\sources\ITHackathon\train\set_000000.json -TotalCount 12
Get-Content _research\IT_Hackathon_2026_20261205\dataset_per_file.json -TotalCount 22
Get-Content _research\IT_Hackathon_2026_SOTA_20261206\EVIDENCE.json -TotalCount 22
git rev-parse --show-toplevel
```

`git rev-parse` chỉ ra monorepo gốc `D:/Code/Code`; thư mục dự án được gitignore. Một lần thử checkpoint đúng file test:

```powershell
git add -- _research/IT_Hackathon_2026_E2E_20261210/test_pipeline.py
git commit --only -m "test: add nesting pipeline contract checks (RED: missing pipeline module)" -- _research/IT_Hackathon_2026_E2E_20261210/test_pipeline.py
```

Cả hai không thành công vì đường dẫn ignored/không tracked. Không force add, không tạo commit, không đổi branch hay chạm các file Git khác.

## Thiết lập môi trường

```powershell
New-Item -ItemType Directory -Force -Path _research\IT_Hackathon_2026_E2E_20261210
python -m venv --system-site-packages _research\IT_Hackathon_2026_E2E_20261210\.venv
& _research\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe -m pip install spyrrow==0.10.0
```

Chỉ thêm spyrrow vào venv riêng. Các package có sẵn được dùng lại và version thực tế chốt vào requirements.txt/environment.json. Không cài toàn cục.

## Thu thập tài liệu và phiên bản

Dùng `web.run` cho search/open, và các đoạn `@' ... '@ | python -` / `... | .venv\Scripts\python.exe -` để tải HTTP công khai bằng requests, trích metadata, lưu JSON/text. Từng URL tìm kiếm ở `sources/search_queries.json`; danh sách tài nguyên ở `sources/source_index.json`; URL và trạng thái tải ở `urls.json`, `new_sources.json`, `extra_urls.json`.

Các đoạn thu thập đã thực hiện lần lượt:

1. Tải API spyrrow, stub, Cargo.toml, README và metadata PyPI 0.10.0; lưu `sources/spyrrow_*`.
2. Tải README/docs Sparrow, PackingSolver, Santa, GFPack++, Nester và Shapely; `new_sources.json` giữ cả HTTP 404. Sửa nhánh `master` cho Santa hạng nhì; Santa hạng nhất không có README ở đường thử, dùng code và repo tác giả đã xác minh.
3. Gọi GitHub releases API cho PackingSolver/spyrrow/Sparrow/dataset. Tải ZIP Windows PackingSolver 18.720.134 byte; kiểm tra đường giải nén ở trong `external/packingsolver/`, ghi SHA-256.
4. Tải sdist spyrrow từ metadata PyPI; đọc đúng Cargo.toml/Cargo.lock/stub trong tar bằng tarfile (không chạy source package), lưu `release_*`.
5. Gọi GitHub tree API PackingSolver, tải các file instance_builder/solution/optimize của irregular vào `sources/ps_*`; trích ví dụ JSON từ docs bằng BeautifulSoup thành `ps_example_*.json`.
6. Gọi GitHub commits/HEAD cho tám repo, lưu SHA/date/status ở current_repositories.json; lưu metadata wheel và hash exe vào environment.json.
7. Tải các nguồn SVGnest/Deepnest/CG winner và preview bài LNS/HHQL/B&B 2026; các HTTP 403/404 không được coi là đọc toàn văn. SVGnest sửa đúng tên `readme.md`; Deepnest sửa đúng repo `deepnest-next/deepnest`, lưu deepnest_verified.txt.
8. Gom URL từ báo cáo cũ và tài nguyên mới, loại trùng: source_index.json có 56 URL. Lưu danh sách truy vấn đã sử dụng.

Các lệnh đọc nguồn/trace phát sinh:

```powershell
rg -n 'class |def __init__|rotation|translation|min_items|num_work|time|early|simpl|seed|Placed' sources\spyrrow_stub.txt
Get-Content sources\spyrrow_cargo.txt
Get-Content sources\spyrrow_stub.txt | Select-Object -Skip 320 -First 45
Get-Content sources\release_spyrrow_pyi.txt | Select-Object -Skip 535 -First 75
Get-Content sources\gfpack_readme.txt -TotalCount 100
Get-Content sources\rl_nester_readme.txt -TotalCount 85
Get-Content sources\new_sources.json
rg -n 'read\(|json|minimum|spacing|rotation|vertices|shape_type|item_types|bin_types' sources\ps_src_irregular_instance_builder.cpp
rg -n 'write|json|angle|rotation|items' sources\ps_src_irregular_solution.cpp
Get-Content sources\ps_src_irregular_instance_builder.cpp | Select-Object -Skip 875 -First 105
Get-Content sources\ps_src_irregular_instance_builder.cpp | Select-Object -Skip 1010 -First 105
Get-Content sources\ps_src_irregular_solution.cpp | Select-Object -Skip 679 -First 24
Get-Content sources\packingsolver_release.json -TotalCount 28
Get-Content ..\IT_Hackathon_2026_SOTA_20261206\artifacts_manifest.json -TotalCount 12
Get-Content ..\IT_Hackathon_2026_SOTA_20261206\repository_versions.json -TotalCount 32
Get-Content ..\IT_Hackathon_2026_SOTA_20261206\SOTA_RESEARCH.md | Select-Object -Last 80
```

Đã đọc lại Cargo/stub và liệt kê thư mục nguồn nhiều lần theo đoạn liên quan, chỉ đọc. Một lệnh `rg` trên wildcard `sources\ps_example_*.json` trong PowerShell không khớp kiểu glob và trả lỗi đường dẫn; ví dụ JSON đã được đọc bằng Python thay thế.

## TDD và xử lý lỗi tích hợp

Từ thư mục research mới:

```powershell
& .venv\Scripts\python.exe -m pytest test_pipeline.py -q
```

- RED ban đầu: chưa có module pipeline.
- GREEN: 22 tests sau triển khai checker/baseline/CLI.
- RED test `-k real_sparrow_adapter`: adapter truyền list thay tuple cho tọa độ.
- GREEN sau sửa: 23 tests; smoke Sparrow thực sự cải thiện 24 → 28 bộ.
- RED `-k 'packingsolver_adapter or crop_selects'`: hai hàm chưa có.
- GREEN: 25 tests sau ghép PackingSolver và chọn cửa sổ theo đủ bộ.
- RED `-k null_certificate --basetemp .tmp_tests`: chứng chỉ native `null` gây AttributeError.
- GREEN: 36 tests sau sửa và thêm regression cho lỗi/timeout/giữ incumbent.

```powershell
& .venv\Scripts\python.exe -m coverage run --source=pipeline -m pytest test_pipeline.py -q
& .venv\Scripts\python.exe -m coverage report -m
& .venv\Scripts\python.exe -c "import numpy,shapely,pytest,coverage; print(numpy.__version__,shapely.__version__,pytest.__version__,coverage.__version__)"
& .venv\Scripts\python.exe -m coverage run --source=pipeline -m pytest test_pipeline.py -q --basetemp .tmp_tests
& .venv\Scripts\python.exe -m coverage report -m
& .venv\Scripts\python.exe -m coverage json -o artifacts\coverage.json
```

Lần 25 test coverage 78%; sau thêm regression và sửa null, 36 test/90%. Lần cuối dùng thư mục tạm trong research. Một số lần thử đầu pytest dùng mặc định thư mục tạm hệ thống; không sửa mã dự án nào ở đó.

## Native probe và E2E

```powershell
& external\packingsolver\packingsolver-windows-x64\packingsolver_irregular.exe --help
& external\packingsolver\packingsolver-windows-x64\packingsolver_irregular.exe
```

Binary không nhận `--help`; không tham số trả bảng option (`-h` là help). Sau khi viết JSON thử từ fixture, đã chạy:

```powershell
& external\packingsolver\packingsolver-windows-x64\packingsolver_irregular.exe --input artifacts\ps_probe\instance.json --certificate artifacts\ps_probe\certificate.json --time-limit 2 --seed 42 --verbosity-level 0 --item-item-minimum-spacing 1.05 --item-bin-minimum-spacing 0
```

Các smoke cùng input 000000, hai output folder khác nhau:

```powershell
& .venv\Scripts\python.exe pipeline.py solve --input ..\IT_Hackathon_2026_20261205\sources\ITHackathon\train\set_000000.json --output artifacts\smoke\set_000000.json --budget 40 --seed 42 --workers 3
& .venv\Scripts\python.exe pipeline.py solve --input ..\IT_Hackathon_2026_20261205\sources\ITHackathon\train\set_000000.json --output artifacts\smoke_fixed\set_000000.json --budget 40 --seed 42 --workers 3
& .venv\Scripts\python.exe benchmark.py --budget 40 --name paired_40s
& .venv\Scripts\python.exe benchmark.py --budget 40 --name paired_40s_v2
& .venv\Scripts\python.exe pipeline.py solve --input ..\IT_Hackathon_2026_20261205\sources\ITHackathon\train\set_000181.json --output artifacts\full_110s\set_000181.json --backend portfolio --budget 110 --seed 42 --workers 3
& .venv\Scripts\python.exe pipeline.py check --input ..\IT_Hackathon_2026_20261205\sources\ITHackathon\train\set_000181.json --output artifacts\full_110s\set_000181.json
```

Smoke đầu giữ baseline vì lỗi interface; paired đầu dừng vì null. Các kết quả có lỗi giữ riêng, không gộp vào paired v2. benchmark.py lưu chính xác command trong logic, seed, budget, hash và output mỗi CLI; chạy tuần tự.

Đã đọc các `.metrics.json`, log và danh sách file attempt sau mỗi lỗi/progress bằng Get-Content/Get-ChildItem và các đoạn Python duyệt trace. Không sửa số đo bằng tay.

## Báo cáo và hình

```powershell
Get-Content C:\Users\HP\.codex\skills\anti-slop-visuals\SKILL.md -TotalCount 145
Get-Content C:\Users\HP\.codex\skills\anti-slop-visuals\references\dataviz.md -TotalCount 155
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
Get-CimInstance Win32_OperatingSystem | Select-Object TotalVisibleMemorySize
& .venv\Scripts\python.exe summarize_results.py
Get-Content E2E_RESULTS.md -TotalCount 70
& .venv\Scripts\python.exe -m py_compile pipeline.py benchmark.py summarize_results.py test_pipeline.py
git status --short -- _research/IT_Hackathon_2026_E2E_20261210
```

Hình Matplotlib sinh từ tọa độ thật, giữ tỉ lệ hình học; đã mở layout_comparison.png để nhìn kiểm tra. Đã so SHA-256 pipeline.py hiện tại với hash lưu trong plan trước benchmark: khớp. Không tạo SVG/HTML nên không có lint giao diện.

## Danh mục file

Mã/tài liệu chính: pipeline.py, test_pipeline.py, benchmark.py, summarize_results.py, README.md, RESEARCH_PHASES.md, E2E_RESULTS.md, COMMANDS.md, requirements.txt, environment.json. Mã nghiên cứu mới, không thay file có sẵn.

Sinh thêm: `sources/` snapshots và metadata; `external/` binary/archive; `artifacts/` outputs/metrics/log/plan/coverage/hình; `.venv/`, `.tmp_tests/`, `.pytest_cache/`, `__pycache__/`, `.coverage` là môi trường/cache kiểm tra. `artifacts_manifest.json` liệt kê từng artifact chính và hash, loại các thư mục môi trường/cache để tránh hàng nghìn file phụ.

Cuối nhiệm vụ đã chạy thêm các đoạn Python: sinh manifest SHA-256 cho 270 file chính (124.543.029 byte); tính tổng WA baseline/portfolio; assert đủ 12 kết quả hợp lệ và wall time < 40s, mọi đường dẫn manifest tồn tại, hash pipeline trùng plan trước benchmark. Tất cả đạt. Các báo cáo được dựng lại bằng summarize_results.py sau khi thêm số đo 110 giây. Không chạy lại benchmark hoặc thay solver sau khi đã đạt kiểm tra.
