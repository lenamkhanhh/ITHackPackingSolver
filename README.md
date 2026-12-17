# ITHackPackingSolver

Bộ giải xếp rập lên vải cho IT Hackathon 2026: xếp được càng nhiều **bộ hoàn chỉnh** càng tốt lên tấm 6000 × 1500 mm trong 120 giây. Mảnh được xoay tự do, không được lật, cách nhau ít nhất 1 mm.

Repo private của team. Đọc file này là đủ để biết kết quả hiện tại; các thư mục khác chỉ cần khi muốn chạy lại hoặc xem chi tiết.

## Dành cho team viết proposal

- [Bản thảo proposal](docs/PROPOSAL_DRAFT.md) · [Đề và tài liệu BTC](https://drive.google.com/drive/folders/1qbiFZDVQR2JTLp1Ldg--HhynToMFABuj)
- [M1 và các hướng đã thử](docs/reports/M1.md) · [Mã nghiên cứu](experiments/m1/README.md) · [Dữ liệu và cách kiểm số](results/m1/README.md)

**M1 là mốc nghiên cứu.** Trên 790 ca phát triển × 3 seed, M1 tăng 222 bộ so với W (+0,499%), độ phủ trung bình từ 81,37% lên 81,80%, thời gian trung bình từ 68,53 xuống 63,37 giây. Kết quả 1.000 ca bên dưới thuộc phiên bản lịch sử. Không có kết quả M1 trên 210 ca khóa.

## Kết quả chính

Bản mặc định: [`solver/solve.py`](solver/solve.py) (`parity_i1`, chốt ngày 15/12/2026; bản cũ giữ tại [`solver/solve_legacy.py`](solver/solve_legacy.py)).

Đo trên đủ **1000 input BTC** (790 ca không khóa + 210 ca khóa chạy đúng một lần), GitHub Actions Ubuntu, 3 CPU mỗi lượt, giới hạn 120 s, chấm bằng checker nội bộ.

| Chỉ số | Giá trị |
|---|---:|
| Output hợp lệ | **1000 / 1000**, không ca nào quá giờ |
| Tổng số bộ | **18.812** |
| **Độ phủ vải trung bình** (tiêu chí chính của team) | **81,17%** |
| Trung vị / thấp nhất / cao nhất | 81,4% / 68,0% / 88,9% |
| Số ca phủ ≥ 80% | 679 / 1000 |
| Thời gian p50 / p99 / max | **99,0 s / 103,1 s / 103,9 s** |
| Khe nhỏ nhất giữa hai mảnh | 1,0044 mm (yêu cầu ≥ 1 mm) |
| So với bản cũ | **+197 bộ**, CI 95% **[+166; +228]**, gồm 210 ca khóa **+40** |

Số liệu chi tiết: [results/i1_btc/BTC_FIX_SUMMARY.md](results/i1_btc/BTC_FIX_SUMMARY.md) (1000 ca BTC ghép cặp bản mới với bản cũ trên cùng máy; rows ở `BTC790_FIX_ROWS.jsonl` và `BTC210_ROWS.jsonl`), [results/i1/I1_SUMMARY.md](results/i1/I1_SUMMARY.md) (33 ca tham chiếu × 3 seed so với minh, DEV40, ablation). Bench chạy trên GitHub Actions của 6 repo `geo-sweeps`, 3 CPU mỗi job, seed 42, giới hạn 120 s.

Độ phủ của một ca = số bộ × diện tích một bộ ÷ diện tích tấm. Vải thừa (WA) = diện tích tấm − số bộ × diện tích một bộ, nên phủ cao hơn cũng là WA thấp hơn.

## So sánh lịch sử trước khi dùng parity_i1

| Bộ giải | Dữ liệu | Số bộ | Độ phủ TB | Ghi chú |
|---|---|---:|---:|---|
| **Team mình** | 1000 BTC | **18.606** | **80,3%** | |
| dpvinh30092005 | 1000 BTC | 18.374 | | số họ tự báo, 60 s, máy khác |
| ChiThanh-07 | 1000 BTC | 18.272 | | |
| **Team mình** | 33 ca tham chiếu | 684 | 81,2% | cùng máy, cùng 120 s |
| **minhkoytech** (đội mạnh nhất đã biết) | 33 ca tham chiếu | **700** | **82,9%** | cùng máy, cùng 120 s |

Bảng này dùng bản cũ ở vòng 5. Xem [phép đo ghép cặp với Minh v16](https://github.com/lenamkhanhh/ITHackPackingSolver/blob/8159f5ff49c2451aa68011f5a3267fcec83ea719/results/minh_v16/SUMMARY.md) để đối chiếu phiên bản sau. Chưa đo M1 trực tiếp với Minh v16.

Chỗ minh hơn là **độ đặc bên trong mỗi khối xếp**, không phải phần vải thừa cuối tấm. Ở các ca dễ, minh có 7/33 ca phủ trên 85%, mình chỉ có 1/33. Chi tiết: [docs/reports/CODEX_E2E_ROUND5_REPORT.md](docs/reports/CODEX_E2E_ROUND5_REPORT.md), phần 5A.

## Độ bền với ca lạ

Thử 11 input tự tạo, mỗi ca chạy cả mình lẫn minh trên cùng máy, budget 20 s và 120 s. Mình hợp lệ 22/22 lượt.

| Ca | Mình | Minh |
|---|---:|---:|
| Tấm có W > L | **40** | 38 |
| Có hình tròn | **30** | 29 |
| Mảnh không xếp vừa | 0, file rỗng hợp lệ | 0, file rỗng hợp lệ |
| 40 mảnh/bộ, đa giác lõm 256 đỉnh, 120 s | **12** | 0 (20 s thì được 14) |
| Chỉ 1–2 CPU, máy không có AVX2 | **540** | 462–484, native báo SIGILL rồi chạy lại được |
| Kit chỉ có 1 loại mảnh | 84 | **89** |
| Ca hàng nghìn bộ | 2343 | **3140** |

Ca hàng nghìn bộ là điểm yếu đã biết nguyên nhân: bộ điều khiển đặt mục tiêu quá xa so với nghiệm đang có, mỗi lần thất bại chỉ lùi 1 bộ, và không dùng lại nghiệm cũ. Dữ liệu BTC không có ca nào như vậy (chỉ 5–39 bộ mỗi ca). Chi tiết: [docs/reports/MANY_KITS_DIAG.md](docs/reports/MANY_KITS_DIAG.md), [docs/reports/EDGE_VS_MINH.md](docs/reports/EDGE_VS_MINH.md).

## Cách chạy

Cần Linux x86-64 và Python 3.12.

```bash
pip install -r requirements.lock.txt
python solver/solve.py --input in.json --output out.json
```

Mặc định: seed 42, 3 luồng, engine 100 s. Output được ghi ra file trước khi hết giờ, nên nếu bị dừng giữa chừng vẫn còn nghiệm hợp lệ.

Kiểm tra một output:

```bash
python checker/checker.py --input in.json --output out.json
```

## Thuật toán

Bản mặc định mới (`parity_i1`, trong `solver/parity_i1/`): dựng khối Sparrow lần lượt (áp tham số STEP3 và nới đệm biên); ghép khối theo profile cạnh có xoay 180°; nén dải `n+1` chỉ dùng pha nén với đệm mép (`pad_warm`, khe `1,005 mm` + micro-jitter); lịch thời gian 103/107 s (hạn cứng nén 103 s, hoàn thiện 107 s, ghi output atomic sớm).

Bản cũ (`solver/solve_legacy.py`, giữ làm dự phòng):

1. Xếp nhanh theo hộp bao để có ngay một nghiệm hợp lệ.
2. Chuyển bài toán "tối đa bao nhiêu bộ" thành nhiều lần hỏi "có xếp vừa N bộ không", giải bằng engine [PackingSolver](https://github.com/fontanf/packingsolver) (mã nguồn mở, của Florian Fontan).
3. Mảnh thẳng trục chỉ thử góc 0° và 180°, mảnh nghiêng thì canh theo hộp bao nhỏ nhất. Ít góc hơn thì xếp đặc hơn.
4. Khi dựng bố cục để khe 1,02 mm, rồi xoay cực nhỏ (≤ 1e-6 rad), để nghiệm cuối luôn qua ngưỡng 1 mm của checker.
5. Chỉ giữ nghiệm hợp lệ có nhiều bộ nhất.

Phần team tự làm: adapter hình học, điều khiển tìm kiếm và chia thời gian, sửa khe và biên, checker độc lập, hệ thống bench có kiểm soát nhiễu. Phần dùng lại: engine PackingSolver và Sparrow, xem [THIRD_PARTY.md](THIRD_PARTY.md).

## Những gì đã thử mà không thắng

Mọi thay đổi đều qua cùng một quy trình: chạy 40 ca dev một lần, qua ngưỡng nhiễu mới chạy 49 ca val, qua val mới chạy bộ lớn. Ngưỡng nhiễu đo được là khoảng ±8 bộ trên 40 ca. 300 ca khóa chưa mở lần nào.

| Hướng | Kết quả | Vì sao bỏ |
|---|---|---|
| Đổi khe 1,01 / 1,006 mm | +2 đến +3 bộ trên dev | nằm trong nhiễu |
| Tinh chỉnh tham số Sparrow | +18 trên val | có ca tụt 2 bộ |
| Ghép cặp mảnh | +10 dev, +5 val | khoảng tin cậy chạm 0 |
| Tăng tốc SIMD | −9 dev, −10 BTC | tụt |
| Lát ô tuần hoàn | −2 đến −3 | tụt |
| Kiến trúc khối Sparrow (control90) | +110 trên 790 BTC | vẫn thua minh 0/15/18 ca |
| Chèn thêm bộ vào lỗ trong khối | 0 bộ trên 38 ca | lỗ quá vụn |
| Khối đặc hơn (5C) | +45 val | −73 trên 790 BTC, tranh giờ với nhánh chính |

Các vòng sau thử khởi tạo khối từ nghiệm nhỏ và nén toàn tấm bằng gradient giải tích. Xem [kết quả theo từng bước](docs/reports/M1.md). Báo cáo từng vòng nằm trong [docs/reports/](docs/reports/).

## Bản đồ repo

| Thư mục | Nội dung |
|---|---|
| [experiments/m1/](experiments/m1/README.md) | Mã thử nghiệm và hướng dẫn chạy tách biệt |
| `solver/` | bản mặc định và mọi file nó cần để chạy |
| `checker/` | checker độc lập, đặc tả và bộ ca đúng/sai |
| `bench/` | harness chạy bench trên GitHub Actions, plan và chia tập dev/val/khóa |
| `results/` | dòng kết quả (`*_rows.jsonl`) của các lần đo được dẫn trong README này |
| `docs/reports/` | báo cáo từng vòng, chẩn đoán, so với minh |
| `docs/research/` | ghi chú đề, phân tích dữ liệu, nghiên cứu SOTA |
| `.github/workflows/` | workflow bench |

Lịch sử thí nghiệm cũ (artifact, log, output từng lượt) đã bỏ khỏi nhánh chính để repo gọn. Vẫn xem lại được trong lịch sử git, từ commit trước khi dọn.

## Mốc thời gian

- Vòng loại: nộp proposal trước 23:59 ngày 20/12/2026. Team họp viết ngày 17–18/12.
- Chung kết: 26–27/12/2026.
- Theo Điều 9 thể lệ, code viết trước sự kiện phải công khai trước 26/12 và khai báo, phần đó không tính điểm sáng tạo.
