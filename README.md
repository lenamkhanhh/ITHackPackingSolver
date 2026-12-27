# BOLT

**Phần mềm giác sơ đồ và lập kế hoạch cắt cho xưởng may.** Nhập đơn hàng và rập, nhận kế hoạch cắt đủ số lượng từng cỡ, ít vải nhất tìm được, sau tối đa 4 phút.

![Màn hình bàn cắt: sơ đồ đã giác, diễn biến lượt tính và thiết lập đơn hàng](docs/images/ban-cat.jpg)

[Bắt đầu](#bắt-đầu) · [Cách dùng](#cách-dùng) · [Hiệu quả](#hiệu-quả-đã-đo) · [Kiến trúc](docs/ARCHITECTURE.md) · [Thuật toán](docs/THUAT_TOAN.md) · [Tóm tắt thuật toán (Word, 2 trang)](docs/BRIEF.docx) · [Khai báo và giấy phép](#khai-báo)

## Vì sao cần BOLT

Vải là chi phí lớn của một đơn hàng may. Người lập kế hoạch phải trả lời hai câu hỏi cùng lúc: ghép những cỡ nào trên một sơ đồ, và xếp các mảnh rập ra sao. Tách hai việc này dễ dẫn đến sơ đồ khít nhưng cả đơn lại tốn vải.

BOLT giải cả hai trong một vòng tính, rồi đưa ra nhiều phương án để xưởng chọn theo điều kiện thực tế.

| Xưởng cần | BOLT làm |
|---|---|
| Tiết kiệm vải | Tối ưu tổng mét vải của **cả đơn**, không chỉ một sơ đồ |
| Cắt đúng đơn | Đúng số lượng từng cỡ, không thừa, không thiếu |
| Theo điều kiện xưởng | Giới hạn chiều dài bàn, số lớp mỗi bàn trải, số bộ mỗi sơ đồ |
| Dễ quyết định | So sánh ít vải nhất, ít sơ đồ, ít lớp vải |
| Giữ quyền kiểm soát | Kéo, xoay, khóa mảnh, rồi giác lại phần còn lại |
| Kết quả tin được | Mọi phương án đều qua kiểm tra chồng lấn, biên vải, chiều xoay và số lượng |

## Bắt đầu

Cần Windows và Python 3.13. Mở PowerShell tại thư mục gốc:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
powershell -ExecutionPolicy Bypass -File .\chay-web.ps1
```

Mở <http://127.0.0.1:8151/ban-cat.html>. Nhấn Ctrl+C để dừng.

- **Chia sẻ ra ngoài:** nếu máy có `cloudflared`, lệnh trên in thêm một địa chỉ công khai. Cài bằng `winget install Cloudflare.cloudflared`.
- **Tốc độ:** động cơ biên dịch sẵn tự bật trên CPU có AVX2. Máy khác dùng bản PyPI, chậm hơn khoảng một nửa.

## Cách dùng

1. **Chọn đơn hàng.** Dùng đơn mẫu, mở tệp JSON hoặc dán JSON.
2. **Chọn chiều hướng giác:** tất cả một chiều, mỗi bộ một chiều, hoặc tự do 180° cho từng chi tiết.
3. **Nhập giới hạn của xưởng.** Ô để trống thì phần mềm đề xuất. Khổ vải lấy từ tệp; bấm "Khách yêu cầu khổ khác" khi cây vải thực tế khác khổ.
4. **Lập kế hoạch cắt.** Xem kết quả tốt dần theo thời gian, dừng lúc nào cũng giữ được phương án tốt nhất.
5. **So sánh và chỉnh.** Chọn phương án, sửa tay nếu cần.
6. **Xuất** JSON kết quả và báo cáo in được, đủ 8 chỉ tiêu.

Ví dụ thật, đơn 44720 (530 sản phẩm), bàn 6 m, tối đa 80 lớp, dừng ở giây 60:

| Phương án | Sơ đồ | Bàn trải | Tổng vải | Hiệu suất |
|---|---:|---:|---:|---:|
| Ít vải nhất | 7 | 8 | 702,29 m | 85,81 % |
| **Ít sơ đồ** | **5** | **6** | 702,44 m | 85,80 % |

Bớt 2 sơ đồ và 2 bàn trải, chỉ thêm 15 cm vải.

## Hiệu quả đã đo

Hiệu suất là diện tích rập chia diện tích vải của cả đơn. Mỗi lượt 240 giây, 4 CPU.

| Bộ đo | Hiệu suất | Hợp lệ |
|---|---:|---:|
| 10 đơn của ban tổ chức × 3 chế độ × 4 lượt, không giới hạn | **86,46 %** | 120/120 |
| 10 đơn ngẫu nhiên: bàn 3–6,75 m, tối đa 80 lớp, khổ 1300–1450 mm | **85,17 %** | 10/10 |

Dòng đầu đo trên bản `ad480898f`, dòng sau trên bản `7ec855036`. [Số từng lượt](finals_core/results/gha_final_10x3x4.json) · [Đơn có giới hạn](docs/lab/limits.md) · [Các hướng đã thử](docs/lab/optimizer.md)

**Giới hạn cần biết:** đây là tìm kiếm heuristic, không chứng minh được lời giải là tối ưu tuyệt đối. Rập ống thuôn giác một chiều vẫn khó, có đơn dưới 80 %. Kết quả giảm khi máy đang chạy việc nặng khác. Mỗi lúc máy chủ tính một đơn, các đơn sau xếp hàng.

## Dành cho kỹ thuật

```text
finals_web/    Giao diện web, không cần bước build
finals_api/    Máy chủ, hàng đợi và tiến trình tính
finals_core/   Phối cỡ, giác sơ đồ, kiểm tra kết quả
engine/        Động cơ giác biên dịch sẵn
finals_data/   Dữ liệu mẫu
experiments/   Mã đo và phần mã dùng lại
docs/          Kiến trúc, thuật toán, số đo
```

Chạy từ dòng lệnh và kiểm tra độc lập kết quả:

```powershell
.venv\Scripts\python.exe -m finals_core.pipeline finals_data/228.json --mode free_180 --profile max --theta 0 --max-plies 80 --max-table-len 6000 --out OUT.json --report REPORT.json
.venv\Scripts\python.exe -m finals_core.checker finals_data/228.json OUT.json --mode free_180 --max-plies 80 --max-table-len 6000
```

Kiểm thử (phần web cần Node 22 trở lên):

```powershell
.venv\Scripts\python.exe -m pytest -q
cd finals_web; node --test; cd ..
```

**Dữ liệu của khách:** máy chủ chỉ nghe trên máy này, không gọi dịch vụ AI, không lưu rập ra đĩa. Kết quả nằm trong bộ nhớ và mất khi tắt máy chủ. Khi mở địa chỉ công khai, ai có địa chỉ đều dùng được phần mềm.

## Đội ngũ

**Khô Gà Xé Sợi**, IT Hackathon 2026: Lê Trung Vinh, Nguyễn Chí Thành, Lê Nam Khánh, Hong Dao Kiệt. MSSV ghi ở chân trang web và trong báo cáo.

## Khai báo

Theo Điều 9 và 10 của thể lệ.

**Công cụ AI.** Claude Code (Claude Opus 5.5 và Opus 5.6) viết và sửa mã, viết kiểm thử, đo, phân tích và soạn tài liệu theo yêu cầu của đội. Sản phẩm **không gọi mô hình AI và không dùng học máy** khi chạy.

**Mã có trước giờ thi:**

| Phần | Nguồn |
|---|---|
| Phông chữ, màu, bố cục, cảnh vải 3D `finals_web/js/cloth.js`, cách kể chuyện theo thanh cuộn | Sản phẩm vòng loại của đội, [xep-rap-song-song](https://github.com/VinhTg/xep-rap-song-song) |
| `experiments/bolt_z300/slp_compact.py`, lõi có gọi | Mã vòng loại của đội, commit `32e914eda` ngày 23/12/2026 |

Kho mã có lịch sử từ vòng loại. `finals_core`, `finals_api` và `finals_web` bắt đầu từ ngày 26/12/2026.

**Thư viện, động cơ, phông chữ và dữ liệu:** [THIRD_PARTY.md](THIRD_PARTY.md). Dữ liệu mẫu là [dataset-FinalHackathon](https://github.com/miqua2308/dataset-FinalHackathon/tree/988dae4f34e2b957d261f9e8d6a05b55343dd400) của ban tổ chức.
