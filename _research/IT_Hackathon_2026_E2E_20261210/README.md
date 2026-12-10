# IT Hackathon 2026 — research và prototype E2E

Đọc [research theo phase](RESEARCH_PHASES.md), [số đo E2E](E2E_RESULTS.md), và [nhật ký lệnh](COMMANDS.md). Đây là solver CLI cho JSON đầu vào/đầu ra của đề, không cần web.

## Chạy ngay trên máy hiện tại

Mở PowerShell tại thư mục này:

```powershell
& .venv\Scripts\python.exe pipeline.py solve `
  --input ..\IT_Hackathon_2026_20261205\sources\ITHackathon\train\set_000000.json `
  --output artifacts\my_run\solution.json `
  --backend sparrow --budget 110 --seed 42 --workers 3

& .venv\Scripts\python.exe pipeline.py check `
  --input ..\IT_Hackathon_2026_20261205\sources\ITHackathon\train\set_000000.json `
  --output artifacts\my_run\solution.json
```

`solution.json` chỉ có `placements`; metrics ở `solution.metrics.json`; input/trace/log từng lần thử ở `solution_work/`. Không đưa metrics vào JSON nộp.

Backend:

- `baseline`: xếp hộp bao nhanh.
- `sparrow`: baseline + tối đa bốn lượt Sparrow.
- `portfolio`: baseline + một PackingSolver + ba Sparrow.
- `packingsolver`: baseline + tối đa bốn lượt PackingSolver.

Chưa có bằng chứng portfolio luôn thắng Sparrow. Xem bảng thực nghiệm, đừng chọn chỉ theo số thuật toán ghép.

## Môi trường và tái hiện

Môi trường hiện tại Python 3.14.10 Windows x64; phiên bản package và hash binary trong environment.json. `.venv` riêng cho research dùng system site packages hiện có; chỉ cài thêm spyrrow vào venv, không cài vào Python toàn cục. requirements.txt được chốt theo phiên bản thực tế đã chạy.

Để tạo môi trường sạch ở một máy khác có wheel tương thích:

```powershell
python -m venv .venv
& .venv\Scripts\python.exe -m pip install -r requirements.txt
```

Backend PackingSolver cần `external/packingsolver/packingsolver-windows-x64/packingsolver_irregular.exe`. Binary đã tải nằm tại đây; package Windows từ [release chính thức](https://github.com/fontanf/packingsolver/releases/tag/latest). Tag `latest` thay đổi được; đối chiếu hash trong environment.json. Backend này chưa có adapter đường dẫn Linux/macOS.

## Kiểm thử và benchmark

```powershell
& .venv\Scripts\python.exe -m coverage run --source=pipeline -m pytest test_pipeline.py -q --basetemp .tmp_tests
& .venv\Scripts\python.exe -m coverage report -m
& .venv\Scripts\python.exe benchmark.py --budget 40 --name new_paired_run
```

Benchmark chạy các CLI lần lượt trên sáu ca đã chọn trước: min/25%/50%/75%/max diện tích bộ và case smoke 000000. Có hai cấu hình mỗi ca. Từng output được mở lại và check sau khi tiến trình kết thúc; ghi wall time toàn CLI và SHA của input/output. Không chạy song song hai benchmark để tránh tranh CPU.

## Giới hạn

- Checker ở đây là bản triển khai cục bộ theo đề, chưa đối chiếu checker BTC.
- Heuristic không chứng minh tối ưu, kết quả wall-time/multi-thread có thể đổi dù cùng seed.
- Guard khe 1,05 mm và biên nhỏ là cấu hình thử bảo thủ, có thể giảm số bộ.
- Deadline các solver con được chặn và giữ incumbent. Chưa stress test mọi đầu vào hợp lệ, đặc biệt số mảnh đầu ra cực lớn; baseline/checker cũng cần profiling thêm trước bản thi chính thức.
- Chưa train ML/RL, chạy checkpoint GFPack++/Nester, chuyển code Santa, đo peak RAM, hay benchmark hết 1000 file.
- Research/code hiện tại chưa được nộp lên dịch vụ hay cuộc thi.

## Nguồn và giấy phép

Prototype tự viết adapter, controller, hậu xử lý đủ bộ và checker. Dùng [spyrrow](https://github.com/PaulDL-RS/spyrrow), [Sparrow](https://github.com/JeroenGar/sparrow), [jagua-rs](https://github.com/JeroenGar/jagua-rs), [PackingSolver](https://github.com/fontanf/packingsolver), NumPy và Shapely; cần giữ attribution và giấy phép tương ứng khi đóng gói. Không suy giấy phép toàn dependency từ MIT của wrapper. Chưa sao chép code lời giải Santa vào prototype.
