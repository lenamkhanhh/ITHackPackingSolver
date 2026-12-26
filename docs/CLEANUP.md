# Phạm vi dọn và cách khôi phục

Nhánh `integration/finals-hub` chỉ dành cho chung kết. Không gộp nguyên nhánh vào main nếu vẫn muốn giữ cây vòng loại ở main. Muốn lấy riêng tài liệu thì lấy commit tài liệu và rà lại link theo cây đích.

| Mốc | Nội dung |
|---|---|
| [83711a3](https://github.com/lenamkhanhh/ITHackPackingSolver/commit/83711a35d442b21f76fca9acedd308ed87863b07) | Lõi ban đầu |
| [2a861bb](https://github.com/lenamkhanhh/ITHackPackingSolver/commit/2a861bb8f78f54331f92c18f1af44e5df67b6668) | Bản web của team |
| [0b1619c](https://github.com/lenamkhanhh/ITHackPackingSolver/tree/0b1619c513c4eea7411e2758d5acc3956b2c23f5) | Đủ hai nhánh trước dọn, 3.518 file, 244.281.280 byte |
| [120e9ea](https://github.com/lenamkhanhh/ITHackPackingSolver/commit/120e9ea) | Bỏ 3.407 đường dẫn, cập nhật pytest.ini và .gitignore. Còn 111 file, 4.383.382 byte trước khi bổ sung kết quả và tài liệu. |
| [3464277](https://github.com/lenamkhanhh/ITHackPackingSolver/commit/34642770fbf3b6df8faba9139d3a64ea43cdf94e) | Kết quả stress của Claude, đã ghép ở `bc880bf` |

Dung lượng theo tổng byte file ở từng cây Git. Lịch sử vẫn nguyên nên bản clone đầy đủ vẫn có thể lớn. Để lấy riêng bản nhẹ dùng `git clone --depth 1 --single-branch -b integration/finals-hub https://github.com/lenamkhanhh/ITHackPackingSolver.git`.

Đã đưa khỏi cây làm việc các workflow vòng loại trong `.github`, `RealGarment-100`, `bench`, `checker`, `results`, `scripts`, `solver`, ghi chú và thí nghiệm cũ. Giữ đặc tả chung kết và `experiments/bolt_z300/slp_compact.py` vì bộ hoàn thiện bố cục còn dùng. Giữ công cụ điều phối để người phụ trách có thể dùng lại. Dữ liệu web được giữ riêng vì trang chạy độc lập. Bản lưu nguyên vẹn gồm cả mã team, dữ liệu đánh giá, lịch sử nghiên cứu và ghi nhận nguồn.

```bash
git diff --name-status --diff-filter=D 0b1619c 120e9ea -- .
git worktree add --detach ../qualification-archive 0b1619c
```

Lệnh đầu cho danh sách từng file đã bỏ, lệnh sau mở toàn bộ bản cũ ở thư mục riêng. Để phục hồi chọn lọc, tạo nhánh mới rồi dùng `git restore --source=0b1619c -- duong/dan` sau khi kiểm tra không có thay đổi cục bộ ở đường dẫn đó.

## Kiểm chứng trên máy tích hợp

- `git diff 3464277 -- finals_core finals_data experiments/bolt_z300/slp_compact.py` và `git diff 2a861bb -- finals_web` đều rỗng. Không sửa solver, checker, đầu vào, mã web và kết quả của team.
- `uv venv --python 3.12 .venv` và `uv pip install -r requirements.lock.txt`. Trong `finals_web` chạy `node --test`, 19/19 qua, gồm 10 mẫu.
- Python 3.12, `OPENBLAS_NUM_THREADS=1`, `python -m pytest -q` cho 231 qua, 11 bỏ qua, 4 lỗi. Chạy riêng `python -m pytest -q --lf --lfnf=none --tb=short` lặp lại đúng bốn lỗi. Không đổi điều kiện kiểm thử. Các số trong báo cáo Claude là kết quả trên máy của tác giả.
- `test_milp_marker_cost_and_max_markers` trên 9968 nhận None trong ba lời giải. Cần ghi riêng trạng thái HiGHS cho từng lời gọi trước khi kết luận vô nghiệm. `test_strategy_character` trên 228 cho 4 sơ đồ thay vì tối đa 3 theo đối chứng, trạng thái min_markers là 1 ở lượt đầu.
- `test_shelf_six_sets_fast_and_valid` ở IN51 và Z80252 mất 3,64 và 3,49 s, lượt riêng mất 3,31 và 3,20 s, ngưỡng dưới 3 s. Test dừng tại kiểm thời gian nên chưa kết luận hình học từ hai lỗi này.
- Đọc hai file JSON bằng Python, ghép khóa đơn/mode, đối chiếu seed, tổng diện tích và mét vải. Không chạy lại benchmark chất lượng. Chưa chạy thử sản phẩm web gọi Python xuyên suốt vì hai bên chưa nối.

## Nhật ký thao tác

Dùng `git fetch`, `git ls-remote`, `git log`, `git rev-parse`, `git ls-tree`, `git ls-files`, `git status`, `git diff`, `git remote get-url` và `gh repo view` để rà nhánh và kiểm quyền riêng tư. Dùng `dir`, `type`, `findstr`, đọc mã và tổng hợp JSON qua Python. Tạo worktree riêng bằng `git worktree add -b integration/finals-hub ../finals_hub origin/finals/v1-cop-nesting`, ghép `git merge --no-ff --no-commit origin/finals/web`, commit mốc khôi phục. Chỉ xóa các đường dẫn đã liệt kê từ Git bằng `git --literal-pathspecs rm -q --pathspec-from-file=- --pathspec-file-nul` trên worktree riêng. Sau commit dọn, chạy `git merge --no-edit origin/finals/v1-cop-nesting`. Thay đổi tài liệu dùng `git add` theo đường dẫn, `git diff --cached --check`, `git commit`, `git push -u origin integration/finals-hub`. Không sửa hay xóa nhánh nguồn.
