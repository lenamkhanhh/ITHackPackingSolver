# Architecture experiment — G only

**Đã tạm dừng theo yêu cầu để chuyển sang Actions:** 29/36 case, 145/180 lượt đủ block, 0 lỗi nội bộ; sáu VM Kaggle đã hủy. Đọc [bàn giao đầy đủ](HANDOFF_PAUSED_20261213.md). Chưa dispatch Actions.

Đọc [STEP_0.md](STEP_0.md) để xem số đã đo, phạm vi và cổng còn chờ. Đây là entry nghiên cứu; solver mặc định của repo chưa đổi. Chưa có B/C/D/E.

- [Kế hoạch thực thi](ARCHITECTURE_PLAN.md)
- [Protocol cố định](STEP_0_PROTOCOL.json), [40 input có sẵn](DATA_PLAN.json)
- [Nguồn đã khóa hash](SOURCE_FREEZE.json), [pin archive](BUNDLE_PIN.json)
- [Pilot nội bộ](results/pilot_summary.json), [đối chiếu website](results/pilot_site_summary.json), [log diagnostic](results/pilot_site.jsonl)

`solver_v2.py` bọc controller hiện tại: cùng angle fallback 0/180 → 90 → liên tục; chỉ thay khe dựng bằng context manager, giữ checker cũ; xoay rigid rất nhỏ rồi chỉ giữ nếu hợp lệ và đủ khoảng hở. Không dùng ML/DL/RL. `reference120` là cầu nối budget gốc; so tác động của khe với `reference105` có cùng budget engine 100 s.

## Chạy và tái lập

**Native/benchmark chỉ chạy trên Kaggle Linux.** Các test mock/IO nhỏ có thể chạy local:

```text
python -m pytest tests -q
```

`repro/step0_r2.tar.gz` giữ **đúng byte snapshot đã đo**: code, 40 input, checker/QA và Linux binary, không có credential hay JS website. SHA-256 phải đúng `BUNDLE_PIN.json`. Cần giữ archive vì code nền có một file đang được chat khác sửa, và checkout khác hệ điều hành có thể đổi newline. Không ghi đè các file nền trong working tree để tái lập.

Trên Kaggle: giải nén archive vào một thư mục riêng, vào `_research/IT_Hackathon_2026_ARCH_20261213`, chạy `bench.jobs('pilot')` hoặc `bench.jobs('main')` để lấy lịch; giao mỗi chunk tối đa hai **block nguyên vẹn** cho `queue_run.py --jobs <chunk.json> --output <folder>`. Mỗi block giữ tất cả profile trên cùng VM. Worker dùng ít nhất 3 CPU logic; runner ghim 3 CPU và hard timeout 120 s. Không giao cả lịch cho một interactive VM có tuổi thọ ngắn.

`stage_bundle.py` chỉ khôi phục archive đúng pin vào `bundle/`, không build lại solver. Chạy queue local bằng **`orchestrate_live.py`**: đây là lớp thu snapshot cuối đã sửa race, bọc quanh `orchestrate.py` đã khóa byte. Cần owner-guard Kaggle đã cấu hình; trạng thái ở `orch_r2/`. Raw log/certificate và thử nghiệm lỗi giữ riêng local, không trộn vào bảng kết quả. `snapshot_status.py` cập nhật ledger an toàn, `stage_evidence.py` gom các archive đã nén trên cloud mà không nén lại ở laptop.

Website diagnostic dùng `site_check.py` với harness nghiên cứu bên ngoài, worker và harness đúng SHA trong protocol/báo cáo, subprocess tối đa 30 s và môi trường tối giản. Việc chạy JS đã được chủ workspace cho phép trong chat; không có thao tác nộp website. Worker này chưa được xác nhận là checker chấm chính thức.
