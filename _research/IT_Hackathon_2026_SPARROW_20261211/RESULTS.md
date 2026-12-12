# Kết quả 11–12/12/2026: giới hạn góc xoay, Sparrow và 14 hướng engine

**Chốt: `final_solver.py` = controller `current` (PackingSolver research_search/local_feasible) với góc xoay giới hạn {0°, 180°}.**
Trên 36 input đánh giá × 3 seed, hard120, checker giữ nguyên: tổng số bộ **1.938 → 1.976**, vải thừa **−6,20%**, thắng/hòa/thua **36/72/0**, 108/108 output hợp lệ.

## 1. Thiết lập

- Kaggle CPU, 3 CPU logic ghim cho mỗi lượt (4 cho biến thể `_w4`/portfolio), mỗi máy chỉ chạy một lượt có tính giờ tại một thời điểm. Hard 120 s ngoài tiến trình; quá giờ, lỗi, thiếu output hoặc output sai đều tính n = 0.
- Checker `IT_Hackathon_2026_CHECKER_20261210` v1.0.1 không đổi, gate qualification được kiểm trước mỗi đợt.
- Input: 36 ca evaluation + 4 ca development như `PS_WARM/remote_reports/PLAN.json`; seed 42, 314159, 271828.
- Các bản so sánh cùng input/seed nhưng **không bắt buộc chạy trên cùng VM**: bộ điều phối phân việc theo máy rảnh. Các VM đều là Kaggle CPU cùng loại.
- `current` được chạy lại trong đợt này: 51 lượt từ các shard đầu, 57 lượt qua bộ điều phối. Không dùng lại số của đợt 10/12.

## 2. Kết quả chính (108 cặp, 36 ca × 3 seed)

| Bản | Tổng số bộ | Vải thừa so với `current` (CI 95% bootstrap theo ca) | Thắng/hòa/thua | Dùng vải TB | Hợp lệ | Lâu nhất |
|---|---:|---|---|---:|---:|---:|
| `current` | 1.938 | mốc | — | 77,97% | 108/108 | 110,6 s |
| `current` góc 0/90/180/270 | 1.964 | −3,98% [−5,98; −2,22] | 27/80/1 | 78,85% | 108/108 | 110,8 s |
| **`current` góc 0/180** | **1.976** | **−6,20% [−9,22; −3,53]** | **36/72/0** | **79,34%** | **108/108** | **110,7 s** |

So trực tiếp 0/180 với 0/90/180/270: −2,31% [−4,36; −0,55], 14/92/2.

## 3. Bench mật độ (độ đặc ở số bộ cố định)

Số bộ nguyên làm phần lớn các cặp hòa, nên đo thêm một chỉ số liên tục. Với mỗi input, cố định N = số bộ của `current` (seed 42) + 1, cho engine tối thiểu chiều dài strip trong ~100 s; chiều dài càng ngắn thì càng đặc. Một lượt mỗi engine × ca (`strip_bench.py`, `strip_analyze.py`).

| Engine | Mật độ TB | Chênh so với PackingSolver xoay tự do (CI 95%) | Kỳ vọng thêm bộ/input | Thắng |
|---|---:|---|---:|---|
| PackingSolver xoay tự do | 0,805 | mốc | — | — |
| PackingSolver 45° (8 góc) | 0,780 | −2,21 điểm [−2,59; −1,82] | −0,48 | 1/32 |
| PackingSolver 90° (4 góc) | 0,812 | +0,80 [+0,42; +1,15] | +0,21 | 27/34 |
| **PackingSolver 0/180 (2 góc)** | **0,815** | **+1,15 [+0,77; +1,50]** | **+0,30** | **29/33** |
| Sparrow xoay tự do | 0,796 | −1,14 [−1,51; −0,79] | −0,23 | 3/26 |
| Sparrow 90° | 0,815 | +1,03 [+0,70; +1,35] | +0,27 | 28/32 |

PackingSolver ở bench này chạy profile mặc định open-dimension-x, không phải profile local search mà `current` dùng. Bench chỉ để so mật độ, không phải điểm cuối.

