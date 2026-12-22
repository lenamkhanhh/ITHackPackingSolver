# BOLT · Xếp bộ rập lên vải

**B**lock **O**ptimization and **L**ayout **T**ightening for Complete-Set Garment Nesting

Xếp nhiều **bộ rập hoàn chỉnh** nhất trên một tấm vải trong 120 giây. Mảnh được xoay, cấm lật gương và co giãn, nằm trọn trong tấm và cách mảnh khác ít nhất 1 mm. Bộ thiếu một mảnh không được tính.

[Đề thi và tài liệu BTC](https://drive.google.com/drive/folders/1qbiFZDVQR2JTLp1Ldg--HhynToMFABuj) · [Proposal mới nhất, đủ 5.100 ca](docs/proposal/ITHackathon_5100.pdf) · [Docs chính](https://docs.google.com/document/d/1SlCEXWrLN_4wvJboAZExR6BKYkx-PgC5nmmBeCqXxaQ/edit) · [Lịch sử phát triển](docs/DEVELOPMENT.md) · [Nguồn và giấy phép](THIRD_PARTY.md)

## Nghiên cứu cho vòng chung kết

[**BOLT trong 300 giây — tổng hợp kết quả và hướng cải tiến**](docs/research/bolt300/BOLT_300S_TONG_HOP.md) · [Nhật ký thử nghiệm](docs/research/bolt300/BOLT_300S_TONG_HOP.md#history) · [Biểu đồ](docs/research/bolt300/BTC_FRONTIER.png)

Trên 1.000 ca BTC, HYBRID V1 chạy 300 giây đạt **19.379 bộ, phủ 83,61%**, cả 1.000 ca đều hợp lệ và đúng hạn. So với V1 gốc ở 120 giây, 140 ca tăng bộ, 858 ca giữ nguyên và 2 ca giảm. Phần dưới giữ mốc 120 giây của vòng loại.

## Bản nên đọc trước

**HYBRID V1 với `--variant time-guard`** là bản mới nhất để tích hợp web. Đã chạy lại đủ **1.000 BTC**, đạt **1.000/1.000 hợp lệ, 19.236 bộ, phủ 83,02%**. Bản này chạy đồng thời nhánh ghép khối ULTIMATE Final và nhánh lặp ô của Vinh trong cùng 120 giây, rồi chọn sơ đồ hợp lệ nhiều bộ hơn. [Hướng dẫn nối web](docs/WEB_INTEGRATION.md) · [Thông số JSON cho web](results/hybrid/full5100/web_summary.json).

[Mã và cách chạy](experiments/hybrid_v1/README.md) · [Kết quả và rows](results/hybrid/README.md) · [Tổng kết khi dừng nghiên cứu](results/hybrid/stability/STOP_REPORT.md)

Các hướng V2, Rust R1 và bộ chọn thích ứng có ca cải thiện nhưng chưa đủ ổn định để thay thế. Điểm vào lịch sử `solver/solve.py` vẫn giữ `parity_i1` để tái hiện kết quả cũ. Muốn chạy bản đã xác nhận BTC mới, dùng lệnh `time-guard` bên dưới.

## Kết quả hiện tại

Một lượt mỗi ca, seed kế hoạch 42, 3 CPU, giới hạn 120 giây, checker gốc và khe kiểm tra nội bộ ≥ 1,0001 mm.

| Tập | Ca | Hợp lệ đúng hạn | Tổng bộ | Độ phủ TB |
|---|---:|---:|---:|---:|
| BTC | 1.000 | 1.000 | 19.236 | 83,018% |
| BoundStress | 1.000 | 1.000 | 37.978 | 77,984% |
| Syn-Morph | 1.000 | 1.000 | 17.683 | 76,686% |
| Syn-Adv | 2.000 | 2.000 | 34.920 | 62,140% |
| Syn-Disk | 100 | 100 | 1.969 | 81,283% |
| **Toàn bộ** | **5.100** | **5.100** | **111.786** | **72,568%** |

Độ phủ một ca bằng số bộ × diện tích một bộ ÷ diện tích tấm. Trung bình cho mỗi ca trọng số bằng nhau. Trên riêng 4.100 ca bổ sung, BOLT đạt **70,019%**, tăng **4.286 bộ và 3,740 điểm phần trăm** so với G2 lịch sử. Hai đợt chạy khác thời điểm, nên đây là đối chiếu mô tả.

BTC và 90 ca BoundStress mới dùng `time-guard`; 4.010 ca bổ sung còn lại giữ số liệu V1 đã đo. BTC có thời gian trung bình **107,91 s**, tối đa **112,23 s**. `set_000125` đạt **24 bộ, 87,52%, 103,84 s**. So lượt BTC cũ, 25 ca tăng, 946 giữ nguyên, 29 giảm, tổng **+19 bộ**. [Rows và báo cáo mới](results/hybrid/guard1000/README.md) · [Kết quả full gốc](results/hybrid/full5010/REPORT.md).

Đã đánh giá đủ 5.100 ca, gồm 1.000 BTC và 4.100 bổ sung. 90 ca BoundStress giữ riêng trước đây đã được đo so cặp G2–BOLT, cùng runner, seed 42, 3 CPU và checker gốc. [Rows, biểu đồ và kiểm tra tổng](results/hybrid/full5100/README.md).

Đã bổ sung phép đo so cặp **PackingSolver gốc kèm lớp thử số bộ** và **G2 đóng băng** trên đủ 1.000 BTC, cùng runner, seed 42, ba CPU và hạn 120 giây mỗi bản.

| Mốc BTC1000 | Hợp lệ đúng hạn | Tổng bộ | Phủ TB |
|---|---:|---:|---:|
| PackingSolver gốc + lớp thử số bộ | 1.000/1.000 | 17.842 | 77,17% |
| G2 đóng băng | 1.000/1.000 | 18.952 | 81,79% |

Engine PackingSolver giữ nguyên upstream; lớp ngoài chỉ thử tính khả thi của số bộ hoàn chỉnh, không dùng ghép khối, warm-start hoặc tinh chỉnh của BOLT. PackingSolver là mốc giai đoạn đầu, trước khi NestBench hoàn thiện; lượt bổ sung này chưa đo engine gốc trên 4.100 ca NestBench. Chỉ hai hàng PS–G2 là so cặp cùng máy; BOLT ở bảng chính giữ lượt đã công bố. [Phương pháp, rows và cấu hình máy](results/ps_g2_btc1000/README.md).

## Thuật toán hoạt động thế nào?

Một **khối** là cách xếp sẵn một hoặc vài bộ. Một **ô** là mẫu chính được chọn để lặp dọc tấm. Cả hai đều chứa cụm mảnh, nhưng cách chọn và sử dụng khác nhau.

1. **Đọc rập và kiểm tra hướng đặt.** Tính giới hạn số bộ theo diện tích. Xét góc xoay phù hợp trước khi kết luận mảnh quá khổ.
2. **Nhánh ghép khối.** Sparrow dựng khối, dùng lại khối nhỏ để khởi tạo khối lớn. Chọn tổ hợp khối theo số bộ và chiều dài, thử xoay 180° để phần lồi lọt vào chỗ lõm. Giữ sơ đồ n bộ hợp lệ, đồng thời thử dải n + 1 bộ.
3. **Rút ngắn dải.** Cho từng mảnh đi qua đường ghép để tận dụng hốc bên cạnh. Khi độ dư sau bước này không quá 4%, thử tinh chỉnh bố trí bằng gradient giải tích từ nhiều cách xếp ban đầu. Dừng lần thử ít tiến triển và giữ nghiệm hợp lệ đã có.
4. **Nhánh lặp ô.** Dùng cách tìm ô của VinhTg, chọn ô chính theo mật độ và đo bước lặp thực tế. Dựng ô phụ để tận dụng cuối tấm. Nhánh này có thể thử nén khi dư tối đa 2% và còn ít nhất 20 giây.
5. **Chia tài nguyên và chọn kết quả.** Hai nhánh chia ba lõi, cùng một đồng hồ. Ưu tiên hai lõi cho ghép khối khi bộ có ≤ 8 mảnh hoặc tổng đỉnh có tính số lượng > 1.800. Các trường hợp còn lại ưu tiên lặp ô. Chỉ chọn sơ đồ qua checker và margin, hòa chọn ghép khối.

Với `time-guard`, nhánh ô dừng tìm ở giây 108, nhánh khối ở 110, chờ nhánh ô tới 110,5. Dùng lại kết quả kiểm tra khi checkpoint trùng từng byte với bản đã kiểm. Khoảng còn lại dành cho chọn và ghi kết quả. Bản `v1` đóng băng giữ mốc 113/116/116,5 để tái hiện số liệu lịch sử.

## Từ bản đầu đến bản hiện tại

| Giai đoạn | Điều thay đổi | Bằng chứng và quyết định |
|---|---|---|
| PackingSolver → khối Sparrow | Dùng lại cách xếp của một cụm thay vì xếp lại cả tấm | DEV40 đạt 782 → 788 bộ, 80,57% → 81,19% |
| `parity_i1` | Ghép biên, khởi tạo nén từ dải đã ghép, ghi nghiệm sớm | BTC1000 tăng 197 bộ so bản cũ, 1.000/1.000 hợp lệ |
| W → M1 | Tinh chỉnh bố trí bằng gradient giải tích và nhiều điểm khởi tạo, ngưỡng 1% | BTC790 × 3 seed tăng 222 bộ, 44.488 → 44.710 |
| M1 → G2 | Mở biên trước tinh chỉnh bố trí, chọn cách đặt theo dạng rập | MULTI17 DEV880 × 3 tăng 72 bộ so F4, tăng 0,127 điểm độ phủ |
| G2 → ULTIMATE Final | Sửa hướng xoay, lịch dừng và engine Rust, thử nén đến độ dư 4%, xử lý phần cuối dải | Từng thay đổi đo trên mẫu nhỏ. Không gán toàn bộ mức tăng cho riêng Rust |
| Final → HYBRID V1 | Ghép khối và lặp ô tìm độc lập, chia chung ba CPU | So cặp mini310, 7.553 → 7.637 bộ, +0,742 điểm, thắng/hòa/thua 61/231/18 |
| Sau V1 | Chia sẻ khối, đổi CPU, raster, khởi tạo tiếp xúc, Rust mới và bộ chọn theo hình dạng | Có ca tăng nhưng mất bộ ở tập bảo vệ. Giữ V1 cho báo cáo |
| V1 time-guard | Dừng tìm kiếm sớm hơn, dùng lại kiểm tra checkpoint trùng byte | BTC1000 đạt 1.000/1.000 hợp lệ, 19.236 bộ, phủ 83,02%, thời gian tối đa 112,23 s |

Mỗi dòng là một phép đo riêng. Không cộng các mức tăng giữa những tập khác nhau. [Diễn giải các quyết định và mã còn giá trị](docs/DEVELOPMENT.md) · [Thử nghiệm trước G2](docs/EXPERIMENTS.md).

## Chạy lại

Linux x86-64-v3, Python 3.12, ba CPU. Wheel của nhánh ô cần glibc ≥ 2.34. Chuẩn bị môi trường một lần.

```bash
python -m pip install -r requirements.lock.txt threadpoolctl==3.6.0
python experiments/hybrid_v1/run.py --verify-only --variant time-guard
python experiments/hybrid_v1/run.py --prepare-runtime
python experiments/hybrid_v1/run.py --input bench/data/btc/set_000000.json --output out.json --variant time-guard
python checker/checker.py --input bench/data/btc/set_000000.json --output out.json
```

Đây là wrapper chạy lại gói benchmark đóng băng. Chuẩn bị thư mục và kiểm hash diễn ra ngoài đồng hồ nội bộ của runner. Khi tích hợp để nộp bài, cần kiểm thời gian toàn tiến trình. Kết quả mới có thể dao động theo máy. [Chi tiết môi trường và mã đóng băng](experiments/hybrid_v1/README.md).

Kiểm kết quả đã lưu mà không chạy solver.

```bash
python results/hybrid/verify.py
python results/hybrid/guard1000/verify.py
```

## Đã thử và chưa giữ

- **Khối lớn nén lâu.** +45 bộ trên VAL49, nhưng −73 trên BTC790 do mất thời gian cho các phương án khác.
- **Chèn cả bộ vào lỗ, giữ cố định mảnh cũ.** Không thêm được bộ trong 38 ca.
- **HYBRID V2.** Mini310 thêm 10 bộ, CI độ phủ chứa 0. Mẫu 72 ca khó mất 57 bộ, gồm một ca quá giờ. Chưa thay V1.
- **Rust R1.** Trên 260 ca từng thua × 3 seed tăng 112 bộ, nhưng 64 ca bảo vệ × 3 mất 27 bộ. Khung U cải thiện rõ, một số ca đĩa tròn giảm.
- **Bộ chọn theo hình dạng.** Đã dừng theo yêu cầu. Chỉ 83/160 ca có đủ ba lượt, 249 cặp hoàn tất giảm 3 bộ. Không chạy bù và chưa kết luận cho toàn mẫu.

[Rows, nguồn đối chiếu và giới hạn từng phép đo](results/hybrid/README.md). Kết quả Minh và Vinh chỉ được so ở các mẫu có dữ liệu tương ứng, chưa có phép so cùng máy đủ 5.010 ca với cả hai.

## Đọc repo

| Muốn xem | Nơi lưu |
|---|---|
| Bản đang dùng cho báo cáo | [experiments/hybrid_v1](experiments/hybrid_v1/) |
| Hình minh họa và thuyết minh B5.2 hiện tại | [docs/proposal/B5_2.pdf](docs/proposal/B5_2.pdf) |
| Full 5.100 mới nhất | [results/hybrid/full5100](results/hybrid/full5100/) |
| Full 5.010 lịch sử và so G2 | [results/hybrid/full5010](results/hybrid/full5010/) |
| Mini, V2, Rust và đợt đã dừng | [results/hybrid](results/hybrid/) |
| G2, M1 và thí nghiệm cũ | [experiments](experiments/), [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) |
| Bộ giải mặc định lịch sử | [solver](solver/) |
| Checker, dữ liệu và quy trình đo | [checker](checker/), [bench](bench/) |
| Nguồn các thư viện và giấy phép | [THIRD_PARTY.md](THIRD_PARTY.md) |

Repo private của team. BOLT dùng tối ưu hình học và tìm kiếm heuristic. Hiện chưa dùng ML, DL hay RL.
