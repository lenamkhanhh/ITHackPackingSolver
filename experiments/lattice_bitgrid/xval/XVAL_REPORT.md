# XVAL_REPORT: kiểm chứng độc lập geom.rs / layout.rs với shapely (GEOS của checker)

Nhánh `v3lb/xval`, base `57e409e7`. Máy chạy: Windows, shapely 2.1.2, numpy, binary `geom_probe` build release.

## Cách làm

* `rust_core/src/bin/geom_probe.rs`: đọc danh sách query JSON, ghi kết quả JSON. Hình: `{"poly": [[x,y],...]}` hoặc `{"circle": [cx,cy,r]}`. Op: `dist`, `first_contact`, `last_exit`, `push_limit`, `can_place` (thêm), `self_check`. Trường `reps` lặp lại để đo thời gian (`us` = micro giây mỗi lần gọi).
* `xval/xval_lib.py` + `xval/xval_geom.py`: sinh query xác định (seed 20261226) từ mảnh THẬT: 30 bộ DEV30 (`build_dev_plan`, import read-only) + 93 bộ `rg2_*.json`, tổng 1288 mảnh (1276 đa giác, 12 hình tròn bán kính 109..260). Góc: đúng 0/90/180/270, góc lẻ (0.001, 29.999, 89.9999, 90.0001, -90, 450...), góc ngẫu nhiên. Vị trí: tiếp cận bằng bisection trên khoảng cách shapely để đặt mảnh ở khoảng cách đích 0..5 mm, đúng GAP, GAP±1e-9..1e-5, chồng lấn, chứa hẳn, cùng toạ độ chính xác (cạnh trùng, đỉnh trùng), mảnh nằm nghỉ ở GAP rồi trượt tiếp tuyến / đẩy vào / lùi ra. Hướng: trục chính xác, chéo, ngẫu nhiên.
* Khoảng cách tham chiếu = hàm của checker: `max(0, a.distance(b) - ra - rb)` (hình tròn là `Point` + bán kính).
* Kiểm tra no-tunnelling bằng lấy mẫu dày có chứng nhận Lipschitz (khoảng cách theo t là 1-Lipschitz vì d là vector đơn vị): chia đôi mọi đoạn mà cận dưới `(D_i + D_j - h)/2` còn dưới ngưỡng, tới bước 0.02 mm; cộng thêm mẫu hình học ở hai đầu (1e-9 ... 1 mm). Tỉ lệ đoạn được chứng nhận trung bình: first_contact 0.89, push_limit 0.98, last_exit 0.96 (phần không chứng nhận là các đoạn trượt dọc tiếp xúc GAP, chỉ được lấy mẫu).
* Tự kiểm tra harness (`XVAL_MUTATE=1`): làm hỏng nhẹ kết quả (dist +1e-6, t*0.999, last_exit -0.01, đảo ok). Cả 6 op đều báo lỗi hàng loạt (4001 / 4849 query lỗi, `results/mutation_selftest.json`), nên 0 lỗi ở lần chạy thật có nghĩa.

## Số lượng query và sai số (lần chạy cuối, sau khi sửa lỗi)

| Op | Số query | Query có hình tròn | Lỗi | Sai số lớn nhất |
|---|---|---|---|---|
| dist | 40 000 | 8 647 | 0 | abs 4.5e-12, tương đối (chia max(1, scale)) 4.1e-16; 13 426 ca shapely = 0 đều ra 0.0 trừ 3 ca chạm biên (xem dưới) |
| first_contact | 40 000 | 9 090 | 0 | dừng cách GAP lệch khỏi dải [GAP_BLOCK, GAP] tối đa 4.4e-12; không tunnelling nào |
| last_exit | 15 000 | 2 761 | 0 | `|d(t) - GAP|` 1.6e-10 (cửa sổ đầy đủ), `d(t) - GAP` tối đa 4.8e-11 |
| push_limit | 12 800 | 1 544 | 0 | lệch dải khe 1.4e-11; vượt biên tấm 9.1e-13 |
| can_place | 8 361 | 1 172 | 0 | (so khớp ok/lỗi; 2 759 ok, 5 602 từ chối) |
| self_check | 4 906 | 605 | 0 | min khoảng cách abs 7.0e-13 (rel 2.3e-16); 2 537 ok, 2 369 Err |
| **Tổng** | **121 067** | 23 819 | **0** | |

