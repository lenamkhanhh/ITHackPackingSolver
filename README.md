# IT Hackathon 2026 · Irregular packing

Tối ưu xếp rập trên vải bằng **PackingSolver**, kèm checker độc lập, dữ liệu, nghiên cứu và toàn bộ bằng chứng benchmark. Repo private phục vụ nghiên cứu và tái lập kết quả; chưa phải gói nộp chính thức cho BTC.

**Bản tốt nhất hiện tại: `research_search` / `local_feasible`.** Đợt mới hoàn thành **492/492 lượt hợp lệ**, hard budget **120 giây/input**, giữ nguyên checker. Warm-start chưa thắng ổn định nên chưa được chọn làm mặc định.

## Đề bài và nguồn gốc

| Tài liệu | Link |
|---|---|
| Toàn bộ tài liệu BTC | [Thư mục Google Drive](https://drive.google.com/drive/u/0/folders/1qbiFZDVQR2JTLp1Ldg--HhynToMFABuj) |
| Đề thuật toán | [02 · Đề thi chính thức](https://drive.google.com/file/d/1njmnKPSuhtUYkZwaulVTtCOkXdtalkSG/view) |
| Thể lệ | [03 · Thể lệ cuộc thi](https://drive.google.com/file/d/1jIezSsPTNhp5ivj2uzhcDu2BRN-9w39J/view) |
| Hồ sơ đăng ký | [01 · Mẫu đăng ký](https://drive.google.com/file/d/1MsSBKgikpohKFWonOSFVT1WQr196bjm5/view) |
| Dữ liệu công khai | [miqua2308/ITHackathon](https://github.com/miqua2308/ITHackathon) |
| Engine gốc | [fontanf/packingsolver](https://github.com/fontanf/packingsolver/tree/b8653b9db56aaf2193118f9ca7dedf0b52f0399c) |

Commit upstream: `b8653b9db56aaf2193118f9ca7dedf0b52f0399c`. Link BTC được lưu từ đợt đọc đề; quyền truy cập Drive do chủ tài liệu quản lý. [Bản nghiên cứu đề và dữ liệu](./_research/IT_Hackathon_2026_20261205/BAO_CAO_RESEARCH.md).

## Bài toán

Một tấm vải **6000 × 1500 mm** và một bộ sản phẩm gồm nhiều loại mảnh với số lượng cố định. Cần đặt nhiều **bộ hoàn chỉnh** nhất: quay góc bất kỳ, tịnh tiến, không lật, không biến dạng; các mảnh cách nhau ít nhất **1 mm**, nằm trọn trên vải và được chạm mép vải.

Với diện tích một bộ `A` và số bộ hoàn chỉnh `n`, vải thừa `WA = 9,000,000 − n × A` (mm²), càng thấp càng tốt. Nghiệm thiếu mảnh, sai hình học hoặc quá hạn bị chấm thất bại. Không dùng tổng số bộ giữa các input để thay thế tổng WA.

Input JSON có `L`, `W`, `pieces`; mỗi loại mảnh có `id`, `quantity` và hình học. Output chứa placements theo [đặc tả checker](./_research/IT_Hackathon_2026_CHECKER_20261210/SPEC.md). Các cách hiện tại là tối ưu hình học, **không huấn luyện ML/DL/RL**.

Data đã lưu có **1.000 JSON train duy nhất**, không có nhãn bố trí tối ưu. Mỗi bộ có 6–16 loại, 9–40 mảnh, đa giác 4–96 đỉnh. Không có hình tròn trong train đã audit dù đề cho phép; xem [báo cáo data](./_research/IT_Hackathon_2026_20261205/BAO_CAO_RESEARCH.md).

## Thuật toán được chọn

1. Đọc hình học gốc, tính diện tích, dựng nghiệm nền hợp lệ.
2. Chuyển sang instance PackingSolver với khe 1 mm, cấm mirror.
3. Dùng objective `feasibility`, local search với direct trigonometry. Mục tiêu đầu dựa trên mật độ 0,82; điều chỉnh theo kết quả từng lần thử.
4. Tối đa tám lần thử; hai lần đầu tối đa 24s/lần, các lần sau tối đa 48s/lần, trong ngân sách còn lại. Giữ nghiệm tốt nhất đã qua checker, dành khoảng tám giây kiểm tra/ghi output.
5. Harness ngoài giới hạn **120s tổng** gồm startup, chuyển đổi, search, kiểm tra nội bộ, ghi output. Chấm độc lập sau run; không cứu nghiệm quá hạn.

Source: [solver.py](./_research/IT_Hackathon_2026_PS_DEEP_20261210/solver.py), [native.py](./_research/IT_Hackathon_2026_PS_DEEP_20261210/native.py). Thử nghiệm mới: [warm.py](./_research/IT_Hackathon_2026_PS_WARM_20261210/warm.py), [C++ runner](./_research/IT_Hackathon_2026_PS_WARM_20261210/warm_runner.cpp).

## Benchmark mới · Kaggle CPU / Linux

**60 development + 432 evaluation = 492 lượt**, cùng 40 input lịch sử, seed `42`, `314159`, `271828`. Evaluation: 36 input × 3 seed × 4 cách; ba logical CPU/run, hard120. Tất cả hợp lệ; evaluation lâu nhất **111,48s**.

| Cách | Tổng WA, 108 lượt (mm²) ↓ | Dùng vải TB ↑ | WA so với current | Thắng / hòa / thua current |
|---|---:|---:|---:|---:|
| **current · khuyến nghị** | **212.878.733,724** | **78,10%** | — | — |
| continuous_prior | 251.256.445,140 | 74,15% | tăng 18,028% | 5 / 72 / 31 |
| ladder_cold | 213.552.413,534 | 78,03% | tăng 0,316% | 0 / 107 / 1 |
| ladder_warm | 216.388.228,335 | 77,74% | tăng 1,649% | 3 / 94 / 11 |

`continuous_prior` được chọn từ hai continuous baseline trên development trước evaluation. Warm/cold dùng cùng runner/build; warm truyền nghiệm từng phần tốt nhất của chính run đó. **Không cách mới nào vượt tiêu chí thắng ổn định qua cả ba seed.**

[Kết luận chi tiết](./_research/IT_Hackathon_2026_PS_WARM_20261210/RESULTS.md) · [Bảng main](./_research/IT_Hackathon_2026_PS_WARM_20261210/MAIN_RESULTS.md) · [JSON tổng hợp](./_research/IT_Hackathon_2026_PS_WARM_20261210/artifacts/main_summary.json) · [Xác minh](./_research/IT_Hackathon_2026_PS_WARM_20261210/FINAL_VERIFICATION.json).

## Cải thiện ở đợt Windows trước

So với controller đối chứng dùng PackingSolver native cùng đợt, bản khuyến nghị giảm tổng WA **2,698%** trên 36 input / seed 42 (4 thắng, 32 hòa, 0 thua); dùng vải tăng 77,49% → 78,10%. Tám input lặp seed 314159 giảm WA 4,524% (2/6/0). [Báo cáo đầy đủ 116 lượt full120](./_research/IT_Hackathon_2026_PS_DEEP_20261210/RESULTS.md).

Đây là cải thiện controller so với **đối chứng đã cấu hình**, không chứng minh thắng mọi cấu hình PackingSolver gốc. Không cộng mức cải thiện Windows và Linux vì khác binary/môi trường. 40 input đã dùng để tuning/replication; ba seed không tạo thêm input hình học mới. Chưa chứng minh trên 1.000 input, test ẩn hoặc máy BTC; không tuyên bố SOTA/tối ưu toàn cục.

## Chạy trên Windows

Yêu cầu Windows x64, Python **3.14**, Git và PowerShell. Native binary đã benchmark có sẵn, kèm provenance/SHA.

```powershell
git clone https://github.com/lenamkhanhh/it-hackathon-2026-packingsolver.git
cd it-hackathon-2026-packingsolver
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$psPackingPython = '.\_research\IT_Hackathon_2026_E2E_20261210\.venv\Scripts\python.exe'
& $psPackingPython scripts\run_solver.py `
  --input _research\IT_Hackathon_2026_PS_DEEP_20261210\inputs\set_000181.json `
  --run-dir runs\example --seed 42 --cpus 0,1,2
```

Chọn ba CPU khả dụng; mỗi `--run-dir` phải mới. `--method reference` chạy đối chứng Windows. Output, metrics, execution, log, judge nằm trong thư mục run. Lệnh chạy một input, không tự gửi bài lên BTC. Không chạy benchmark dài trên laptop đang hạn chế CPU.

## Kaggle / Linux

Các run mới dùng CLI **biên dịch lại từ upstream đã pin**, cùng thư viện với warm runner. Release Linux chính thức yêu cầu GLIBC 2.43, không chạy trên Kaggle GLIBC 2.39; pilot lỗi được lưu riêng và loại khỏi 492 run.

Repo giữ [hai binary Linux đã đo](./_research/IT_Hackathon_2026_PS_WARM_20261210/bin/), [build provenance](./_research/IT_Hackathon_2026_PS_WARM_20261210/remote_reports/BUILD_PROVENANCE.json), source build và plan đã khóa. [Hướng dẫn tái lập](./docs/REPRODUCIBILITY.md) giải thích môi trường, deadline và chạy lại protocol. Không ghi đè archive đã hoàn tất.

## Checker và bằng chứng

Checker độc lập của project, **không phải checker chính thức BTC**, không có chứng nhận kiểm duyệt bên ngoài. Corpus có ca đúng/sai, biên vừa khít và [hồ sơ review tự động](./_research/IT_Hackathon_2026_CHECKER_20261210/CORPUS_REVIEW.md). SHA256 checker giữ nguyên:

```text
532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b
```

Raw output, native certificates/instances/commands, log, điểm và deadline của cả 12 shard mới nằm nguyên bytes trong [development](./_research/IT_Hackathon_2026_PS_WARM_20261210/artifacts/development/) và [main](./_research/IT_Hackathon_2026_PS_WARM_20261210/artifacts/main/). Mỗi shard có inventory SHA256 và VERIFIED; tổng **10.878 file / 3.730.230.293 byte**. Đợt cũ, kết quả âm và pilot lỗi được giữ để đối chiếu.

## Điều hướng

- [Bản đồ source, data, research và kết quả](./docs/REPOSITORY.md)
- [Kiểm chứng, tái lập và giới hạn](./docs/REPRODUCIBILITY.md)
- [Research tối ưu PackingSolver](./_research/IT_Hackathon_2026_PS_DEEP_20261210/RESEARCH.md)
- [SOTA và tài nguyên tham khảo](./_research/IT_Hackathon_2026_SOTA_20261206/SOTA_RESEARCH.md)
- [Phạm vi xuất bản và dọn repo](./PUBLISHING.md)
- [Attribution / giấy phép](./THIRD_PARTY.md)

Cache, venv, checkout upstream lồng Git và bundle chuyển máy trùng lặp không thuộc gói. Không thay solver/checker, seed hoặc data đã khóa để dọn repo. Tên thư mục giai đoạn được giữ để không phá import/provenance; README root và docs là điểm đọc chính.
