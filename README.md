# ITHackPackingSolver

**Vòng 5 (14/12): sửa checkpoint sớm giữ control nội bộ49/49 ca; ca từng mất81 bộ đã giữ82. VAL49 mới:1243/1249 (−6), CI95%[−22,+4], chưa qua cổng; đã dừng,5C vẫn OFF.** [Báo cáo và chẩn đoán các ca thua](./docs/khanh/CODEX_E2E_ROUND5_REPORT.md). Hợp lệ+margin49/49, wall max106,00s; checker/mặc định giữ nguyên, locked chưa mở. VAL mới chạy đúng1 lần trên6 acc.

**Vòng4 (14/12): giữ mặc định cũ.** [Báo cáo stack/leave-one-out, A/A và smoke](./docs/khanh/CODEX_E2E_ROUND4_REPORT.md). DEV40 không vượt nhiễu; VAL 1.246→1.242 bộ, BTC hòa, không duyệt lớn. Vòng3 chỉ chạy DEV. Checker/120s giữ nguyên; locked chưa mở.

**Vòng2 (14/12) đã duyệt: giữ mặc định cũ.** [Báo cáo R1–R3 và duyệt lớn](./docs/khanh/CODEX_E2E_ROUND2_REPORT.md). Checker và120s giữ nguyên;300locked chưa mở.

**Vòng1 (13/12): giữ mặc định cũ.** [Báo cáo Vòng1](./docs/khanh/CODEX_E2E_REPORT.md) · [Từng bước](./_research/IT_Hackathon_2026_NEXT_20261213/STEP7.md) · [Code/tái lập](./_research/IT_Hackathon_2026_NEXT_20261213/REPRODUCE.md).

Mặc định hiện có là [FINAL_20261213/solve.py](./_research/IT_Hackathon_2026_FINAL_20261213/solve.py): PackingSolver, góc hybrid, khe dựng 1,02 mm và micro-jitter; mốc lịch sử 18.606 bộ/1.000 BTC. Bản nghiên cứu Sparrow xếp khối → DP ghép bộ → nén thêm n+1 đã được đóng gói và bench, nhưng chưa qua cổng thay mặc định.

Vòng1: holdout100 1850→1860 bộ nhưng CI còn chứa0; tham chiếu33 mình683,minh:3702 cùng máy; BTC790 14627→14737 bộ. Checker và120s giữ nguyên, chạy trên6acc Actions được phép.300locked chưa mở;không có số1.000/40mới.Các mục12/12bên dưới là lịch sử.

**Bộ giải xếp rập tự động để giảm vải thừa trong 120 giây.** Solver chính dùng tối ưu hình học trên PackingSolver, điều khiển tìm kiếm và checker độc lập. ML chọn cấu hình đã có thử nghiệm offline riêng, chưa dùng làm mặc định.

Đã có pipeline **JSON đầu vào → tìm bố trí → kiểm tra → JSON đầu ra**. Repo phục vụ team nghiên cứu và viết proposal, chưa phải gói nộp chính thức.

## Lịch sử 12/12: `final_solver.py`

Vẫn là controller `research_search / local_feasible` trên PackingSolver, chỉ **giới hạn góc xoay về {0°, 180°}**. Trên 36 input đánh giá × 3 seed (Kaggle, hard120, checker giữ nguyên):

| Bản | Tổng số bộ | Vải thừa (CI 95% theo ca) | Thắng/hòa/thua | Hợp lệ |
|---|---:|---|---|---:|
| `current` (xoay tự do) | 1.938 | mốc | — | 108/108 |
| góc 0/90/180/270 | 1.964 | −3,98% [−5,98; −2,22] | 27/80/1 | 108/108 |
| **góc 0/180** | **1.976** | **−6,20% [−9,22; −3,53]** | **36/72/0** | **108/108** |

Bench mật độ ở số bộ cố định cho cùng kết luận: càng ít góc thì xếp càng đặc (8 góc −2,21 điểm, 4 góc +0,80, 2 góc +1,15). Đã thử thêm 14 hướng engine: Sparrow (patch Rust, add-a-kit, knapsack native), lát ô, khối dọc, ghép cặp, làn mảnh dải, lattice, portfolio, hybrid, kick. Chưa hướng nào thắng `current` trên số bộ. Rủi ro chính là hướng mảnh trong test ẩn. [Kết quả, giới hạn, tái lập](./_research/IT_Hackathon_2026_SPARROW_20261211/RESULTS.md) · [Thiết kế engine + lớp model](./_research/IT_Hackathon_2026_SPARROW_20261211/ENGINE_DESIGN.md).

