# Bộ điều phối GitHub Actions sáu tài khoản (`tools/gha_orchestrator`)

Công cụ độc lập để đóng gói, mã hóa, gửi job song song lên 6 repo tính toán `geo-sweeps`, theo dõi trạng thái, thu/giải mã/kiểm hash artifact và hủy đúng run ID theo từng đợt chạy.

Toàn bộ mã nguồn chỉ dùng thư viện chuẩn Python (`python >= 3.10`), `git`, `gh` và `openssl` có sẵn trên máy — **không phụ thuộc** vào cấu trúc thư mục hay mã nội bộ của Phase 0 (`launch_local.py`, `HYBRID_V1_BTC300/run.py`, `hv5010_finish.py`).

## 1. Kiến trúc bảo mật & phân tách repo

- **Repo private của đội (`lenamkhanhh/ITHackPackingSolver`)**: lưu mã điều phối, cấu hình mẫu sạch, mã solver/dữ liệu nội bộ và báo cáo kết quả đọc được.
- **6 repo tính toán (`<owner>/geo-sweeps`)**: chỉ nhận đúng 2 tệp trong mỗi nhánh orphan riêng của đợt chạy (`codex/<run_tag>`):
  - `.github/workflows/multi.yml` (workflow chung, không chứa bí mật hay dữ liệu cuộc thi)
  - `pack.enc` (payload mã hóa bằng OpenSSL `AES-256-CBC` + `PBKDF2` 200.000 vòng)
- **Artifact kết quả**: tên `multi-<batch>`, bên trong chỉ chứa `result.enc` đã mã hóa bằng secret `MVP_ARTIFACT_KEY` trên GitHub Actions.
- **Xác thực song song không đổi tài khoản `gh` toàn cục**:
  - Mặc định (`auth.mode = "gh_default"`): dùng phiên đăng nhập `gh` hiện tại trên máy nếu tài khoản đó đã có quyền push/Actions trên các repo `geo-sweeps`.
  - Tùy chọn theo từng repo (`auth.mode = "token_env"` hoặc `"token_file"`): chỉ truyền `GH_TOKEN` vào biến môi trường của tiến trình con riêng cho repo đó, tuyệt đối không gọi `gh auth switch`, không in token hay khóa mã hóa ra console/log/commit.

## 2. Yêu cầu cài đặt & tệp cấu hình cần chuẩn bị

### Công cụ trên máy local

- Python `>= 3.10` (`python`, và `pythonw` trên Windows cho watcher chạy ẩn)
- `git`
- GitHub CLI `gh` đã đăng nhập (`gh auth status`)
- `openssl` hỗ trợ `-aes-256-cbc -pbkdf2 -iter 200000`

### Khóa mã hóa `MVP_ARTIFACT_KEY` (không commit vào git)

Bộ điều phối tự tìm khóa theo thứ tự ưu tiên sau và **không bao giờ in giá trị khóa**:

1. Biến môi trường `MVP_ARTIFACT_KEY` (hoặc tên cấu hình trong `encryption.key_env`).
2. Biến môi trường `MVP_ARTIFACT_KEY_FILE` trỏ tới tệp khóa local.
3. Trường `encryption.key_file` trong tệp override local (ví dụ `local.override.json`, đã nằm trong `.gitignore`) hoặc tham số `--key-file`.
4. Tự động tìm tệp `<git-common-dir>/ithack-mvp-dataset-20261213-artifact.key` nếu `auto_discover_git_key: true`.

Trên cả 6 repo `geo-sweeps`, GitHub Actions secret `MVP_ARTIFACT_KEY` phải khớp cùng giá trị với khóa local.

### Tệp cấu hình mẫu (không chứa giá trị bí mật)

- [examples/smoke_config.json](examples/smoke_config.json): cấu hình smoke hạ tầng nhẹ 6 tài khoản (mỗi tài khoản 1 job in CPU/RAM, không chạy solver, không dùng dữ liệu cuộc thi).
- [examples/experiment.example.json](examples/experiment.example.json): mẫu cấu hình chạy thử nghiệm solver, tách rõ `solver_budget_s`, `runs_per_job`, `overhead_minutes` và `workflow_timeout_minutes`.
- [examples/local_override.example.json](examples/local_override.example.json): mẫu file override local (đường dẫn khóa hoặc `token_env` riêng từng repo) — copy ra tên `*.local.json` để dùng riêng trên máy, không commit.

### Phân bổ tải, `max-parallel` và tính timeout

- **Phân bổ tải**: dùng thuật toán LPT (xếp job nặng trước vào tài khoản có tổng tải dự kiến theo trọng số thấp nhất), đảm bảo quyết định hoàn toàn lặp lại được.
- **Giới hạn đồng thời**: mỗi tài khoản bị chặn cứng `max_parallel <= 20`. Lưu ý `20` là mức trần cấu hình của workflow; số job thực sự chạy cùng lúc còn phụ thuộc hàng đợi runner và giới hạn gói tài khoản GitHub.
- **Tách riêng timeout workflow và budget solver**:
  - `solver_budget_s`: ngân sách thời gian cho **một** lượt solver.
  - `runs_per_job`: số phương án/ca chạy **tuần tự** trong cùng một job runner.
  - `workflow_timeout_minutes`: bắt buộc phải lớn hơn hoặc bằng `ceil((runs_per_job * solver_budget_s) / 60) + overhead_minutes`. Nếu đặt nhỏ hơn, `doctor` và `prepare` sẽ báo lỗi ngay trước khi gửi job.

## 3. Các lệnh sử dụng

