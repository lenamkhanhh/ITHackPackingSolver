# Kiến trúc solver v2: xếp khối + ghép + nén, có lưới an toàn (giao cho Codex làm end-to-end)

Viết 12/12/2026. Đây là bản kế hoạch **thực thi**: làm theo đúng thứ tự, mỗi bước có cổng đo; không qua cổng thì không sang bước sau và không đổi bản mặc định. Hạn: buổi meet viết proposal 17–18/12, nộp 20/12 (vòng loại chấm proposal). Chung kết 26–27/12 phải viết code mới trong giờ thi; code có trước chỉ dùng được nếu **public trước 26/12 và khai báo**.

## 0. Mục tiêu và thước đo

- Điểm BTC = **tổng WA** (vải thừa) trên các bộ test; ca lỗi hoặc > 120 s tính WA = L×W. Mọi so sánh dùng **tổng WA** + số bộ + thắng/hòa/thua theo cặp + CI bootstrap theo ca. Không dùng "trung bình % vải" làm chỉ số chính.
- Mục tiêu: hơn mọi repo đối thủ đã biết trên data BTC, và **không có nhóm input nào mất trắng** (stress).
- Mốc hiện tại (đã đo, xem `_research/IT_Hackathon_2026_SPARROW_20261211/RESULTS.md`, `_research/IT_Hackathon_2026_HOLDOUT_20261212/RESULTS.md`):

| Bản | Data | Kết quả |
|---|---|---|
| `final_solver` (PackingSolver + góc 0/180) | 36 ca × 3 seed | 1.976 bộ, WA −6,20% so với `current` |
| `final_solver` | 100 ca holdout BTC | 1.839 bộ, 79,86% vải, hơn Vinh 9,46% WA |
| `mrr180` (canh góc theo mảnh) | 50 ca holdout | +12 bộ so với 0/180 |
| `final_solver` | stress của Vinh, 50 ca | 1.939 bộ (Vinh 2.383); nhóm xoay chéo **0 bộ** |
| `cap40` (lần thử 40/80 s) | 50 ca holdout | −1,60% WA |

- Đối thủ (số họ tự báo, khác máy; báo cáo: `D:/Code/Code/AIO/Code/ZaloAIC/_research/IT_Hackathon_2026_COMPETITORS_20261212/COMPETITOR_REPORT.md`):
  - `minhkoytech` v11: 20 ca `set_000000, 000050, …, 000950` → **397 bộ, 82,8%** (Sparrow + xếp khối + ghép DP + nén dải). Đây là mục tiêu phải vượt.
  - `dpvinh30092005`: 1.000 ca, 79,2%, ~58 s/ca (C++ NFP-BLF portfolio + GLS).
  - Vinh (team): 1.000 ca, 77,5%.

## 1. Kiến trúc tổng

```
input → [A] phân tích & định tuyến → [B] xếp khối (nhiều cỡ, nhiều engine, song song)
      → [C] ghép khối (DP) → [D] trượt biên → [E] nén cả tấm / thêm bộ
      → [F] lưới an toàn: final_solver hiện tại chạy song song, lấy nghiệm tốt hơn
      → [G] hậu xử lý an toàn khe → checker nội bộ → JSON
```
Mọi nghiệm trung gian phải qua checker nội bộ (`IT_Hackathon_2026_CHECKER_20261210/checker.py`, **không sửa**) mới được giữ làm incumbent. Luôn có nghiệm hợp lệ để trả (baseline xếp hộp bao).

