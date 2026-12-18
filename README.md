# BOLT

**B**lock **O**ptimization and **L**ayout **T**ightening for Complete-Set Garment Nesting

Tối ưu khối và nén sơ đồ cắt vải để xếp tối đa số bộ rập hoàn chỉnh trong 120 giây. Mỗi mảnh được xoay tự do, không lật gương, nằm trong tấm và cách các mảnh khác ít nhất 1 mm. Khi so nhiều ca, ưu tiên tổng diện tích vải thừa thấp hơn, hòa thì xét thời gian.

[Đề thi và mẫu S1](https://drive.google.com/drive/folders/1qbiFZDVQR2JTLp1Ldg--HhynToMFABuj) · [Proposal PDF](docs/proposal/BOLT.pdf) · [LaTeX và bản Word S1](docs/proposal/README.md) · [Lịch sử thử nghiệm](docs/EXPERIMENTS.md)

## Bản nên dùng

**G2 là mốc nghiên cứu của đội.** G2 dựng các khối chứa đủ chi tiết, ghép theo đường biên rồi thử thêm một bộ. Nếu dải mới dài hơn tấm từ trên 1% đến 6%, G2 cho từng mảnh dịch qua đường ghép. Khi chỉ còn dư tối đa 1%, bộ giải thử nén song song từ ba bố cục ban đầu. Chỉ thay nghiệm đang giữ khi phương án mới có thêm bộ và qua kiểm tra hình học.

Chạy từ gốc repo trên Linux x86-64, Python 3.12, ba CPU. Ca mẫu thuộc tập phát triển.

```bash
python -m pip install -r requirements.lock.txt threadpoolctl==3.6.0
python experiments/g2/run.py --input bench/data/btc/set_000000.json --output out.json
python checker/checker.py --input bench/data/btc/set_000000.json --output out.json
```

[Lệnh G2](experiments/g2/README.md) chạy trong thư mục tạm. [Điểm vào mặc định](solver/solve.py) vẫn là `parity_i1`. [Mã và giấy phép bên thứ ba](THIRD_PARTY.md).

## Kết quả đã đo

| Phép so cùng máy | Bộ hoàn chỉnh | Độ phủ trung bình | Kết luận |
|---|---:|---:|---|
| [BTC 1.000 ca, seed 42](results/i1_btc/BTC_FIX_SUMMARY.md) | 18.615 → 18.812 | 80,36% → 81,17% | Bản lịch sử parity_i1 tăng 197 bộ so với bản cũ |
| [BTC 790 ca × 3 seed](docs/reports/M1.md) | 44.488 → 44.710 | 81,37% → 81,80% | W → M1, nhanh hơn 5,16 giây/lượt |
| [MULTI17 DEV 880 ca × 3 seed](docs/reports/G2.md) | 199.704 → 199.776 | 79,43% → 79,55% | F4 → G2, tăng 72 bộ, cả 5.280 lượt hợp lệ |

Mỗi dòng là một thí nghiệm riêng. Không cộng các mức tăng. Số liệu BTC 1.000 ca thuộc phiên bản lịch sử. Đội chưa đo G2 trên toàn bộ BTC hoặc trên tập thi ẩn.

**Vì sao dừng ở G2?** Trong lượt abc2, C tăng thêm 29 bộ so với G2 chạy lại, nhưng khoảng tin cậy 95% chứa 0 và tốn thêm 7,90 giây/lượt. [Bảng theo nhóm và dữ liệu ghép cặp](results/g2/README.md) · [Các hướng đã thử và mã lưu trữ](docs/EXPERIMENTS.md) · [Ghi chú kỹ thuật cho proposal](docs/PROPOSAL_DRAFT.md).
