# BOLT

**B**lock **O**ptimization and **L**ayout **T**ightening for Complete-Set Garment Nesting

Tối ưu khối và nén sơ đồ cắt vải để xếp tối đa số bộ rập hoàn chỉnh trong 120 giây. Mỗi mảnh được xoay tự do, không lật gương, nằm trong tấm và cách các mảnh khác ít nhất 1 mm. Khi so nhiều ca, ưu tiên tổng diện tích vải thừa thấp hơn, hòa thì xét thời gian.

[Đề thi và mẫu S1](https://drive.google.com/drive/folders/1qbiFZDVQR2JTLp1Ldg--HhynToMFABuj) · [Proposal PDF](docs/proposal/BOLT.pdf) · [LaTeX và bản Word S1](docs/proposal/README.md) · [Lịch sử thử nghiệm](docs/EXPERIMENTS.md)

**Đọc nhanh [thuyết minh 19 trang kể cả bìa](docs/proposal/BOLT.pdf)** · tr. 4 kết quả · tr. 6–9 thuật toán · tr. 10–13 EDA của Thành · tr. 14 đối chứng theo nhóm · tr. 15–18 NestBench và giới hạn.

## Cách BOLT tìm thêm một bộ

**G2** là mốc nghiên cứu. Chương trình lưu trước một sơ đồ hợp lệ gồm n bộ rồi tìm cách đặt đủ bộ thứ n + 1. Mọi bước dùng chung 120 giây.

| Bước | Cách làm | Đầu ra |
|---|---|---|
| C1 · Dựng khối | Dùng Sparrow xếp một hoặc nhiều bộ cùng lúc. Tận dụng khối nhỏ để khởi tạo khối lớn. | Thư viện khối đủ định mức |
| C2 · Ghép biên | Ghép phần lồi vào hốc của khối kế bên. | Sơ đồ vừa tấm và dải thử n + 1 |
| C3 · Nén | Dư trên 1% đến 6% thì cho mảnh đi qua đường ghép, tối đa 22 giây. Dư tối đa 1% thì thử ba điểm khởi tạo với gradient giải tích. | Chỉ nhận thêm bộ sau kiểm tra hình học |

Ví dụ trên rập `fg_0388`, seed 44, dải 14 bộ ngắn từ 6.096,2 xuống 5.983,1 mm, vừa tấm 6 m. Hai seed còn lại hòa đối chứng. [Xem phân tích G2](docs/reports/G2.md).

## Chạy thử G2

Chạy từ gốc repo trên Linux x86-64, Python 3.12, ba CPU. Ca mẫu thuộc tập phát triển.

```bash
python -m pip install -r requirements.lock.txt threadpoolctl==3.6.0
python experiments/g2/run.py --verify-only
python experiments/g2/run.py --input bench/data/btc/set_000000.json --output out.json
python checker/checker.py --input bench/data/btc/set_000000.json --output out.json
```

[Lệnh G2](experiments/g2/README.md) chạy trong thư mục tạm. `out.json` lưu vị trí và góc xoay, `out.metrics.json` lưu nguồn nghiệm và thời gian. [Điểm vào mặc định](solver/solve.py) vẫn là `parity_i1`. [Mã và giấy phép bên thứ ba](THIRD_PARTY.md).

## Kết quả đã đo

| Phép so cùng máy | Bộ hoàn chỉnh | Độ phủ trung bình | Kết luận |
|---|---:|---:|---|
| [BTC 1.000 ca, seed 42](results/i1_btc/BTC_FIX_SUMMARY.md) | 18.615 → 18.812 | 80,36% → 81,17% | Bản lịch sử parity_i1 tăng 197 bộ so với bản cũ |
| [BTC 790 ca × 3 seed](docs/reports/M1.md) | 44.488 → 44.710 | 81,37% → 81,80% | W → M1, nhanh hơn 5,16 giây/lượt |
| [MULTI17 DEV 880 ca × 3 seed](docs/reports/G2.md) | 199.704 → 199.776 | 79,43% → 79,55% | F4 → G2, tăng 72 bộ, cả 5.280 lượt hợp lệ |

Mỗi dòng là một thí nghiệm riêng. Không cộng các mức tăng. Số liệu BTC 1.000 ca thuộc phiên bản lịch sử. Đội chưa đo G2 trên toàn bộ BTC hoặc trên tập thi ẩn.

**Vì sao dừng ở G2?** Trong lượt abc2, C tăng thêm 29 bộ so với G2 chạy lại, nhưng khoảng tin cậy 95% chứa 0 và tốn thêm 7,90 giây/lượt. [Bảng theo nhóm và dữ liệu ghép cặp](results/g2/README.md) · [Các hướng đã thử và mã lưu trữ](docs/EXPERIMENTS.md) · [Ghi chú kỹ thuật cho proposal](docs/PROPOSAL_DRAFT.md).


## G2 trên dữ liệu EDA của Thành và Vinh

[4.010 ca, 31 nhóm, seed 42](results/g2/nest4100/README.md) · **85.286 bộ, phủ 66,24%**, 4.010 đầu ra hợp lệ, trung bình 66,77 giây. Loại 90 ca trùng tập khóa trước khi chạy. Có 46 ca xoay chéo trả 0 bộ do bộ lọc chỉ thử góc nguyên. Các ca đó vẫn nằm trong mẫu. Đây là phép đo G2 riêng, chưa có đối chứng trên cùng tập.

## Dữ liệu và kiểm chứng

- **EDA** mô tả 1.000 ca BTC và 4.100 ca bổ sung của NestBench. Sáu [cụm biểu đồ](docs/proposal/eda/) cho thấy các dạng hình và giới hạn kích thước cần thử. Đây là khảo sát đầu vào.
- **MULTI17 DEV** dùng riêng 480 ca rập may, 240 ca thử thách, 80 ca biên và 80 ca chuyển từ ESICUP. Chênh lệch G2 so với F4 lần lượt là +32, +25, +17 và −2 bộ qua ba seed. Độ phủ tăng 0,127 điểm phần trăm, thời gian tăng 5,92 giây/lượt.
- **Kiểm tra lại** bằng `python -B results/g2/verify.py`. Lệnh đối chiếu mã và tính lại tổng từ kết quả đã lưu. Khi chạy mới, dùng cùng máy, seed 42/43/44, ba CPU và [checker gốc](checker/checker.py) kèm ngưỡng khe nội bộ 1,0001 mm.