### [G] trước tiên: an toàn khe (bước 0, làm đầu tiên)
- Rủi ro: repo `the-aris-club` chạy worker checker công bố trên website, bị báo `GAP_VIOLATION` sai ở 529/1.000 nghiệm (cạnh gần song song, |tích chéo| ≤ 1e-12, tài liệu: `the-aris-club_.../docs/KIEM-TRA-WEBSITE.md`). Bản 0/180 của mình giữ mọi bản sao cùng hướng nên cạnh song song tuyệt đối → rủi ro cao hơn. Khe nhỏ nhất đo được ở output của mình: 1,000186 mm (39 cặp < 1,01 mm trên `set_000037`).
- Việc:
  1. Nâng khe khi xếp: `core.GAP` truyền cho PackingSolver từ 1,0 → **1,01** (thử 1,005 / 1,01 / 1,02), Sparrow `SAFE_GAP` 1,001 → 1,01. Đo số bộ mất trên 36 ca × 1 seed.
  2. Hậu xử lý: xoay mỗi mảnh một góc rất nhỏ xác định (≤ 1e-6 rad quanh trọng tâm, dời tối thiểu để còn trong tấm) để phá cạnh song song tuyệt đối; chỉ nhận nếu checker nội bộ vẫn hợp lệ và khe nhỏ nhất ≥ 1 + 1e-4.
  3. Kiểm bằng checker website (`the-aris-club_.../tools/site_checker`): **cần người dùng cho phép** trước khi chạy JS bên thứ ba. Ghi tỉ lệ báo sai trước/sau.
- Cổng: 0 lỗi checker nội bộ; mất ≤ 0,3% WA so với khe 1,0; báo cáo tỉ lệ site checker.

### [A] Phân tích & định tuyến (rẻ, < 1 s)
- Đặc trưng: số loại, mảnh/bộ, cận (`bounds.py`, có khe), % hình tròn, % mảnh thẳng trục (lệch hộp bao nhỏ nhất < 1°), độ lồi, tỉ lệ mảnh lớn nhất, số mảnh trên tấm ở cận.
- Luật ban đầu (đã thấy trên 50 ca stress, phải kiểm lại trên ca mới): **có hình tròn hoặc ≤ 3 loại mảnh → thêm engine của Vinh vào portfolio** (code đã vendor: `_research/IT_Hackathon_2026_HOLDOUT_20261212/vinh_solver/`, Vinh đồng ý dùng trong team).
- Chọn tập góc theo mảnh: `hybrid` đã code trong `ps_rot.py` (mảnh thẳng trục giữ 0/180 input, mảnh nghiêng canh theo hộp bao); `mrr180`; tự do. Không chốt cứng; để [B] thử song song.

### [B] Xếp khối (bước tăng lớn nhất của đối thủ)
- Một khối = k bộ (k = 1..6, sao cho khối ~30–60 mảnh) trong dải cao W = 1500, tối thiểu chiều dài.
- Engine cho khối, chạy song song, giữ khối ngắn nhất cho mỗi k:
  - PackingSolver `open-dimension-x` (strip) với tập góc {0/180, hybrid, tự do}.
  - Sparrow đã patch (`bin/sparrow_target`, `patch_sparrow.py`): chế độ thu strip bình thường; đối thủ thấy **xoay tự do tốt nhất ở khối nhỏ**, phải thử cả tự do và 0/180.
- Ngân sách: ~60% tổng thời gian; nhiều k chạy song song theo số CPU; ghi lại chiều dài khối theo thời gian để lịch [B]/[E] tự chỉnh.
- Code dùng lại: `sparrow_tile.py`, `sparrow_slab.py` (đã có tile, replicate, doc conversion), `strip_bench.py` (đã có chạy PS và Sparrow ở chế độ strip).

### [C] Ghép khối (DP)
- Bài cái túi 1 chiều: chọn số lượng mỗi loại khối (mỗi khối dùng chiều dài thật + khe) sao cho tổng chiều dài ≤ 6000 và tổng số bộ lớn nhất; hòa thì phần dư dài nhất (để [E] nhét thêm). `sparrow_slab.compose` đã có bản đầu.
- Cho phép lật khối 180° khi ghép (giữ tính hợp lệ vì là phép xoay).

### [D] Trượt biên
- Hai khối kề nhau: tính khoảng cách mép thật theo các dải ngang 0,25 mm, đẩy khối sau sát vào khối trước tới khe an toàn; DP chọn thứ tự và hướng (0/180) các khối để tổng chiều dài nhỏ nhất. Đối thủ lấy lại 2–5 mm mỗi mối nối.

