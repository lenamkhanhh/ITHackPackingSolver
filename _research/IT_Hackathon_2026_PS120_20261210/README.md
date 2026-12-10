# PackingSolver làm engine chính, giới hạn 120 giây

**Giữ PackingSolver reference làm bản chính**: hai controller mới chưa cải thiện ổn định. Kết quả tại RESULTS.md; RECOMMENDED_SOLVER.json trỏ bản mặc định. SELECTED_SOLVER.json vẫn lưu người thắng theo quy tắc riêng tập B (V1 giảm WA 0,33% trên B nhưng tăng WA 1,12% khi xét đủ 36 input A+B). Giữ kết quả thử nghiệm thất bại ở RESULTS_V1.md.

Không thay checker, corpus đã kiểm duyệt, epsilon, khe, biên, geometry core hoặc binary native. Dùng lại PackingSolver native và Python environment đã có; không cần ML/DL training hay website.

## Chạy một input

Từ thư mục này trong PowerShell, dùng đúng môi trường có sẵn:

```powershell
$ps120Python = '..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe'
Get-Content RECOMMENDED_SOLVER.json
```

Bản chính hiện tại (`recommended=reference`):

```powershell
& $ps120Python ..\IT_Hackathon_2026_FIT_FIX_20261210\pipeline.py solve --backend packingsolver `
  --input inputs\set_000181.json --output artifacts\my_reference\output.json `
  --budget 120 --seed 42 --workers 3
```

Hai bản thử nghiệm: V1 dùng `solver.py`, V2 dùng `solver_frontier.py`. Ví dụ chạy V2:

```powershell
& $ps120Python solver_frontier.py `
  --input inputs\set_000181.json --output artifacts\my_frontier\output.json `
  --budget 120 --seed 42 --workers 3
```

Đây là lệnh solver trực tiếp. Giới hạn wall-time 120s tính cả startup và ghi output được chặn thật trong benchmark harness. Solver dành 8s dự phòng nhưng tự nó không thay thế hạn ngoài. `workers=3` là tham số tương thích/metadata; native thread count giữ nguyên, harness giới hạn bằng CPU affinity. Dùng thư mục output mới cho mỗi lần chạy để giữ log/chứng chỉ rõ ràng.

## Các bản đối chứng

- Reference: lõi sửa khe/biên trước đó, bốn lượt PackingSolver tối đa 24s, seed 42–45.
- V1 adaptive: target bắt đầu baseline+1, dùng strip width từ chứng chỉ khả thi để ước lượng target sau; bốn lượt phân phối thời gian tăng dần. Giữ nghiệm hợp lệ tốt nhất; seed 42–45.
- V2 frontier: cùng chính sách target V1, tối đa sáu lượt; năm lượt đầu tối đa 12s, lượt cuối dùng ngân sách còn lại sau dự phòng. Seed 42–47; đây là thay đổi có chủ đích.

Các thay đổi gồm cả chọn target, số seed và chia thời gian. Chưa có ablation tách từng thành phần. Lần tìm thất bại không phải bằng chứng target bất khả thi. Không warm-start layout giữa các lượt và không gọi đây là SOTA mới.

## Dữ liệu và thứ tự thí nghiệm

1. Development: 4 input cũ; reference/V1 chạy 8 lượt trước khóa V1 bằng FROZEN_MODEL.json.
2. Evaluation A: 24 input mới, hai input mỗi trong 12 phân vị diện tích/bộ, seed chọn 20261210; reference/V1 chạy 48 lượt. Giữ V1 nguyên nguồn suốt đợt.
3. V2 được thiết kế sau khi xem một phần A; A vì vậy là dữ liệu chẩn đoán cho V2. V2 chạy 4 development rồi khóa FROZEN_FRONTIER.json.
4. Evaluation B: 12 input mới khác, một input mỗi phân vị, seed chọn 20261212; loại mọi input cũ/A. Reference/V1/V2 chạy 36 lượt. Không chỉnh solver sau khi đọc B.

Tổng cộng 40 input BTC riêng biệt, 96 lượt solver. Tất cả dùng cùng giới hạn ngoài 120s/input, cùng seed gốc 42, cùng snapshot input và checker. Không có nhãn tối ưu cho dữ liệu BTC; các file có thể còn cùng họ hình.

Bốn nhóm logical CPU [0,1,2], [4,5,6], [8,9,10], [12,13,14] chạy song song. Trong mỗi input các phương án lần lượt trên đúng cùng nhóm. A cân bằng thứ tự toàn mẫu nhưng cố định trong nhóm. B cân bằng vị trí từng phương án trong từng nhóm qua ba input/nhóm. CPU P/E/SMT, RAM và nhiệt dùng chung gây nhiễu thời gian; không so trực tiếp với bảng 40s chạy tuần tự trước.

## Kiểm tra và tái lập

13 test V1 đạt, statement coverage 85%; 8 test V2 đạt, statement coverage 100%. Qualification lưu trong artifacts, gồm hash source/test. Native e2e dùng input thật, output được checker độc lập chấm sau solver. Timeout/process error/output trễ bị tính n=0, WA=LW; không cứu điểm output quá hạn.

COMMANDS.md lưu các lệnh chính và file đã tạo. `summarize_final.py` tái chấm mọi output và kiểm tra hash/deadline/score/lịch chạy trước khi chọn phương án. Mỗi thư mục run lưu plan/results JSON+CSV, output, metrics, judge và logs. Plan và freeze từ chối ghi đè; muốn chạy lại dùng tên run mới và giữ đúng snapshot nguồn.

Checker cục bộ chưa đối chiếu checker chính thức BTC. Chưa bench hết 1000 input ở 120s, chưa đo đa seed độc lập/peak RSS và không chứng minh tối ưu.
