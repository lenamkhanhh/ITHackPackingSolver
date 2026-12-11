# Phạm vi xuất bản private

Repo độc lập: [lenamkhanhh/ITHackPackingSolver](https://github.com/lenamkhanhh/ITHackPackingSolver), chỉ giữ nhánh `main` và đặt làm default branch. Không sửa index/branch/remote monorepo demo.

## Nội dung giữ lại

- Nguyên bảy giai đoạn đã xuất bản, 7.253 file nguồn theo SNAPSHOT_SOURCE_MANIFEST.
- Source/input/test và toàn bộ kết quả PS_WARM: 492 lượt, 12 shard, 10.878 file raw / 3.730.230.293 byte; inventory SHA, certificates, output, log, điểm và deadline.
- Pilot GLIBC lỗi có dấu loại trừ, kết quả âm và bằng chứng các đợt cũ.
- Hai binary Linux lấy từ runtime v2, kiểm với PLAN trước khi bỏ tar trùng. Không thay solver/checker/data/seed/hyperparameter đã khóa.
- README/docs đầy đủ nguồn đề Drive, data, thuật toán, benchmark, cách chạy và giới hạn.
- PS_GEOM: source/test, audit 1.000 input và so khớp upstream hiện tại, tám input mới, toàn bộ 52 lượt pilot 20/60/120s, sáu shard được rejudge/seal/SHA256; bản Drive cập nhật 7–8/12 cùng diff. Hình học không cải thiện WA, giữ current. Hai worker đã COMPLETE, notebook vẫn private.

## Dọn ngày 10/12/2026

Bổ sung ngày 11/12: STRESS giữ corpus v1 lịch sử/v2 đúng định dạng, QA/witness/negative, RED/GREEN 10 test (98,68%), freeze; 7 raw collection chứa 60 thực thi timed (48 hàng chính, 12 v1 bị loại), lineage và 48 verdict cuối. Chỉ giữ report phân tích mỏng, cây canonical tái tạo bằng `finalize_v2.py`; không thêm bundle/venv/cache/inventory notebook không liên quan. Các source/checker/binary/data cũ giữ nguyên bytes.

Tách khỏi repo độc lập: checkout upstream lồng Git, remote_bundle/v2, relay trùng, runtime tar chuyển máy, cache/test tạm, XML RED/GREEN cục bộ và ba tài liệu handoff/WIP đã hoàn tất. Giữ qualification cuối, provenance, task logs và tất cả raw benchmark. File dư được chuyển ra thư mục dự phòng cạnh repo; không xóa nghiên cứu gốc ngoài repo.

Capacity reports và ledger HEAD bỏ notebook không liên quan/đường dẫn token, giữ identity/privacy worker task. Dọn HEAD không phải xóa lịch sử Git; không rewrite hoặc force-push.

Các report root publish_verification/runtime_validation/smoke là bằng chứng đợt Windows đầu, không đại diện 492 lượt mới. Đợt mới dùng PS_WARM/FINAL_VERIFICATION và VERIFIED từng shard. Kiểm gói hiện tại ở reports/publication_20261210.json.

## Seal / kiểm chứng

Bổ sung ablation 11/12: 108 lượt hard120 / bốn input, gồm 12 seed needles × năm cách (bốn treatment cùng runner + current reference), ba control × bốn seed × bốn treatment. Sáu raw collection 3.674 file / 59.103.441 byte, fresh indexed/exhaustive rejudge toàn bộ, first-call controls 24/24, source/analysis freeze, RED/GREEN và report/CI. Thư mục bundle/venv/cache/inventory notebook khác không publish. Các source/checker/engine/data lịch sử giữ nguyên bytes; không đổi mặc định. Checker, thống kê và native đều chạy trên Kaggle; laptop chỉ IO/hash/Git.

Sealer đọc danh sách đã review/stage trong Git index, không quét mọi file ignored. Từ chối cache/venv/.git, tên file nhạy cảm, symlink và file ≥100 MiB; đối chiếu bytes snapshot ban đầu. Stage explicit code/docs/raw/binary trước khi seal.

```text
python scripts/seal_package.py
git add PUBLISH_MANIFEST.json
git write-tree
python scripts/verify_git_tree.py --revision <tree-oid>
git commit -m "Publish verified warm-start benchmarks and clean repository documentation"
git push origin main
git --git-dir <independent-bare-clone> fetch origin main
python scripts/verify_git_tree.py --git-dir <independent-bare-clone> --revision <pushed-commit>
```

Git giữ bytes qua .gitattributes. PUBLISH_MANIFEST không tự chứa SHA chính nó. Auth qua GitHub CLI, không lưu token. Repo giữ private; About/homepage dẫn Drive đề.

Đợt dọn/push chỉ làm I/O/hash, rà tài liệu/link và Git; không chạy lại solver/test/build/benchmark trên laptop. Các câu “chưa push/không commit” trong COMMANDS lịch sử thuộc phạm vi cũ.
