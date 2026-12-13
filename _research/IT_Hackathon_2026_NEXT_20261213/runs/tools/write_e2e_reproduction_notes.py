"""Document executed tools and source inventory, without changing any solver."""
import hashlib,json,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent;PRIVATE=P/'packingsolver';N=PRIVATE/'_research/IT_Hackathon_2026_NEXT_20261213';R=N/'runs'
relative=N.relative_to(PRIVATE).as_posix()
repro='''# Tái lập nghiên cứu E2E

Mặc định được bảo vệ nằm ở `../IT_Hackathon_2026_FINAL_20261213/solve.py`.
`solve_next.py` là entry nghiên cứu, chưa được duyệt thay mặc định.
Engine và dependency được lưu đầy đủ trong `e2e_engine/`; Linux x86-64, Python3.13.

## Chạy một input trên Actions/Ubuntu

Không build hay benchmark solver trên laptop trong đợt này.
Các lệnh dưới đây dùng trên máy cloud; chạy từ gốc repo private:

```bash
python -m pip install numpy==2.3.5 shapely==2.1.2 psutil==7.2.2 spyrrow==0.10.0
chmod +x _research/IT_Hackathon_2026_NEXT_20261213/e2e_engine/lib/m_warm/bin/rebuilt_irregular
chmod +x _research/IT_Hackathon_2026_NEXT_20261213/e2e_engine/lib/m_rot/bin/sparrow_target
chmod +x _research/IT_Hackathon_2026_NEXT_20261213/e2e_engine/budget31v2/native/sparrow_deadline
python _research/IT_Hackathon_2026_NEXT_20261213/solve_next.py --input in.json --output out.json --budget 120 --seed 42
```

Chạy CLI trực tiếp chỉ kiểm chức năng; so sánh công bằng phải qua harness ghim3CPU và hard120s.
Workflow `e2e26-large.yml` lưu trong `e2e_engine/.github/workflows/` thực hiện việc đó.
Không sửa code, seed hay cấu hình của lượt audit đã có kết quả.

## Điều phối 6 tài khoản

790ca được chia132/132/132/132/131/131,trên6repo đã có;không tạo tài khoản/repo mới.
Đo thực tế:3acc cũ đạt20job đồng thời và xong~14phút;3acc mới cao nhất8job,xong37–38,65phút.
Chia đều số ca vì vậy tạo đuôi chậm;lượt mới nên chia theo throughput thực tế,không dựa vào số acc.
Số đo/khuyến nghị nằm ở `runs/SIX_ACCOUNT_THROUGHPUT.json`;không rerun audit này để thử điều phối.

## Bản code và dữ liệu thực tế

- `runs/STEP7_FIXED_SOLVER.json`:hash80file engine cố định qua cả3cohort.
- `runs/E2E_SOURCE.json`, `runs/E2E_SYNC.json`:commit source chính và snapshot của từng repo.
- `e2e_engine/e2e26/SOURCES.json`:hash toàn bộ runtime, dữ liệu mã hóa và cấu hình.
- `runs/STEP7_*_PLAN.json`:đúng danh sách100/33/790input;seed42,120s,3CPU.
- `runs/PAYLOAD_*_RECEIPT.json`:input BTC khớp byte với nguồn cũ;90caMVP so JSON tương đương.
- `runs/STEP7_CACHED_SOURCES.json`:hash cache mặc định và commit/blob nguồn đối chứng.

Dữ liệu train gốc: https://github.com/miqua2308/ITHackathon/tree/74dc598ba24ae50e4b483cc6d452a932927db66c/train
Không augment trong lượt audit. Các dải n+1 chỉ là subproblem DEV để thử LNS,không thêm vào mẫu độc lập.
Gói input/raw artifact được mã hóa;khóa nằm ngoài Git và trong Actions Secret `MVP_ARTIFACT_KEY`.
Không chép khóa vào source,command line hay README.

## Xem log và kết quả

Lấy `databaseId`, `repository` từ `runs/STEP7_<COHORT>_RUNS.json`:

```bash
gh run view RUN_ID -R OWNER/geo-sweeps --log
gh run view RUN_ID -R OWNER/geo-sweeps --json status,conclusion,jobs
gh run download RUN_ID -R OWNER/geo-sweeps -n large-verified-btc-SHARD -D DEST
```

`*_ROWS.jsonl` là số liệu đã được chấm lại độc lập trên Actions;`*_RECEIPTS.json` chứng minh inventory/hash/run.
Log GitHub/raw artifact có thời hạn lưu;rows,hash,receipt,source và báo cáo đã được lưu trong repo private.
Lượtminh33clone đúngcommit `eceb083bc320055a578426441c0198373790b264` lúc chạy;
binary đối chứng tái dùng từ build đã xác minh trong `runs/STEP7_BLACKBOX_REUSE.json`.
Không vendor code/patch/hằng số hay binary đối chứng vào engine của mình.

## Driver và kiểm thử

Các driver gốc được lưu trong `runs/tools/`. Chúng giả định layout workspace:
`_publish/packingsolver` là repo private và `_publish/benchpub` là checkout runner.
Muốn chạy driver,copy chúng ra `_publish/`;entry `solve_next.py` không cần layout này.
Không gọi `dispatch` để chạy lại audit đã tiêu thụ;dùng các receipt/run ID để tiếp tục thu kết quả.

Xem `runs/IMPLEMENTATION_COMMANDS.md` để biết lệnh đã chạy và file đã đụng.
Locked300 chưa được đọc;7ca tham chiếu locked là tập con của300,không phải7ca cộng thêm.
'''
(N/'REPRODUCE.md').write_text(repro,encoding='utf8')
base=subprocess.check_output(['git','rev-parse','91b6a9f^'],cwd=PRIVATE,text=True).strip()
files=subprocess.check_output(['git','diff','--name-only',base,'HEAD','--',relative,'README.md','docs/khanh'],cwd=PRIVATE,text=True).splitlines()
files+=subprocess.check_output(['git','diff','--cached','--name-only','--',relative,'README.md','docs/khanh'],cwd=PRIVATE,text=True).splitlines()
anticipated=[f'{relative}/STEP7.md',f'{relative}/STEP7_ROWS.jsonl',f'{relative}/REPRODUCE.md',
    f'{relative}/CURRENT_STATUS.md',f'{relative}/runs/IMPLEMENTATION_COMMANDS.md','docs/khanh/CODEX_E2E_REPORT.md']
files=sorted(set(files+anticipated))
inventory=dict(scope='E2E task files since first archived CODEX plan; other worktree changes excluded',
    baseline_commit=base,files=files,default_solver_sha256=hashlib.sha256((PRIVATE/'_research/IT_Hackathon_2026_FINAL_20261213/solve.py').read_bytes()).hexdigest())
(R/'TOUCHED_FILES.json').write_text(json.dumps(inventory,indent=2),encoding='utf8')
commands='''# Lệnh thực thi và file thay đổi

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
'''
(R/'IMPLEMENTATION_COMMANDS.md').write_text(commands,encoding='utf8')
print(json.dumps(dict(reproduction_notes=True,touched_file_inventory=len(files))))
