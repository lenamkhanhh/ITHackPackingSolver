# Nhật ký tối ưu profile `max`

Cập nhật 27/12/2026, 00:55. Tỷ lệ là hiệu suất gộp theo công thức của đề: tổng diện tích rập ÷ tổng diện tích vải. Trừ khi ghi khác, đo trên GitHub Actions, 4 CPU, tối đa 240 giây mỗi ca, 10 bộ của ban tổ chức, checker nghiêm. "±" là sai số chuẩn của chênh lệch ghép cặp theo ca.

## Kết quả hiện tại

| Bản | 1 chiều | Mỗi bộ 1 chiều | Tự do | Chung | Hợp lệ |
|---|---:|---:|---:|---:|---:|
| Bản đầu của `max` (`bf8bcfda`), 0°, 2 seed | 83,70 | 85,63 | 86,72 | 85,33 | 60/60 |
| Sửa luật dừng sớm, engine PyPI, 0° | 84,02 | 85,72 | 86,75 | 85,48 | 30/30 |
| **Thêm engine biên dịch riêng, 0°** | **84,59** | **86,20** | **87,27** | **86,01** | 30/30 |
| Như trên, tự chọn góc | 84,28 | 86,19 | 87,21 | 85,88 | 30/30 |
| **Thêm nén cuối, ít tỷ lệ cỡ và lượt ngắn (`1c057206`), 0°, 2 seed** | **84,97** | **86,85** | **87,82** | **86,53** | 60/60 |
| Như trên, tự chọn góc, 2 seed | 84,80 | 86,66 | 88,00 | 86,47 | 60/60 |

Từng dòng: `finals_core/results/gha_max_10x3x2_v2.json` (mới nhất), `gha_native_engine.json`, `bench_max_gha_10x3x2.json`.

## Giữ lại

| Thay đổi | Bằng chứng |
|---|---|
| Xếp tiếp từ bố cục tốt nhất (`continue_from`) | Bản chỉ có nhiều seed ngắn: 79,42 % trên 228 `one_way`, đứng từ giây 109. Có xếp tiếp: 80,74 % (laptop, 240 s) |
| Engine `spyrrow` biên dịch riêng (AVX2, SIMD) | Nhanh gấp ~1,9 lần. Cả đơn: **+0,52 ± 0,10** điểm, hơn 23/30 ca |
| Bỏ luật dừng sớm dựa trên thời gian | Trước đó 9968, IN51, Z80252, 282626 dừng ở giây 142–161. Mức tăng +0,12 điểm, nằm trong nhiễu |
| Dò góc 0° và 90°, giữ lại bố cục đã giác | Theo yêu cầu của Vinh. Tính chung kém 0° khoảng 0,13 điểm; 9968 `free_180` lợi 1,9 điểm |

## Đã thử, không giữ

| Ý tưởng | Kết quả |
|---|---|
| 1 luồng mỗi lượt giác | −0,18 ± 0,19 |
| Lượt giác ngắn bằng nửa | −0,06 ± 0,18 (với engine cũ) |
| Xếp tiếp sau 3 thay vì 6 seed | +0,13 ± 0,08, chưa đủ chắc |
| Chốt tỷ lệ cỡ sớm hơn | +0,10 ± 0,09, chưa đủ chắc |
| Ghép hai sơ đồ tốt rồi xếp tiếp | −0,19 ± 0,15 so với xếp tiếp sơ đồ cũ (19 ca) |
| Dò góc mỗi 15° | Không lợi tính chung, tốn 15 % thời gian |

Từng dòng của năm cấu hình tìm kiếm: `finals_core/results/gha_search_settings.json`.

## Trần thực tế: 90 % trung bình chưa khả thi

Dồn 900 giây cho **một** sơ đồ 6 bộ (`gha_single_marker_ceiling.json`, engine PyPI). Không ca nào chạm 90 %.

| Bộ | `one_way` 240 s → 900 s | `free_180` 240 s → 900 s |
|---|---:|---:|
| 9968 | 76,55 → 77,47 | 83,62 → 84,67 (góc 90°: 86,37 → 86,50) |
| 228 | 80,69 → 81,29 | 85,68 → 85,80 |
| V3207-BLUE | 83,22 → 83,27 | 84,80 → 85,56 |
| PPJ-QJM-002-100CT | 83,44 → 85,25 | 88,40 → 88,75 |
| 232161 | 85,04 → 85,14 | 86,72 → 87,15 |
| 44720 | 87,94 → 88,51 | 88,31 → 89,69 |

