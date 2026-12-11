# Ablation 120s: mức tăng 63→68 đến từ đâu?

**Phần lớn mức tăng đến từ warm-start.** Trên 12 seed của `needles`, current/cold đều 63 bộ; warm trung bình **66,58**, random **66,50**, hình học **67,25**. Hình học hơn warm **0,67 bộ/seed**, nhưng bootstrap 95% **[0; 1,33]** còn chứa 0 và có ba seed thua warm. Giữ current làm mặc định trên real input; hình học vẫn là hướng thử nghiệm có triển vọng cho ca mảnh mỏng này.

Đã hoàn tất **108/108 lượt hợp lệ**, hard120, ba logical CPU, cùng checker byte-identical. Bốn cách cold/warm/random/geometry dùng cùng binary `warm_runner`, cùng controller và quy tắc cap thời gian. Current chạy lại làm mốc riêng. 24/24 block khớp target/cap/seed/native input/binary name ở lượt đầu. [Xác minh](./FINAL_VERIFICATION.json).

## So sánh đủ 12 seed trên needles

| Cách | Số bộ TB | Min–max | Đạt 68 bộ |
|---|---:|---:|---:|
| current · mốc | 63,000 | 63–63 | 0/12 |
| cold · cùng runner | 63,000 | 63–63 | 0/12 |
| warm · giữ toàn bộ bố trí | 66,583 | 65–68 | 4/12 |
| random · phá ngẫu nhiên | 66,500 | 66–67 | 0/12 |
| geometry · phá theo hình học | **67,250** | 66–68 | 4/12 |

Các contrast WA và bootstrap gốc nằm trong [SUMMARY](./remote_reports/ablation_final/SUMMARY.json); không cộng các phần trăm của các contrast.

| Root seed | current | cold | warm | random | geometry |
|---:|---:|---:|---:|---:|---:|
| 42 | 63 | 63 | 66 | 67 | 68 |
| 314159 | 63 | 63 | 68 | 66 | 68 |
| 271828 | 63 | 63 | 65 | 66 | 67 |
| 7 | 63 | 63 | 67 | 66 | 68 |
| 19 | 63 | 63 | 67 | 67 | 68 |
| 73 | 63 | 63 | 65 | 67 | 67 |
| 101 | 63 | 63 | 68 | 67 | 67 |
| 2027 | 63 | 63 | 68 | 66 | 67 |
| 12345 | 63 | 63 | 65 | 66 | 67 |
| 65537 | 63 | 63 | 66 | 66 | 67 |
| 104729 | 63 | 63 | 66 | 67 | 66 |
| 999983 | 63 | 63 | 68 | 67 | 67 |

Mức **+5 bộ** trước đây là kết quả hai seed 42/314159. Mở rộng đủ 12 seed: hình học tăng **3–5 bộ**, TB **+4,25**, so với current. Không còn diễn giải là luôn tăng đúng năm bộ.

## Phân rã theo đường so sánh đã khóa

| Contrast | Chênh lệch bộ TB | Bootstrap 95% | Thắng / hòa / thua | WA tương đối |
|---|---:|---:|---:|---:|
| cold − current | 0,000 | [0; 0] | 0 / 12 / 0 | 0% |
| warm − cold | **+3,583** | **[2,917; 4,250]** | **12 / 0 / 0** | **−24,343%** |
| random − warm | −0,083 | [−0,750; +0,583] | 5 / 2 / 5 | +0,748% |
| geometry − random | +0,750 | [+0,250; +1,167] | 8 / 3 / 1 | −6,684% |
| geometry − warm | +0,667 | [0; +1,333] | 7 / 2 / 3 | −5,986% |
| geometry − current | +4,250 | [+3,917; +4,583] | 12 / 0 / 0 | −28,872% |

Theo đường đã chọn: **0 + 3,583 − 0,083 + 0,750 = 4,250 bộ**. Đây là các so sánh có điều kiện trên cùng runner; tương tác giữa khởi tạo, target và lịch tìm kiếm khiến chúng không phải một cách phân bổ phần trăm nhân quả duy nhất. Không cộng các tỷ lệ WA.

10.000 bootstrap resample **root seed theo cặp**, dùng cùng chỉ số resample giữa các contrast, analysis seed 20261211. Khoảng này mô tả biến thiên giữa các run trên **một input đã quan sát trước**, không phải khoảng tin cậy cho toàn train/test ẩn. Không dùng p-value hoặc nhiều lần thử để chọn lại nhóm/seed.

