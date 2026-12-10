# Stress v2 · hard120 · 11/12/2026

**Giữ current mặc định.** Geometry có tín hiệu tốt ở mảnh dài mỏng, chưa chứng minh thắng rộng khắp. Checker giữ nguyên, ba logical CPU, budget 120s, roots 42/314159. Tổng 48/48 được chấp nhận, mọi execution status `OK`.

| Ca | Current, seed 42 / 314159 | Geometry, seed 42 / 314159 |
|---|---:|---:|
| gap_exact | 1 / 1 | 1 / 1 |
| gap_impossible | 0 / 0 | 0 / 0 |
| circle_boundary | 3 / 3 | 3 / 3 |
| circle_oversize | 0 / 0 | 0 / 0 |
| mixed_curves | 17 / 17 | 17 / 17 |
| star128 | 18 / 18 | 18 / 18 |
| star256 | 24 / 24 | 24 / 24 |
| concave | 14 / 14 | 14 / 14 |
| rotated_chiral | 1 / 1 | 1 / 1 |
| **needles** | **63 / 63** | **68 / 68** |
| demand_skew | 7 / 7 | 7 / 7 |
| max30_40 | 7 / 7 | 7 / 7 |

- 24 cặp input/seed: **2 thắng, 22 hòa, 0 thua**; chỉ 1/12 hình dạng cải thiện.
- Tổng WA giảm **1,4281%**, tính `100 × (sum(WA_geometry)/sum(WA_current) − 1)`, không phải trung bình phần trăm từng ca.
- Riêng bảy ca chưa biết tối ưu: 14 cặp, 2 thắng/12 hòa/0 thua; tổng WA giảm **3,4373%**.
- `needles`: A=115.800 mm²/bộ; 63→68 bộ (**+7,94%**); WA 1.704.600→1.125.600 mm² (**−33,9669%**), giống nhau ở hai seed.
- Năm ca có chứng minh: mỗi cách đạt tối ưu **10/10 lượt**; không hàng nào dưới witness đã biết.
- Mean WA current 3.378.730,19; geometry 3.330.480,19 mm². Thang điểm stress riêng, không so tuyệt đối với train.
- Wall mean current 73,16s, geometry 66,13s; max 110,15s / 110,39s. Nhiều ca kết thúc sớm, hai loại host: không suy thành engine nhanh hơn.
- Không có trường `error` trong native attempt metrics của 48 hàng chính; không có nghĩa mọi cảnh báo upstream đã được chứng minh vắng mặt.

## Phạm vi kết luận

Geometry gồm cả lịch native và warm-start bố trí từng phần: đây là so sánh cả variant với current, chưa cô lập lợi ích chọn vùng phá hình học so với warm thông thường/ngẫu nhiên. Pilot real-input trước đó geometry hòa current, random tăng WA 1,417%. Không cộng các tỷ lệ hoặc gọi đây là thắng PackingSolver gốc.

Stress không đại diện phân phối train, chỉ 12 hình dạng/hai seed; bảy tối ưu chưa biết. Năm proof case chủ yếu kiểm tính đúng. Reviewer dùng một phần chung GEOS; checker không phải BTC. Chưa có bằng chứng test ẩn/tối ưu toàn cục/SOTA.

## Đính chính và provenance

V1 bỏ sót giới hạn INPUT sáu chữ số thập phân. Loại toàn bộ 12 lượt trên ba input ảnh hưởng, sửa v2 và QA trước chạy bù. Chín input byte-identical giữ đủ 36 lượt. **60 thực thi timed, 48 hàng chính, 12 v1 bị loại**. Không đổi checker/source/binary/budget/seeds.

[QA](./v2/CORPUS_QA.json) · [Plan](./v2/DATA_PLAN.json) · [Quarantine](./QUARANTINE.json) · [Lineage](./remote_reports/final_analysis/LINEAGE.json) · [SUMMARY](./remote_reports/final_analysis/SUMMARY.json) · [ROWS](./remote_reports/final_analysis/ROWS.json) · [Xác minh](./FINAL_VERIFICATION.json).

## Hướng thử tiếp

1. Development riêng cho mảnh dài/mỏng; khóa holdout mới gồm real input và stress, không chọn policy trên 12 ca này rồi gọi lại là holdout.
2. Ablation cold, warm không phá, random phá, geometry phá **cùng runner/lịch thời gian** để biết 5 bộ tăng từ đâu.
3. Sau ablation mới thử truyền vị trí chèn đích hoặc cố định vùng không phá trong native. Chưa có số đo cho hai thay đổi này; ML/DL/RL chưa cần ở bước kế tiếp.
