# BOLT · Giác sơ đồ và lập kế hoạch cắt

**Vòng chung kết IT Hackathon 2026 · Khô Gà Xé Sợi**

Khách đặt 60 sản phẩm S và 30 sản phẩm M. Nếu xếp được 2 bộ S và 1 bộ M trên một lớp vải, xưởng có thể trải 30 lớp rồi cắt cùng lúc. Nhưng nếu sơ đồ khác ngắn hơn khi tính cả số lớp, xưởng sẽ tiết kiệm vải hơn. BOLT giải hai việc cùng nhau, chọn cách chia đơn hàng và tìm vị trí từng mảnh rập.

[Đề](https://docs.google.com/document/d/1BrpsByQTJB5BOQNtbVwdt5wnYKi7borzgIzL2y0qc6k/edit?tab=t.0) · [Kiến trúc](docs/ARCHITECTURE.md) · [Nghiên cứu](docs/RESEARCH.md) · [Kế hoạch tối ưu](docs/BIG_JUMP.md) · [Chia việc cho Codex](docs/CODEX.md) · [Lịch sử và khôi phục](docs/CLEANUP.md)

> **Thuật toán tốt nhất là gì?** Đọc [một trang giải thích](docs/THUAT_TOAN.md).
>
> **Đang ở đâu?** Xem [bảng tiến độ](docs/TIEN_DO.md): đã xong gì, đang làm gì, cần ai quyết.
>
> **Nhánh `finals/bolt-core`.** Đang làm song song với `finals/v1-cop-nesting` của Khánh. Trước khi sửa `finals_core/`, đọc [bảng đồng bộ](docs/sync/FROM_VINH.md): ai giữ tệp nào, số đã đo, cách trả lời.

**Trước khi tối ưu**, đọc [thuật toán vòng loại nào còn dùng được](docs/QUALIFICATION_TO_FINALS.md) và [đối chiếu quy trình xưởng, blog và diễn đàn](docs/FIELD_NOTES.md). Ví dụ đơn 9968 cho thấy vì sao nên lưu riêng bố cục của từng sơ đồ dù bỏ kế hoạch đã sinh ra nó.

## Bản tích hợp hiện có gì?

| Phần | Trạng thái |
|---|---|
| [Web của team](finals_web/README.md) | Mở mẫu, thao tác trên bàn cắt và xuất kết quả. Gọi lõi Python qua máy chủ tính toán. |
| [Máy chủ tính toán](finals_api/server.py) | `python -m finals_api` phục vụ trang và chạy lõi Python: xếp hàng, hủy, dừng sớm lấy phương án tốt nhất. |
| [Bộ tìm kiếm 240 giây](finals_core/optimizer.py) | Profile `max`: phối cỡ và giác trong cùng một vòng, xếp tiếp từ bố cục tốt nhất. |
| [Lõi Python](finals_core/pipeline.py) | Tạo nhiều kế hoạch, xếp bằng Spyrrow, giải lại theo chiều dài đã đo, thử rút ngắn sơ đồ rồi kiểm tra. Chạy độc lập qua CLI. |
| [Kiểm tra](finals_core/checker.py) và [dữ liệu](finals_data/README.md) | 10 mẫu trên web. Lõi có thêm dev3-105-pcs. Ba chế độ xoay tạo 33 cặp đơn hàng và chế độ. |
| [Đặc tả Claude](docs/CLAUDE_FINALS_COP_NESTING_E2E.md) và [kết quả](finals_core/REPORT_BENCH.md) | Giữ nguyên bản bàn giao. Kế hoạch vòng 2 ở dưới là đề xuất cần đo. |
| [Điều phối](tools/gha_orchestrator/README.md) | Công cụ phụ trợ. Chưa cấu hình để tự chạy bài chung kết trên nhánh này. |

## Chạy tại thư mục gốc

Dùng Python 3.12 trong môi trường ảo. Trên Windows có thể kích hoạt bằng `.venv\Scripts\Activate.ps1` sau lệnh đầu.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock.txt
python -m pytest -q
python -m finals_core.pipeline finals_data/228.json --mode free_180 --profile demo_fast --seed 0 --max-plies 50 --max-sets 6 --max-table-len 8000 --out OUT.json --report REPORT.json
python -m finals_core.checker finals_data/228.json OUT.json --mode free_180 --max-plies 50 --max-sets 6 --max-table-len 8000
```

`OUT.json` chỉ chứa sơ đồ và vị trí mảnh. `REPORT.json` dùng để giải thích phương án. Khi để chương trình đề xuất giới hạn, đối chiếu giới hạn thực dùng trong báo cáo lúc chấm lại.

Bản chất lượng cao nhất dùng `--profile max`, tính tối đa 4 phút.

```powershell
python -m finals_api
```

Mở [bàn cắt](http://127.0.0.1:8151/ban-cat.html). Máy chủ chỉ nghe trên máy này và giữ máy không ngủ. Muốn giám khảo mở từ ngoài, chạy một tunnel trỏ vào cổng 8151 trên cùng máy. Trang hỏi trạng thái định kỳ nên tunnel ngắt kết nối dài vẫn dùng được.

```powershell
cd finals_web
node --test
```

Node chỉ cần cho kiểm thử web.

## Kết quả đã đo

Cùng 11 đơn × 3 chế độ, `demo_fast`, seed 0. Tỷ lệ chung bằng tổng diện tích rập cần cắt chia cho tổng diện tích vải đã dùng. Mỗi chế độ là một kịch bản riêng.

| Giới hạn | Hợp lệ | Một chiều | Theo bộ | Tự do 0°/180° | Chung | Tổng vải |
|---|---:|---:|---:|---:|---:|---:|
| [Tự đề xuất](finals_core/results/bench_demo_fast.json) | 33/33 | 79,30% | 80,97% | 81,77% | **80,67%** | 22.684,46 m |
| [50 lớp/bàn, 6 bộ/sơ đồ, 8 m](finals_core/results/bench_demo_fast__stress.json) | 33/33 | 79,67% | 81,43% | 83,26% | **81,42%** | 22.473,21 m |

Bộ giới hạn thứ hai tiết kiệm **211,25 m** trên 33 lượt. Cả ba giới hạn thay đổi cùng lúc nên cần thử riêng từng yếu tố. Hướng ưu tiên là cho sơ đồ nhỏ cạnh tranh với sơ đồ lớn trong cùng điều kiện, sau đó dồn thời gian vào nơi tiết kiệm được nhiều mét vải nhất.

**Profile `max` (240 giây, 4 CPU, 10 bộ × 3 chế độ, 120/120 lần tính hợp lệ):** 86,53 % ở góc 0°, 86,47 % khi tự chọn góc. Cách đo, hướng thất bại và trần thực tế nằm ở [nhật ký tối ưu](docs/lab/optimizer.md). Hai bảng trên đo ở 20 giây nên không so trực tiếp.

**Bắt đầu làm song song** bằng [bảng phân công](docs/CODEX.md). Mỗi người lấy cùng một commit, tách nhánh riêng và gửi kết quả theo từng đơn. Chỉ một người ghép thay đổi vào pipeline.

[Quyền sử dụng và nguồn](THIRD_PARTY.md) · [Kho vòng loại trước khi dọn](https://github.com/lenamkhanhh/ITHackPackingSolver/tree/0b1619c513c4eea7411e2758d5acc3956b2c23f5)
