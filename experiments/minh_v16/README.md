# Đo minh v16

Nguồn mình ghim fd8f502f14f351abdef90050aa1d72fdbb13936b. Đối thủ ghim 11bf166ac719012026cbd162fc4e8cfce48d9886, clone trên Actions và build nguyên scripts/build_sparrow.sh. Repo private chỉ chứa bộ điều phối và rows số liệu.

33 case_id lấy theo thứ tự xuất hiện trong results/E2E/ROUND2/LARGE_REFERENCE_ROWS.jsonl, đối chiếu plan tham chiếu. Hai ca dev và một ca val đã có trong danh sách được giao. Tất cả đều thuộc BTC, không có test_locked.

Mỗi ca dùng một runner ubuntu-24.04, ghim ba CPU. Chạy ba cặp tuần tự. Case index chẵn chạy mình trước, lẻ chạy minh trước. Mình seed 42/43/44, minh dùng seed mặc định qua CLI. Budget CLI 120 s, timeout ngoài 120 s, quá giờ giết process group. Wall tính cả khởi động Python và ghi output, không tính build/chấm. Các biến BLAS/OMP/MKL = 1 trên cùng môi trường cả hai bên. Python 3.12, dependency theo requirements.lock.txt của mình.

Workflow push trên các nhánh codex/minh-v16-run ở sáu geo-sweeps, tối đa sáu job mỗi tài khoản. Không sửa main của các repo này. Bundle mã hóa bằng secret MVP_ARTIFACT_KEY. Đối thủ chỉ tồn tại trong runner dùng một lần, không upload code, binary, patch, log hay output đối thủ. Chỉ rows.jsonl rời runner.

Lệnh dùng từ gốc worktree private (Windows hoặc Linux có Git, OpenSSL và gh) được thực hiện theo thứ tự sau.

1. git fetch origin, tạo worktree codex/minh-v16 từ origin/main, đọc spec trên máy.
2. Đặt MINHV16_KEY tới file khóa và MINHV16_OUT tới thư mục ngoài checkout. Chạy python experiments/minh_v16/launch.py một lần. Script tạo và push sáu nhánh mới, tuyệt đối không dùng lại nếu các nhánh đã tồn tại.
3. python experiments/minh_v16/status.py để xem trạng thái, python experiments/minh_v16/collect.py để chờ và tải rows.
4. python experiments/minh_v16/summarize.py để kiểm đủ 198 rows và ghi báo cáo.
5. Kiểm cú pháp bằng ast.parse, kiểm lỗi F/E9 bằng ruff và git diff --check. Commit chỉ experiments/minh_v16 và results/minh_v16, push codex/minh-v16.

Các job build lại độc lập nên thời gian chờ gồm build và hàng đợi. Không tái chạy phép đo để chọn kết quả tốt. Artifact rows giữ 30 ngày và có bản sao trong repo private. Chênh lệch giữa các seed có cả nhiễu thời gian và lịch luồng.
