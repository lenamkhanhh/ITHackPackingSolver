# Kiểm tra và tái lập

Thư mục làm việc là `_publish/FINALS_R4_PLAN/STRATEGY`. Gói này chỉ chứa phân tích và mã thử thuật toán. Bản PDF, bảng số và ví dụ hình học đọc được ngay. Để dựng lại từ đầu, cần bản sao Git của repo riêng ITHackPackingSolver có đủ lịch sử các nhánh `main`, `finals/bolt-core`, `finals/v1-cop-nesting` và các commit dữ liệu được ghim trong mã. Giữ gói trong nhóm.

## Chạy lại

Đặt thư mục hiện hành ở nơi có `reproduce.py`. Thay đường dẫn repo nếu dùng máy khác. Các lệnh ghi lại kết quả trong thư mục phân tích nên hãy dùng một bản giải nén khác khi muốn so với dữ liệu đi kèm.

```powershell
$env:FINALS_REPO = 'D:\Code\Code\AIO\Code\ZaloAIC\_publish\finals_hub'
$py = Join-Path $env:FINALS_REPO '.venv\Scripts\python.exe'
& $py -B reproduce.py
python -B brief.py
python -B bundle.py
```

Môi trường phân tích dùng Python 3.12.13, NumPy 2.3.5, SciPy 1.16.3 và Shapely 2.1.2. Bước kiểm đơn dùng các phụ thuộc sẵn trong môi trường của repo. Bước xuất PDF dùng Python 3.14, ReportLab 4.5.0, PyMuPDF và phông Segoe UI của Windows. Để kiểm nhanh các bảng sẵn có, chạy `& $py -B verify.py`. Không dùng Python với tùy chọn `-O` vì các phép kiểm dùng `assert`.

## Công việc đã thực hiện

Đọc đề chính thức và đối chiếu tài liệu trong [danh mục nghiên cứu](02_PAPERS.md). Dùng các lệnh dưới đây để xem nhánh, lịch sử, các tệp nguồn và bảng kết quả. Các lệnh tra cứu có nhiều biến thể theo commit và đường dẫn, được nhóm theo chức năng.

```text
git ls-remote --heads origin
git -c http.version=HTTP/1.1 fetch --no-tags origin refs/heads/finals/bolt-core:refs/remotes/origin/finals/bolt-core refs/heads/finals/v1-cop-nesting:refs/remotes/origin/finals/v1-cop-nesting
git status --short -- finals_core bolt_final_26 docs finals_data
git for-each-ref
git rev-parse <ref>
git log <ref> -- <path>
git ls-tree -r <ref> -- <path>
git show <ref>:<path>
git diff --stat <ref1> <ref2> -- <path>
git diff --name-only <ref1> <ref2> -- <path>
```

Các lệnh `dir`, `type` và `python -B -c` dùng để kiểm kê tệp, đọc JSON, thống kê theo chế độ, kiểm nguồn, đọc lại PDF và kết xuất ảnh kiểm tra. Mã và tài liệu được tạo bằng `apply_patch`. Các bước phân tích đã chạy riêng với `python -B <tên tệp>`. Tệp `reproduce.py` gom thứ tự chạy đó, đặt giới hạn một luồng cho các thư viện tính toán. Các phép tính lại dùng chiều dài cũ và các ví dụ nhỏ. Không chạy lại benchmark 240 giây.

| Mã đã chạy | Tệp tạo hoặc đối chiếu | Điều đã kiểm |
|---|---|---|
| `bands.py`, `cover.py` | `bands.csv`, `bands_examples.json`, `cover.csv` | 2.160 mẫu, 196 trường hợp lồng vừa dù hộp bao tràn. 10/60 cặp giảm chiều dài ở bước tám mảnh. |
| `slices.py`, `compact.py` | `seams.csv`, `seams.json`, `compact.csv`, `layouts.json` | Dịch ở cao độ cố định. Đối chiếu nghiệm đồ thị với quy hoạch tuyến tính. |
| `critical.py`, `repair.py` | `critical.csv`, `repair.csv`, `repairs.json` | Kiểm 23 mục tiêu bằng vét cạn. Đặt lại tối đa hai mảnh giúp một trong mười mẫu ngắn thêm. |
| `margins.py`, `trades.py`, `blind.py` | `replay.csv`, `trades.csv`, `pairs.csv`, `blind.csv` | So các phương án trên cùng kho chiều dài, kiểm cân bằng đủ từng cỡ. |
| `orbits.py`, `latest.py` | `orbits.csv`, `later.csv` | So cách chia hướng, kiểm lại trên R3.1 và tính khoảng tin cậy theo mã. |
| `evidence.py` | `ten.csv`, `cohorts.csv`, `odd_orders.csv` | Điểm gộp 10 mã, chia theo họ rập, tạo 10 đơn có lượng đặt lẻ. |
| `check_orders.py` | `sanity.csv` | Dùng checker gốc từ Git. 10 đơn × 4 trạng thái, có trạng thái giống nhau. Sau khi ghi và đọc JSON, 40/40 đạt, cả 40 bản cố ý thiếu mảnh bị loại. |
| `verify.py` | Đọc bảng sẵn có | 1.500 mẫu va chạm, phép đổi tỷ lệ trên 1.407 vectơ nhu cầu, khớp sát biên và các điều kiện nhất quán. |
| `brief.py` | `figures/efficiency.png`, `figures/geometry.png`, `output/pdf/BOLT_THUAT_TOAN.pdf` | Dựng năm trang, xem lại bản kết xuất trong `tmp/pdfs`. Ảnh kiểm bổ sung trong `tmp` không đóng gói. |
| `bundle.py` | `MANIFEST.sha256` và `../BOLT_ALGORITHM_TEAM.zip` | Kiểm đường dẫn nội bộ, số trang PDF, CRC và SHA-256 từng tệp. |

Các tài liệu viết mới gồm `README.md`, `01_THUAT_TOAN.md`, `02_PAPERS.md`, `03_DOI_CHUNG.md` và `04_KIEM_TOAN.md`. Danh sách tệp giao nằm trong `MANIFEST.sha256`. Tệp này nhận diện đúng bản đã đóng gói. Một lần tính lại có thể khác ở thời gian, sai số số thực hoặc thứ tự chọn các nghiệm bằng điểm.

Không sửa mã chạy chính, checker, giao diện hay cấu hình mặc định. Không đẩy lên remote.