Chi tiết dải query: first_contact 15 992 xa, 10 076 gần, 13 932 nghỉ ở GAP (tiếp tuyến 4 882, nghiêng vào 2 130, nghiêng ra 1 410, pháp tuyến vào/ra 2 057/1 417, ngẫu nhiên, trục); 28 193 ca dừng vì bị chặn, 11 807 ca đi hết t_max. dist: 13 297 gần 0..5 mm, 8 027 chồng lấn, 2 204 chạm 0, 2 779 chứa hẳn, 4 009 trùng toạ độ chính xác. Bố cục (push_limit/can_place/self_check): 1 600 bố cục dày dựng bằng đẩy tới tiếp xúc, kèm biến thể ép vi phạm quanh `GAP_VALID ± 3e-6` và lố biên tấm 1e-12 .. 1e-3.

Ngưỡng theo yêu cầu: (a) dist `<= 1e-9 * max(1, scale)`, bằng 0 đúng khi shapely cho 0; (b) khoảng cách tại t* trong `[GAP_BLOCK - 1e-7, GAP + 1e-7]` khi bị chặn, không mẫu nào `< GAP_BLOCK - 1e-9` trên `[0, t*]`; (c) tại t_r khoảng cách bằng GAP ±1e-7 và mọi mẫu sau t_r tới hết cách ly hộp `>= GAP - 1e-9`; (d) push_limit/can_place/self_check khớp kiểm tra toàn cặp bằng shapely.

## Lỗi tìm thấy

### 1. Lỗi thật, đã sửa: `poly_circle_dist` trả `cap` trừ sai số làm tròn (geom.rs)

Khi không cạnh nào gần hơn `cap`, hàm trả `sqrt((cap + r)^2) - r`. Với r lớn giá trị này làm tròn thấp hơn `cap` một chút, nên `separated()` và `Layout::can_place` từ chối nhầm hình tròn thật sự cách >= cap. Chỉ xảy ra khi hộp bao của đa giác và hình tròn chồng/ gần nhau (nếu không, nhánh thoát sớm bằng hộp trả đúng). Lỗi theo hướng an toàn (từ chối vị trí hợp lệ), nhưng làm mất vị trí hợp lệ của hình tròn.

* Trước khi sửa: 48 / 4 182 query `can_place` sai (chạy 60 523 query), mọi ca đều có hình tròn. Test hồi quy thất bại 9 596 / 24 000.
* Sửa: commit `8092178b`; không đổi API. Nếu không có cạnh nào gần hơn `cap` thì trả đúng `cap`.
* Test hồi quy: `geom::tests::circle_far_enough_is_never_rejected_by_rounding` (r từ 1 đến 275 mm, 4 khoảng cách, 3 cap). Repro lưu ở `failures/can_place_can_place_mismatch_{1..5}.json` (chạy trước khi sửa, đã tái hiện lỗi). `cargo test --lib`: 17 test đều qua.
* Sau khi sửa chạy lại toàn bộ 121 067 query: 0 lỗi.

### 2. Không phải lỗi, ghi nhận giới hạn của hợp đồng (repro ở `failures/classified_not_bugs/`)

* `last_exit` theo biên: hình dịch chuyển bị nuốt trọn vào trong hình cố định (hoặc ngược lại) trong cửa sổ `[t_lo, t_hi]` một phần có khoảng cách hình 0 nhưng biên cách >= GAP, nên kết quả nhỏ hơn "supremum" theo khoảng cách hình. Đúng như ghi chú trong mã ("không thể vào mà biên không qua g trước"). Với cửa sổ đầy đủ tới hết cách ly hộp (cách dùng của lattice `last_exit(A, A, x_hat, 0, w)`) không xảy ra lần nào trong 10 494 ca. Harness xếp 244 ca vào `limit_swallowed_in_partial_window` sau khi kiểm tra lại bằng khoảng cách biên đa giác (đa giác/đa giác) hoặc điều kiện bao hàm (có hình tròn). Mọi ca khác đều qua kiểm tra gốc.
* `dist` giữa hai đa giác chỉ chạm biên (diện tích giao 0): Rust trả nhiễu làm tròn 1.4e-14 .. 2.8e-14 thay vì đúng 0.0 (3 ca / 13 426 ca shapely = 0). Mọi ca giao có diện tích > 0 hoặc chứa hẳn đều ra đúng 0.0. Vô hại, vì mọi ngưỡng sử dụng là GAP_VALID = 1.00599. Nếu cần đúng 0 cho ca chạm biên thì phải thêm kiểm tra điểm-thuộc-đoạn; không sửa vì ngoài phạm vi "chỉ sửa lỗi đã chứng minh".
* 5 ca mà `shapely.intersects` và `distance == 0` của chính shapely không nhất quán (chưa phân loại thêm; harness lấy `distance` làm chuẩn như checker, và Rust khớp `distance` ở cả 5 ca).

