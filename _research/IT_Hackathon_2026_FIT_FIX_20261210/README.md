# Sửa mất nghiệm vừa khít và benchmark trước/sau

Bản solver sửa nằm ở đây; bản cũ, checker độc lập, corpus và dữ liệu benchmark được giữ nguyên. Đọc [kết quả trước/sau](RESULTS.md), [diff solver](artifacts/solver_changes.diff), [nhật ký](COMMANDS.md).

Kết quả: 48/48 output được checker cũ nhận; các lượt toy đạt tối ưu tăng 8/16 → 16/16. Trên sáu ca BTC seed 42, cấu hình PackingSolver mới dùng vải trung bình 75,49% (cũ 75,11%), không giảm số bộ ở ca nào trong mẫu. Sparrow có một ca giảm một bộ; không coi giảm guard là cải thiện đồng đều cho mọi pipeline. Với tập đang đo, ưu tiên thử `--backend packingsolver` cho dữ liệu BTC; đây chưa phải kết luận trên holdout.

## Chạy solver mới

Từ thư mục này trong PowerShell:

```powershell
& ..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe pipeline.py solve `
  --input ..\IT_Hackathon_2026_CHECKER_20261210\corpus\files\opt_two_squares\input.json `
  --output artifacts\my_run\output.json --backend portfolio --budget 40 --seed 42 --workers 3

python ..\IT_Hackathon_2026_CHECKER_20261210\checker.py `
  --input ..\IT_Hackathon_2026_CHECKER_20261210\corpus\files\opt_two_squares\input.json `
  --output artifacts\my_run\output.json
```

Hai hình vuông phải cho 2 bộ hợp lệ. Circle đơn vừa khít 2×2 phải cho 1 bộ. Solver không đọc đáp án hoặc tên/hash để chọn bố trí: baseline dựng từ kích thước/hình học như các input khác.

## Thay đổi có chủ đích

- Baseline và PackingSolver dùng khe đúng 1 mm; Sparrow float32 giảm guard từ 1,05 xuống 1,001 mm. Checker vẫn yêu cầu 1 mm với epsilon cũ.
- Dùng toàn bộ chiều cao W và chiều dài cửa sổ L; bỏ inset 0,005 mm và phần trừ biên.
- Baseline circle dùng AABB giải tích; proxy Sparrow vẫn ngoại tiếp nhưng xoay pha để AABB đúng 2r, khóa orientation vì circle không cần xoay; không simplify instance có circle.
- Góc 0/90/180/270 dùng ma trận chính xác để không loại nhầm hình vừa kích thước.
- Khi native Sparrow từ chối khởi tạo exact-fit, adapter giữ bố trí baseline nếu nó đặt đủ target; worker payload ghi `origin=baseline_on_engine_rejection`.

Không sửa checker, baseline đối chứng cũ, dữ liệu, seed, lịch chạy, budget, objective hoặc controller chọn n. Chỉ thay các tham số/liên kết liên quan khe, biên, biểu diễn circle và phần giữ nghiệm exact-fit.

## Kiểm thử

```powershell
& ..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe -m pytest test_exact_fit.py test_pipeline_legacy.py -q --basetemp .tmp_tests
```

52 tests đạt, solver statement coverage 89,49%. 16 ca mới được viết để tái hiện mất nghiệm trước khi sửa; giữ 36 ca kiểm tra cũ. Các assertion cuối dùng checker độc lập đóng băng.

## Benchmark cùng giao thức

```powershell
& ..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe benchmark_compare.py --name my_replay
```

Lịch được replay từ `../IT_Hackathon_2026_CHECKER_20261210/artifacts/fair_40s_v2/plan.json`: 48 lượt, cùng input SHA, seed, 40 giây và affinity [0,1,2]. Không thay checker/harness cũ; gọi lại hàm quản lý tiến trình và tính điểm đã kiểm duyệt. Chạy tuần tự, ghi raw output và verdict từng lượt.

Kết quả lần này: `artifacts/fit_fixed_40s/`. `report_compare.py` chỉ tạo RESULTS.md sau khi lịch hoàn tất và đọc lại mọi output/hash/score. Venv và binary được dùng lại từ thư mục trước, không cài thêm hoặc build lại.

## Giới hạn của thư viện đã xác minh

[Sparrow paper, mục 10](https://arxiv.org/html/2509.13329v4) nêu giới hạn exact-fit do cơ chế sampling và bảo thủ số học của collision engine. Không giải quyết nó bằng nới tấm hoặc thay checker. Nghiệm fallback luôn có nhãn nguồn riêng.

[Issue upstream #176](https://github.com/JeroenGar/sparrow/issues/176) mô tả việc simplification có thể tăng hộp bao và làm mất khả năng xếp; issue này đã đóng, không kết luận lỗi ấy còn nguyên trong bản wrapper hiện tại. Tắt simplify cho circle là lựa chọn bảo thủ để giữ proxy có hộp bao đã xác định.

Circle proxy Sparrow vẫn là một xấp xỉ ngoại tiếp và guard 0,001 mm vẫn tồn tại trong tìm kiếm float32. Chưa bảo đảm mọi nghiệm vừa khít bất kỳ đều được heuristic tìm thấy. Checker cục bộ chưa đối chiếu checker BTC.
