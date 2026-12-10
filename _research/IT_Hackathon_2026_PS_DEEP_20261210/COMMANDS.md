# Lệnh và file của đợt nghiên cứu PackingSolver

CWD: `D:\Code\Code\AIO\Code\ZaloAIC\_research\IT_Hackathon_2026_PS_DEEP_20261210`. Mọi code/artifact mới nằm tại đây. Không sửa source/binary/checker/corpus cũ; không train ML/DL, không chạy GPU, không cài package, không commit/push hay force-add.

## File nguồn và cấu hình

- `native.py`, `native_worker.py`, `test_native.py`: adapter/profiles, worker probe và test; dùng native có sẵn, tái dùng core geometry/crop cũ nguyên SHA.
- `solver.py`, `test_solver.py`: research_search/reference_tail và test.
- `prepare_plan.py`, `dataset_plan.json`, `inputs/`: cùng 40 input, đúng SHA, cohort/seed thứ hai và cổng ổn định.
- `screen.py`, `screen_known.py`, `NATIVE_SELECTION.json`, `KNOWN_SELECTION.json`, `FOLLOWUP_PLAN.json`: screening target+1 và follow-up target đã biết. Giữ nguyên kết quả âm trước, chọn profile bằng follow-up đã công bố riêng.
- `benchmark.py`, `freeze_candidate.py`, `SELECTED_CANDIDATE.json`, `FROZEN.json`: full120 và khóa ứng viên trước main/stability.
- `confirm.py`, `CONFIRMATION_PROTOCOL.json`: xác nhận TẤT CẢ ca có chênh lệch (tăng và giảm) với root seed 271828, đảo thứ tự từng ca. Bổ sung khi main đã có 36/80 lượt; không thay source/controller/gate ban đầu. Report riêng do có chọn mẫu sau quan sát.
- `resume_main.py`, `test_resume.py`, `PAUSED.json`, `artifacts/resume_1/`: tiếp tục sau yêu cầu sleep máy. Kiểm tra lại hash và chấm lại 49 output trước resume; giữ 24 cặp hoàn chỉnh (48 lượt), lưu riêng một reference chưa đủ cặp và chạy lại cả cặp đó. Mỗi lượt mới có đủ hard120. Không xóa/ghi đè thư mục native đang dang dở; kết quả mới dùng hậu tố `__resume1` và `artifact_dir` trong results. Năm test resume đạt; code solver/checker/benchmark gốc giữ nguyên SHA.
- `summarize.py`, `RESULTS.md`, `RECOMMENDED_SOLVER.json`, `artifacts/final_summary.json`: tái chấm/kiểm hash/deadline/score và áp dụng gate đã khai báo.
- `RESEARCH.md`, `README.md`, `COMMANDS.md`: nguồn, thiết kế và hướng dẫn; `finalize_artifacts.py`, `artifacts_manifest.json`: checkpoint SHA cuối.
- `progress.py`: chỉ đọc kết quả hiện có, tính các cặp evaluation đã đủ; không khởi chạy hoặc chỉnh solver. `environment.json`: snapshot môi trường trong lúc main chạy, không phải peak-RSS.
- `sources/`: 18 file nguồn PackingSolver từ commit b8653b9db56aaf2193118f9ca7dedf0b52f0399c, MIT LICENSE, GitHub commit/tree/release metadata, help CLI và zip release chính thức. Đã đối chiếu digest zip và SHA exe trùng exe cũ; không thay exe.
- `artifacts/`: coverage/qualification, plan/results JSON/CSV, output, metrics, judge và native command/instance/certificate/log. `.coverage*`, `.tmp*`, cache là artifact kiểm thử tạm.

## Các lệnh chính