## Ghi chú khác

* `self_check` báo khoảng cách trong thông điệp lỗi với 9 chữ số thập phân nên sai lệch tới 4.9e-10 khi đối chiếu số liệu trong chuỗi (không phải lỗi số học).
* `serde_json` mặc định không bật `float_roundtrip`, nên toạ độ đọc vào có thể lệch 1 ulp so với Python (khoảng 1e-13). Không ảnh hưởng ngưỡng nào ở đây (nhỏ nhất 1e-9); cũng không đổi `Cargo.toml`.
* Ứng dụng thực tế: `can_place` cần `min_gap`/`separated` đúng cho hình tròn (12 bán kính trong dữ liệu). Mọi chỗ gọi `shape_dist(.., cap)` dùng giá trị trả về như "khoảng cách >= cap" (snap, bitgrid) đều hưởng lợi từ bản sửa.

## Thời gian

* Toàn bộ 121 067 query: 485 s đồng hồ (3 tiến trình BelowNormal, máy dùng chung với 7 worker khác). CPU Python: sinh query + tham chiếu 1 111 s, kiểm tra 254 s. Rust (release) cho toàn bộ query: 41 s, gồm cả dựng bố cục.
* Lần chạy 60 523 query trước khi sửa mất 89 s (máy ít tải hơn).

## Hiệu năng `first_contact` (release, mảnh thật)

3 000 cặp thật (từ bộ sinh first_contact, mỗi cặp lặp 30 lần, đo bằng `Instant`). Đo khi máy đang tải bởi các worker khác nên là cận trên.

| Tích số số đỉnh (moving x fixed) | Số cặp | Trung bình (µs) | Trung vị (µs) |
|---|---|---|---|
| 0 .. 400 | 1 673 | 2.9 | 1.0 |
| 400 .. 1 000 | 449 | 10.2 | 3.4 |
| 1 000 .. 2 500 | 562 | 23.8 | 6.1 |
| >= 2 500 | 316 | 60.4 | 10.5 |
| Tất cả | 3 000 | 14.0 | 2.0 (p95 72.7, max 680) |

Phần lớn cặp có hộp quét không chạm nhau nên thoát ngay bằng lọc hộp; cặp thật sự chạm hộp mới tốn 10 .. 60 µs.

## Kết luận

Với 121 067 query trên mảnh thật (23 819 query có hình tròn), `geom.rs`/`layout.rs` khớp shapely: sai số khoảng cách tối đa 4.5e-12 mm, mọi điểm dừng của `first_contact`/`push_limit` nằm trong dải [GAP_BLOCK, GAP] với sai số 1.4e-11, không có tunnelling, `last_exit` ở cửa sổ đầy đủ đúng GAP trong 1.6e-10. Tìm thấy và sửa 1 lỗi thật (khoảng cách đa giác-hình tròn bị làm tròn thấp hơn `cap`, ảnh hưởng `separated`/`can_place` với hình tròn); sau sửa 0 lỗi. Hai giới hạn hợp đồng ở trên cần nhớ: `last_exit` chỉ chính xác với cửa sổ đầy đủ (hoặc khi hai hình không thể nuốt nhau), và `dist` của hai đa giác chỉ chạm biên có thể là 1e-14 thay vì 0.

Chạy lại: `cargo build --release --bin geom_probe` rồi `python xval_geom.py --procs 3 --scale 5 --bench` (`--scale 0.1` cho chạy thử; `XVAL_MUTATE=1` cho tự kiểm tra). Kết quả lưu ở `results/summary.json`, bản trước khi sửa ở `results/summary_before_fix.json`.
