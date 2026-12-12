# Step 0 — an toàn khe, đang kiểm chứng

Chưa qua cổng G; chưa triển khai B/C/D/E và chưa đổi solver mặc định.

## Điều kiện cố định

- Dùng lại 4 development case và 36 evaluation case đã có, không tạo/augment data.
- Checker nguyên bản SHA-256 `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`.
- Hạn ngoài 120 s, 3 logical CPU; tất cả native/timed runs trên Kaggle CPU.
- Seed 42. Pilot: 4 case × 2 profile × 2 lần lặp = 16 lượt. Main: 36 case × 5 profile = 180 lượt.
- `reference120` giữ budget engine gốc 120 s. `reference105` và các ứng viên dùng engine 100 s + dự trữ 5 s hậu xử lý. Chênh lệch gap đo với `reference105`; cầu nối với 120 s báo riêng.
- Khe dựng: 1,005 / 1,01 / 1,02 mm; xoay rigid xác định tối đa 1e-6 rad. Chỉ nhận perturbation qua checker cũ và audit khoảng hở ≥ 1,0001 mm.
- Một block case/seed/repeat chạy tuần tự trên cùng VM. Lưu cả các lần lỗi, instance/certificate/log và hash manifest.
- Nguồn điều kiện chi tiết: `STEP_0_PROTOCOL.json`, `DATA_PLAN.json`, `SOURCE_FREEZE.json`, `BUNDLE_PIN.json`.

## Đã xác minh

- Mock/IO/fresh-process tests: **18/18 pass** cả local và ba VM Kaggle của revision R2. Local không chạy binary/benchmark.
- Coverage cloud trước R2: **99,34%** trên `safety.py` + `solver_v2.py` (17 tests); cần phân biệt với full benchmark.
- Native smoke đầu tiên: 18 bộ, checker hợp lệ, native spacing 1,01 mm; bound khoảng hở 1,009997500001133 mm.
- Worker website đúng SHA `707eb94db130da8a1c61be21bbfdb58a635995837cc1f74e9ec36fbf0e9707a2` đã chạy trên Kaggle sau khi người dùng cho phép. Smoke trước/sau jitter đều valid và 18 bộ. Đây là implementation website công bố, chưa xác nhận checker chấm chính thức.
- Harness diagnostic bên ngoài SHA `99c86fba453eac476fbe26def38a353f277b29ddfa5e098404887f561aef301a`; không đưa JS bên thứ ba vào repo, không nộp website.

## Lỗi kỹ thuật được giữ lại

Pilot R0 phát hiện entry phục hồi `sys.path` trước khi controller lazy-import `solver`; các tiến trình dừng trước native. Đã giữ source bundle, output 0, log và traceback. Hai block đầu (4 lượt) được ingest; thêm một block (2 lượt) đã thu raw. Các lỗi vẫn là lỗi ở revision R0, không chuyển thành điểm hợp lệ và không trộn vào kết luận R2.

Sửa: preload đúng controller dưới đường dẫn gốc trước khi phục hồi search path. Thêm test tiến trình mới (RED tái hiện lỗi, GREEN sau sửa). Chạy lại **toàn bộ** lịch pilot với mã job `r2_...`, không chọn lại riêng các kết quả kém. Một lỗi đường dẫn tương đối của script diagnostic cũng được giữ log và sửa trước phép đối chiếu thành công.

## Trạng thái

R2 đang chạy pilot trên acc2/slot1 và acc3/slot1–2; không dùng acc4. Main 180 lượt chưa bắt đầu. Chưa có số liệu đủ để kết luận mất/tăng WA hoặc chọn khe. Chỉ đi tiếp sau báo cáo đủ dữ liệu và cổng G.

## Lệnh kiểm tra chính

```powershell
python -m pytest tests -q --tb=short --junitxml=qualification/green_r2_18.xml
python bench.py pilot
python bench.py main
python ..\prepare_arch_bundle.py green  # chạy tại root packingsolver, trước timed R2
```

Cloud dùng owner-guard `arch_remote.py` với account, slot và RPC session chính xác. Các thao tác đã chạy: inventory/quota/capacity; push archive; giải nén, đối chiếu hash; pytest với coverage; native smoke; fetch worker đúng SHA; diagnostic Node timeout 30 s; background `queue_run.py`; kéo và kiểm manifest. Pipeline/solver/binary/checker gốc không chỉnh sửa.
