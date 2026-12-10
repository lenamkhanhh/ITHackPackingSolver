# IT Hackathon 2026 — PackingSolver research and complete benchmark archive

Repo private lưu đầy đủ bảy giai đoạn nghiên cứu và thực nghiệm IT Hackathon: đề/nguồn dữ liệu, toàn bộ 1.000 input train đã thu thập, SOTA research, checker độc lập, các bản solver, corpus đúng/sai, test, raw output, log và native certificate. Các byte lịch sử được giữ nguyên; file môi trường máy và cache được tái tạo từ dependency lock.

**Bản khuyến nghị: `research_search` + `local_feasible`.** Checker v1.0.1 giữ nguyên SHA256 `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`; hard wall 120s/input.

| Đợt đo | Tăng / hòa / giảm | Giảm vải thừa |
|---|---:|---:|
| 36 evaluation, seed 42 | 4 / 32 / 0 | 2,70% |
| 8 input lặp, seed 314159 | 2 / 6 / 0 | 4,52% |
| 4 ca thắng được xác nhận riêng, seed 271828 | 3 / 1 / 0 | Báo riêng do chọn mẫu |

116/116 lượt được đưa vào bảng chấm hợp lệ, lâu nhất 112,34s. Bản mới trung bình 110,61s, reference 99,96s trên 36 evaluation. Đây là tuning/replication trên bộ 40 input đã dùng; chưa chứng minh trên toàn bộ 1.000 input hoặc máy chấm BTC.

## Bắt đầu trên Windows

Yêu cầu Python **3.14**, Git và PowerShell. Native Windows x64 đã có trong snapshot và giữ đúng binary đã benchmark.

```powershell
git clone https://github.com/lenamkhanhh/it-hackathon-2026-packingsolver.git
cd it-hackathon-2026-packingsolver
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$psPackingPython = '.\_research\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe'
& $psPackingPython scripts\verify_snapshot.py --rejudge
& $psPackingPython scripts\run_solver.py `
  --input _research\IT_Hackathon_2026_PS_DEEP_20261210\inputs\set_000181.json `
  --run-dir runs\example --seed 42 --cpus 0,1,2
```

Mỗi `--run-dir` phải mới. `run_solver.py` gọi nguyên solver đã khóa, chặn thật ở 120s kể cả startup/IO/ghi output, ghim ba logical CPU và chấm bằng checker cũ. `--method reference` chạy bản đối chứng; `--cpus` chọn ba CPU khả dụng, cần ghi rõ phần cứng khi so kết quả. Output, metrics, execution và judge nằm trong thư mục run.

## Đọc kết quả và mã nguồn

- [Báo cáo mới nhất](./_research/IT_Hackathon_2026_PS_DEEP_20261210/RESULTS.md)
- [Mã solver được khuyến nghị](./_research/IT_Hackathon_2026_PS_DEEP_20261210/solver.py)
- [Research các hướng tối ưu native](./_research/IT_Hackathon_2026_PS_DEEP_20261210/RESEARCH.md)
- [Checker và đặc tả](./_research/IT_Hackathon_2026_CHECKER_20261210/SPEC.md)
- [Hai controller thử trước đó, gồm cả kết quả âm](./_research/IT_Hackathon_2026_PS120_20261210/RESULTS.md)
- [Sửa lỗi khe/biên vừa khít](./_research/IT_Hackathon_2026_FIT_FIX_20261210/RESULTS.md)
- [SOTA research ban đầu](./_research/IT_Hackathon_2026_SOTA_20261206/SOTA_RESEARCH.md)
- [Dữ liệu và báo cáo audit](./_research/IT_Hackathon_2026_20261205/BAO_CAO_RESEARCH.md)

## Snapshot lịch sử và tái lập

Giữ đủ raw artifacts, kể cả các phương án không cải thiện, nghiệm native bị checker loại, các lượt bị ngắt do sleep và checkpoint resume. Một reference đã hoàn tất nhưng thiếu counterpart được lưu riêng và chạy lại cả cặp; bảng main không ghép hai phía trước/sau sleep.

Các plan/FROZEN có đường dẫn tuyệt đối của workspace gốc. Chúng được lưu nguyên để không phá SHA. `scripts/verify_snapshot.py` ánh xạ đường dẫn lúc đọc để có thể kiểm tra ở chỗ clone mới; không sửa source/checker/plan cũ. Các harness lịch sử từ chối ghi đè artifact và không nên chạy trực tiếp trên archive đã hoàn tất. Xem [PUBLISHING.md](./PUBLISHING.md) cho phạm vi và kiểm chứng repo.

`SNAPSHOT_SOURCE_MANIFEST.json` ghi SHA256 từng file được sao từ workspace. `PUBLISH_MANIFEST.json` ghi toàn bộ file của gói repo; Git được cấu hình giữ nguyên byte/line ending. `.venv`, cache và file test tạm được dựng lại, không phải dữ liệu thực nghiệm.

PackingSolver và các nguồn/dependency thuộc tác giả tương ứng; xem [THIRD_PARTY.md](./THIRD_PARTY.md). Repo này không gán giấy phép chung cho toàn bộ code/dataset thu thập.
