# BOLT · Xếp bộ rập lên vải

**B**lock **O**ptimization and **L**ayout **T**ightening for Complete-Set Garment Nesting

Xếp nhiều **bộ rập hoàn chỉnh** nhất trên một tấm vải trong 120 giây. Mảnh được xoay, cấm lật gương và co giãn, nằm trọn trong tấm và cách mảnh khác ít nhất 1 mm. Bộ thiếu một mảnh không được tính.

[Đề thi và tài liệu BTC](https://drive.google.com/drive/folders/1qbiFZDVQR2JTLp1Ldg--HhynToMFABuj) · [B5.2 mới nhất, có sơ đồ và ví dụ](docs/proposal/B5_2.pdf) · [Docs chính](https://docs.google.com/document/d/1SlCEXWrLN_4wvJboAZExR6BKYkx-PgC5nmmBeCqXxaQ/edit) · [Lịch sử phát triển](docs/DEVELOPMENT.md) · [Nguồn và giấy phép](THIRD_PARTY.md)

## Bản nên đọc trước

**HYBRID V1** là bản BOLT dùng cho báo cáo hiện tại, đã đo đủ **5.010 ca**. Bản này chạy đồng thời nhánh ghép khối ULTIMATE Final và nhánh lặp ô của Vinh trong cùng 120 giây, rồi chọn sơ đồ hợp lệ nhiều bộ hơn.

[Mã và cách chạy](experiments/hybrid_v1/README.md) · [Kết quả và rows](results/hybrid/README.md) · [Tổng kết khi dừng nghiên cứu](results/hybrid/stability/STOP_REPORT.md)

Các bản sau V1 có ca cải thiện nhưng chưa đủ ổn định để thay thế. Điểm vào lịch sử `solver/solve.py` vẫn giữ `parity_i1` để tái hiện kết quả cũ. Muốn chạy V1, dùng lệnh bên dưới.

**Nhánh nghiên cứu V3, chưa thay V1.** V3 giữ nguyên mã tìm kiếm của V1 và sửa phần điều phối.
- **Đồng hồ:** tính từ lúc mở tiến trình. V3 bỏ các lượt chấm lại cuối lượt. Chính các lượt này làm ca sơ đồ lớn vượt 120 s: trên máy thử, 3 ca `lt_bien_nhieu_dinh` bị 0 bộ, trong khi trên Actions các ca đó vừa kịp ở 117–119,5 s.
- **Chia CPU:** luật chia CPU được tách ra để đo từng cách chia.
- **Nhánh NFP-BLF:** thêm nhánh tự viết cho rập dạng khung. Ca `chenh_kich_thuoc_053` tăng từ 28 lên 33 bộ.

Lý do chọn từng thay đổi, phản biện cấu trúc V1 và các phép đo đang chạy ở [experiments/hybrid_v3](experiments/hybrid_v3/README.md). Bảng đối chiếu 5.010 ca với mọi đội ở [results/landscape](results/landscape/report.html).

## Kết quả hiện tại

Một lượt mỗi ca, seed kế hoạch 42, 3 CPU, giới hạn 120 giây, checker gốc và khe kiểm tra nội bộ ≥ 1,0001 mm.

| Tập | Ca | Hợp lệ đúng hạn | Tổng bộ | Độ phủ TB |
|---|---:|---:|---:|---:|
| BTC | 1.000 | 999 | 19.217 | 82,963% |
| BoundStress | 910 | 910 | 34.744 | 77,934% |
| Syn-Morph | 1.000 | 1.000 | 17.683 | 76,686% |
| Syn-Adv | 2.000 | 2.000 | 34.920 | 62,140% |
| Syn-Disk | 100 | 100 | 1.969 | 81,283% |
| **Toàn bộ** | **5.010** | **5.009** | **108.533** | **72,450%** |

Độ phủ một ca bằng số bộ × diện tích một bộ ÷ diện tích tấm. Trung bình cho mỗi ca trọng số bằng nhau. Trên riêng 4.010 ca bổ sung, V1 đạt **69,829%**, tăng **4.030 bộ và 3,586 điểm phần trăm** so với G2 lịch sử. Hai đợt chạy khác thời điểm, nên đây là đối chiếu mô tả.

Ca BTC `set_000125` có 23 bộ đạt hình học nhưng mất 120,8574 giây, được tính 0 bộ. Giữ nguyên ca này trong kết quả. 42 ca mất artifact do shard hết thời gian đã được chạy bù đúng phần thiếu. [Báo cáo full](results/hybrid/full5010/REPORT.md).

5.100 tệp dùng cho EDA gồm 1.000 BTC và 4.100 bổ sung. Khi chạy solver, để riêng 90 ca bổ sung trùng tên hoặc nội dung với danh sách kiểm thử dành riêng, còn 5.010 ca. Lượt full đã được cho phép mở 210 BTC khóa một lần. Việc xuất bản repo dùng lại rows cũ.

## Thuật toán hoạt động thế nào?

Một **khối** là cách xếp sẵn một hoặc vài bộ. Một **ô** là mẫu chính được chọn để lặp dọc tấm. Cả hai đều chứa cụm mảnh, nhưng cách chọn và sử dụng khác nhau.

1. **Đọc rập và kiểm tra hướng đặt.** Tính giới hạn số bộ theo diện tích. Xét góc xoay phù hợp trước khi kết luận mảnh quá khổ.
2. **Nhánh ghép khối.** Sparrow dựng khối, dùng lại khối nhỏ để khởi tạo khối lớn. Chọn tổ hợp khối theo số bộ và chiều dài, thử xoay 180° để phần lồi lọt vào chỗ lõm. Giữ sơ đồ n bộ hợp lệ, đồng thời thử dải n + 1 bộ.
3. **Rút ngắn dải.** Cho từng mảnh đi qua đường ghép để tận dụng hốc bên cạnh. Khi độ dư sau bước này không quá 4%, thử nén tinh bằng gradient giải tích từ nhiều cách xếp ban đầu. Dừng lần thử ít tiến triển và giữ nghiệm hợp lệ đã có.
4. **Nhánh lặp ô.** Dùng cách tìm ô của VinhTg, chọn ô chính theo mật độ và đo bước lặp thực tế. Dựng ô phụ để tận dụng cuối tấm. Nhánh này có thể thử nén khi dư tối đa 2% và còn ít nhất 20 giây.
5. **Chia tài nguyên và chọn kết quả.** Hai nhánh chia ba lõi, cùng một đồng hồ. Ưu tiên hai lõi cho ghép khối khi bộ có ≤ 8 mảnh hoặc tổng đỉnh có tính số lượng > 1.800. Các trường hợp còn lại ưu tiên lặp ô. Chỉ chọn sơ đồ qua checker và margin, hòa chọn ghép khối.

Nhánh ô dừng tìm ở khoảng giây 113, nhánh khối có thể tới khoảng 116, chờ nhánh ô tới 116,5. Khoảng còn lại để kiểm tra và ghi kết quả. Việc chia CPU có thể khiến V1 thua bản đơn trên từng ca. V1 được chọn vì kết quả tổng thể, chưa bảo đảm tốt nhất ở mọi hình dạng.

## Từ bản đầu đến bản hiện tại

| Giai đoạn | Điều thay đổi | Bằng chứng và quyết định |
|---|---|---|
| PackingSolver → khối Sparrow | Dùng lại cách xếp của một cụm thay vì xếp lại cả tấm | DEV40 đạt 782 → 788 bộ, 80,57% → 81,19% |
| `parity_i1` | Ghép biên, khởi tạo nén từ dải đã ghép, ghi nghiệm sớm | BTC1000 tăng 197 bộ so bản cũ, 1.000/1.000 hợp lệ |
| W → M1 | Nén tinh bằng gradient giải tích và nhiều điểm khởi tạo, ngưỡng 1% | BTC790 × 3 seed tăng 222 bộ, 44.488 → 44.710 |
| M1 → G2 | Mở đường ghép trước nén tinh, chọn cách đặt theo dạng rập | MULTI17 DEV880 × 3 tăng 72 bộ so F4, tăng 0,127 điểm độ phủ |
| G2 → ULTIMATE Final | Sửa hướng xoay, lịch dừng và engine Rust, thử nén đến độ dư 4%, xử lý phần cuối dải | Từng thay đổi đo trên mẫu nhỏ. Không gán toàn bộ mức tăng cho riêng Rust |
| Final → HYBRID V1 | Ghép khối và lặp ô tìm độc lập, chia chung ba CPU | So cặp mini310, 7.553 → 7.637 bộ, +0,742 điểm, thắng/hòa/thua 61/231/18 |
| Sau V1 | Chia sẻ khối, đổi CPU, raster, khởi tạo tiếp xúc, Rust mới và bộ chọn theo hình dạng | Có ca tăng nhưng mất bộ ở tập bảo vệ. Giữ V1 cho báo cáo |

Mỗi dòng là một phép đo riêng. Không cộng các mức tăng giữa những tập khác nhau. [Diễn giải các quyết định và mã còn giá trị](docs/DEVELOPMENT.md) · [Thử nghiệm trước G2](docs/EXPERIMENTS.md).

## Chạy lại

Linux x86-64-v3, Python 3.12, ba CPU. Wheel của nhánh ô cần glibc ≥ 2.34. Chuẩn bị môi trường một lần.

```bash
python -m pip install -r requirements.lock.txt threadpoolctl==3.6.0
python experiments/hybrid_v1/run.py --verify-only
python experiments/hybrid_v1/run.py --prepare-runtime
python experiments/hybrid_v1/run.py --input bench/data/btc/set_000000.json --output out.json
python checker/checker.py --input bench/data/btc/set_000000.json --output out.json
```

Đây là wrapper chạy lại gói benchmark đóng băng. Chuẩn bị thư mục và kiểm hash diễn ra ngoài đồng hồ nội bộ của runner. Khi tích hợp để nộp bài, cần kiểm thời gian toàn tiến trình. Kết quả mới có thể dao động theo máy. [Chi tiết môi trường và mã đóng băng](experiments/hybrid_v1/README.md).

Kiểm kết quả đã lưu mà không chạy solver.

```bash
python results/hybrid/verify.py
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
| Full 5.010 ca và so G2 | [results/hybrid/full5010](results/hybrid/full5010/) |
| Mini, V2, Rust và đợt đã dừng | [results/hybrid](results/hybrid/) |
| G2, M1 và thí nghiệm cũ | [experiments](experiments/), [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) |
| Bộ giải mặc định lịch sử | [solver](solver/) |
| Checker, dữ liệu và quy trình đo | [checker](checker/), [bench](bench/) |
| Nguồn các thư viện và giấy phép | [THIRD_PARTY.md](THIRD_PARTY.md) |

Repo private của team. BOLT dùng tối ưu hình học và tìm kiếm heuristic. Hiện chưa dùng ML, DL hay RL.
