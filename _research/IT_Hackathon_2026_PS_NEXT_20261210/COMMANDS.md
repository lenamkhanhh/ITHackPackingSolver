# Nhật ký thực hiện giai đoạn research / screening

Mọi build/test/training trong giai đoạn này chạy trên **Kaggle CPU**. Local chỉ
đọc/ghi file, API, Git và kiểm hash/XML/JSON. Chưa chạy solver benchmark mới.

## Nguồn và read-only preflight

- Đọc solver.py, native.py, warm.py, warm_runner.cpp và báo cáo PS120/DEEP/WARM;
  không sửa các file này. Web search/open primary links trong RESEARCH.md.
- `gh api repos/alehuger/rl_nester/commits/main`, rồi lấy README, LICENSE,
  requirements, pyproject và ba architecture/env/agent docs theo commit pinned.
- Owner-guard Python: `capacity_check.py --account acc2`; ba trang / 212 kernels,
  không active/queued được trả, 96 history statuses HTTPError; không suy rằng
  toàn bộ account idle. Hai task worker được API xác nhận COMPLETE, metadata
  private. Quota còn 29,68 GPU-giờ lúc preflight; job mới chỉ xin CPU.
- `kaggle_status(slot=all/1/2)`, `kaggle_quota()`; `kaggle_up(slot=1,
  accelerator=cpu,gpu=false,idle_timeout_min=15,wait_ready_sec=30)` tạo version4.
  Một reconnect trả reused_existing=true cùng v4, không tạo duplicate retry.
- `kaggle_batch_logs(kernel_ref=phattruongpo344/codex-live-worker/4)` trả
  QUEUED/0 log. SDK status cũng QUEUED, private metadata true/version4.

## Queue recovery cùng identity/hardware

Owner UI Active Events ghi version4 Queued khoảng 9–10 phút. Stop Session đúng
v4; xác nhận không còn active event. Mở Editor cùng owner, accelerator None/CPU,
Start session. Draft chuyển Starting → Running. Không xoay account, đổi GPU,
xóa notebook hoặc lấy stale stopped handshake v3 làm liveness cho phiên mới.

## Test trước code và screening

Import notebook chứa stub và sáu contract. Trên draft:

```text
python -m pytest test_screen_selector.py -q --junitxml=red.xml
```

Kết quả 6 failed, exit1, đều NotImplementedError đúng chức năng còn thiếu;
không phải missing dependency. Commit RED `dbba813`.

Sau triển khai, import notebook mới chứa source/test/data đã SHA-check rồi chạy:

```text
python -m coverage run --source=screen_selector -m pytest test_screen_selector.py -q --junitxml=green.xml
python -m coverage json -o coverage.json
python -m coverage report --fail-under=80
python screen_selector.py --data data.json --out result
```

Coverage được cài từ PyPI bằng `python -m pip install --quiet coverage==7.15.2`
chỉ nếu chưa có. Không hạ/cài lại dependency checker cũ. 8 passed / coverage
93,33%; commit GREEN `a302112`. Model chạy sáu fold × năm repeat, 128 trees,
depth4/min_leaf3, one CPU thread; input-level split, cả ba seed luôn đi cùng.

## Tải và kiểm chứng

Runner tạo MANIFEST size/SHA từng file rồi ZIP trong /kaggle/working. Download
qua UI; browser download event timeout nhưng file thực đã có ở Downloads.
Không rerun notebook chỉ để export. SHA ZIP khớp marker remote; giải vào
artifacts/screening, kiểm đúng chín file, từng hash và XML/test counts, source
và paired payload bằng byte. Xem COLLECTION_VERIFIED.json.

Sau khi đã có bản local verified, Stop session trên đúng draft; UI ghi Draft
Session off. Không dùng API status committed v4 để suy trạng thái draft.

## Kiểm tra publication

- Kiểm byte input/hash/rows với nguyên archive WARM; checker SHA cũ không đổi.
- Rà link reader docs, các mẫu credential, diff whitespace `cr-at-eol`.
- Stage riêng README, attribution và PS_NEXT source/docs/evidence; loại
  screen_bundle, cache, full notebook inventory không liên quan.
- Cập nhật PUBLISH_MANIFEST chỉ cho path mới/đổi, chứng minh các path khác
  không đổi từ commit manifest trước; không hash/rejudge lại toàn bộ 6,8GB.
- Git commit/push main; đối chiếu remote HEAD và blob hash cho file thay đổi,
  private/default main/only main và working tree sạch.

SCREENING là exploratory replay; không cộng nó vào 492 full-budget solver runs
hoặc quảng cáo có improvement mới trên test chưa thấy. Các budget trong PLAN
là dự toán tối đa, chưa phải số giờ đã dùng hay benchmark tốc độ engine.