**Đọc ra:** với ~500 mảnh và 120 s, càng ít góc thì nghiệm càng đặc. Các bộ giống hệt nhau giữ cùng hướng nên khóa vào nhau đều đặn. Train chỉ có khoảng 40% mảnh thẳng trục (lệch < 1°), nên lợi thế này **không** đến từ việc mảnh thẳng trục.

## 4. 14 hướng engine khác (dev, 4 ca, seed 42)

So với `current` (36 + 22 + 17 + 5 = 80 bộ):

| Hướng | Tổng | Ghi chú |
|---|---:|---|
| Sparrow add-a-kit (patch Rust: nhảy thẳng tới L, dừng khi vừa) góc 90°, 180°, hoặc 90° + 4 core | 80 | hòa |
| Portfolio PackingSolver ∥ Sparrow (2 + 2 core) | 44/44 trên 3 ca | hòa |
| Sparrow xoay tự do; v3 ép chặt / nhét vào khe; lát ô; ghép cặp mảnh; hybrid PS→Sparrow; làn mảnh dải; góc 45°; Rust knapsack native; lattice cặp bộ | 78–79 | thua 1–2 bộ, chủ yếu ở `set_000046` |
| Kick + lịch góc; khối dọc | 78 | thua 2 |
| Phát hiện kẹt + khởi động lại | 55 | lỗi quá giờ ở `set_000181` → n = 0 |

Sparrow 90° trên bench main seed 42: 645 → 624 bộ, vì **một lượt crash trước khi ghi output (n = 0)**. Chưa dùng làm engine chính.

## 5. Phân tích bổ trợ

- **Chỗ hao vải** (`analysis/WASTE_ANALYSIS.md`): vùng trống của `current` chiếm 21,9%, rải đều mỏng khắp tấm. Không có đuôi thừa ở cuối tấm, khoảng trống lớn nhất 190 × 123 mm. Diện tích trống đủ cho trung bình 5 bộ nhưng không nhét được bộ nào: nút cổ chai là độ khít hình học, không phải diện tích. Thêm 1 bộ cần tăng mật độ khoảng 4,5%.
- **Cận trên** (`bounds.py`): cận có khe 0,5 mm giảm 1 bộ ở 361/1.000 input. `current` đạt khoảng 81,5% cận chặt, cách trung bình 4,2 bộ.
- **SOTA ngách** (`analysis/SOTA_NICHE.md`): chưa tìm thấy paper nào tối ưu trực tiếp "số bộ hoàn chỉnh trên một tấm". Đội hạng 4 Santa 2025 cũng giới hạn góc.

## 6. Giới hạn và rủi ro

- **Hướng mảnh trong test ẩn.** 0/180 giữ nguyên hướng mảnh như trong input. Nếu test ẩn xoay mảnh ngẫu nhiên, lợi thế có thể giảm hoặc đảo chiều. Nên hỏi BTC; `--rot-step 90` hoặc `0` là phương án dự phòng.
- **Mảnh không vừa.** Nếu có mảnh không vừa tấm ở 0/180, `final_solver` tự lùi về 90° rồi xoay tự do. Trên train, mảnh cao nhất theo hướng gốc chỉ bằng 0,35·W.
- **Overfit.** 40 input đã dùng qua nhiều đợt, đây chưa phải holdout độc lập. Nên kiểm thêm trên input train chưa dùng.
- **Máy chấm.** Thời gian lâu nhất 110,7 s trên Kaggle CPU; máy BTC chậm hơn khoảng 8% là có thể chạm trần 120 s.

## 7. Tái lập

- Solver: `python final_solver.py --input in.json --output out.json [--rot-step 180|90|0]`. Bản bench tương ứng là `current_r180.py` / `current_r90.py`.
- Bench: `orchestrate.py` + `queue_run.py` (xem `orch/README.md`). Toàn bộ dòng kết quả ở `orch/rows.jsonl`, output/metrics ở `orch/collected/`, 51 lượt `current` đầu ở `collected/*/col/res.tgz`.
- Phân tích: `python main_compare.py <thư mục giải nén res.tgz>` và `python strip_analyze.py`.
- Sparrow patch: `patch_sparrow.py`, `rust_knapsack/`; binary Linux trong `bin/` (build trên Kaggle, rustc 1.100.1, commit `6186a79`).