Chạy từ thư mục gốc của repo (có thể dùng `python -m tools.gha_orchestrator ...` hoặc `python tools/gha_orchestrator/cli.py ...`).

### Kiểm tra môi trường & quyền truy cập (`doctor`)

```powershell
python -m tools.gha_orchestrator doctor --config tools/gha_orchestrator/examples/smoke_config.json
```

### Đóng băng kế hoạch & manifest chưa gửi job (`prepare`)

```powershell
python -m tools.gha_orchestrator prepare --config tools/gha_orchestrator/examples/smoke_config.json --run-tag infra-smoke-20261222
```

Lệnh này tạo thư mục trạng thái riêng `<state_dir>/<run_tag>/` gồm `plan.json`, `MANIFEST.json` (chứa SHA-256 của toàn bộ mã và input) và bản chụp đóng băng `frozen_payload/`.

### Gửi đúng các shard chưa được gửi (`dispatch`)

```powershell
# Xem trước (không push)
python -m tools.gha_orchestrator dispatch --config tools/gha_orchestrator/examples/smoke_config.json --run-tag infra-smoke-20261222 --dry-run

# Gửi thật (chạy lại sẽ tự bỏ qua các tài khoản đã có shards/<owner>.json)
python -m tools.gha_orchestrator dispatch --config tools/gha_orchestrator/examples/smoke_config.json --run-tag infra-smoke-20261222
```

### Xem trạng thái theo từng tài khoản (`status`)

```powershell
python -m tools.gha_orchestrator status --config tools/gha_orchestrator/examples/smoke_config.json --run-tag infra-smoke-20261222
```

Hiển thị `queued (Q)`, `running (R)`, `completed (C)`, `failed (F)`, `run_id` và số batch đã thu theo từng repo.

### Xem log trực tiếp của một run trên GitHub Actions

Lấy `run_id` từ lệnh `status` (hoặc `<state_dir>/<run_tag>/STATUS.json`), sau đó chạy:

```powershell
gh run view <RUN_ID> --repo <OWNER>/geo-sweeps --log
```

Hoặc xem riêng log các bước lỗi:

```powershell
gh run view <RUN_ID> --repo <OWNER>/geo-sweeps --log-failed
```

### Thu, giải mã và kiểm tra hash kết quả (`collect`)

```powershell
python -m tools.gha_orchestrator collect --config tools/gha_orchestrator/examples/smoke_config.json --run-tag infra-smoke-20261222
```

Lệnh ghép đúng `commit` -> `run_id` -> artifact `multi-<batch>`, tải zip, giải mã `result.enc`, kiểm tra an toàn đường dẫn, đối chiếu SHA-256 với `output_hashes.json` (nếu worker phát sinh) và ghi dấu `batches/<batch>/done.json` để lần sau tự bỏ qua.

### Theo dõi tự động (`watch`) & chạy ẩn trên Windows

```powershell
# Chạy trực tiếp trong terminal hiện tại
python -m tools.gha_orchestrator watch --config tools/gha_orchestrator/examples/smoke_config.json --run-tag infra-smoke-20261222 --interval 30

# Chạy ẩn nền trên Windows (dùng pythonw.exe + CREATE_NO_WINDOW, không bật terminal nhấp nháy)
python -m tools.gha_orchestrator watch --config tools/gha_orchestrator/examples/smoke_config.json --run-tag infra-smoke-20261222 --interval 30 --detach
```

Mọi lệnh con (`gh`, `git`, `openssl`) trên Windows đều gắn cờ `CREATE_NO_WINDOW` (`0x08000000`) nên không làm nhấp nháy cửa sổ dòng lệnh.

### Khôi phục sau khi laptop sleep hoặc tắt máy

- **GitHub Actions vẫn tiếp tục chạy trên cloud khi laptop sleep hoặc tắt máy.**
- **Bộ theo dõi / thu local cần máy hoạt động** để gọi API, tải artifact và giải mã. Khi laptop sleep, tiến trình `watch` tạm ngừng; khi máy bật lại nó tiếp tục vòng lặp bình thường.
- Nếu tiến trình `watch` bị dừng do khởi động lại máy, chỉ cần chạy lại đúng lệnh `watch` (hoặc `collect`) cùng `--run-tag` cũ: bộ điều phối đọc lại `shards/*.json` và `batches/*/done.json`, **tuyệt đối không gửi lại job** và chỉ tải nốt các artifact còn thiếu.

### Hủy đúng run ID của đợt chạy (`cancel`)

```powershell
# Kiểm tra trước những run ID sẽ bị hủy
python -m tools.gha_orchestrator cancel --config tools/gha_orchestrator/examples/smoke_config.json --run-tag infra-smoke-20261222 --dry-run

# Hủy đúng các run ID khớp commit của đợt này (có thể lọc bằng --accounts owner1 owner2)
python -m tools.gha_orchestrator cancel --config tools/gha_orchestrator/examples/smoke_config.json --run-tag infra-smoke-20261222
```

Lệnh `cancel` đối chiếu lại `head_sha == commit` và `run_id` đã lưu trước khi gửi yêu cầu hủy, tránh hủy nhầm đợt chạy khác trên cùng repo.

## 4. Kiểm thử cục bộ & báo cáo smoke

Chạy bộ unit test + mock toàn vòng đời (không đẩy lên GitHub):

```powershell
python -m unittest discover -s tools/gha_orchestrator/tests -v
```

Báo cáo kết quả smoke hạ tầng nhẹ trên 6 tài khoản (chỉ đọc CPU/RAM và kiểm đối chiếu hash, không chạy solver): xem [SMOKE_REPORT.md](SMOKE_REPORT.md).
