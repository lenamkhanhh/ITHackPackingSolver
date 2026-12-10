# PackingSolver: nghiên cứu native và đối chứng đủ 120s

**Bản khuyến nghị: `research_search`. Ứng viên `research_search` / `local_feasible` đạt cổng ổn định đã đặt trước.**

116 lượt full-budget được đưa vào bảng đối chứng trên đúng 40 input cũ (108 lượt theo lịch ban đầu và 8 lượt xác nhận có điều kiện), cộng 72 native probe ngắn phục vụ screening. 36 evaluation là kết quả chính, 4 development dùng chọn cấu hình, 8 ca được lặp thêm với seed khác. Mọi lượt full-budget chặn ngoài ở 120s, gồm startup/IO/search/kiểm tra nội bộ/ghi output; chấm độc lập chạy sau deadline.

## Kết quả chính: cùng 36 evaluation, root seed 42

| Phương án | Hợp lệ | WA tổng (mm²) | Dùng vải TB | Wall TB / max |
|---|---:|---:|---:|---:|
| reference | 36/36 | 72935578.000 | 77.49% | 99.96s / 104.48s |
| research_search | 36/36 | 70967446.327 | 78.10% | 110.61s / 112.34s |

research_search: tăng/hòa/giảm **4/32/0**, giảm tổng WA **2.70%** (âm nghĩa là kém hơn).

Đợt main được tạm dừng theo yêu cầu để sleep máy: giữ 48 lượt của 24 cặp đã đủ, chạy tiếp 32 lượt sau khi mở máy. Một lượt reference đã hoàn tất nhưng chưa đủ cặp được lưu nguyên trong checkpoint và chạy lại cùng counterpart; không có cặp so sánh nào ghép hai phía trước/sau sleep. Các lượt bị ngắt không được chấm như timeout hoặc dùng ngân sách còn dở; mỗi lượt chạy lại nhận đủ 120s. PAUSED.json và artifacts/resume_1/ ghi toàn bộ lịch sử; mã solver/checker/binary không đổi.

| Input | CPU group | Reference n | Candidate n | Delta n |
|---|---:|---:|---:|---:|
| set_000037 | 1 | 26 | 26 | +0 |
| set_000039 | 2 | 15 | 15 | +0 |
| set_000070 | 1 | 33 | 33 | +0 |
| set_000074 | 1 | 12 | 12 | +0 |
| set_000162 | 0 | 10 | 10 | +0 |
| set_000201 | 0 | 17 | 17 | +0 |
| set_000220 | 2 | 9 | 9 | +0 |
| set_000265 | 1 | 21 | 21 | +0 |
| set_000266 | 1 | 17 | 17 | +0 |
| set_000353 | 3 | 13 | 13 | +0 |
| set_000413 | 0 | 33 | 33 | +0 |
| set_000429 | 2 | 25 | 25 | +0 |
| set_000432 | 1 | 28 | 28 | +0 |
| set_000451 | 2 | 18 | 18 | +0 |
| set_000473 | 1 | 23 | 23 | +0 |
| set_000475 | 3 | 30 | 31 | +1 |
| set_000508 | 0 | 12 | 13 | +1 |
| set_000517 | 2 | 10 | 11 | +1 |
| set_000537 | 3 | 8 | 8 | +0 |
| set_000538 | 0 | 7 | 7 | +0 |
| set_000567 | 3 | 26 | 26 | +0 |
| set_000607 | 2 | 13 | 14 | +1 |
| set_000679 | 0 | 8 | 8 | +0 |
| set_000740 | 2 | 25 | 25 | +0 |
| set_000741 | 3 | 12 | 12 | +0 |
| set_000757 | 3 | 17 | 17 | +0 |
| set_000790 | 2 | 14 | 14 | +0 |
| set_000827 | 2 | 22 | 22 | +0 |
| set_000852 | 0 | 25 | 25 | +0 |
| set_000859 | 0 | 14 | 14 | +0 |
| set_000889 | 3 | 15 | 15 | +0 |
| set_000890 | 0 | 19 | 19 | +0 |
| set_000935 | 1 | 11 | 11 | +0 |
| set_000944 | 3 | 20 | 20 | +0 |
| set_000949 | 3 | 15 | 15 | +0 |
| set_000967 | 1 | 20 | 20 | +0 |