### [E] Nén cả tấm / thêm bộ
- Từ layout ghép: thêm 1 bộ (append bên phải hoặc chèn vào phần dư), rồi nén về 6000 bằng Sparrow add-a-kit (`sparrow_warm.py`, patch target-width; có bản native Rust `rust_knapsack/`). Thành công thì thử thêm bộ nữa.
- Tùy chọn (sau khi các bước trên đạt cổng): nén nhiều vùng song song như đối thủ (chia dải thành vùng, mỗi vùng chỉ dời mảnh của mình).

### [F] Lưới an toàn
- `final_solver.py` hiện tại (PackingSolver + 0/180, thêm lịch `cap40` nếu qua xác nhận) chạy song song trên 1 luồng/1 tiến trình; kết quả cuối = nghiệm hợp lệ nhiều bộ nhất (hòa: WA thấp hơn, rồi thời gian).
- Engine của Vinh tham gia khi luật [A] chọn.

### Điều phối thời gian và CPU
- Hạn cứng 120 s; tự đặt **≤ 105 s** (máy BTC có thể chậm hơn). Lịch: [A] 1 s, [B] ~60%, [C]+[D] ~2 s, [E] phần còn lại, [G] + ghi file ≤ 5 s.
- Số luồng đọc từ máy (`os.cpu_count()`), thiết kế chạy tốt với 2, 4, 8 luồng; tất định khi cố định seed và 1 luồng (để tái lập).

## 2. Data để đo (dùng chung với `IT_Hackathon_2026_DATASET_20261213/DATASET_PLAN.md`)

| Tập | Dùng làm gì |
|---|---|
| BTC dev: 36 ca × 3 seed cũ (`PS_WARM/remote_reports/PLAN.json`) | so cặp từng bước, quyết định nhanh |
| BTC holdout 100 ca (`HOLDOUT_20261212/PLAN.json`) | xác nhận trước khi đổi mặc định |
| 20 ca của `minhkoytech` (`set_000000, 000050, …, 000950`) | so trực tiếp với đối thủ mạnh nhất (số của họ: 397 bộ) |
| Stress của Vinh 50 ca (`HOLDOUT_20261212/practice_inputs/`) + bản xoay hướng mảnh | không được có nhóm mất trắng |
| BTC locked (theo DATASET_PLAN, chỉ chạy khi chốt) | số đưa vào proposal |

## 3. Quy trình đo (cổng cho mọi thay đổi)

- So **theo cặp** cùng ca, cùng seed, cùng loại máy, cùng checker, hard 120 s (`benchmark_fair.run_process`). Báo tổng WA, số bộ, W/T/L, CI bootstrap theo ca, số ca lỗi, thời gian lớn nhất.
- Đo nhiễu trước: chạy lại cùng cấu hình 2 lần, ghi chênh lệch; cải tiến phải vượt dải nhiễu.
- Báo theo nhóm (diện tích bộ, số loại, có tròn, % thẳng trục).
- Cổng đổi mặc định: thắng trên dev 36×3 **và** holdout 100 (CI WA < 0), không tệ hơn trên stress (không nhóm nào giảm > 5%), 0 lỗi, thời gian lớn nhất ≤ 110 s.
- Sau mỗi đợt bench: push báo cáo ngắn (cách đo + bảng + jsonl) vào `docs/khanh/` của repo team `VinhTg/xep-rap-song-song` (theo yêu cầu của chủ repo).

## 4. Nơi chạy bench (không lách giới hạn)

- **Chính: Kaggle CPU** qua bộ điều phối `IT_Hackathon_2026_SPARROW_20261211/orchestrate.py` + `queue_run.py` (xem `orch/README.md`): 6 máy (acc1–acc3 × 2 slot, **không dùng acc4**), máy sống ~40 phút, chunk ≤ 25 phút, tự kéo kết quả. Giữ máy tính không sleep khi chạy.
- **GitHub Actions** (workflow có sẵn trong repo private: `holdout_bench.yml`, `tune_bench.yml`, `robust_bench.yml`, `vinh_bench.yml`): phút private gần hết; tăng hạn mức bằng **GitHub Student Developer Pack** (3.000 phút) hoặc nhờ thành viên khác chạy workflow trên repo/tài khoản của họ.
- **Repo public: không làm trước 21/12.** Không tạo repo public chứa code mã hóa/ngụy trang để lấy phút miễn phí: đó là lách điều khoản tính phí của GitHub (có thể bị khóa Actions/tài khoản), và code public thì tìm được qua code search dù đặt tên gì. Sau khi vòng loại chấm xong (22–25/12) mới public repo thật (đúng Điều 9 thể lệ: code có trước phải public trước 26/12 và khai báo); khi đó Actions public miễn phí.
- Không chạy solver nặng trên laptop.