```bash
python _research/IT_Hackathon_2026_SPARROW_20261211/final_solver.py --input in.json --output out.json
```

Phần dưới đây là lịch sử các đợt trước, giữ nguyên để đối chiếu.

## 1. Đề và dữ liệu

[Drive BTC](https://drive.google.com/drive/u/0/folders/1qbiFZDVQR2JTLp1Ldg--HhynToMFABuj) · [Đề thuật toán](https://drive.google.com/file/d/1njmnKPSuhtUYkZwaulVTtCOkXdtalkSG/view) · [Thể lệ](https://drive.google.com/file/d/1jIezSsPTNhp5ivj2uzhcDu2BRN-9w39J/view) · [Mẫu đăng ký](https://drive.google.com/file/d/1MsSBKgikpohKFWonOSFVT1WQr196bjm5/view) · [Data](https://github.com/miqua2308/ITHackathon).

Xếp nhiều **bộ sản phẩm hoàn chỉnh** nhất trên vải **6000 × 1500 mm**. Mỗi bộ có số lượng từng loại mảnh cố định; được quay/tịnh tiến, cấm lật/biến dạng. Mảnh phải nằm trong vải, cách nhau ít nhất **1 mm**, được chạm mép vải.

Với diện tích một bộ `A`, đặt được `n` bộ thì **`WA = 9.000.000 − n × A` mm²** là vải thừa, càng thấp càng tốt. Đầu ra JSON chứa `placements`.

**Đã đối chiếu Drive ngày 10/12 với bản lưu 05/12:** đề sửa ngày 08/12, thể lệ sửa ngày 07/12. Đề mới mô tả trừ các bộ vi phạm rồi đếm phần còn lại, nhưng cách xử lý va chạm giữa bộ/lỗi toàn test chưa rõ. Checker giữ nguyên làm gate nội bộ nghiêm ngặt: mọi bố trí phải hợp lệ, quá hạn vẫn thất bại. Hạn vòng loại **23:59 ngày 20/12/2026**, chọn tối đa **10 đội**; sản phẩm chung kết phải kế thừa và phát triển sản phẩm vòng loại. [Bản mới và thay đổi chi tiết](./_research/IT_Hackathon_2026_PS_GEOM_20261210/drive_update/CHANGES.md).

Đã audit **1.000 input train**, không có nhãn nghiệm tối ưu; 6–16 loại và 9–40 mảnh/bộ. Train chưa có hình tròn dù đề cho phép. [Phân tích đề/data](./_research/IT_Hackathon_2026_20261205/BAO_CAO_RESEARCH.md).

## 2. Thuật toán chính

Đổi bài toán “tối đa bao nhiêu bộ?” thành nhiều lần thử **“có xếp vừa N bộ không?”**:

1. **Khởi tạo:** xếp hộp bao để có nghiệm nền hợp lệ; tính cận trên `floor(diện tích vải / A)`. Cận diện tích không phải nghiệm tối ưu đã biết.
2. **Chọn N:** bắt đầu gần mật độ vải 82%, giới hạn bởi cận trên và cao hơn nghiệm đang giữ. 82% là tham số heuristic, không phải mức sử dụng được bảo đảm.
3. **Tìm bố trí:** chuyển N bộ sang PackingSolver, giữ khe 1 mm/cấm mirror. Engine dùng objective `feasibility` và local search `direct trigonometry` để tìm vị trí/góc quay vừa vải.
4. **Thử tiếp:** đạt N hợp lệ thì tăng mục tiêu; chưa đạt thì hạ mục tiêu nhưng vẫn cao hơn nghiệm tốt nhất. Đổi seed giữa các lượt; chỉ giữ ứng viên hợp lệ có nhiều bộ hơn.
5. **Giới hạn thời gian:** tối đa tám lượt, cap 24s cho hai lượt đầu và 48s cho các lượt sau, cắt theo ngân sách còn lại. Dự phòng khoảng 8s; harness chặn **120s tổng**, rồi xuất nghiệm tốt nhất đã kiểm tra.

[solver.py](./_research/IT_Hackathon_2026_PS_DEEP_20261210/solver.py) · [Adapter native](./_research/IT_Hackathon_2026_PS_DEEP_20261210/native.py).

## 3. Phần dùng lại và phần project phát triển

**Dùng lại:** engine [PackingSolver](https://github.com/fontanf/packingsolver/tree/b8653b9db56aaf2193118f9ca7dedf0b52f0399c) của Florian Fontan và contributors, commit `b8653b9…`; không nhận local search upstream là thuật toán mới của team.

**Đã phát triển:** adapter hình học/định dạng đề, sửa khe/biên, chọn số bộ và chia thời gian tìm kiếm, giữ nghiệm hợp lệ, checker/corpus đúng–sai, harness hard120 và benchmark tái lập. Warm-start có runner C++ gọi API upstream. Hiện là solver CLI, chưa có web.

Checker nội bộ độc lập, **không phải checker BTC** hay có chứng nhận bên ngoài. [Đặc tả](./_research/IT_Hackathon_2026_CHECKER_20261210/SPEC.md) · [Review corpus](./_research/IT_Hackathon_2026_CHECKER_20261210/CORPUS_REVIEW.md) · [Attribution](./THIRD_PARTY.md).

## 4. Các hướng đã thử

Mỗi hàng phải đọc theo data/budget của đợt đó; không gộp thành một bảng xếp hạng chung.

| Hướng | Kết luận |
|---|---|
| Hộp bao, PackingSolver, Sparrow, portfolio | Chọn PackingSolver làm chính; ghép engine chưa cho thấy luôn tốt hơn. [E2E](./_research/IT_Hackathon_2026_E2E_20261210/E2E_RESULTS.md) |
| Sửa khe/biên vừa khít | Bốn ca tối ưu nhỏ × bốn pipeline: 8/16 → 16/16 lượt đạt tối ưu, budget 40s. [Fit-fix](./_research/IT_Hackathon_2026_FIT_FIX_20261210/RESULTS.md) |
| Adaptive / frontier | Adaptive tăng WA 1,12% trên 36 evaluation; frontier tăng 0,90% trên 12 evaluation B, so reference từng đợt. [PS120](./_research/IT_Hackathon_2026_PS120_20261210/RESULTS.md) |
| Chọn objective/profile và controller | Screening 72 probe ngắn rồi bench full120; chọn **research_search/local_feasible**. [Research](./_research/IT_Hackathon_2026_PS_DEEP_20261210/RESEARCH.md) |
| Native chạy liên tục | Thử target theo mật độ 82% hoặc cận diện tích; chọn cách 82% trên development, nhưng evaluation vẫn kém current. [Kết quả](./_research/IT_Hackathon_2026_PS_WARM_20261210/RESULTS.md) |
| Cold / warm-start | Cùng runner/build/lịch thời gian; warm truyền bố trí từng phần của chính run để tìm tiếp. Chưa tốt hơn tổng thể. [Mã](./_research/IT_Hackathon_2026_PS_WARM_20261210/warm.py) |
| Phá–sửa theo hình học / ngẫu nhiên | Pilot mới 52/52 hợp lệ ở 20/60/120s, tám input mới. 120s: hình học hòa current cả tám cặp; ngẫu nhiên tăng WA 1,417%. **Giữ current.** [Kết quả](./_research/IT_Hackathon_2026_PS_GEOM_20261210/RESULTS.md) |

## 5. Kết quả chính và giới hạn

**Stress riêng ngày 11/12:** 12 ca tổng hợp × 2 seed × 2 cách, 48/48 hợp lệ ở hard120. Geometry thắng 2/hòa 22/thua 0; chỉ ca mảnh dài mỏng tăng **63→68 bộ**. Tổng WA stress giảm **1,428%**. Corpus v2 sửa giới hạn sáu chữ số, loại 12 lượt v1 và chạy bù; checker không đổi. Chưa cô lập tác động của chọn vùng phá so với warm-start, chưa thay current mặc định. [Data/QA](./_research/IT_Hackathon_2026_STRESS_20261211/README.md) · [Kết quả và hướng thử tiếp](./_research/IT_Hackathon_2026_STRESS_20261211/RESULTS.md).

**Windows:** bản được chọn giảm WA **2,70%** trên 36 evaluation / seed 42: 4 thắng, 32 hòa, 0 thua so **controller đối chứng đã cấu hình**. Dùng vải TB **77,49% → 78,10%**; thời gian TB khoảng **100 → 111s**, vẫn dưới hard120. Không suy thành thắng mọi cấu hình PackingSolver gốc. [Báo cáo](./_research/IT_Hackathon_2026_PS_DEEP_20261210/RESULTS.md).

**Kaggle/Linux mới:** **492/492 lượt hợp lệ**, gồm 60 development và 432 evaluation. Evaluation: 36 input × 3 seed (`42`, `314159`, `271828`) × 4 cách; ba logical CPU/run, cùng hard120 và checker không đổi.

| Cách, mỗi cách 108 lượt evaluation | Dùng vải TB | WA so với current |
|---|---:|---:|
| **current · được chọn** | **78,10%** | mốc |
| continuous_prior · chạy liên tục | 74,15% | tăng 18,028% |
| ladder_cold · khởi tạo mới | 78,03% | tăng 0,316% |
| ladder_warm · tái dùng bố trí | 77,74% | tăng 1,649% |

Không ứng viên mới thắng ổn định qua ba seed: **giữ current**. [Chi tiết/raw evidence](./_research/IT_Hackathon_2026_PS_WARM_20261210/RESULTS.md) · [Xác minh](./_research/IT_Hackathon_2026_PS_WARM_20261210/FINAL_VERIFICATION.json).

**Giới hạn:** 40 input lịch sử đã dùng để tuning/replication, chưa là holdout độc lập hay đủ 1.000 input. Ba seed không tạo thêm hình học mới. Không gộp phần trăm Windows/Linux; chưa chứng minh trên test ẩn/máy BTC hay tối ưu toàn cục.

## 6. Định hướng proposal

**Ablation mới đã hoàn tất:** 108/108 lượt hợp lệ trên Kaggle, bốn input stress, hard120 và checker không đổi. Với 12 seed mảnh mỏng: current/cold 63 bộ; warm TB 66,58; random 66,50; hình học 67,25. Phần lớn lợi ích đến từ tái dùng bố trí. Hình học hơn warm +0,67 bộ nhưng CI bootstrap 95% [0;1,33] còn chứa 0; ba đối chứng đều hòa. Hai chính sách phá khớp số mảnh, chưa khớp loại mảnh/diện tích, nên cần random khớp loại trước khi quy riêng hiệu ứng không gian. **Giữ current mặc định.** [Toàn bộ seed, phân rã và bằng chứng](./_research/IT_Hackathon_2026_ABLATION_20261211/RESULTS.md).

**Đề xuất:** bộ giải xếp rập có kiểm chứng hình học và giới hạn thời gian, dựa trên PackingSolver và cải tiến lớp điều khiển tìm kiếm. Đầu ra dự kiến: solver JSON/CLI, checker và bộ benchmark tái lập; kết quả hiện có là bằng chứng ban đầu.

Hướng tiếp theo, **chưa có số đo chứng minh cải thiện**:

1. Khóa tập input chưa dùng, phân tầng theo hình học/diện tích; chọn cấu hình trên development trước khi mở evaluation.
2. Thử riêng chính sách chọn N, mật độ, restart và chia thời gian; giữ checker/data/seed/hard120 để tách tác động.
3. Thử xen kẽ cold/warm hoặc phá một phần bố trí; chỉ nhận bản mới khi giảm WA ổn định qua nhiều seed.

Đã bổ sung [research các hướng hình học/ML/RL](./_research/IT_Hackathon_2026_PS_NEXT_20261210/RESEARCH.md)
và [kế hoạch 10 ngày](./_research/IT_Hackathon_2026_PS_NEXT_20261210/PLAN.md).
Sàng lọc 20s → 60s → 120s, chỉ finalist bench đầy đủ; trần solver dự kiến giảm
từ 108,8 xuống 63,13 VM-giờ (~42%), chưa phải tốc độ engine đo được tăng 42%.

**Screening ML đầu tiên đã chạy trên Kaggle:** replay 432 output cũ / 36 input,
group ba seed theo input. Oracle biết trước cách tốt nhất chỉ có dư địa giảm
WA 1,157%; ExtraTrees cross-validation làm WA tăng TB 0,247%, bản chọn thận
trọng hòa current. Đây chưa phải benchmark solver mới/holdout mới. Ưu tiên tạo
operator hình học tốt hơn trước khi mở rộng model.
[Kết quả và cách tái lập](./_research/IT_Hackathon_2026_PS_NEXT_20261210/README.md).

**Pilot hình học đã hoàn tất trên Kaggle:** xóa bớt mảnh quanh vùng chèn ứng viên,
rồi warm-start native. Chưa giảm WA ở nhóm xác nhận 120s. Hướng tiếp theo là
truyền cả vị trí chèn vào native hoặc giới hạn chuyển động ngoài vùng phá;
chưa có số đo cho hai hướng đó. [Thiết kế và giới hạn](./_research/IT_Hackathon_2026_PS_GEOM_20261210/NEXT.md).

## 7. Chạy thử / đọc sâu

[Cài và chạy Windows/Kaggle](./docs/REPRODUCIBILITY.md) · [Bản đồ source/data/artifact](./docs/REPOSITORY.md) · [SOTA và tài nguyên](./_research/IT_Hackathon_2026_SOTA_20261206/SOTA_RESEARCH.md) · [Phạm vi xuất bản](./PUBLISHING.md).

Code và raw output/certificate/log/hash đều giữ trong repo. Benchmark dài chạy trên worker phù hợp; không cần chạy lại trên laptop để team review.
