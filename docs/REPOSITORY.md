# Bản đồ repo

Tên giai đoạn giữ nguyên vì có import tương đối và plan lịch sử. Không cần đọc tuần tự mọi archive.

| Cần tìm | Điểm vào |
|---|---|
| Kết luận mới nhất | [PS_WARM/RESULTS.md](../_research/IT_Hackathon_2026_PS_WARM_20261210/RESULTS.md) |
| Solver được chọn | [PS_DEEP/solver.py](../_research/IT_Hackathon_2026_PS_DEEP_20261210/solver.py), [native.py](../_research/IT_Hackathon_2026_PS_DEEP_20261210/native.py) |
| Chạy Windows hard120 | [scripts/run_solver.py](../scripts/run_solver.py) |
| Bản nền đã sửa khe/biên | [FIT_FIX/pipeline.py](../_research/IT_Hackathon_2026_FIT_FIX_20261210/pipeline.py) |
| Checker, harness, corpus đúng/sai | [CHECKER/README.md](../_research/IT_Hackathon_2026_CHECKER_20261210/README.md), [SPEC.md](../_research/IT_Hackathon_2026_CHECKER_20261210/SPEC.md) |
| Continuous, cold/warm, paired planner | [PS_WARM/](../_research/IT_Hackathon_2026_PS_WARM_20261210/) |
| Train, tài liệu đề, audit | [20261205/](../_research/IT_Hackathon_2026_20261205/) |
| 40 input và phân chia 4/36 | [PS_WARM/inputs/](../_research/IT_Hackathon_2026_PS_WARM_20261210/inputs/), [PLAN](../_research/IT_Hackathon_2026_PS_WARM_20261210/remote_reports/PLAN.json) |
| Native Windows, các backend đầu | [E2E/](../_research/IT_Hackathon_2026_E2E_20261210/) |
| Controller trước và kết quả âm | [PS120/RESULTS.md](../_research/IT_Hackathon_2026_PS120_20261210/RESULTS.md) |
| Nghiên cứu SOTA | [SOTA_RESEARCH.md](../_research/IT_Hackathon_2026_SOTA_20261206/SOTA_RESEARCH.md) |

## Artifact mới

`PS_WARM/artifacts/{development,main}/shard_N/` có:

- `results.json/csv`: số bộ, WA, timing, trạng thái và hash từng run.
- `schedule.json`: thứ tự, CPU affinity, plan hash.
- `COMPLETED.json`, `VERIFIED.json`: hoàn tất và rejudge trên worker.
- `artifact_manifest.json`: size/SHA từng file trừ manifest/VERIFIED để tránh tự tham chiếu.
- `set_*/seed_*/METHOD/`: output, metrics, execution, judge, process log.
- `work/`: native instances/certificates/commands, initial partial layouts, log; giữ để phân tích lại nguyên nhân thắng/thua.

12 shard chứa 492 run. Pilot `artifacts/infrastructure_preflight_1/` có dấu loại trừ, không cộng vào chất lượng. `remote_reports/collection/` ghi kiểm chứng tải về; `remote_reports/logs/` giữ log của task. KAGGLE_JOBS chỉ giữ công việc liên quan; inventory notebook project khác đã bỏ khỏi HEAD.

README/COMMANDS/FROZEN từng đợt mô tả thời điểm đó; câu “đang chạy”, “chưa push” trong tài liệu cũ không phải trạng thái hiện tại. Dùng README root và PS_WARM/RESULTS để xem kết luận cuối. Giữ kết quả âm và run bị ngắt để tránh chỉ chọn ca thắng.