## 5. Thứ tự công việc và cổng

| # | Việc | Cổng | Hạn |
|---|---|---|---|
| 0 | An toàn khe [G] | mất ≤ 0,3% WA, 0 lỗi | 13/12 |
| 1 | Chạy `final_solver` (khe mới) trên 20 ca `minhkoytech` | có khoảng cách thật với 397 bộ | 13/12 |
| 2 | [B] xếp khối, đo riêng: chiều dài khối k bộ theo engine × tập góc, trên 36 ca | biết engine/góc nào cho khối ngắn nhất | 14/12 |
| 3 | [C]+[D] ghép + trượt biên → layout cả tấm | vượt `final_solver` trên dev 36×3 | 15/12 |
| 4 | [E] nén/thêm bộ + [F] lưới an toàn + [A] định tuyến Vinh | vượt bước 3; stress không mất nhóm nào | 16/12 |
| 5 | Xác nhận holdout 100 + 20 ca `minhkoytech` + stress | cổng đổi mặc định (mục 3) | 16/12 |
| 6 | Chốt bản, chạy BTC locked, viết số cho proposal | có bảng số cuối | 17/12 |

Mỗi bước: code + test nhỏ (pytest, không cần binary nếu có thể mock) + bench + báo cáo ngắn trong thư mục này (`STEP_<n>.md`) + push báo cáo sang repo Vinh.

## 6. Cấu trúc file

```
_research/IT_Hackathon_2026_ARCH_20261213/
  ARCHITECTURE_PLAN.md   (file này)
  solver_v2.py           điểm vào: --input --output [--budget 105] [--seed] [--threads]
  analyze.py             [A]
  blocks.py              [B]
  compose.py             [C]+[D]
  compress.py            [E]
  safety.py              [G]
  portfolio.py           [F] (dùng lại SPARROW/portfolio.py nếu hợp)
  tests/                 pytest
  STEP_*.md, results/*.jsonl
```
Dùng lại, không sửa: checker, `PS_DEEP/native.py`, `FIT_FIX/pipeline.py`, `SPARROW/ps_rot.py`, `sparrow_warm.py`, `sparrow_tile.py`, `sparrow_slab.py`, `final_solver.py`, binary trong `PS_WARM/bin` và `SPARROW/bin`.

## 7. Điều cấm / lưu ý

- Không chép code của repo không có LICENSE (`minhkoytech`, …): chỉ học ý tưởng từ README, tự viết.
- Không sửa checker; không hạ chuẩn khe.
- Không đổi mặc định khi chưa qua cổng mục 3.
- Không push lên repo nào ngoài repo private của mình và `docs/khanh/` repo Vinh; không public gì trước 21/12.
- Ghi rõ mọi số là đo trên máy nào, bao nhiêu CPU, bao nhiêu ca, bao nhiêu seed.

## 8. Rủi ro

| Rủi ro | Giảm thiểu |
|---|---|
| Checker chính thức báo sai khe | [G] + hỏi BTC (bản nháp câu hỏi của `the-aris-club`, `docs/CAU-HOI-BTC.md`) |
| Test ẩn có mảnh xoay/hình tròn | tập góc theo mảnh + định tuyến engine Vinh + stress |
| Máy BTC chậm hơn | tự đặt 105 s, đo thời gian lớn nhất |
| Xếp khối không thắng trên BTC | giữ `final_solver` làm lưới an toàn; báo trung thực trong proposal |
| Kaggle worker chết | chunk ngắn, kéo kết quả mỗi ≤ 4 phút, tự chia lại job |