## Kiểm tra đổi seed trên 8 ca đã chọn trước

Root seed 314159 tạo chuỗi native không trùng root seed 42–49. Đây là đổi seed trên cùng hình học, không phải thêm tám input mới.

| Phương án | Hợp lệ | WA tổng (mm²) | Dùng vải TB | Wall TB / max |
|---|---:|---:|---:|---:|
| reference | 8/8 | 17085603.293 | 76.27% | 99.02s / 100.89s |
| research_search | 8/8 | 16312658.768 | 77.34% | 110.60s / 111.36s |

research_search: tăng/hòa/giảm **2/6/0**, giảm tổng WA **4.52%** (âm nghĩa là kém hơn).

| Input | Reference n seed314159 | Candidate n seed314159 | Delta seed42 | Delta seed314159 |
|---|---:|---:|---:|---:|
| set_000037 | 26 | 26 | +0 | +0 |
| set_000265 | 21 | 21 | +0 | +0 |
| set_000538 | 7 | 7 | +0 | +0 |
| set_000567 | 26 | 27 | +0 | +1 |
| set_000607 | 13 | 14 | +1 | +1 |
| set_000740 | 25 | 25 | +0 | +0 |
| set_000741 | 12 | 12 | +0 | +0 |
| set_000852 | 25 | 25 | +0 | +0 |

## Cổng đánh giá ổn định đã khai báo trước

- PASS: all_main_and_repeat_accepted
- PASS: evaluation_WA_lower
- PASS: evaluation_more_wins_than_losses
- PASS: evaluation_at_most_three_losses
- PASS: secondary_seed_WA_lower
- PASS: secondary_more_wins_than_losses

Cổng yêu cầu mọi output hợp lệ/dưới hạn; WA giảm và số ca tăng nhiều hơn giảm ở cả 36 evaluation lẫn 8 ca đổi seed; không quá 3 ca giảm trên 36 evaluation. Đây chỉ là bằng chứng trong mẫu đo, không chứng minh ổn định ở toàn bộ 1000 file hoặc máy chấm BTC.

## Xác nhận có điều kiện trên toàn bộ ca có chênh lệch

Root seed 271828, chạy cả ca tăng lẫn ca giảm; thứ tự phương án đảo lại so với từng ca gốc. Quy tắc bổ sung ghi khi main đã có 36/80 lượt, trước khi main hoàn tất. Đây là xác nhận có chọn mẫu sau quan sát, không gộp vào ước lượng cải thiện toàn tập hoặc thay cổng tám ca ban đầu.

| Phương án | Hợp lệ | WA tổng (mm²) | Dùng vải TB | Wall TB / max |
|---|---:|---:|---:|---:|
| reference | 4/4 | 9031247.566 | 74.91% | 101.11s / 104.07s |
| research_search | 4/4 | 7573363.443 | 78.96% | 110.73s / 110.87s |

research_search: tăng/hòa/giảm **3/1/0**, giảm tổng WA **16.14%** (âm nghĩa là kém hơn).

| Input | Delta n seed42 | Delta n seed271828 |
|---|---:|---:|
| set_000475 | +1 | +1 |
| set_000508 | +1 | +1 |
| set_000517 | +1 | +1 |
| set_000607 | +1 | +0 |

## Toàn bộ 40 input ở seed 42 (bao gồm development)

| Phương án | Hợp lệ | WA tổng (mm²) | Dùng vải TB | Wall TB / max |
|---|---:|---:|---:|---:|
| reference | 40/40 | 81722076.956 | 77.30% | 99.86s / 104.48s |
| research_search | 40/40 | 79132393.179 | 78.02% | 110.65s / 112.34s |

research_search: tăng/hòa/giảm **6/34/0**, giảm tổng WA **3.17%** (âm nghĩa là kém hơn).

## Development chọn giữa hai controller

