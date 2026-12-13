# Lệnh thực thi và file thay đổi

Không chạy native solver/build trên laptop. Local chỉ chạy kiểm thử giả lập,hình học nhỏ,schema và thống kê.
Build Rust,native probe,DEV/VAL/holdout/reference/BTC đều chạy trên Actions.
Danh sách đầy đủ file của phần E2E được lưu trong `TOUCHED_FILES.json`.
Các file dữ liệu/row được giữ tách với source trong `e2e_engine/` và `runs/`.

## Driver đã thực thi (từ root workspace)

```powershell
python _publish/manage_e2e.py dispatch
python _publish/manage_e2e.py resume_dispatch
python _publish/manage_e2e.py collect
python _publish/analyze_e2e.py
python _publish/manage_e2e_tune.py dispatch --mode search
python _publish/manage_e2e_tune.py collect --mode search
python _publish/select_e2e_parameters.py
python _publish/manage_e2e_tune.py dispatch --mode confirmation
python _publish/manage_e2e_tune.py collect --mode confirmation
python _publish/analyze_e2e_confirmation.py
python _publish/manage_e2e.py dispatch --cohort val
python _publish/manage_e2e.py collect --cohort val
python _publish/analyze_e2e_validation.py
python _publish/analyze_e2e_step4.py
python _publish/collect_e2e_lns_inputs.py
python _publish/manage_e2e_lns.py dispatch
python _publish/regrade_e2e_lns.py
python _publish/manage_e2e_lns.py collect
python _publish/analyze_e2e_lns.py
python _publish/prepare_e2e_step5_last.py
python _publish/manage_e2e.py resume_dispatch
python _publish/close_e2e_step5.py
python _publish/close_e2e_step6.py
python _publish/prepare_e2e_large.py metadata
python _publish/prepare_e2e_large.py pack --cohort holdout
python _publish/prepare_e2e_cached.py
python _publish/pin_e2e_audit_candidate.py
python _publish/manage_e2e_large.py dispatch --cohort holdout
python _publish/manage_e2e_large.py collect --cohort holdout
python _publish/analyze_e2e_large.py --cohort holdout
python _publish/prepare_e2e_large.py pack --cohort reference
python _publish/prepare_e2e_blackbox_reuse.py
python _publish/manage_e2e_large.py dispatch --cohort reference
python _publish/manage_e2e_large.py collect --cohort reference
python _publish/analyze_e2e_large.py --cohort reference
python _publish/authorize_e2e_six_accounts.py
python _publish/enable_e2e_six_runner.py
python _publish/collect_e2e_capacity.py
python _publish/prepare_e2e_large.py pack --cohort btc
python _publish/package_e2e_tune.py
python _publish/manage_e2e_large.py dispatch --cohort btc
python _publish/status_e2e_large.py --cohort btc
python _publish/manage_e2e_large.py collect --cohort btc
python _publish/analyze_e2e_large.py --cohort btc
python _publish/summarize_e2e_throughput.py
python _publish/inspect_e2e_worst.py
python _publish/finalize_codex_e2e.py
python _publish/write_e2e_reproduction_notes.py
python _publish/verify_e2e_delivery.py
```

`prepare_*`, `close_*`,source hashing/sync và packaging chỉ sửa source/metadata hoặc sao chép data;không solve.
Mỗi native epoch có `*_RUNS.json`,`*_PLAN.json`,`*_RECEIPTS.json` để chỉ đúng input/source/budget.
`resume_dispatch` chỉ nhận lại receipt hoặc các shard chưa gửi,không lặp shard đã có.
Lỗi GitHub trả mã run trễ đã sửa bằng cách lưu trực tiếp URL/id mà lệnh dispatch trả về.

## Kiểm thử local đã chạy

- `test_e2e_grow35.py`:controller/fallback/budget bằng giả lập.
- `test_e2e_parallel.py`, `test_stable_blocks.py`, `test_e2e_simd_pipeline.py`:quyền sở hữu tiến trình/deadline/worker.
- `test_e2e_tune_block.py`, `test_e2e_native_options.py`, `test_e2e_tuned_pipeline.py`:CLI tham số và fallback.
- `test_e2e_pairs.py -k "not grid"`:rigid transform,số lượng,ghép/tách;grid thật chỉ chạy Actions.
- `test_e2e_proxy_block.py`, `test_e2e_geometry_pipeline.py`:certification của mảnh gốc và hook restoration.
- `test_e2e_window_lns.py`, `test_e2e_lns_probe.py`:9test đạt,coverage96% ở mốc probe1.
- `test_e2e_lns_hybrid.py`, `test_e2e_lns_pipeline.py`, `test_e2e_solver.py`:20test đạt,coverage95% ở mốc hybrid.
- `test_e2e_solver.py`:14test đạt sau hoàn thiện CLI;runtimecoverage98–99%.
- `e2e26/test_large_bench.py`:4test đạt,coverage92%;790case chia6không trùng/thiếu và chặn locked trước freeze.
- `_publish/test_e2e_large_stats.py`:2test đạt,bootstrap theo ca và ΔWA đúng.
- `e2e26/test_lns_audit.py`:so float provenance không được làm đổi bool verdict/số bộ;1test đạt.
- `python -m py_compile`:các driver/probe mới trước khi dispatch.

Các testcase RED được commit trước triển khai controller;đã giữ lịch sử,chỉ gửi bản GREEN lên Actions.
Coverage chỉ áp dụng vào module ghi trong từng lệnh,không phải tỷ lệ toàn bộrepo.

## Kiểm thử remote và các lỗi được giữ lại

- Build Sparrow SIMD và bảnCLI23tham số;5test Rust cấu hình đạt.
- Mỗi DEV/VAL epoch có qualification,mock contracts,source hash,đối chiếu checker gốc và chấm lại độc lập.
- Fixture runtime5ca:1mảnh,tròn,nhiều mảnh nhỏ,ép nhánh khôngAVX2 và tiêm lỗi native.
- Fixture nhiều mảnh ban đầu sai schema60>40;đã sửa39và chạy lại riêngfixture,sameenginehash.
- LượtDEV2 bước3 thiếu bit executable,bảyhash engine/config/checker không đổi khi sửa quyền;giữepochlỗi riêng.
- LNS chấm lại khác~1e−14mm giữaCPU;chỉ sửa so provenance,không nới checker/margin,same native artifact.
- 3acc bổ sung đã qua kiểm khóa dữ liệu và≥3CPU;probe không chạy native và không đọc locked.

## Git và khóa bảo vệ

Chỉ commit các đường dẫn E2E/README/docs thuộc nhiệm vụ;không lấy những thay đổi không liên quan.
Private receiver:`lenamkhanhh/ITHackPackingSolver`;không push vàoVinh.
SáurepoActions là các repo đã có và được anh cho phép;sync bằng commitfast-forward có parent,không forcepush.
Gitpush dùng `-c http.postBuffer=524288000 -c http.version=HTTP/1.1` khi truyền source/blob.
`FINAL_20261213/solve.py` phải giữ SHA256 `ac920007767b04b9a5fc86fa9b71553d0950001b030dfd376bb451143ede8a0d`.
Checker phải giữ SHA256 `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`.
Khóa artifact chỉ được gửi vào `gh secret set` bằng stdin;không có giá trị khóa trong source/receipt/lệnh.