## Cơ chế quan sát được và giới hạn của random control

Ở seed 42, cùng target đầu 64 bộ, cùng cap 24s:

- Current và cold không tìm được 64, giữ nền 63; mỗi cách dùng bốn native call trong cả run.
- Warm tìm được 64 trong invocation đầu khoảng **0,13s**; cuối run 66 bộ, năm call.
- Random khoảng **9,53s** cho invocation đầu; cuối run 67 bộ, sáu call.
- Hình học khoảng **0,89s** cho invocation đầu; cuối run 68 bộ, bảy call.

Thời gian trên gồm invocation/decode, không phải C++ CPU time thuần. Warm nhanh nhất ở bước đầu nhưng vẫn thua ở kết quả cuối seed này: phần phá bố trí có thể giúp những lần nâng target về sau. Không quy toàn bộ lợi ích cho tốc độ chèn mảnh đầu tiên. [Trace đầy đủ](./remote_reports/ablation_final/DIAGNOSTICS.json).

Audit loại mảnh là phân tích **exploratory/posthoc**, thêm sau khi thấy một phần output; không đổi contrast/bootstrap hay solver. Ở lần khởi tạo đầu của **cả 12 seed**, hình học xóa **29 needle, 0 strip**. Random cũng xóa 29 nhưng xóa thêm **7–14 strip**, tùy seed; riêng seed42 là 15 needle + 14 strip. Do đó contrast geometry−random còn chứa tác động **loại mảnh/diện tích bị xóa**, ngoài vị trí. Chưa chứng minh riêng lợi ích của tính cục bộ không gian. [Certificate audit](./remote_reports/ablation_final/FIRST_CALL_CONTROLS.json).

Các mảnh được giữ vẫn được native di chuyển. Đây là khởi tạo từng phần và sửa toàn cục, chưa phải LNS cố định vùng ngoài hay engine hình học mới.

## Ba ca đối chứng và phạm vi kết luận

48 lượt đối chứng: ba input × bốn seed × bốn cách. Tất cả hòa:

| Input | cold / warm / random / geometry, ở cả bốn seed |
|---|---:|
| mixed_curves | 17 bộ |
| concave | 14 bộ |
| max30_40 | 7 bộ |

Chỉ bốn hình học tổng hợp có chủ đích, không phải holdout ngẫu nhiên đại diện train. Không gộp tỷ lệ WA với các đợt real-input, không gọi 108 run là 108 input độc lập. Chưa thay current mặc định; benchmark real-input trước đó vẫn là cơ sở chọn mặc định.

## Bước tối ưu tiếp có giá trị nhất

1. **Random khớp loại mảnh:** giữ đúng số needle/strip bị xóa như hình học, chỉ ngẫu nhiên hóa vị trí. Cùng runner/budget để tách thiên hướng loại mảnh khỏi chọn vùng không gian.
2. Sau khi tách được hiệu ứng, thử **warm rồi phá khi kẹt**; policy/cap phải khóa trên development trước khi mở holdout mới.
3. Xác nhận trên real input chưa dùng và stress mới trước khi đổi mặc định. Chưa cần thêm ML/DL/RL để thực hiện hai thí nghiệm này.

## Bằng chứng và tái lập

- [Protocol](./PROTOCOL.json), [plan](./DATA_PLAN.json), [source freeze](./SOURCE_FREEZE.json), [analysis freeze](./ANALYSIS_FREEZE.json).
- [108 ROWS](./remote_reports/ablation_final/ROWS.json), [108 cặp indexed/exhaustive verdict](./remote_reports/ablation_final/judges), [6 source seals](./remote_reports/ablation_final/SOURCE_SEALS.json), [final verification](./FINAL_VERIFICATION.json).
- 3.674 raw file / 59.103.441 byte, đủ output/certificate/log/native command/metrics; sáu collection SHA được kiểm sau khi tải thật. Không sửa output sau deadline, không bỏ run xấu.
- 16 test qualification pass, statement coverage 87,84% cho wrapper/driver; analysis core ba test pass / 100%. Collector không nằm trong số coverage đó, được xác minh bằng lần chạy đầy đủ và đối chiếu file/score thực tế.
- Hai máy CPU Kaggle, cùng Python3.13.16/NumPy2.3.5/Shapely2.1.2/psutil7.2.2, mỗi run ba logical CPU, một timed child/VM. Source, seed, input, checker và native binary gốc giữ nguyên. [Lệnh và thay đổi](./COMMANDS.md), [ledger/cleanup](./JOBS.json).
