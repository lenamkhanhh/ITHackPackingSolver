# Kết luận: giữ research_search + local_feasible

**Không có ứng viên mới thắng bản hiện tại qua ba root seed. Warm-start đã
chạy thật nhưng làm tăng tổng vải thừa 1,6486%; chưa dùng làm mặc định.**

Đã hoàn tất 492 lượt full-budget: 60 development và 432 evaluation. Giữ nguyên
40 input lịch sử (4 development, 36 evaluation), checker v1.0.1, khe 1 mm,
epsilon 1e-6 mm, không mirror và hạn ngoài 120s. Mỗi phương án có ba logical
CPU; các phương án cùng input/seed chạy lần lượt trên cùng VM, đổi thứ tự.
Tám VM Kaggle CPU được dùng; không chạy benchmark trên laptop sau yêu cầu dừng.

## Kết quả chính: 36 input × 3 seed

Root seed: 42, 314159, 271828. Mỗi phương án có 108 output; đây vẫn là 36 input
riêng biệt, không phải 108 hình học mới.

| Phương án | Hợp lệ | Dùng vải TB | Vải thừa tăng so current | Thắng / hòa / thua | Wall TB |
|---|---:|---:|---:|---:|---:|
| current: research_search/local_feasible | 108/108 | **78,10%** | mốc | — | 110,04s |
| continuous_prior | 108/108 | 74,15% | +18,028% | 5 / 72 / 31 | 110,31s |
| ladder_cold | 108/108 | 78,03% | +0,316% | 0 / 107 / 1 | 109,93s |
| ladder_warm | 108/108 | 77,74% | +1,649% | 3 / 94 / 11 | 110,15s |

Tổng WA current: **212.878.733,724 mm²**; warm: **216.388.228,335 mm²**.
Toàn bộ 432 output hợp lệ, không timeout ngoài; wall lớn nhất **111,476s**.
Đây là tỷ lệ thay đổi diện tích vải thừa; không phải phần trăm thay đổi số bộ
hay điểm leaderboard chính thức.

## Kiểm tra độ ổn định của warm-start

| Root seed | Thắng / hòa / thua so current | Vải thừa tăng |
|---|---:|---:|
| 42 | 1 / 32 / 3 | +1,366% |
| 314159 | 1 / 31 / 4 | +2,492% |
| 271828 | 1 / 31 / 4 | +1,096% |

So với matched cold, warm đạt **3 / 95 / 10**, tăng WA **1,328%**. Vì cả hai dùng
cùng binary C++, API, tham số và lịch 24/48s, kết quả này trực tiếp kiểm tra
lợi ích của việc truyền layout ban đầu trong controller đã thử.

Ví dụ có giữ cả ca tốt lẫn xấu:

- set_000607: current 14 bộ, warm 13 bộ ở cả ba seed.
- set_000451: current 18 bộ, warm 17 bộ ở cả ba seed.
- set_000567: warm tăng 26→27 bộ ở seed42 và 314159; seed271828 hòa current.
- set_000162: warm thua ở seed314159 và thắng ở seed271828, cho thấy độ nhạy
  theo seed. Đây cũng là ca cold thua current ở seed314159.

Không ứng viên nào đạt cổng đã khai báo trước: mọi output hợp lệ, WA giảm và
số thắng lớn hơn số thua ở từng root seed, không quá ba ca thua mỗi seed.
RECOMMENDED_SOLVER.json giữ current. SELECTED.json chỉ chọn baseline liên tục
để đối chứng, không phải chọn solver mặc định cuối cùng.

## Đã thử gì

Hai baseline chạy native liên tục gần đủ thời gian: target theo prior mật độ
0,82 hoặc theo cận diện tích. Sau 4 development ×3 seed, continuous_prior tốt
hơn continuous_upper nên được khóa để đánh giá trên 36 input. Cả hai vẫn kém
current trên development; không gộp development vào kết quả chính.

Warm-start dùng một runner C++ mỏng gọi API local_search sẵn có của PackingSolver
với partial Solution: giữ layout tốt trong chính run đó, để engine chèn các
miếng còn thiếu. Cold gọi cùng runner với initial_solution=null. Các integration
test xác minh số initial_items và việc thêm miếng còn thiếu. Không đọc nghiệm
từ phương án hay run khác, không sửa engine hình học hoặc checker.

Warm hiện tại chưa cho lợi ích tổng thể. Một giả thuyết cần thử riêng là layout
ban đầu hạn chế việc thoát bố cục kém; kết quả này chưa tách được cơ chế đó.
Nếu nghiên cứu tiếp, có thể thử chiến lược trộn warm/cold trong cùng 120s, với
cấu hình chọn trên development rồi khóa trước evaluation mới. Chưa có số đo
chứng minh hướng đó thắng; không áp dụng nó vào đợt đã khóa này.

## Kiểm chứng và giới hạn

- 24 test adapter/controller/protocol/native và 4 test auditor đều pass trên
  Kaggle; checker/harness cũ 86/86 pass. Coverage đo cho warm/experiment: 86%.
- Checker SHA256 không đổi:
  `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`.
- Tái chấm độc lập mọi output; đủ lịch, input/source/output hash, budget và
  affinity. Thu đủ raw artifacts và xác minh inventory, size, SHA256 ở máy nhận.
- Bản Linux phát hành sẵn yêu cầu GLIBC2.43; Kaggle có2.39. Pilot khởi động lỗi
  được lưu tại infrastructure_preflight_1 và loại khỏi so sánh. Đợt chính dùng
  cùng bản build GCC13 từ upstream commit b8653b9db56aaf2193118f9ca7dedf0b52f0399c
  cho CLI và thư viện của runner. Current dùng nguyên source controller cũ.
- So sánh là giữa các lượt chạy Linux cùng đợt; không cộng phần trăm này vào
  mức cải thiện đo trên Windows trước đây. Tất cả 40 input từng được dùng ở đợt
  trước; chưa phải test chưa thấy, chưa đánh giá đủ1000 file hoặc máy BTC.

MAIN_RESULTS.md và artifacts/main_summary.json chứa bảng chi tiết; từng shard
có results, output, metrics, certificate, log, VERIFIED và artifact_manifest.
remote_reports/collection/ chứng minh toàn bộ dữ liệu đã tải về khớp checksum.
COMMANDS.md và KAGGLE_JOBS.json giữ lịch thực thi và nguồn gốc từng job.