Đây là giới hạn của engine này, không phải giới hạn toán học.

Phép đo trên chỉ gồm 6 bộ khó hơn, sơ đồ 6 bộ và engine cũ, nên không chứng minh được 90 % là bất khả thi. Đo thêm tối 26/12 trên laptop, `free_180`:

| Cả đơn, engine biên dịch riêng, 4 luồng, seed 11, ba ca chạy cùng lúc | 240 s | 900 s | Chênh |
|---|---:|---:|---:|
| 228 (0°) | 85,42 | 85,47 | +0,05 |
| V3207-BLUE (0°) | 84,77 | 85,34 | +0,57 |
| 9968 (90°) | 85,66 | 86,31 | +0,65 |

6/6 hợp lệ ở checker nghiêm. Mỗi ô một lượt, nên từng ca còn trong nhiễu.

- Sơ đồ 12 bộ (80 s) kém 6 bộ (40 s) 0,96 điểm: trung bình 4 bộ khó × 2 seed.
- Nới góc trái luật, chỉ để tham khảo (10 bộ × 2 seed, 20 s, sơ đồ 6 bộ): 0/180° 86,34; 0/90/180/270° 86,87; góc bất kỳ 86,36. Không cách nào tới 90 %.

### Tối 26/12: thời gian mua được bao nhiêu

**Vinh chốt: mỗi lượt tính phải dưới 5 phút.** Các lượt dài hơn chỉ để hiểu thuật toán, không nộp.

| Tự chọn góc, 4 CPU | 240 s | Thay đổi | Số cặp |
|---|---:|---|---:|
| 285 s, ba chế độ, seed 6 và 7 | 86,40 | 86,53 (+0,12 ± 0,06) | 60 |
| Trong đó `free_180` | 87,99 | 88,05 (+0,06 ± 0,12) | 20 |
| 20 phút, `free_180`, một lượt | 88,00 | 88,73 (+0,72 ± 0,14, hơn 10/10 bộ) | 10 |
| 20 phút, `one_way`, một lượt | 84,80 | 85,31 (+0,47 ± 0,26, hơn 8/10 bộ) | 10 |

- Giữ 240 giây: 285 giây lợi quá ít.
- `free_180`, lấy lần **may mắn nhất** của mỗi bộ trong khoảng 42 lượt dưới 5 phút: gộp lại 88,84 %. Đây không phải điểm của thuật toán, chỉ cho thấy tầm với của nó.
- Nếu mọi sơ đồ phụ khít như sơ đồ tốt nhất, `free_180` mới lên khoảng 88,5 %. Phần lớn vải mất nằm trong lòng sơ đồ.
- Laptop demo (i5-13420H, 12 luồng), `free_180`, 240 giây, tự chọn góc, mỗi bộ một lượt: **87,85 %**, so với 88,00 % là trung bình 4 lượt trên GitHub 4 CPU (−0,15 ± 0,20, ngang nhau). Có gấp đôi số lượt giác nhưng không tăng điểm. Từng dòng: `laptop_free_240s.json`.
- Sơ đồ dài và ghép khối: không lợi, xem nhánh `finals/bolt-long`, `docs/lab/long_marker.md`.
- Cho sơ đồ tới 270 mảnh thay vì 170 (`one_way`, bundle, 10 bộ × seed 8 và 9): 85,89 → 85,69 %, −0,21 ± 0,10. Riêng 228, bộ gợi ra ý này, cũng giảm (−0,64 ± 0,55). Từng dòng: `gha_marker_cap.json`.
- Xếp mảnh lớn trước (`finals/bolt-lns`, `docs/lab/lns.md`), tự thích nghi theo đơn, đo cả đơn ở `one_way` và bundle, 10 bộ × seed 10 và 11, 120/120 hợp lệ. Cùng thời gian mỗi lượt giác: −0,01 ± 0,08. Lượt dài gấp đôi: +0,07 ± 0,12. **Hòa, không bật.** Lợi lớn thấy ở từng sơ đồ của 9968 và 228 không còn khi vào cả đơn. Riêng `one_way` với lượt gấp đôi được +0,25 ± 0,13 (15/20), nhưng nhóm này chọn sau khi xem số. Đo lại bằng seed 12–15: chỉ +0,07 ± 0,14 (21/40), không lặp lại. Từng dòng: `gha_big_first_orders.json`, `gha_big_first_one_way_retest.json`.