| Phương án | Hợp lệ | WA tổng (mm²) | Dùng vải TB | Wall TB / max |
|---|---:|---:|---:|---:|
| reference | 4/4 | 8786498.956 | 75.59% | 99.45s / 101.50s |
| reference_tail | 4/4 | 8786498.956 | 75.59% | 110.60s / 110.83s |
| research_search | 4/4 | 8164946.852 | 77.32% | 110.20s / 111.39s |

reference_tail: tăng/hòa/giảm **0/4/0**, giảm tổng WA **0.00%** (âm nghĩa là kém hơn).

research_search: tăng/hòa/giảm **2/2/0**, giảm tổng WA **7.07%** (âm nghĩa là kém hơn).

## Đã áp dụng gì và tại sao

- Đối chiếu 18 file nguồn của release pinned, xác minh zip/exe trùng binary cũ; không thay engine.
- So chín cấu hình: auto open/feasibility, tree riêng, tree ratio thấp/0, local riêng, periodic riêng và maximal spaces. Xem RESEARCH.md và hai thư mục screen.
- Probe reference+1 chưa có target thành công trong 24s. Probe mức reference chọn local_feasible: 4/4 target, mean 10,24s; auto_feasible 4/4, mean 11,80s. Không coi đây là kết quả tối ưu 120s.
- research_search: prior mật độ 0,82 như reference, tối đa tám lượt; hai lượt đầu tối đa 24s, sau đó tối đa 48s; ưu tiên tìm đủ số bộ thay vì tiếp tục thu ngắn strip của một số bộ đã cố định.
- reference_tail: gọi đúng reference cũ để lấy incumbent mới trong run, sau đó tìm thêm best+1 bằng local_feasible trong thời gian còn lại. Tối đa hai lượt, seed gốc+4/+5. Không đọc sẵn output của run khác.
- Cả hai chừa 8s; thay đổi gồm objective/engine/lịch tìm kiếm nên chưa quy công riêng từng yếu tố. Không warm-start layout giữa các process; CLI không expose initial-solution.

## Kiểm chứng và giới hạn

Checker giữ nguyên SHA `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`, gate `d650f82b5d28bab60ce2db05acbf1858a8b4e93a92ca5d902b189ba4bb5dc356`. Binary `eb927e319e42c91bcbe7d92cd9c6934a28adad767c98e5622870ed52b7d827af` không đổi. Khe 1mm, epsilon 1e-6mm, biên/hình gốc/không mirror vẫn như trước.

21 test đạt: native adapter 100% statement coverage, controller 96,30%. Kiểm lại đủ lịch, hash input/source/output/results, điểm và deadline; tái chấm mọi output/probe bằng checker cũ.

Một native output maximal-spaces trong screening bị loại vì khe khoảng 0,9999976357mm. Giữ cả nghiệm lỗi, không nới epsilon. Controller mới chỉ nhận candidate qua checker và giữ incumbent khi candidate lỗi.

Tất cả dữ liệu đã được dùng ở đợt trước. Chọn cấu hình bằng bốn development, khóa trước khi xem đối chứng mới; kết quả là tuning/replication trên cùng benchmark, không phải test chưa thấy. Tham số và cohort/seed thứ hai được ghi trước; không đổi cấu hình giữa đợt.

Mỗi cặp cùng ba logical CPU; bốn nhóm P/E/SMT không trùng chạy đồng thời và chia sẻ RAM/thermal. Thứ tự hai phương án cân bằng trong từng group. Chưa đo peak RSS, chưa chạy hết 1000 input, chưa đối chiếu checker chính thức. Các seed lặp không phải nhiều hình học độc lập.

## Artifact

RESEARCH.md: nguồn và ma trận tối ưu. README.md: cách chạy bản được khuyến nghị và bản thử. COMMANDS.md: file/lệnh. dataset_plan.json/FOLLOWUP_PLAN.json: cùng input và quy tắc chọn. FROZEN.json/SELECTED_CANDIDATE.json: khóa trước đối chứng. artifacts/{development,main,stability,confirmation,screen,screen_known}: plan, results, output, judge, metrics, native certificates/logs. artifacts_manifest.json: hash artifact cuối đợt.
