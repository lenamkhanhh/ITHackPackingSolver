# Phạm vi bản đẩy lên repo private

Được người dùng yêu cầu push đầy đủ và chọn tạo repo private riêng. Repo mới tách khỏi monorepo `demo`; không sửa branch/index/remote của monorepo hoặc bất kỳ repo khác.

## Nội dung

Bảy thư mục `IT_Hackathon*` được sao byte-identical dưới `_research/`, gồm data/nguồn, research, checker, corpus, native binary, toàn bộ code, test và artifacts của các đợt E2E, fit-fix, PS120, PS_DEEP. Dependency `.venv` và cache/test tạm được tái tạo bằng setup; nguồn dữ liệu thực nghiệm/raw output đều giữ lại.

Các câu “không commit/push/force-add” trong COMMANDS của đợt research là lịch sử phạm vi của đợt đó. Việc xuất bản này được người dùng chỉ định sau, vào repo private riêng. Không sửa các tài liệu lịch sử để thay đổi bằng chứng.

## Kiểm chứng trước push

1. Kiểm tra mỗi byte sao chép bằng SHA256 và kích thước từ `SNAPSHOT_SOURCE_MANIFEST.json`.
2. Kiểm source/binary/checker của FROZEN bằng ánh xạ đường dẫn lúc đọc; nguyên bytes của plan/source không đổi.
3. Tái chấm đủ 116 output full120 trong gói; kiểm SHA input/output, plan/results, điểm và deadline cũ.
4. Dựng môi trường Python 3.14 bằng requirements.lock, chạy 21 test thuật toán và 5 test resume từ snapshot.
5. Chạy smoke wrapper hard120 trên một ca tối ưu đã biết; wrapper gọi nguyên solver/checker và lưu execution/judge.
6. Giữ nguyên line ending qua `.gitattributes`; chỉ stage các đường dẫn có trong manifest đã rà, không stage cache hoặc môi trường.
7. Sau push, lấy lại repo vào object store độc lập và đối chiếu commit/tree/file bytes với manifest.

## Công cụ bổ sung ở root

- `scripts/setup.ps1`: dựng đúng layout môi trường mà các module lịch sử tham chiếu.
- `scripts/snapshot.py`: ánh xạ đường dẫn nguồn cũ sang vị trí clone mới khi đọc.
- `scripts/verify_snapshot.py`: kiểm file/freeze và tái chấm archive.
- `scripts/run_solver.py`: entrypoint portable cho Windows, hard120 qua harness cũ, CPU affinity ba logical CPU.
- `requirements.lock.txt`, `.gitignore`, `.gitattributes`: môi trường và giữ nguyên byte của snapshot.
- `scripts/seal_package.py`: tạo manifest và danh sách path được phép stage; source snapshot phải giữ đúng SHA, file quá 100MiB bị từ chối.
- `scripts/verify_git_tree.py`: đọc toàn bộ blob trực tiếp từ Git object store và đối chiếu SHA256 với manifest, kể cả khi kiểm tra bản clone remote độc lập.

## Lệnh Git xuất bản

```text
git init -b codex/packingsolver-full
git config core.autocrlf false
git config core.longpaths true
python scripts/seal_package.py
git add -f --pathspec-from-file=.git/publish-pathspec --pathspec-file-nul
git write-tree
python scripts/verify_git_tree.py --revision <tree-oid>
git commit -m "Archive complete PackingSolver research, data and verified benchmarks"
git gc
gh repo create lenamkhanhh/it-hackathon-2026-packingsolver --private
git remote add origin https://github.com/lenamkhanhh/it-hackathon-2026-packingsolver.git
git push -u origin codex/packingsolver-full
git clone --bare <private-repo-url> <independent-verification-directory>
python scripts/verify_git_tree.py --git-dir <independent-verification-directory> --revision <pushed-commit>
```

Force-add chỉ nhận danh sách path của gói mới đã kiểm tra, không dùng trên monorepo hay thư mục khác. Xác thực Git dùng GitHub CLI, không lưu token trong repo. `.gitattributes` tắt biến đổi text/filter/ident để giữ nguyên bytes của các file SHA-pinned.

Lệnh kiểm tra và kết quả nằm trong `reports/`. Các manifest ở root không tự chứa SHA của chính nó để tránh vòng tham chiếu. Không chạy lại các benchmark 120s chỉ để xuất bản, vì code và dữ liệu lịch sử được giữ nguyên.
