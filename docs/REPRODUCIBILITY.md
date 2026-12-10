# Kiểm chứng và tái lập

## Một input trên Windows

Yêu cầu Windows x64, Python 3.14, Git, PowerShell. Binary Windows đã đo có sẵn.

```powershell
git clone https://github.com/lenamkhanhh/ITHackPackingSolver.git
cd ITHackPackingSolver
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$psPackingPython = '.\_research\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe'
& $psPackingPython scripts\run_solver.py `
  --input _research\IT_Hackathon_2026_PS_DEEP_20261210\inputs\set_000181.json `
  --run-dir runs\example --seed 42 --cpus 0,1,2
```

Chọn ba logical CPU khả dụng; mỗi run-dir phải mới. `--method reference` chạy
đối chứng Windows. Wrapper giữ hạn ngoài 120s, ghi output/metrics/execution/log/judge.
Không chạy benchmark dài trên laptop đang hạn chế CPU; lệnh không tự gửi bài BTC.

## Kiểm file khi clone

Không cần dependency để kiểm mọi blob Git, chỉ I/O và hash:

```powershell
python scripts\verify_git_tree.py --revision HEAD
```

PUBLISH_MANIFEST mô tả gói hiện tại, không tự chứa hash chính nó. SNAPSHOT_SOURCE_MANIFEST chỉ mô tả bảy giai đoạn ban đầu và giữ làm provenance lịch sử. Verifier đối chiếu pathset, size, SHA256; không chạy solver/rejudge.

Kiểm một shard mới:

```powershell
$stage = '_research/IT_Hackathon_2026_PS_WARM_20261210'
python "$stage/verify_collection.py" "$stage/artifacts/main/shard_0" `
  --plan "$stage/remote_reports/PLAN.json" --report runs/collection_shard_0.json
```

Lặp với bốn development shard, tám main shard khi cần. Report phải ngoài shard đã seal. Hash không thay thế rejudge; các shard đã rejudge trên Kaggle, biên bản gốc ở VERIFIED và FINAL_VERIFICATION.

## Một input trên Kaggle/Linux

Đặt clone ở `/kaggle/working/ps`, dùng worker riêng để không tranh CPU. Xem HOST.json từng worker cho phần cứng và Python thực tế. Package chính:

```bash
cd /kaggle/working/ps
python -m venv --without-pip /kaggle/working/psenv
python -m pip --isolated --python /kaggle/working/psenv/bin/python install \
  --index-url https://pypi.org/simple numpy==2.3.5 shapely==2.1.2 \
  psutil==7.2.2 pytest==9.1.1 coverage==7.15.2 wrapt==1.17.3
export PS_NATIVE_EXE=$PWD/_research/IT_Hackathon_2026_PS_WARM_20261210/bin/rebuilt_irregular
export PS_WARM_EXE=$PWD/_research/IT_Hackathon_2026_PS_WARM_20261210/bin/warm_runner
chmod +x "$PS_NATIVE_EXE" "$PS_WARM_EXE"
```

Đối chiếu hai binary với `hashes` trong `remote_reports/PLAN.json`. `warm.py --mode current` gọi controller tốt nhất, nhưng CLI này tự nó không thay thế harness hard120. Ví dụ dùng harness thật:

```bash
/kaggle/working/psenv/bin/python - <<'PY'
import json, pathlib, sys
root = pathlib.Path('/kaggle/working/ps')
stage = root / '_research/IT_Hackathon_2026_PS_WARM_20261210'
sys.path.insert(0, str(root / '_research/IT_Hackathon_2026_CHECKER_20261210'))
import psutil
from benchmark_fair import run_process, scored_verdict
from checker import check_files, parse_instance, load_json_text
source = stage / 'inputs/set_000181.json'
run = root / 'runs/linux_example'
run.mkdir(parents=True, exist_ok=False)
cpus = sorted(psutil.Process().cpu_affinity())[:3]
assert len(cpus) == 3
command = [sys.executable, str(stage/'warm.py'), '--mode', 'current',
           '--input', str(source), '--output', str(run/'output.json'),
           '--budget', '120', '--seed', '42']
execution = run_process(command, 120, cpus, run/'process.log')
verdict = check_files(source, run/'output.json')
score = scored_verdict(parse_instance(load_json_text(source.read_text())), verdict, execution)
for name, value in [('execution', execution), ('judge', verdict), ('score', score)]:
    (run/f'{name}.json').write_text(json.dumps(value, indent=2))
print(json.dumps(score, indent=2))
PY
```

Đổi mode để thử continuous_prior/ladder_cold/ladder_warm; giữ seed/CPU/budget giữa các phía. Ví dụ được ghép từ thành phần đã đo, chưa chạy lại trong đợt dọn repo. Windows dùng lệnh ở đầu tài liệu này.

## Dựng native / lặp protocol

[remote_setup.sh](../_research/IT_Hackathon_2026_PS_WARM_20261210/remote_setup.sh) lưu build recipe: upstream đã pin, GCC13.3, CLP off, HiGHS on. [warm_target.cmake](../_research/IT_Hackathon_2026_PS_WARM_20261210/warm_target.cmake) thêm runner bên ngoài, không sửa engine upstream. Setup thuộc luồng bundle cũ, cần `BUNDLE_SHA256.json`, `LINUX_RELEASE.json`; không gọi trực tiếp trên clone chưa staging hai file này. Provenance/build logs ở remote_reports.

Dùng **workspace chạy mới**, không ghi đè các artifact/SELECTED đã lưu. [experiment.py](../_research/IT_Hackathon_2026_PS_WARM_20261210/experiment.py) có `prepare`, `run`, `select`; prepare khóa source, binary và đường dẫn tuyệt đối tại môi trường thật. Lưu archive riêng và bỏ output/selection điều khiển cũ khỏi workspace mới trước khi prepare. Không sửa PLAN lịch sử để giả vờ dùng cùng binary nếu đã rebuild.

Protocol: 4 development × 3 seed × 5 method, chọn continuous baseline theo WA rồi khóa selection; 36 evaluation × 3 seed × 4 method. Shard theo case, các method một block case/seed trên cùng VM, chạy tuần tự, xoay thứ tự. Ba logical CPU, external hard120; seed gốc 42/314159/271828, ánh xạ native cố định trong code.

Runtime tar chuyển máy cũ đã bỏ vì trùng source/binary. Bản v2 từng thiếu copy input vào thư mục stage; worker copy từ 40 input DEEP byte-identical và xác minh trước bench. Không coi runtime tar cũ là gói tái lập hoàn chỉnh; binary hiện lưu riêng, SHA trong PLAN.

## Xác minh và giới hạn

- Checker nội bộ độc lập, SHA giữ nguyên; không phải checker BTC.
- Đợt mới: 28 test mới và 86 checker/harness test pass trên worker; XML giữ lại. 492 run hợp lệ, 12 shard rejudge/tải về/kiểm SHA.
- Windows: 26 test và 116 rejudge pass trong lần xuất bản đầu; report cũ chỉ có phạm vi đó.
- Đợt dọn/push làm I/O, hash, rà tài liệu và kiểm Git; không chạy lại test/build/benchmark trên laptop.
- 40 input lịch sử không phải holdout độc lập. Khác môi trường có thể khác kết quả. Không có nhãn nghiệm tối ưu.
