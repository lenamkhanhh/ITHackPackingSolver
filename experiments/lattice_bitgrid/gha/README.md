# Hạ tầng GHA cho BOLT v3 (Stage 2/3)

Chạy bằng `tools/gha_orchestrator` có sẵn. Mỗi job = 1 runner `ubuntu-24.04`, ghim 3 CPU, `300 s`. Rust được build **trong job** (`cargo build --release`, ngoài ngân sách solver, giây build ghi vào kết quả).

| Suite | Số job | Loại | Đối thủ | Tài khoản | Workflow timeout | Ước tính 1 wave |
|---|---:|---|---|---|---:|---|
| `dev30_v3` | 30 | single (chỉ v3) | không | 6 core | 20 phút | ~7-8 phút |
| `dev30_v3_h2h` | 30 | pair | `wp22_final_z` | 6 core | 30 phút | ~13-15 phút |
| `btc60_v3_h2h` | 120 (60 ca x seed 42, 662607) | pair | `wp22_final_z` | 6 core (đủ 120 slot) | 30 phút | ~13-15 phút |
| `rg2_v3_h2h` | 93 (RealGarment v2, xoay theo từng ca) | pair | Finals v2.6 (`finals_solve.py`) | 6 core | 30 phút | ~13-15 phút |
| `thanh10_v3` | 10 | single | không | 6 core | 20 phút | **TẮT** (xem mục 5) |

Ước tính là suy ra từ các wave cũ (pair ~12-13 phút) cộng build Rust, chưa đo trên runner thật. Wave 121-142 job tự thêm 2 tài khoản phụ (`khanhdz36667`, `Nhan-cpp`, mỗi tài khoản 11 slot). Không bao giờ dùng `huypham1042007-alt`, `KhangCloudOps`, `SkyHappyyy`. Trên 142 job builder báo lỗi, hãy tách wave.

File đã sinh sẵn và commit: `config_dev30_v3.json` + `plan_dev30_v3.json`, `config_dev30_v3_h2h.json` + `plan_dev30_v3_h2h.json`. Các suite còn lại sinh khi cần (mục 2).

## 1. Trước khi bắn: sinh lại config sau khi merge

Payload gồm `v3_wrapper.py`, các file `*.py` cạnh nó (trừ `test_*`, `build_*`) và toàn bộ `rust_core/src` tại thời điểm sinh. Config commit hiện tại được sinh **trước khi** `v3_wrapper.py` được merge, nên `doctor`/`prepare` sẽ báo thiếu file cho tới khi wrapper có mặt. Sau khi merge xong mọi worker, chạy lại:

```powershell
$py = "D:\.Code\ITHackPackingSolver\.venv\Scripts\python.exe"   # hoặc python của bạn
& $py experiments/lattice_bitgrid/build_v3_gha_config.py --suite dev30_v3
& $py experiments/lattice_bitgrid/build_v3_gha_config.py --suite dev30_v3_h2h
& $py -m pytest experiments/lattice_bitgrid/test_v3_gha_config.py -q   # test_wrapper_present hết skip
```

## 2. Sinh các suite khác

```powershell
& $py experiments/lattice_bitgrid/build_v3_gha_config.py --suite btc60_v3_h2h   # 120 pair
& $py experiments/lattice_bitgrid/build_v3_gha_config.py --suite rg2_v3_h2h     # 93 pair
& $py experiments/lattice_bitgrid/build_v3_gha_config.py --suite thanh10_v3     # lỗi cho tới khi điền THANH10_CASES
```

Tuỳ chọn: `--seeds 42 271828` (đổi seed), `--run-tag <tên>` (mặc định `v3lb-<suite>`), `--out-dir <thư mục>`. Builder chỉ đọc `bench/data/dev`, `bench/data/realgarment_v2`, `RealGarment-100`; không mở `val`/`locked`.

## 3. Lệnh dispatch / watch / collect (chạy từ gốc repo)

Mỗi wave dùng **run-tag mới** (`prepare` từ chối ghi đè run đã dispatch). Ví dụ `dev30_v3`:

```powershell
$cfg = "experiments/lattice_bitgrid/gha/config_dev30_v3.json"
$tag = "v3lb-dev30-v3-20261226a"      # đổi hậu tố mỗi lần bắn

python -m tools.gha_orchestrator doctor   --config $cfg --run-tag $tag                 # công cụ + khoá + 6 repo
python -m tools.gha_orchestrator prepare  --config $cfg --run-tag $tag                 # đóng băng payload, MANIFEST.json (SHA-256)
python -m tools.gha_orchestrator dispatch --config $cfg --run-tag $tag --dry-run
python -m tools.gha_orchestrator dispatch --config $cfg --run-tag $tag                 # BẮN
python -m tools.gha_orchestrator status   --config $cfg --run-tag $tag
python -m tools.gha_orchestrator watch    --config $cfg --run-tag $tag --interval 30   # tự collect
python -m tools.gha_orchestrator collect  --config $cfg --run-tag $tag
```