Từng dòng: `gha_240_vs_285.json`, `gha_whole_order_20min.json`.

### Tính lại số lớp sau bước nén cuối

Ý của Khánh (`FROM_KHANH.md` seq 9), mở rộng để chọn trong mọi sơ đồ đã giác. Đo trước và sau ngay trong cùng một lượt nên không có nhiễu seed. 10 bộ × 3 chế độ × seed 16 và 17, 240 giây, 120/120 hợp lệ.

| | Lượt có lợi | Tiết kiệm tổng | Nhiều nhất một lượt |
|---|---:|---:|---:|
| Không giới hạn | 1/60 | 0,02 m | 0,02 m |
| 50 lớp, 6 bộ, bàn 8 m | 3/60 | 0,33 m | 0,26 m |

Hiệu suất gộp không đổi (86,50 % và 86,62 %). Giữ lại vì không bao giờ kém đi và gần như không tốn giờ. Từng dòng: `gha_replan.json`.

## Nén cuối và dồn thời gian

`one_way` và `free_180`, 10 bộ, engine biên dịch riêng, góc 0°.

| Cấu hình | Seed 0 so với gốc | Seed 1 so với gốc |
|---|---|---|
| Lượt giác ngắn hơn | +0,03 ± 0,11 | |
| Ít tỷ lệ cỡ hơn | +0,08 ± 0,16 | |
| **Cả hai: ~7 tỷ lệ cỡ thay vì ~17, lượt ngắn** | **+0,33 ± 0,15** | |
| Nén cuối mới (`finisher.py`) | | +0,12 ± 0,08 |
| **Nén cuối mới + ít tỷ lệ cỡ, lượt ngắn** | | **+0,51 ± 0,20** |
| Như trên, nén 14 % thời gian thay vì 8 % | | +0,45 ± 0,13 |

Đã bật dòng in đậm cuối làm mặc định: thắng ở seed 0, rồi thắng lại ở seed 1 chưa từng xem. Từng dòng: `gha_concentration.json`, `gha_finisher_and_concentration_seed1.json`. Chi tiết nén cuối: [finisher.md](finisher.md). Hướng xếp tuần hoàn không đạt: [periodic.md](periodic.md).

### Dồn mạnh hơn nữa: không cách nào hơn

Cùng 10 bộ, `one_way` và `free_180`, seed 3, so với cấu hình đang bật (86,45 %). Từng dòng: `gha_concentration_round2.json`.

| Cách | Chênh |
|---|---|
| Phạt nặng mỗi sơ đồ thêm vào | −0,04 ± 0,15 |
| Lượt giác ngắn hơn nữa (~40 → ~63 lượt) | −0,22 ± 0,16 |
| 10 seed đầu thay vì 6 | +0,08 ± 0,12 |
| Chỉ giữ một bố cục để xếp tiếp | −0,17 ± 0,12 |

Chỉnh thông số đã chững. Muốn tăng tiếp cần thêm sức tính (máy nhiều nhân hơn, thời gian dài hơn) hoặc một cách giác khác.

## Lập kế hoạch cho bộ rập rất nhỏ

Chạy lại trọn bộ kiểm thử mới thấy: "ít tỷ lệ cỡ, lượt ngắn" làm Ví dụ 2 của đề tụt từ 88 % xuống 73 % (240 giây, 4 CPU). Mười bộ chính thức không có rập nhỏ nên không lộ ra. Ba nguyên nhân, đã sửa cả ba:

1. Bài toán chọn kế hoạch có biến có/không cho từng sơ đồ. Trong 0,4 giây bộ giải hay dừng ở kế hoạch dài gấp đôi, và bộ tìm kiếm tin theo. Không phạt số sơ đồ thì không cần các biến đó.
2. Mô hình ước lượng cho rằng 4 bộ tí hon dài 15 mm trong khi một mảnh đã rộng 72 mm. Nay không bao giờ ngắn hơn mảnh dài nhất.
3. Bước lọc tỷ lệ vứt các sơ đồ nhỏ dùng để cắt số lẻ. Nay luôn giữ tỷ lệ đã đo và vài ứng viên ở mỗi mức số bộ.

| GitHub, 240 giây, seed 4 và 5 | Trước | Sau |
|---|---:|---:|
| Ví dụ 2 của đề (4 lượt) | 72,69 % | **93,02 %** |
| 10 bộ chính thức (40 lượt) | 86,27 % | 86,21 % (−0,06 ± 0,08, ngang nhau) |

Từng dòng: `gha_planner_two_seeds.json`. Với thời gian rất ngắn trên máy đang bận, Ví dụ 2 vẫn dao động nhiều.

## Giới hạn xưởng: khổ 1450 mm, tối đa 80 lớp, bàn 8 m

Mười bộ × 3 chế độ × 2 seed, 240 giây, 4 CPU. Cả 10 bộ đặt khổ 1450 mm, riêng 9968 vốn 1390 mm nên là nới rộng. 120/120 hợp lệ, nhiều nhất 80 lớp, sơ đồ dài nhất 7,97 m.

| | Tất cả 1 chiều | Mỗi bộ 1 chiều | Tự do | Gộp | Gộp khi khổ gốc, không giới hạn |
|---|---:|---:|---:|---:|---:|
| Góc gốc 0° | 84,73 | 86,74 | 87,59 | **86,34** | 86,53 |
| Tự chọn góc | 84,69 | 86,61 | 87,81 | **86,35** | 86,47 |

Chín bộ giảm từ 1500 mm (góc 0°): 87,17 → 86,96 %, vải 18.602 → 19.292 m (+3,7 %). Riêng khổ hẹp hơn đã cần thêm 3,4 % chiều dài nếu hiệu suất giữ nguyên. Mốc cũ đo trước bản sửa bộ lập kế hoạch. Từng dòng: `gha_limits_1450_80_8m.json`.

## Xếp tiếp bị từ chối trên rập lạ

Engine nới đường viền theo khe rồi mới đơn giản hóa. Đổi khe thì hình đơn giản hóa cũng đổi một chút, nên đôi khi engine từ chối nạp lại chính bố cục của nó. Trên 10 bộ chính thức hiếm gặp (5 trong 836 lượt giác), nhưng trên FinalGarment-100 gặp ở 6 trong 23 đơn đầu, và bố cục bị bỏ thường là bản tốt nhất.

| Cách | Kết quả |
|---|---|
| Luôn dùng đường viền chính xác | Hết lỗi, nhưng −0,13 ± 0,17 điểm trên cả đơn |
| Dung sai 3e-5 thay vì 1e-4 | +0,01 ± 0,17, vẫn 5 lỗi |
| **Chỉ dùng đường viền chính xác khi bị từ chối** (đã bật) | 14 trong 80 lượt bị từ chối, cả 14 được cứu. Không đổi gì khi không lỗi |

Lỗi này không làm sai kết quả, chỉ mất bố cục tốt. Phiên chat phụ phát hiện nó khi thử trên rập ngoài 10 bộ.

## Chọn góc

Trong 60 lượt tự chọn, 9 lượt chọn 90°. 9968 `free_180` đúng cả hai lượt (+2,4 điểm). V3207-BLUE chọn nhầm ở ba lượt và mất khoảng 0,7–1,1 điểm, vì ngưỡng 1 % nhỏ hơn độ lệch thường gặp giữa hai seed. Đã nâng ngưỡng lên 2 %, **chưa đo lại**.

**Khi nào góc đáng giá:** rập có mảnh dài gần hết khổ. Ví dụ `final_020_wide_leg_pants` của FinalGarment-100, thân quần cao 950–1.140 mm trên khổ 1.500 mm nên ở 0° không xếp chồng được hai mảnh: 66,5 % ở 0°, **82,9 % ở 90°** (`free_180`, một lượt 30 giây). Phần mềm tự chọn đúng 90°.