```powershell
$psDeepPython = '..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe'
& $psDeepPython -m pytest test_native.py -q --basetemp .tmp_native
& $psDeepPython -m coverage run --source=native -m pytest test_native.py -q --basetemp .tmp_native
& $psDeepPython prepare_plan.py
& $psDeepPython screen.py
& $psDeepPython -m pytest test_solver.py -q --basetemp .tmp_solver
& $psDeepPython -m coverage run --data-file=.coverage_solver --source=solver -m pytest test_solver.py -q --basetemp .tmp_solver
& $psDeepPython screen_known.py
& $psDeepPython -m coverage run --data-file=.coverage_qualified --source=native,solver -m pytest test_native.py test_solver.py -q --basetemp .tmp_qualified
& $psDeepPython -m coverage json --data-file=.coverage_qualified -o artifacts/coverage.json
& $psDeepPython -m py_compile native.py solver.py benchmark.py freeze_candidate.py summarize.py
& $psDeepPython benchmark.py --phase development
& $psDeepPython freeze_candidate.py
& $psDeepPython benchmark.py --phase main
# Chỉ dùng khi main đang dừng ở checkpoint đã ghi:
& $psDeepPython -m pytest test_resume.py -q --basetemp .tmp_resume
& $psDeepPython resume_main.py
& $psDeepPython benchmark.py --phase stability
& $psDeepPython confirm.py --phase confirmation
& $psDeepPython summarize.py
& $psDeepPython finalize_artifacts.py
```

Qualification cuối chạy qua `runpy` để ghim riêng vào CPU [3,7,11,15], không trùng nhóm CPU của screening đang chạy. 21 test đạt, statement coverage native 100%, controller 96,30%. Có chạy RED trước khi thêm module; hai mock metadata của test được sửa để đúng contract thực của core.solve trước khi GREEN. Không chỉnh code sau khi xem main.

## Tra cứu và kiểm chứng phụ

- Tìm có giới hạn trong MEMORY.md để lấy bối cảnh rồi kiểm chứng bằng workspace; không cập nhật memory. Đọc hai hướng dẫn research, dùng web search/open làm fallback vì không có Exa/Firecrawl.
- Search/open tài liệu chính thức, repo, release, mục tiêu, selection, tree/local/periodic/maximal-spaces và sequential feasibility; URL bằng chứng trong RESEARCH.md.
- Python urllib tải GitHub API/raw nguồn, lưu URL/commit/SHA; zip được xác minh digest trước khi đọc exe để so SHA, không cài đè.
- Native `--help` không được nhận; `-h` in danh sách options và trả 1 do cách khai báo help/required input của upstream. Lưu nguyên help, đối chiếu CLI main.cpp và flags thực sự dùng.
- `rg` và `Get-Content` được giới hạn source pinned, code reference, plan/results/log liên quan. Một đường dẫn formatter ban đầu chưa tải đã được bổ sung vào source manifest.
- Python tạo follow-up screening từ cùng harness, thay đúng target và đường artifact; không sửa harness đang chạy. Snapshot hash trước/sau giữ được kết quả hai đợt.
- Kiểm tra output maximal-spaces bị loại: execution OK nhưng GAP khoảng 0,9999976357mm; không coi là process crash hoặc nới checker để chấp nhận.
- Lệnh từng worker đầy đủ (input/output/profile/seed/seconds) lưu trong results.json hoặc native/command.json. Mọi run full120 có seed, CPU group, trạng thái ngoài, deadline và hash input/output; judge chạy sau.
- Sau hoàn tất: summarize tái chấm toàn bộ, xác nhận đủ 108 full120 ban đầu +2 lượt mỗi ca xác nhận có điều kiện, 72 probe, đúng 40 input/8 replay, SHA/freeze/score/deadline/order. Manifest cuối loại cache/temp và chính manifest để tránh tự tham chiếu; kiểm lại hash toàn bộ file bền vững.

Selector/plan/freeze/harness không ghi đè run cũ. Các lệnh tạo plan hoặc phase đã chạy sẽ từ chối chạy lại trong cùng thư mục; dùng bản sao thư mục mới nếu cần tái lập nguyên đợt.
