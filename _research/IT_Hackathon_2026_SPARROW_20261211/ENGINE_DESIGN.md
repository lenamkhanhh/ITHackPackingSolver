# Engine design: phân tích bài toán và kiến trúc engine + lớp model

Ngày 11/12/2026. Tài liệu thiết kế, **chưa phải kết quả benchmark**: mọi hướng dưới đây phải qua cùng checker, hard120 và data trước khi được nhận.

## 1. Bài toán thuộc lớp nào

Xếp **N bộ giống hệt nhau** lên tấm cố định 6000 × 1500 mm, tối đa N. Trong tài liệu nó nằm giữa ba lớp:

| Lớp | Giống | Khác |
|---|---|---|
| Irregular strip packing (ESICUP, Sparrow) | đa giác bất kỳ, xoay, khe | strip có chiều dài thay đổi; ở đây tấm cố định |
| Irregular knapsack | tấm cố định, chọn tập mảnh | giá trị chỉ tính theo **bộ hoàn chỉnh**, không theo từng mảnh |
| Packing đồng nhất / lattice (Santa 2025, CG:SHOP) | nhiều bản sao giống hệt | mỗi bộ gồm 6–16 loại mảnh khác nhau |

Hệ quả: lời giải mạnh nhất phải kết hợp **separation kiểu Sparrow** (cho phép chồng lấn tạm thời, rồi tối thiểu chồng lấn bằng GLS), **cấu trúc lặp** (các bộ giống hệt nhau) và **khung knapsack theo bộ** (thêm/bớt nguyên bộ).

## 2. Số liệu cấu trúc trên 1.000 input train

Phân vị min / p10 / p50 / p90 / max:

| Đại lượng | Giá trị |
|---|---|
| Loại mảnh / bộ | 6 / 7 / 12 / 16 / 16 |
| Mảnh / bộ | 9 / 15 / 25 / 35 / 40 |
| Cận diện tích (bộ) | 6 / 12 / 21 / 36 / 44 |
| Mảnh trên cả tấm (cận × mảnh/bộ) | 180 / 299 / **483** / 836 / 1.428 |
| Độ lồi TB theo loại | 0,77 / 0,88 / 0,935 / 0,96 / 0,99 |
| Mảnh lõm nhất | 0,42 / 0,42 / 0,83 / 0,88 / 0,92 |
| Tỉ lệ dài/rộng lớn nhất (hộp xoay) | 2,2 / 3,8 / **19** / 23,6 / 28 |
| Độ lấp hộp bao TB | 0,60 / 0,76 / 0,82 / 0,87 / 0,94 |
| Mảnh lớn nhất / diện tích bộ | 0,04 / 0,08 / 0,13 / 0,20 / 0,37 |
| Cạnh ngắn lớn nhất / W | 0,07 / 0,10 / 0,12 / 0,15 / 0,17 |

Đọc ra:
1. **Quy mô lớn**: trung vị ~480 mảnh trên tấm. Benchmark Sparrow thường ~100–300 mảnh; search toàn tấm trong 120 s bị loãng. → **chia nhỏ bài**: lát ô theo bộ, cắt tấm thành khối dọc giống hệt nhau.
2. **Mảnh dài mỏng phổ biến** (trung vị tỉ lệ 19): đai, dây. Engine 2D tổng quát xếp chúng kém. → **làn ngang 1D** cho mảnh dải, 2D nesting cho phần còn lại.
3. **Mảnh nhỏ so với W** (cạnh ngắn ≤ 0,17 W): cắt khối dọc hay làn ngang đều ít hao.
4. **Hộp bao mất ~18%** → phải nesting thật; xếp hình chữ nhật chỉ làm nghiệm nền.

## 3. Kiến trúc engine

```
input ─▶ phân tích (loại dải, cận, đặc trưng)
        ─▶ khởi tạo:   baseline hộp bao │ lát ô k bộ × r tầng │ khối dọc m phần │ làn dải + vùng nest
        ─▶ lõi:        Sparrow separation (GLS) ở chiều dài cố định L
        ─▶ vòng knapsack: vừa N bộ ─▶ thêm 1 bộ (chèn vào khe / mép) ─▶ separation ─▶ ...
        ─▶ portfolio:  PackingSolver ∥ Sparrow, giữ nghiệm tốt hơn
        ─▶ checker độc lập ─▶ JSON
```

| Thành phần | File | Trạng thái 11/12 |
|---|---|---|
| Patch Sparrow: nhảy thẳng tới L, dừng khi vừa | `patch_sparrow.py` | build xong trên Kaggle |
| Vòng thêm bộ (warm-start qua CLI) | `sparrow_warm.py` | test qua; dev2 mất do worker chết, chạy lại trong dev3 |
| Ép chặt trước khi chèn, chèn vào dải trống | `sparrow_warm3.py` | code + test giả lập |
| Lát ô k bộ × r tầng | `sparrow_tile.py` | code + test giả lập |
| Ghép cặp mảnh thành siêu mảnh | `sparrow_pairs.py` | code + test giả lập |
| Portfolio PackingSolver ∥ Sparrow | `portfolio.py` | code + test giả lập |
| Khối dọc m phần | `sparrow_slab.py` | đang code |
| Làn ngang cho mảnh dải | `sparrow_lanes.py` | đang code |
| Thêm bộ ngay trong Rust (không khởi động lại tiến trình) | `rust_knapsack/` | đang code |

## 4. Lớp model (sau khi chốt engine)

Nguyên tắc: model **chỉ đưa ra quyết định cho engine**, còn tính hợp lệ do hình học và checker quyết định. Mọi model phải thắng engine không có model trong ablation cùng điều kiện.

| Quyết định | Đầu vào | Nhãn lấy từ đâu | Model |
|---|---|---|---|
| Mật độ / N khởi đầu | đặc trưng input (`features.py`) | log bench: N đạt được | ridge / GBDT nhỏ |
| Chọn chiến lược khởi tạo (lát ô, khối dọc, làn, thẳng) | đặc trưng input | chiến lược thắng trên từng input | phân loại nhỏ, hoặc bandit |
| Vị trí chèn bộ mới | ảnh chiếm chỗ (occupancy map) + hình mảnh | lần chèn thành công / thời gian separation | CNN/GNN nhỏ chấm điểm vùng |
| Chọn toán tử khi kẹt (phá–sửa, đổi seed, nhảy chiều dài) | trạng thái search (loss, số lần thất bại) | kết quả bước tiếp theo | RL (bandit / PPO) |

Dữ liệu sinh ra bằng cách cho engine tốt nhất chạy trên 1.000 input train, ghi log mọi quyết định. Holdout: một phần input chưa từng dùng để tune.

## 5. Cách nhận một cải tiến

Cùng checker, hard120, cùng input và seed, chạy theo cặp trên cùng VM, ≥ 3 seed. Báo tổng vải thừa (WA), số thắng/hòa/thua, CI bootstrap theo input. Không gộp số Windows với Linux, không trộn đợt này với đợt khác.