### Quét 16 góc trên bốn bộ yếu (27/12)

Laptop demo, một sơ đồ 1/1/1/1, 20 giây × 2 luồng, seed 1 và 2, 256 lượt đều hợp lệ. Hiệu suất trung bình, %:

| Bộ, chế độ | 0° | 5° | 15° | 45° | 75° | 90° | 175° |
|---|---:|---:|---:|---:|---:|---:|---:|
| 9968 `one_way` | **75,8** | 74,9 | 72,5 | 67,6 | 64,7 | 67,1 | 75,5 |
| 9968 `free_180` | 81,9 | 83,5 | 81,2 | 74,9 | 82,6 | **85,3** | 83,3 |
| 228 `one_way` | **77,5** | 75,5 | 71,8 | 69,0 | 65,5 | 68,4 | 76,8 |
| 228 `free_180` | **84,8** | 83,5 | 80,5 | 74,4 | 79,7 | 84,6 | 83,5 |
| PPJ-QJM-002-100CT `one_way` | **82,8** | 81,1 | 76,6 | 75,0 | 68,4 | 72,2 | 80,4 |
| PPJ-QJM-002-100CT `free_180` | **85,9** | 84,5 | 82,3 | 77,5 | 78,4 | 83,6 | 85,4 |
| V3207-BLUE `one_way` | 81,2 | 79,3 | 79,5 | 75,2 | 78,9 | **81,8** | 79,9 |
| V3207-BLUE `free_180` | 82,9 | 82,4 | 79,9 | 77,1 | 81,7 | **83,7** | 82,9 |

Trong 16 góc, 0° hoặc 90° tốt nhất ở cả 8 trường hợp. Kiểm tra thêm góc lệch 2° và 5° ở `free_180`, bốn seed mới (3–6), 84 lượt:

| Bộ | 0° | 2° | 5° | 88° | 90° | 92° | 178° |
|---|---:|---:|---:|---:|---:|---:|---:|
| 228 | 82,83 | 83,33 | 83,52 | 83,67 | **84,62** | 83,68 | 83,47 |
| 9968 | 82,08 | 82,00 | 83,27 | 84,49 | **85,28** | 84,61 | 82,53 |
| V3207-BLUE | **84,64** | 83,25 | 82,17 | 82,37 | 84,23 | 83,44 | 83,61 |

- **Giữ hai góc 0° và 90°.** Không góc nghiêng nào hơn góc tốt nhất trong hai góc này.
- 9968 `free_180`: 90° hơn 0° 3,20 ± 0,54 điểm trên sơ đồ nhỏ này.
- 228 `free_180`: 90° hơn 0° 1,80 ± 0,49 điểm ở seed 3–6, nhưng ngang nhau (−0,17) ở seed 1–2. Chưa đo trên cả đơn.
- Quần dài ở `one_way`: 90° kém 0° khoảng 9–11 điểm.

Từng dòng: `laptop_angle_scan.jsonl`, `laptop_angle_small_tilts.jsonl`. Mã đo: `experiments/angles/angle_scan.py`.

## Dò lỗi trên FinalGarment-100

Một test cho mỗi mẫu trong 28 mẫu rập gốc, ba chế độ xen kẽ, 60 giây, góc 0°, một nửa có giới hạn 50 lớp, 6 bộ, bàn 8 m: **28/28 hợp lệ, đều có ít nhất 3 phương án**. Hai ca lố 60 giây, nhiều nhất 63,8 giây, lúc máy đang chạy việc khác. Chạy trước khi sửa lỗi nạp lại, và 9 ca có gặp lỗi đó. Bộ này dễ hơn dữ liệu chính thức nên chỉ dùng để bắt lỗi. Từng dòng: `smoke_finalgarment_28.json`.

## Lưu ý khi đọc số

- Hai seed cùng ca lệch trung bình 0,57 điểm, nhiều nhất 2,19. Đừng kết luận từ một ca.
- Laptop 12 luồng cao hơn GitHub khoảng 0,7 điểm trên 17 ca chung. `laptop_max_240s_partial.json` là lượt đo dở, vài ca chạy chung máy với việc khác.
