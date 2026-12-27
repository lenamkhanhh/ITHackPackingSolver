# BOLT · Giác sơ đồ và lập kế hoạch cắt

**Vòng chung kết IT Hackathon 2026 · Khô Gà Xé Sợi**

Khách đặt 60 sản phẩm S và 30 sản phẩm M. Nếu xếp được 2 bộ S và 1 bộ M trên một lớp vải, xưởng có thể trải 30 lớp rồi cắt cùng lúc. Nhưng một cách chia khác có thể tốn ít vải hơn. BOLT giải hai việc cùng nhau: chọn cách chia đơn hàng và tìm vị trí từng mảnh rập, sao cho cả đơn tốn ít vải nhất.

[Cách thuật toán chạy](docs/THUAT_TOAN.md) · [Kiến trúc](docs/ARCHITECTURE.md) · [Trang web](finals_web/README.md) · [Tiến độ và số đo](docs/TIEN_DO.md) · [Nguồn và giấy phép](THIRD_PARTY.md)

## Cài đặt (Windows, Python 3.13)

Mở PowerShell tại thư mục gốc của kho mã:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
```

Động cơ giác biên dịch sẵn trong `engine/` tự bật khi chạy Python 3.13 trên Windows và CPU có AVX2. Máy khác dùng bản `spyrrow` từ PyPI, chậm hơn khoảng một nửa.

## Chạy

```powershell
powershell -ExecutionPolicy Bypass -File .\chay-web.ps1
```

Mở <http://127.0.0.1:8151/ban-cat.html>. Nếu máy có `cloudflared`, lệnh trên in thêm địa chỉ công khai để người khác mở từ ngoài. Chưa có thì cài bằng `winget install Cloudflare.cloudflared`. Nhấn Ctrl+C để dừng.

Chỉ cần chạy trên máy này thì dùng `.venv\Scripts\python.exe -m finals_api`. Máy chủ chỉ nghe trên `127.0.0.1` và giữ máy không ngủ. Mỗi đơn tính tối đa 4 phút, dừng sớm vẫn lấy được phương án tốt nhất đã có.

## Dùng thử

1. Chọn một đơn mẫu, mở tệp JSON hoặc dán JSON.
2. Chọn chiều hướng giác. Góc gốc chung của cả đơn do phần mềm tự chọn.

| Chế độ | Ý nghĩa |
|---|---|
| Tất cả 1 chiều | Mọi chi tiết cùng một hướng |
| Mỗi bộ 1 chiều | Cả bộ cùng hướng, từng bộ có thể quay 180° |
| Tự do 180° | Từng chi tiết ở 0° hoặc 180°, đặt riêng được |

3. Nhập giới hạn: số lớp tối đa, số bộ mỗi sơ đồ, chiều dài bàn cắt. Ô để trống thì phần mềm đề xuất. **Khổ vải khóa theo tệp**; bấm "Khách yêu cầu khổ khác" để mở khóa.
4. Bấm **Lập kế hoạch cắt**, rồi so sánh các phương án:

| Phương án | Ưu tiên |
|---|---|
| Ít vải nhất | Tổng mét vải nhỏ nhất |
| Ít sơ đồ | Ít sơ đồ khác nhau phải chuẩn bị |
| Ít lớp vải | Ít lớp phải trải |

Có đơn hai mục tiêu cho cùng một kế hoạch. Khi đó phần mềm thay bằng phương án khác, ví dụ "Bàn ít lớp, dễ cắt".

5. Kéo, xoay, khóa mảnh hoặc giác lại phần chưa khóa, rồi xuất JSON kết quả và báo cáo.

Mỗi yêu cầu nhận tối đa 5 MB, 400 mục chi tiết, 1000 đỉnh mỗi chi tiết. Cỡ hỗ trợ: S, M, L, XL.

## Kiểm thử và dòng lệnh

```powershell
.venv\Scripts\python.exe -m pytest -q
cd finals_web; node --test; cd ..
```

Kiểm thử web cần Node 22 trở lên, không phải cài gói nào.

```powershell
.venv\Scripts\python.exe -m finals_core.pipeline finals_data/228.json --mode free_180 --profile max --max-plies 50 --max-sets 6 --max-table-len 8000 --out OUT.json --report REPORT.json
.venv\Scripts\python.exe -m finals_core.checker finals_data/228.json OUT.json --mode free_180 --max-plies 50 --max-sets 6 --max-table-len 8000
```

Ba chế độ trên dòng lệnh là `one_way`, `bundle_one_way`, `free_180`. `OUT.json` là tệp kết quả theo đề, `REPORT.json` giải thích phương án.

## Kết quả đã đo

Bản `ad480898f`, 10 bộ dữ liệu × 3 chế độ × 4 lượt, 240 giây, 4 CPU: **86,46 %** khi tự chọn góc, 120/120 lượt hợp lệ. Hiệu suất là tổng diện tích rập chia tổng diện tích vải. [Số từng lượt](finals_core/results/gha_final_10x3x4.json) · [Cách đo và các hướng đã thử](docs/lab/optimizer.md)

## Khai báo theo Điều 9 và 10 của thể lệ

### Công cụ AI

| Công cụ | Phạm vi | Mục đích |
|---|---|---|
| Claude Code (Claude Opus 5.5 và Opus 5.6) | `finals_core`, `finals_api`, `finals_web`, `engine`, kiểm thử, công cụ đo, tài liệu | Viết và sửa mã, viết kiểm thử, đo và phân tích, soạn tài liệu theo yêu cầu của đội |

[docs/CODEX.md](docs/CODEX.md) là bảng chia việc soạn cho các phiên Codex.

AI chỉ dùng khi phát triển. **Sản phẩm không gọi mô hình AI và không dùng học máy** lúc chạy: phương án do tìm kiếm và tối ưu hóa tạo ra. Người dùng xem, chỉnh tay và chọn phương án; mọi phương án đều được trang kiểm tra lại.

### Mã có trước giờ thi

| Phần | Nguồn |
|---|---|
| Phông chữ, màu, bố cục trong `finals_web/style.css`; cảnh vải 3D `finals_web/js/cloth.js`; cách kể chuyện theo thanh cuộn | Sản phẩm vòng loại của đội, [xep-rap-song-song](https://github.com/VinhTg/xep-rap-song-song) |
| Bộ dịch chuyển mảnh `experiments/bolt_z300/slp_compact.py`, lõi có gọi | Mã vòng loại của đội, commit `32e914eda` ngày 23/12/2026 |
| Công cụ chạy đo `tools/gha_orchestrator` | Đội viết ngày 22/12/2026, không thuộc sản phẩm chạy |

Kho mã này có lịch sử từ vòng loại. `finals_core`, `finals_api` và `finals_web` bắt đầu từ ngày 26/12/2026.

### Thư viện và dữ liệu

Danh sách thư viện, phông chữ và giấy phép nằm ở [THIRD_PARTY.md](THIRD_PARTY.md). Dữ liệu là [dataset-FinalHackathon](https://github.com/miqua2308/dataset-FinalHackathon/tree/988dae4f34e2b957d261f9e8d6a05b55343dd400) của ban tổ chức, [mô tả từng đơn](finals_data/README.md).
