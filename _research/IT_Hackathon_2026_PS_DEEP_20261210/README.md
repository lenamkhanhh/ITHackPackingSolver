# PackingSolver native: research, apply và kiểm tra độ ổn định

**Bản khuyến nghị sau benchmark: `research_search` + `local_feasible`.** Trên 36 evaluation, tăng/hòa/giảm 4/32/0 và giảm tổng vải thừa 2,70%; tám ca đổi seed đạt 2/6/0, giảm 4,52%. Bốn ca thắng ban đầu được xác nhận bằng seed thứ ba: ba ca tiếp tục tăng một bộ, một ca hòa. Không có ca giảm trong các lượt đã đo. Đây là kết quả trên bộ benchmark đã dùng để tuning/replication, chưa phải khẳng định trên toàn bộ 1000 input hay môi trường chấm BTC.

RESEARCH.md chứa ma trận các hướng tối ưu và nguồn pinned. RESULTS.md được xuất sau khi đủ tất cả phase; RECOMMENDED_SOLVER.json chỉ rõ bản dùng mặc định và kết quả cổng ổn định. Thư mục này không sửa checker hay source/binary cũ.

## Bản thử đã áp dụng

`native.py` chuyển đúng vector/circle gốc sang PackingSolver, giữ khe 1mm, boundary 0, no mirror và miền quay 0–360°. Đã xác nhận binary cũ trùng release chính thức pinned. Trong chín native profile, screening chọn **local search direct trigonometry riêng + feasibility** (`local_feasible`).

Hai controller thử trên development:

- `research_search`: cùng prior mật độ 0,82 của reference; tối đa 8 lượt, hai lượt đầu tối đa 24s, các lượt sau tối đa 48s trong thời gian còn lại. Native dừng khi tìm đủ target thay vì tiếp tục thu ngắn strip của cùng N.
- `reference_tail`: gọi nguyên reference, sau đó thử thêm best+1 trong thời gian còn lại. Tối đa hai lượt bổ sung, không đọc output của run khác và không làm mất incumbent trong chính run đó.

Cả hai chừa 8s và chỉ nhận nghiệm qua checker cũ. Phần thời gian thực dùng, số seed/attempt và profile ghi trong metrics. Chưa tách ablation từng yếu tố; không gọi là SOTA mới.

## Chạy input đơn

Từ thư mục này bằng PowerShell:

```powershell
$psDeepPython = '..\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe'
Get-Content RECOMMENDED_SOLVER.json
Get-Content SELECTED_CANDIDATE.json
```

Bản reference:

```powershell
& $psDeepPython ..\IT_Hackathon_2026_FIT_FIX_20261210\pipeline.py solve --backend packingsolver `
  --input inputs\set_000181.json --output artifacts\my_reference\output.json `
  --budget 120 --seed 42 --workers 3
```

Bản được khuyến nghị đã khóa (đọc mode từ SELECTED_CANDIDATE.json):

```powershell
$psDeepMode = (Get-Content SELECTED_CANDIDATE.json -Raw | ConvertFrom-Json).mode
& $psDeepPython solver.py --mode $psDeepMode --profile local_feasible `
  --input inputs\set_000181.json --output artifacts\my_candidate\output.json `
  --budget 120 --seed 42 --workers 3
```

Dùng thư mục output mới cho từng lần chạy. Lệnh trực tiếp có dự phòng 8s; **hard wall thật** tính cả startup/IO/validation/ghi output do benchmark harness áp đặt ở bên ngoài. `workers=3` là CLI/metadata tương thích; native thread count không sửa, CPU được harness ghim vào ba logical CPU.

## Dữ liệu và đối chứng

Giữ đúng 40 input cũ, SHA byte-identical. Bốn development dùng chọn native profile/controller. Đợt main chạy reference và ứng viên trên đủ 40 ca; kết quả chính chỉ lấy 36 evaluation. Tất cả đã được benchmark từ trước, nên đây là tuning/replication, không phải holdout chưa thấy.

Sau main, 8 ca đã chọn trước được chạy cặp lại với root seed 314159. Root seed 42 dùng chuỗi native tối đa 42–49; seed thứ hai không trùng chuỗi đó. Cùng geometry, đổi seed không được tính thành tám input mới.

108 lượt có hard cap 120s theo lịch ban đầu: 12 development +80 main +16 đổi seed. Sau đó lặp thêm toàn bộ ca evaluation có chênh lệch (cả tăng lẫn giảm) ở seed 271828, đảo thứ tự hai phương án; đây là xác nhận có chọn mẫu, báo riêng và không thay cổng tám ca ban đầu. Ngoài ra có 72 probe ngắn (native cap 24s, outer cap 30s), báo riêng để không trộn với đối chứng full-budget. Giữ cả probe không tìm được target và một nghiệm maximal-spaces bị checker loại vì khe nhỏ hơn chuẩn.

Mỗi cặp cùng CPU group và chạy lần lượt; bốn nhóm [0,1,2], [4,5,6], [8,9,10], [12,13,14] chạy song song. Main/stability cân bằng thứ tự trong từng nhóm. P/E/SMT, RAM và thermal dùng chung vẫn gây nhiễu; đây không phải môi trường chấm chính thức BTC.

## Cổng ổn định

Quy tắc được ghi trước main: không invalid/timeout; giảm tổng WA và số ca tăng nhiều hơn giảm trên cả 36 evaluation lẫn 8 ca đổi seed; không quá 3 ca giảm trong 36 evaluation. Nếu không đạt, giữ reference làm mặc định. Kết quả chỉ có giá trị trong mẫu đo, chưa chứng minh tối ưu hay tổng quát lên toàn bộ 1000 file.

21 test mới đạt, native adapter 100% statement coverage và controller 96,30%; có actual-native test và kiểm tra giữ incumbent khi lỗi/hết giờ. Checker v1.0.1, epsilon 1e-6mm và corpus QA không đổi. Các output được tái chấm bằng checker cũ trước khi xuất kết luận.

Main được tiếp tục sau yêu cầu sleep máy: giữ 24 cặp hoàn chỉnh, chạy lại cả hai phía của cặp bị ngắt. Cả 49 kết quả trước pause vẫn lưu trong checkpoint; một reference chưa đủ cặp được thay bằng cặp chạy lại, không ghép hai phía trước/sau sleep. Năm test resume mới đạt; source solver/checker/binary vẫn cùng SHA.

COMMANDS.md liệt kê lệnh/file. FROZEN.json gắn hash trước main, các plan giữ input/seed/order và raw output/metrics/judge/log/certificate nằm trong artifacts. artifacts_manifest.json là checkpoint SHA cục bộ; thư mục research đang bị Git ignore, không force-add/commit.