Thay `$cfg` bằng `config_dev30_v3_h2h.json`, `config_btc60_v3_h2h.json`, `config_rg2_v3_h2h.json`. Muốn hủy: `python -m tools.gha_orchestrator cancel --config $cfg --run-tag $tag --dry-run`.

Kiểm tra offline (không gọi GitHub): `doctor --skip-remote`, `prepare`, và `pytest experiments/lattice_bitgrid/test_v3_gha_config.py`. `doctor` cần `openssl` và khoá `MVP_ARTIFACT_KEY` trên máy bạn (không được in hay commit khoá).

## 4. Báo cáo sau collect

Kết quả nằm ở `bench/work/lattice_bitgrid/<run_tag>/batches/<job>/`.

```powershell
$run = "bench/work/lattice_bitgrid/$tag"
# single (dev30_v3, thanh10_v3): file single.json
python experiments/lattice_bitgrid/gha/report_single.py --run-dir $run --out $run/report.json
# pair BTC60 / DEV30: file pair.json cùng dạng bs_pair_runner (v1 = nhà vô địch, trial = v3)
python experiments/wallpaper_router/report_h2h_btc60.py --run-dir $run --out $run/report.json
# pair RealGarment v2
python experiments/wallpaper_router/report_rg2.py --run-dir $run --out $run/report.json
```

`pair.json`: `v1` = champion (`wp22_final_z` chạy bằng `trial.py` đúng như `bs_pair_runner`, hoặc Finals v2.6 qua `finals_solve.py` cho RG2), `trial` = v3. Thứ tự hai nhánh đổi theo chẵn/lẻ của job (`order`). Mỗi nhánh có `wall`, `timeout`, `rc`, `valid`, `orientation_ok`, `n`, `u`, `min_gap_lb_mm`, `verdict`; thêm `dn`, `dp`, `saved_mm2`, và `build.build_s` (giây build Rust). `single.json` chỉ có nhánh `trial`.

## 5. Điều cần biết trước khi bắn

- **`thanh10_v3` đang tắt.** Danh sách 10 ca `thanh10` trích từ `RealGarment-100` không có trong repo (tài liệu chỉ nêu tên `real_048_bucket_hat_M_L_XL_rotB`). `results/robust1/THANH10_ROWS.jsonl` là bộ khác (Gen_test_2, `bench/thanh100`), không dùng. Điền các tên file (không có `.json`) vào `THANH10_CASES` trong `build_v3_gha_config.py` rồi sinh lại.
- **Hợp đồng wrapper** (`experiments/lattice_bitgrid/v3_wrapper.py`): runner gọi `python v3_wrapper.py INPUT OUTPUT --budget 300 --seed S --mode auto --tilt 0 --events PATH`, cwd = thư mục tạm của nhánh, `PYTHONPATH` = gốc payload. Wrapper phải in 1 dòng JSON (`valid, margin_ok, ori_ok, n, ub, utilization, min_gap_lb_mm, elapsed_s`) và thoát 0 khi mọi thứ ổn. Runner **không tin dòng đó**: chấm lại bằng `grade.py` (checker.py + `margin_audit(1.0001)`) và `check_orientation_compliance` cho B/S.
- **Biến môi trường cho wrapper:** `V3_RUST_BIN` = đường dẫn binary vừa build; `V3_FROZEN_DIR` = `<gốc>/frozen`. Runner cũng tạo symlink `checker/`, `solver/`, `experiments/hybrid_v1/frozen` trỏ vào `frozen/` để các đường dẫn theo repo vẫn chạy. Nếu wrapper tự tìm binary, nó nằm ở `experiments/lattice_bitgrid/rust_core/target/release/lattice_bitgrid` (payload tái dựng đúng cấu trúc thư mục repo cho `v3_wrapper.py` và `rust_core`).
- **Quy tắc timeout nhánh v3:** kill ở `budget + 2 s` (`V3_TO_GRACE_S`). Quá mốc đó là `timeout=true` và `valid=false`. Chạy trong khoảng `300-302 s` vẫn `valid` nhưng `within_budget=false`; đếm cột này khi xét cổng "0 TO". Nhánh champion giữ luật gốc của `bs_pair_runner` (`wall <= budget`). Wrapper nên dừng tìm kiếm trước `budget - 6 s` như spec.
- **Rust trên runner:** dùng `cargo` có sẵn; thiếu thì cài `rustup` minimal stable. Không dùng `--locked`; `Cargo.lock` luôn nằm trong payload. Crate cần mạng để tải `serde_json` (runner GitHub có mạng).
- **Chưa đo trên runner thật:** thời gian build Rust lạnh và thời gian wave ở bảng trên là ước tính. Đã thử offline: `cargo build --release` bằng `build_rust()` trên Windows (14 s), toàn bộ luồng runner với wrapper giả, `prepare` cho hai config đã commit. Đường `rustup` tự cài và pin CPU `sched_setaffinity` chỉ chạy trên Linux nên chưa thử.
- Runner có chế độ chạy thử cục bộ `V3_GHA_LOCAL=1` (bỏ kiểm tra Linux/Actions, hash payload, pin CPU).
