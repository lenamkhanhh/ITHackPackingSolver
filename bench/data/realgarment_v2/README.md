# RealGarment v2 — Bộ test rập công nghiệp (93 ca)

93 bài toán định dạng BTC (`{"L", "W", "rotation", "pieces"}`), mỗi ca là một bàn cắt thật trên một cuộn vải nhà máy. Cả 93 ca qua đủ 5 cổng kiểm định ở mục 5. Mọi số liệu dưới đây được tính lại bằng `tools/rg2_stats.py` và `tools/validate_rg2.py`.

| Nhóm | Số ca | Nguồn hình học |
|---|---:|---|
| `rg` | 62 | 26 rập CAD trace thật của [`RealGarment-100/`](../../../RealGarment-100/) (chỉ đọc), đã vá lỗi và gắn khổ vải thật |
| `fs` | 25 | 16 mẫu [FreeSewing 4.10.2](https://freesewing.eu) (MIT) dựng từ số đo chuẩn của `@freesewing/models` |
| `up` | 6 | Bàn cắt nội thất và túi dựng từ kích thước sản phẩm ghi trong manifest |

## 1. So sánh ba bộ rập thật

| | RealGarment-100 | Mini Garment v2 | **RealGarment v2** |
|---|---|---|---|
| Số ca | 100 | 18 | **93** |
| Nguồn | 28 rập trace từ ảnh | GarmentCode `3b3c23c` (tham số) | 26 rập trace của RG-100 + FreeSewing 4.10.2 + nội thất/túi |
| Qua `checker/checker.py` | 99/100 (`real_073` có 32 loại mảnh) | 18/18 | **93/93** |
| Khổ vải | chỉ `6000 × 1500` | `12000–14000 × 1500` | **17 khổ**: W ∈ {1100, 1450, 1500, 1600, 1800}, L ∈ {6000, 9000, 12000, 15000} |
| `ub` min / trung vị / max | 1 / 6 / 49 | 8 / 13 / 16 | **5 / 10 / 30** |
| Ca `ub ≤ 3` | 23 | 0 | **0** |
| Ca `5 ≤ ub ≤ 35` | 62/100 | 18/18 | **93/93** |
| Chế độ xoay | trong file: 33 Z / 34 S / 33 B | không ghi (đo cả 3 chế độ) | **trong file: 31 Z / 31 B / 31 S** |
| Canh sợi ở 0° | theo hình vẽ (dọc hoặc ngang) | dọc trục X | **dọc trục X (chiều cuộn)** |
| Ca có mảnh tròn `radius` | 4 | 0 | **7** |
| Ratio marker (khác 1:1:1) | 0 | 2 | **16** |
| Loại mảnh tối đa / mảnh mỗi bộ | 32 / 3–39 | 24 / 4–26 | 30 / 3–39 |
| Cặp trái/phải | 2 bản giống nhau | 2 loại L/R | `rg`: 2 bản giống nhau (giữ quy ước RG-100); `fs`: 2 loại L/R, gộp khi mảnh tự đối xứng |
| Đường may | theo nét vẽ | +10 mm | `rg`: theo nét vẽ; `fs`, `up`: +10 mm |
| Kiểm định | audit thủ công | 8 cổng | 5 cổng + `pytest` 385 test |

## 2. Định dạng

- Mỗi file chỉ có `L`, `W`, `rotation`, `pieces`. Mảnh đa giác dùng `vertices` (CCW, làm tròn 3 chữ số, hộp bao bắt đầu tại `(0, 0)`); mảnh tròn dùng `radius` nguyên theo đúng định dạng BTC.
- `rotation` theo đúng quy ước của solver (`experiments/bolt_z300/orientation.py`, `bs_pair_runner.check_orientation_compliance`): **Z** xoay tự do, **B** chỉ 0°/180°, **S** chỉ 0°. Handoff ghi S = 0°/90°/180°/270°; vì mọi mảnh đều nằm vừa khổ ở 0°, ca nào cũng giải được theo cả hai cách hiểu.
- Ở 0°, canh sợi của mọi mảnh chạy dọc trục X (chiều dài cuộn vải), nên B/S là khóa canh sợi thật.
- [`manifest.json`](manifest.json): id, file, sha256, nhóm, sản phẩm, cỡ, ratio, chế độ, loại vải, `L`, `W`, `ub`, đặc trưng hình học, nguồn và ghi chú sửa đổi của từng ca.

## 3. Ba nhóm ca

### 3.1. `rg` — RealGarment-100 nâng cấp (62 ca)

Mỗi rập gốc lấy 2 ca của RG-100: ca một cỡ đầu tiên và bundle nhiều cỡ có diện tích bộ nhỏ nhất, giữ nguyên cỡ, chế độ xoay và hệ số nhảy cỡ của từng ca (52 ca). Thêm 10 ratio marker mới dựng từ rập gốc theo bảng nhảy cỡ của RG-100 (`1S:2M:1L`, `1M:2L:1XL`, `1S:2M:2L:1XL`).

| Sửa đổi | Chi tiết |
|---|---|
| **Lỗi 1: `real_073`** | Ca kế thừa `rg2_041_rg_denim_jacket_full_S_M_rotS`: mỗi cỡ gộp 2 cặp mảnh nhỏ trace đối xứng (`piece7/8`, `piece9/10`, lệch 2,9 và 3,2 mm) thành loại số lượng 2, đúng quy ước RG-100 dùng cho mọi cặp khác. 32 → 28 loại, qua `checker.py`. |
| **Lỗi 2: khổ cố định** | Khổ theo loại vải (denim/suiting 1500–1450, shirting 1450–1500–1100, jersey/fleece 1800–1600, mũ 1100–1450). Chọn L ngắn nhất cho `ub ≥ 10` và tối đa 600 mảnh/tấm, nếu không thì L cho `ub` lớn nhất trong 5..35. 0 ca `ub ≤ 3`. |
| Canh sợi | Rập vẽ canh sợi dọc được quay −90° để canh sợi chạy theo cuộn. Mảnh dài ≥ 2,5 lần bề ngang (cạp, cổ, măng sét, cầu vai, ống dài) đặt cạnh dài theo canh sợi. Tay áo vẽ nằm ngang của `tshirt_basic` cũng được quay theo cách này. |
| Nhảy cỡ | `dress_midi` vẽ nằm ngang: RG-100 đặt hệ số chiều rộng lên chiều dài thân, nay đổi lại. Tay áo và mảnh nhỏ vẽ đứng của rập này quay −90°. `bucket_hat` giữ nguyên như hình vẽ. |
| Đường viền | Bỏ đỉnh trùng/thẳng hàng. Bậc thang do trace pixel trên đường cong được làm trơn cục bộ ở `shirt_raglan`, `tshirt_basic`, `dress_shirt_ls` (lệch tối đa 5,8 mm; cạnh dài và góc giữa hai cạnh dài giữ nguyên). |
| Loại ở Gate 3 | `jeans_men_a0`, `denim_jacket`: đường trace bám theo nét chú thích, viền răng cưa, có phần thừa, 9,7 % và 15,9 % đỉnh bậc thang. |

### 3.2. `fs` — FreeSewing 4.10.2 (25 ca, 16 mẫu)

| Kiểu rập công nghiệp (handoff 2.2) | Mẫu FreeSewing | Ca |
|---|---|---|
| Vest may đo: tay hai mảnh, ve áo, nẹp ve | `jaeger` | 1 cỡ (S); 2 cỡ, túi và viền túi dùng chung (B) |
| Áo khoác dài: dây đai dài, tay hai mảnh | `carlton` | 2 ca một cỡ (B, S) |
| Hoodie raglan: mũ 2 mảnh + dải giữa, túi kangaroo, bo tay/gấu | `hugo` | 1 cỡ (Z); 2 cỡ (B) |
| Váy xòe tròn, nửa tròn, 4 mảnh xòe (cung lõm sâu) | `sandy` | tròn (S), nửa tròn `1S:2M:1L` (B), 4 mảnh 2 cỡ (Z) |
| Đồ bảo hộ liền thân: thân + ống liền dài 1,4 m, gusset dài | `onyx` (ống 90 %, tay dài, khóa trước) | 1 cỡ (S); 2 cỡ (B) |
| Legging (tỷ lệ dài/rộng cao, đường đáy sâu) | `lily`, `lumina` | `lily` 1 cỡ (Z), `1S:2M:1L` (S); `lumina` (B) |
| Đồ bơi | `bee`, `shin` | `1XS:2S:2M` (Z); `1S:2M:2L:1XL` (B) |
| Quần chinos: cạp, dải đỉa quần, nẹp khóa | `charlie` | 1 cỡ (B); 2 cỡ (S) |
| Sơ mi: cổ, chân cổ, măng sét, thép tay | `simon` | 1 cỡ (S); 2 cỡ (Z) |
| Áo thun, gile, quần quấn, mũ nồi, túi xách | `teagan`, `wahid`, `waralee`, `florent`, `hortensia` | 5 ca |

- [`tools/freesewing/export_freesewing.mjs`](tools/freesewing/export_freesewing.mjs) dựng từng mẫu với số đo `cisMaleAdult` / `cisFemaleAdult` và xuất đường may tịnh (`sa = 0`), canh sợi, đường gập và cut list vào [`source/freesewing/`](source/freesewing/). Xuất lại cho kết quả trùng byte 46/46 file.
- Builder thêm 10 mm đường may (offset góc vát), mở mảnh cắt trên đường gập, quay cho canh sợi FreeSewing nằm dọc X. Mảnh "cắt 2, mặt phải úp vào nhau" thành 2 loại L/R đối xứng gương; nếu mảnh tự đối xứng thì gộp thành số lượng 2. Chỉ lấy vải chính theo cutting list trên freesewing.eu (bỏ lót, canvas, mex).
- Nhãn cỡ: nam 36/38/40/42 = S/M/L/XL, nữ 30/32/34/36/38 = XS/S/M/L/XL (bước 2 inch của model FreeSewing).

### 3.3. `up` — Nội thất và túi (6 ca, 4 ca có mảnh tròn)

| Ca | Sản phẩm | Đặc điểm |
|---|---|---|
| `rg2_088` | 2 đệm sofa chữ L 600×600×120 | mặt đệm L trái/phải, dải boxing, dây viền cắt chéo 45° (B) |
| `rg2_089` | 4 đệm ghế tròn D400 | 8 mảnh tròn `radius`, dải boxing 1277 mm, 16 dây buộc (Z) |
| `rg2_090` | Đôn trụ D500 × H400 | 2 mảnh tròn, 4 mảnh hông, 2 quai (S) |
| `rg2_091` | Túi bucket da PU | đáy tròn, thân hình quạt khai triển từ hình nón, 8 tab nhỏ, tỷ lệ diện tích 32× (B) |
| `rg2_092` | Túi tote canvas | mảnh lớn 400×440 cạnh tab 70×50, tỷ lệ diện tích 51× (Z) |
| `rg2_093` | Túi trống (barrel duffel) | 2 đầu tròn, thân 520×900, dây đeo 1300 mm, tỷ lệ diện tích 75× (Z) |

## 4. Đặc trưng toàn bộ

- 21 ca có tỷ lệ diện tích mảnh lớn/nhỏ ≥ 20× (tối đa 75×); 5 ca có mảnh độ lồi < 0,70; 15 ca có ≥ 30 mảnh/bộ.
- Một bộ chiếm 3,3–19,3 % tấm; tối đa 420 mảnh/tấm (`ub × mảnh/bộ`). Mảnh dài nhất 1395,8 mm (đồ bảo hộ liền thân, `rg2_073`).

## 5. Năm cổng kiểm định

| Cổng | Nội dung | Kết quả |
|---|---|---|
| 1 | `checker.parse_instance`; 1–30 loại, ≤ 40 mảnh/bộ; đa giác đơn, hợp lệ, CCW, ≤ 150 đỉnh; không đỉnh trùng, thẳng hàng (≤ 0,01 mm) hay gai < 3°; mọi mảnh nằm vừa `L × W` ở 0° còn dư 10 mm (hợp lệ cho cả Z, B, S) | **93/93** |
| 2 | `5 ≤ ub ≤ 35`; khổ thuộc bộ cuộn nhà máy; cạnh dài nhất mỗi mảnh 40–1400 mm; diện tích hữu hạn, dương | **93/93**, `ub` 5–30 |
| 3 | Ảnh PNG từng ca ([`previews/rg2_*.png`](previews/)) và 16 tờ tổng hợp (`previews/overview_*.png`), soát bằng mắt | 93/93; loại 2 rập, làm trơn 3 rập, sửa hướng 3 mảnh (mục 3.1) |
| 4 | Giải nhanh 5 s, chấm bằng `checker.py`, `safety.margin_audit(required=1.0001)` và kiểm tra khóa góc B/S | **4/4**, 0 crash (bảng dưới) |
| 5 | `pytest -q scripts/test_realgarment_v2.py` | **385 passed** |

Gate 4 dùng [`tools/smoke_solve.py`](tools/smoke_solve.py): runner BOLT (`trial_wallpaper.py`) giữ 5,5 s dự phòng và chỉ dựng tile đầu khi còn hơn 10 s, nên với 5 s nó trả lời rỗng. Script này chạy đúng nhánh Flat của BOLT trong 5 s: spyrrow 0.10.0 dựng tile 1 bộ và 2 bộ theo `OrientationPolicy` của ca, rồi `tile_v2.ChainEngine.dp_global` nối tile dọc cuộn. Đây là kiểm tra chạy được, không phải điểm benchmark.

| Ô | Ca | Chế độ | n / ub | Độ phủ | Khe nhỏ nhất | Thời gian |
|---|---|---|---:|---:|---:|---:|
| Z | `rg2_063_fs_hoodie_raglan_L_rotZ` | Z | 10 / 13 | 76,72 % | 1,0100 mm | 4,77 s |
| B | `rg2_073_fs_coverall_S_M_rotB` | B | 5 / 7 | 67,44 % | 1,0100 mm | 4,64 s |
| S | `rg2_081_fs_chinos_M_XL_rotS` | S | 5 / 7 | 67,63 % | 1,0100 mm | 4,74 s |
| tròn | `rg2_022_rg_bucket_hat_S_M_L_rotS` | S | 8 / 10 | 74,55 % | 1,0100 mm | 4,68 s |

Kết quả máy đọc: [`validation/gates_1_3.json`](validation/gates_1_3.json), [`validation/gate4_smoke.json`](validation/gate4_smoke.json), [`validation/suite_comparison.json`](validation/suite_comparison.json).

## 6. Chạy lại

```bash
# (tùy chọn) xuất lại FreeSewing: cần Node >= 20
cd bench/data/realgarment_v2/tools/freesewing && npm install && node export_freesewing.mjs jobs.json ../../source/freesewing && cd -

python bench/data/realgarment_v2/tools/rg2_build.py          # dựng 93 ca + manifest.json (tất định)
python bench/data/realgarment_v2/tools/validate_rg2.py       # Gate 1-3 + ảnh previews/
python bench/data/realgarment_v2/tools/validate_rg2.py --gates 0 --gate4 --spyrrow <thư mục có spyrrow 0.10.0> --budget 5
pytest -q scripts/test_realgarment_v2.py                     # Gate 5
python bench/data/realgarment_v2/tools/rg2_stats.py          # số liệu bảng so sánh
```

Builder chỉ đọc `RealGarment-100/` và `source/freesewing/`; không ghi ra ngoài `bench/data/realgarment_v2/`.

## 7. Giới hạn đã biết

- Nhảy cỡ của nhóm `rg` vẫn là phép co giãn hai trục của RG-100, không phải quy tắc nhảy cỡ theo điểm.
- Canh sợi của nhóm `rg` suy ra từ hướng hình vẽ và quy tắc mảnh dài; vài mảnh nhỏ có thể lệch so với mũi tên canh sợi gốc.
- Nhóm `fs`, `up` dùng một mức đường may 10 mm cho mọi cạnh, kể cả gấu.
- Gate 4 chỉ chứng minh ca giải được và hợp lệ; benchmark thật cần chạy BOLT 300 s.
