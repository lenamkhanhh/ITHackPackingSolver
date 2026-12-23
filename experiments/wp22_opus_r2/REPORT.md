# WP22 Vòng 2 · Commit 2–5 — Phản biện log GHA thật, Go/No-Go Big-Jump, variant `wp22_remfix` + `wp22_bigfirst` + `wp22_cavity` (Claude Opus, máy cá nhân)

Nhánh: `research/wp22-opus-r2-bigjump`, nối sau Commit 1 `e0cd4b89` (Mini Garment v2). Đề: [docs/CLAUDE_OPUS_ROUND2_BRIEF.md](../../docs/CLAUDE_OPUS_ROUND2_BRIEF.md). Phạm vi đã đổi giữa chừng theo chủ dự án: không chạy 9 ca sát mép tuần tự; mỗi hướng chỉ 2–3 ca × 20–30 s để chứng minh cơ chế; không làm lại `tight_y` cho p2, SLP Phase 4 dài hơn, Universal End-Cap ExplPin (đội GHA đã có).

**Kết luận ngắn** (Commit 3 chấm lại theo luật chủ lúc 01:30: local chỉ xác nhận không crash, checker hợp lệ, cơ chế chạy; số độ dài local cỡ mẫu nhỏ không còn là căn cứ NO-GO; GHA đo số thật)

| Hướng | Bằng chứng | Quyết định |
|---|---|:---:|
| (a) `set_000153` thua 5/6 | Log GHA: không phải cổng định tuyến (Flat hòa 1/3, Wall hòa 1/4). Chỗ sửa đúng: cổng phần dư Wall Phase 2 (`trial_wallpaper.py:1046`) đóng vì `best_for(1)` luôn là `quick1` | **GO opt-in `wp22_remfix`** cho GHA đo; lợi chỉ là giả thuyết |
| (a′) `after: null` sau Track W | P1 local: 3/12 → 0/12 (xác nhận cơ chế) | Trùng `tight_y` của đội GHA; không làm |
| (a″) `flat_guard` bị nhiễm bởi chính Wall | Log `set_000650` s271828 | Ghi nhận; không làm |
| (b) Cavity / Window LNS | P2 local n = 5 trên dải chưa siết: không so được với dải GHA. `win` trùng End-Cap ExplPin. Cavity Ruin-and-Recreate: ca synthetic đóng được khoảng rỗng giữa dải, smoke 60 s 3/3 hợp lệ | **GO opt-in `wp22_cavity`** (Commit 5, mục 4.1) cho GHA đo, 24 cặp; DEFER nếu `cavity_repaired` ≈ 0 |
| (c-3a) Two-Stage Big-First | P3: cơ chế chạy, hợp lệ 4/4 trên Group C v2; mini-smoke 60 s 2/2 hợp lệ, cả 2 giai đoạn chạy | **GO opt-in `wp22_bigfirst`** (Commit 4) cho GHA đo, 36 cặp |
| (c-3b) Mode B khóa 0° | P4 + log GHA | **DEFER** cho wave `mg18-v2`; công cụ trích `analysis/modeb_extract.py` (Commit 4) |

Chưa phân tích: `set_000138` s42 và `set_000203` s42 (2/7 ca thua). Chủ thu hẹp phạm vi lúc 01:30 nên để ngoài. Số sẵn có: `138` p2 `k = 1`, dư 11,10 mm (sau SLP 6009,48); `203` p1 `k = 2`, dư 7,77 mm (sau SLP 6005,84). Cả hai có Track W chạy, nên không cùng lỗi phần dư với `153`.

Code: Commit 2 không đổi hành vi solver. Commit 3 thêm `wp22_remfix` (opt-in, chỉ thêm 1 cờ profile) và `--cases` / `--variants` cho `build_wp21_configs.py --suite confirm5`. Commit 4 thêm `wp22_bigfirst` (opt-in, Phase 1A CPU 2, mục 5 · 3a), `wallpaper_lib.big_first_split` / `big_first_eligible` / `two_stage_big_first` (hàm mới), `--cases` cho `--suite mini_garment`, và `analysis/modeb_extract.py`. Commit 5 thêm `wp22_cavity` (opt-in, giữa Phase 3 và SLP, mục 4.1), cherry-pick module `experiments/wp22_opus_r2/cavity/` (commit gốc `e7290dae` → `36e7e8b0` trên nhánh này), và sửa `build_wp21_configs.py`: mọi lần chạy có `--cases` **hoặc** `--variants` đều ghi `plan_/config_<run-tag>.json`. Mặc định của `wp21_cleanfix`, `wp21_flat_only` và mọi variant cũ giữ nguyên (mục 2.2, mục 4.1, mục 5, mục 7).

**Số dòng:** mọi `trial_wallpaper.py:NNN` trong mục 1–3 là số dòng ở `3b52f209` (Commit 2). Ở Commit 5: cổng Phase 1A `:781`, móc Big-First `:875`, guard Phase 2 `:1075`, cổng Phase 2 (`p2_sec + 36.0`) `:1078`, cổng phần dư `:1157`, `rk` `:1198`, nhánh Flat `rem_missing` `:1274`, `squeeze_deadline` `:502`, Phase 3.5 Cavity `:1810`, bản trải Wall vào `best_strip_all` `:697`.

**Seed đã chạy ở local:** 577215 và 662607 đã chạy local (P6 của Commit 3, mini-smoke của Commit 4) để kiểm cơ chế. Không có tham số nào chỉnh theo chúng. Hai wave đã commit (`wp22r2-remfix-153`, `wp22r2-bigfirst-mgC`) giữ nguyên vì đội GHA có thể đang chạy. Seed local khác: 42, 7, 11, 141421, 161803, 271828, 8675309 (smoke Cavity). Ngoài ra còn `zl_fixes.py` + `test_zl_fixes.py` (bản sao squeeze chỉ dùng cho P1, không vào solver) và `mini_smoke_r2.py`.

---

## 0. Tuân thủ 5 Luật Đỏ và cách đo

- Không sửa `checker/checker.py`, `solver/safety.py`, `jagua-rs`, `solver/solve.py`, `experiments/hybrid_v1/`, `bench/splits/manifest.jsonl`. SHA-256 `checker/checker.py` = `532d81a2…0f2b`. Kiểm tay trước và sau, và trong P6 (`checker_sha_equal: true`). Mini-smoke 60 s lúc đầu không ghi `checker_sha.json` vào commit.
- Chỉ đọc `bench/data/dev/set_*.json` và `bench/data/mini_garment/*_v2.json`. Không mở `val`/`locked`/`test_locked`, không `lt_*`/Vinh/NestBench. Không chạy 300 s.
- spyrrow vá: build lại từ `experiments/bigjump_v3/patch_spyrrow_bigjump.py` trong `bench/work/bj_build/` của worktree này (37 s, `--release --features simd`). Bản chung (`D:\.Code\ITHackPackingSolver\bench\work\build\`, `bench\work\runtime\patched`) là bản vá HYBRID V1. Nó từ chối `periodic` (`ValueError: Unknown override 'periodic'`), nên với bản chung máy này **không chạy được đường Wall** (p1/p2). Probe P1–P5 chạy được Wall chỉ nhờ bản tự build (gitignored); máy khác phải tự build như mục 8.
- **Smoke ≤ 60 s không vào được Phase 2:** cần còn ≥ `p2_sec + 36` = 60 s (`trial_wallpaper.py:967`) sau Phase 1A/1B, tức budget ≳ 95 s. Mọi cơ chế ở Phase 2 chỉ thấy được trên GHA 300 s.
- Probe P1 và P2 được chạy trước khi phạm vi đổi; P1 giữ lại làm bằng chứng. P2 dừng sau 5 lượt; không chạy thêm trên 9 ca.

## 1. Phát hiện A — 9 ca sát mép và 16 ca dư ≤ 20 mm

Script đọc log: `analysis/log_audit.py`, `analysis/log_audit2.py` (bảng đầy đủ: `analysis/out/audit_runs.json`).

### 1.1 `set_000650` và `set_000836` (seed 271828): giả thuyết "flat_guard 6020 đẩy nhầm về flat_champion"

| Ca | Gap Wall − Flat ở 1B | Cổng `gate_pp` 0,65 pp | `flat_next_len` lúc Phase 2 (nguồn) | Cổng guard `> L + 20` | Phase 2 chọn | Track W p2 Phase 3 |
|---|---:|:---:|---|:---:|---|---|
| `set_000650` | +3,48 pp | mở | **6019,29** (`p2_unr_p1b`, tức bản trải của chính p2) | **đóng** | `flat_champion` | Có, t = 227,5 s: trải 6019,29 → ExplPin 6004,47 → Track B 6001,96 → Rescue +0 → SLP 6001,73 |
| `set_000836` | +0,50 pp | **đóng** | 6070,98 (`all_p1b`) | mở | `flat_champion` | Không chạy; Track B + Rescue từ chuỗi Flat 6043,08 → 6001,51 → SLP 6000,34 |

- `flat_guard` là **tương đối**: `flat_next_len > length + flat_guard_mm` (`trial_wallpaper.py:964`). Ở L = 6000 nó là 6020; ở L = 12000 (Mini Garment v2) nó là 12020.
- Giả thuyết đúng một nửa. Với `650` cổng guard đóng, nhưng vì `best_strip_all[n+1]` chứa cả bản trải Wall (`trial_wallpaper.py:613`), nên "flat_next" lúc đó thật ra là p2. Wall càng tốt thì càng bị chặn. Với `836`, cổng `gate_pp` mới là thứ đóng (p2 chỉ hơn +0,50 pp), không phải guard.
- Trên 20 lượt có đủ log (7 thua + 4 đối chứng + 9 sát mép), cổng guard chỉ đóng ở 1 lượt (`650`). Cả 2 ca vẫn được Track W hoặc Track B kéo về +1,5..+2 mm. Phase 2 sai đường không phải lý do chúng kẹt.

### 1.2 Vì sao Track B / Rescue / SLP không qua 6000,0 ở 9 ca

| Ca (suite) | Sau Track W | Track B + 3 Rescue | Thời gian chết | SLP: trước → sau (giây) |
|---|---|---|---|---|
| `765` s271828 (UNSEEN) | 6001,47 | Track B không đổi, **3 Rescue null** (2 s) | 235,6 → 288,6 s: reroll | 6001,47 → **6000,22** (4,05, chạm trần 4 s) |
| `836` s271828 (DEV30) | — | 6043 → 6001,51 | 0 | 6001,51 → **6000,34** (4,0) |
| `650` s271828 (DEV30) | 6004,47 | 6001,96 | 0 | 6001,96 → 6001,73 (4,1) |
| `384` s271828 (DEV30) | 6013,49 | 6001,97 | 0 | 6001,97 → **6000,40** (2,3, tự dừng) |
| `662` s42 (UNSEEN) | 6008,0 | 6002,43 | 0 | 6002,43 → **6000,59** (4,0) |
| `405` s271828 (UNSEEN) | 6009,66 | 6003,43 | 0 | 6003,43 → 6001,33 (4,0) |
| `384` s314159 (DEV30) | 6003,88 | Track B không đổi, **3 Rescue null** | 227,4 → 287,5 s | 6003,88 → 6003,11 (2,3) |
| `836` s141421 (DEV30) | 6005,08 | Track B không đổi, **3 Rescue null** | 227,5 → 287,3 s | 6005,08 → 6004,58 (4,0) |
| `850` s141421 (DEV30) | 6005,50 | Track B không đổi, **3 Rescue null** | 229,7 → 287,8 s | 6005,50 → 6005,04 (3,7) |

- **4/9 ca:** ngay sau Track W p2, Track B trả `after = before` (không đổi) và 3 Deep-Rescue trả `after: null`, mất ~2 s. ~60 s sau đó không có event nào. Suy từ code (không có event): chúng rơi vào Step 3.4 reroll (`trial_wallpaper.py:1645`).
- P1 tìm ra nguyên nhân: hộp squeeze cả dải cao `W − HEIGHT_TRIM` = 1499,98 mm (`tile_v2.py:875`), nhưng dải p2/ExplPin chạm tới y = 1499,99 (`wallpaper_lib.py:248, :327` dùng hộp `max(W − HEIGHT_TRIM, top_y)`). sparrow đòi khe ≥ sep tới biên hộp, nên khi đỉnh vượt quá `SQUEEZE_RELIEF + relief` thì mọi mức relief đều bị từ chối. Đây đúng là lỗi đội GHA đã vá bằng `tight_y` (30 → 0 lỗi `deep_rescue`). Số P1 chỉ là xác nhận độc lập:

| P1 (`probes/p1_null_squeeze.py`, 6 family × 2 seed = 12 tile p2+ExplPin, mỗi squeeze 10 s) | Hộp cũ `W − 0,02` | Hộp theo đỉnh thật |
|---|---:|---:|
| Lượt squeeze trả null (cả fwd lẫn rev) | **3/12** (đỉnh vượt +0,0083..+0,0125 mm; 9–10 lần relief đều hỏng) | **0/12** |
| Số lần relief bị từ chối khi đỉnh vượt +0,0054..+0,0065 mm | 6–8 (khe phải nới về 1,0026 mm) | 1–2 |
| Độ dài khi cả hai chạy được (9/12) | — | hộp mới dài hơn −0,3..+10,0 mm (không tốt hơn; chỉ khác ở chỗ chạy được) |

- **SLP Phase 4 không phải chỗ hỏng.** Sau SLP, 4 ca chỉ còn dư +0,22 / +0,34 / +0,40 / +0,59 mm (`best_next_len` trong `done` ghi số *trước* SLP). SLP đã dừng ở sàn khe `target_gap = 1,0006` / `min_accept_gap = 1,0003`. Cho thêm thời gian không giúp, khớp với kết quả 0/180 của đội GHA khi kéo SLP lên 10 s.
- **Thời gian trống:** `done` ở 283,5–294,3 s; trước `work_deadline` = 294,5 s còn 0,2–11,0 s (sát mép: 1,8–8,9 s). Rescue chỉ chạy khi còn `rem_b >= 11.0` (`trial_wallpaper.py:1599`; `r_sec` tối thiểu 8 s ở `:1603`). Khoảng này nhỏ hơn mức đó và SLP đã tự dừng, nên không dùng được. Chỗ phí thật là 60 s reroll ở 4 ca null, đã được `tight_y` lấy lại.
- **90 lượt 6000–6100 mm** (270 cặp BTC60): 55 `wallpaper_champion_p2`, 18 `…_p1`, 17 `flat_champion`. Có 16 lượt ≤ 20 mm, gồm 10 lượt p2, 4 Flat, 2 p1, thuộc 13 family. Chỉ 3/16 lượt là thua V1 (`203`, `138`, `153`); 13 lượt còn lại hòa `n`.

## 2. Phát hiện B — `set_000153` thua 5/6 seed (DEV30)

### 2.1 Sáu lượt cùng family (log `btc60_7losses_events.json`)

| Seed (suite) | Gap Wall−Flat 1B | Phase 2 | Track W (trải → ExplPin) | Chuỗi tốt nhất N = 29 | Track A (disc) | Kết quả |
|---|---:|---|---|---:|---|:---:|
| 141421 (DEV30) | +0,55 | flat | — | 6015,92 | 6105 → 6069 | 28 |
| 161803 (DEV30) | −0,32 | flat | — | 6053,94 | 6137 → 6093 | 28 |
| 314159 (DEV30) | +0,49 | flat | — | **5996,40** (Track A) | 6067 → 5996 | **29** |
| 173205 (DEV30) | +1,34 | p2 | 6078 → 6028 | 6027,83 | 6134 → 6053 | 28 |
| 271828 (DEV30) | +1,50 | p1 | 6106 → 6067 | 6053,78 | 6183 → 6103 | 28 |
| 42 (DEV30) | +0,88 | p2 | 6266 → 6084 | 6045,80 | 6141 → 6069 | 28 |
| 42 (nhãn "UNSEEN_BTC30" trong file) | +2,12 | p1 | 6052 → **5986** | 5986,09 | — | **29** |

- **Không phải lỗi router.** Nhánh Flat hòa 1/3 lượt, nhánh Wall hòa 1/4 lượt. Không luật định tuyến nào biến được 5 lượt thua thành hòa. Cùng family, cùng seed 42, hai wave GHA cho 28 và 29: đây là ca nằm ngay mép. Ghi chú: file đánh nhãn lượt hòa seed 42 là `UNSEEN_BTC30_3seed`, nhưng `set_000153` thuộc DEV30. Đội GHA nên kiểm lại nhãn này.
- **Mật độ cần:** V1 đạt 29 bộ ở u = 0,857 (`c2_blocks`, 3 CPU cả 280 s). Kho Flat của `wp21_cleanfix` sau Phase 2 có tile tốt nhất 0,852–0,857 (`fused_sq_8`, `p2_2cpu_sq_k4`), Wall 0,844–0,858. Cả hai chạm đúng mức cần nên thua hay hòa phụ thuộc may rủi ở Phase 3.
- **CPU dành cho Flat theo pha** (CPU·giây, 3 worker):

| Pha | `wp21_cleanfix`, nhánh Flat | `wp21_cleanfix`, nhánh Wall | `wp21_flat_only` | V1 |
|---|---:|---:|---:|---:|
| 1A (65 s, `trial_wallpaper.py:697-808`) | 65 (chỉ `k = guess = 4`) | 65 (chỉ `k = 4`) | 195 (`k = 4, 5, 3`) | 3 CPU tile cả buổi |
| 1B (27 s, `:851`) | 27 | 27 | 81 | |
| 2 (80 s, `:1029-1334`) | 240 (2 CPU `k1 = 4` + 1 CPU fused 8 / dư `k = 5`) | 80 (1 CPU, `rk = rem_per if need_per_rem else k1` `:1087`, tức lại `k = 4`) | 240 | |
| Tổng trước Phase 3 | 332 | **172** | 516 | ~840 |

- **P5** (`probes/p5_flat_k.py`, `set_000153`, 25 s mỗi tile, 1 worker/tile, DP `chain.dp_global` như trial): có tile `k = 4, 5, 3` thay vì chỉ `k = 4` (+ tile 1 bộ quick1) làm chuỗi N = 29 ngắn hơn **61,3 mm** (s141421: 6279,5 → 6218,2) và **119,4 mm** (s161803: 6265,3 → 6145,9). Chuỗi N = 28: −51,0 và −116,4 mm. n = 2 seed, đây là tín hiệu cơ chế, không phải số thống kê.
- **Phản biện giả thuyết "1 vs 3 CPU":** đúng về hướng, nhưng thứ thiếu là **cỡ `k`**, không chỉ số CPU. N = 29 lẻ, 29 = 7 × 4 + 1. Với chỉ `k = 4`, phần dư phải dùng tile 1 bộ quick1 (ρ ≈ 0,79). Nhánh Wall còn tệ hơn: Flat chỉ có 172 CPU·s và Phase 2 dựng lại `k = 4` thay vì phần dư. p1 `k = 3` cho 29 = 9 × 3 + 2; p2 `k = 2` cho 29 = 14 × 2 + 1. Cả hai đều cần phần dư Flat. Lợi thế Wall +0,9..+1,5 pp (~55–90 mm) bị phần dư và nắp ăn hết: trải ra 6078–6266, ExplPin 6028–6084.
- Ngay cả thuần Flat cũng chỉ hòa V1 2/3 seed (G4 Vòng 1), nên đa cỡ `k` không chắc đủ.

**(a) Go/No-Go (chấm lại ở Commit 3):** Zero-Loss Router NO-GO, vì nguyên nhân `153` không nằm ở cổng định tuyến. Đề xuất "đa cỡ `k` cho phần dư Flat… như `:1158`" của Commit 2 **chỉ sai chỗ** (review-c2 N1). `pick_rem_candidates(t1)` tính theo `k` của tile Flat tốt nhất (4) nên cho cỡ 5. Nó phục vụ chuỗi Flat, không phục vụ phần dư 1 bộ mà `unroll_wall(..., rem_t)` dùng. P5 chỉ đo chuỗi Flat, nên không chứng minh gì cho nhánh Wall.

### 2.2 Chỗ sửa đúng: `wp22_remfix` (opt-in, GO cho GHA đo)

- **Cơ chế (log GHA):** 3 lượt Wall thua có `k_win = 2`, `best_n = 28`, nên `rem_per = 29 % 2 = 1` (`trial_wallpaper.py:1045`). `lib_all` luôn có tile `quick1` (1 bộ, 3 s, ρ ≈ 0,79, dài ~221–224 mm). Vì vậy `need_per_rem = rem_per > 0 and best_for(rem_per) is None` (`:1046`) luôn sai. CPU Flat của Phase 2 dựng lại `k1 = 4` (`:1087`), còn phần dư của Wall mãi là `quick1`.
- **Sửa:** điều kiện tách thành hàm thuần `need_rem_tile(rem_per, best_rem_tile, rebuild_quick)` trong `trial_wallpaper.py`. Khi cờ profile `rem_rebuild_quick` tắt (mọi variant cũ), nó y hệt điều kiện cũ. Khi bật (`wp22_remfix`), cổng mở thêm khi tile tốt nhất cho `rem_per` có `tag` bắt đầu bằng `quick`. `rk = rem_per if need_per_rem else k1` ở `:1087` giữ nguyên. Không đổi `p2_sec`, guard `:964`, nhánh Flat `:1157-1160`, hằng 36.0 ở `:967`.
- **Lợi:** chỉ là giả thuyết. Một tile 1 bộ build 16 s có thể ngắn hơn `quick1` cỡ ~0–15 mm, cùng cỡ độ hụt 16–100 mm của `153`. GHA đo.
- **Kiểm cơ chế ở local:**
  - Unit test `experiments/wallpaper_router/test_wp22_remfix.py`, 4 test: profile `wp22_remfix` = `wp21_cleanfix` + 1 cờ, không variant nào khác có cờ. Cổng cũ giữ nguyên trên lưới `rem_per ∈ {0, 1, 3}` × tile `{None, quick1, tile thường}`. Với `remfix`: chỉ `quick1` → mở; tile thường → đóng; `rem_per = 0` → đóng. Có test cả `--cases` và tên tệp.
  - Smoke gọi thẳng `probes/p6_remfix_smoke.py` (`set_000153`, 1 tiến trình, quick1 3 s + tile 16 s = `b_f` của `_p2_1cpu_flat_sup` khi `p2_sec = 24`). Làm như trial: `quick1` → `TileLibrary` → `best_for(1)`, rồi `need_rem_tile`, rồi `tv2.build_tile_spyrrow(rk)`, rồi `checker/checker.py` + `margin_audit(1.0001)`. Không gọi `_p2_1cpu_flat_sup` vì nó là closure trong `solve_wallpaper_router`. Gọi thẳng 2 hàm nó dùng là cách duy nhất không đổi code solver.

| P6 seed | `best_for(1)` | Cổng `wp21_cleanfix` | Cổng `wp22_remfix` | `rk` | Tile 1 bộ (mm) | checker | `margin_ok` (gap) | `best_for(1)` sau |
|---|---|:---:|:---:|---:|---:|:---:|:---:|---|
| 577215 | `quick1` (224,01) | đóng | **mở** | 1 | 221,43 | hợp lệ, n = 1 | ✓ (1,050) | `p2f_d_k1` |
| 662607 | `quick1` (223,53) | đóng | **mở** | 1 | 223,67 | hợp lệ, n = 1 | ✓ (1,025) | `p2f_d_k1` |

  - P6 **chỉ gọi tay** `need_rem_tile` và `tv2.build_tile_spyrrow` (với `k_win = 2`, `best_n = 28` gõ cứng). Nó không chạy đường solver thật, tức `need_per_rem` → closure `_p2_1cpu_flat_sup` → `add_discrete`. Tile mới chỉ ngắn hơn `quick1` ở **1/2 seed** (577215: −2,58 mm; 662607: +0,14 mm). Số mm không phải bằng chứng lợi (n = 2, tile chưa squeeze). Cổng mở thật trong Phase 2 **chỉ thấy được trên GHA 300 s**.
  - **Đánh đổi:** dưới `wp22_remfix`, CPU Flat dựng tile `rem_per` (1 bộ) thay vì `k1` (4 bộ), nên bỏ một lượt build + squeeze `k1` (`p2f_d_k4` / `p2f_sq_k4`) mà `wp21_cleanfix` có.
- **Đội GHA cần xem trong `events.jsonl` của `wp22_remfix`:** `phase2_done` có `mode = wallpaper_champion_*` và 3 trường mới (chỉ có ở `wp22_remfix`): `rem_per`, `need_per_rem` (phải `true` khi `rem_best` chỉ có `quick1`), `rem_best` (tag các tile phần dư lúc kết thúc Phase 2; có `p2f_d_k1` / `p2f_sq_k1` nghĩa là tile mới đã dựng xong). Sau đó là `phase3_track_wall` (`unroll_len`, `pincap_len`) và `done.best_n` / `best_next_len`. Lượt rơi vào `flat_champion` không đi qua cổng này, nên cơ chế không áp dụng.

## 3. Phát hiện C — Mode B (13 thua, 7 thắng)

- Theo `phase2_mode`: thua 6 `flat_champion` + 6 `wallpaper_champion_p2` + 1 `p1`; thắng 1 + 5 + 1.
- **Không so được `best_source` cuối như đề yêu cầu:** `modeB_diagnostics.json` không có `best_source`, cũng không có event của `wp21_flat_only`. Chỉ có `phase2_mode`, ρ, `best_next_len`, `track_w_events`. Cần đội GHA trích thêm 2 trường này.
- **6 thua ở `flat_champion`** (`836` × 3, `633`, `650`, `772`): Wall không được chọn. Giả thuyết là thuế CPU Flat như mục 2 (332 so với 516 CPU·s, suy từ cấu trúc job, không có trong log). Không có event của `flat_only` nên chưa kiểm được; `633` (Flat hơn Wall 9,35 pp) cũng thua, có thể chỉ là phương sai.
- **Nghịch lý `set_000347`** (`analysis/modeb_347.py`): p2 `k = 2`, P = 319,3 mm (ρ 0,877); N = 37 = 18 × 2 + 1. Lõi 18 bản sao dài 5747 mm, còn 253 mm cho 1 bộ dư cần ρ ≥ 0,553; Flat 1 bộ ở ρ 0,676 chỉ tốn ~207 mm. Về số học thì 37 bộ vừa. Log ghi `track_w_events = []` ở **cả 2 lượt thua** (s314159, s42), còn mọi lượt thắng Mode B đều có Track W. ExplPin ở các lượt thắng cắt 59–320 mm (vd `465` s42: 6304 → 5984). Vậy `347` thua vì **Track W không chạy**. Không phải vì "ExplPin thiếu xoay 360°": ExplPin đã chạy ở cả 7/7 lượt thắng Mode B. Lý do Track W không chạy không đọc được từ file (thiếu event Phase 3). Ứng viên trong code là điều kiện `raw_est < cur_flat_len − core_margin_mm` (`trial_wallpaper.py:1374`) hoặc `tried_wall` (`:1361`).
- ρ của tile chỉ là chỉ báo: `465` s271828 có ρ_p2 − ρ_flat = +13,3 pp vẫn thua; `745` s271828 chỉ +2,3 pp lại thắng.

## 4. Hướng (b) — Cavity Ruin-and-Recreate / Pinned-Window: chưa kết luận, GHA đo

**Khác End-Cap ở đâu.** Cả `win` lẫn `lns` gọi **chính primitive của End-Cap**, `wallpaper_lib._run_one_pinned_cap_v2` (`wallpaper_lib.py:142`). Đây cũng là hàm mà `pinned_core_endcap_flatten_v2` gọi ở `:389`, `:408` (Rust `optimize_pinned_cap`, explore-enabled). Vì vậy `win` **trùng** wave Universal End-Cap ExplPin mà đội GHA đang bắn trên BTC60. Khác biệt thật chỉ là cách chọn vùng mở và bước Ruin của `lns`. End-Cap / ExplPin (`wallpaper_lib.pinned_core_endcap_flatten_v2`) chỉ chạy trên tile tuần hoàn p1/p2. Nó ghim lõi gồm các bản sao giống hệt nhau (`pin_copies`), chỉ mở 1–4 **bản sao** ở hai đầu, và dựng rào `free_x_min` ở mép lõi. Probe P2 chạy trên **dải bất kỳ** (kể cả chuỗi Flat hay dải giải thẳng N bộ). Nó mở một **cửa sổ theo số mảnh** (20% mảnh có tâm x lớn nhất), không có rào lõi:
- `win`: giữ nguyên vị trí mảnh trong cửa sổ, `optimize_pinned_cap` explore-enabled.
- `lns`: **ruin** trước. Rút các mảnh trong cửa sổ, xáo thứ tự theo seed, xếp thành 1 hàng hợp lệ bên phải dải, rồi **recreate** bằng `optimize_pinned_cap` explore-enabled.
- Cửa sổ ở giữa dải không làm ngắn được dải nếu phần bên phải vẫn bị ghim (dải chỉ co từ phải). Vì vậy mọi cửa sổ có ích phải kéo dài tới đuôi.

**Cách đo (probe tương đối, không tái hiện 9 ca GHA vì JSON không có layout):** tự tạo layout N = ⌊0,85·ub⌋ bộ bằng `direct_full_n_solve` 40 s; đặt L′ = độ dài đạt được − 3 mm; ba nhánh cùng 20 s, 3 worker, cùng SLP 4 s.

| Lượt (P2, `probes/out/P2.jsonl`) | Mảnh | Gốc → L′ | Razor | Window | Ruin-Recreate |
|---|---:|---|---:|---:|---:|
| `765` s42 (UNSEEN) | 783 | 6046,97 → 6043,97 | **6002,41** ✓ | 6008,28 ✓ | 6008,80 ✓ |
| `836` s42 (DEV30) | 465 | 5856,20 → 5853,20 | **5836,94** ✓ | 5853,07 ✓ (nhờ SLP) | 5872,21 ✗ |
| `153` s42 (DEV30) | 448 | 6063,42 → 6060,42 | **6032,74** ✓ | 6061,48 ✗ | 6127,22 ✗ |
| `650` s42 (DEV30) | 525 | 5523,39 → 5520,39 | **5517,24** ✓ | 5520,75 ✗ | 5619,37 ✗ |
| `765` s271828 (UNSEEN) | 783 | 6010,41 → 6007,41 | **5936,10** ✓ | 5947,49 ✓ | 5962,21 ✓ |
| **Đạt L′** | | | **5/5** | 3/5 | 2/5 |

- Probe này **không so được** với dải GHA: dải tự dựng 40 s chưa siết, nên Razor hạ 40–100 mm là hiển nhiên. Dải GHA đã Razor + SLP và chỉ dư 1,5–5 mm. n = 5, đo hiệu năng local, trái luật chủ. Số trên chỉ chứng minh cơ chế: cả ba nhánh chạy, hợp lệ 15/15.
- Không có phần "Cavity" thật: probe không tìm vùng rỗng/cụm đè giữa dải. Một cửa sổ giữa dải chỉ làm ngắn dải nếu phần bên phải được bỏ ghim và trượt sang trái.
- **Quyết định:** chưa kết luận, GHA đo. `win` không làm variant riêng vì trùng End-Cap ExplPin. **Cavity Ruin-and-Recreate** do một chat khác làm riêng (`experiments/wp22_opus_r2/cavity/`, nhánh khác); commit này không đụng thư mục đó. Không viết Rust.

### 4.1 `wp22_cavity` — Cavity Ruin-and-Recreate (Commit 5, opt-in, GHA đo)

Module: `experiments/wp22_opus_r2/cavity/cavity_lns.py`, cherry-pick từ chat Cavity (`e7290dae`). Hand-over: `bench/work/conductor_r2/handover-cavity.md` (ngoài repo).

**Cơ chế.** Độ dài dải là x lớn nhất. Khoảng rỗng giữa dải chỉ làm dải ngắn đi nếu các mảnh bên phải nó trượt được sang trái. Module làm ba bước:
1. `find_cavity`: chia dải thành slab 25 mm, chọn cửa sổ (~1 đường kính mảnh lớn nhất) có diện tích trống lớn nhất. Tâm cửa sổ phải nằm trong [10 %, 85 %] độ dài (đầu phải là việc của End-Cap).
2. `split_ruin`: PINNED = mảnh nằm hẳn bên trái cửa sổ (ghim). RUINED = mảnh trong cửa sổ. RIGHT = mọi mảnh bên phải (không ghim).
3. Ruin: xếp RUINED thành cột ở phải dải (`area_desc`). Recreate: `optimize_pinned_cap` explore-enabled kéo cả RUINED lẫn RIGHT sang trái. Chỉ nhận khi `validate_layout` hợp lệ **và** dải ngắn hơn ≥ 0,05 mm.

| Mục | End-Cap (`pinned_core_endcap_flatten_v2`) | `wp22_cavity` (`cavity_ruin_recreate`) |
|---|---|---|
| Đầu vào | tile tuần hoàn p1/p2 (`copies`, `slice_period`) | mọi dải hợp lệ (Flat, Wall, Track B, Rescue) |
| Vùng mở | ≤ 4 bản sao ở **hai đầu** | cửa sổ trống nhất **giữa dải** + mọi mảnh bên phải |
| Phần ghim | cả lõi giữa (0 mm) | chỉ phần bên trái cửa sổ |
| Ruin | không | có (xếp lại thành cột, đổi thứ tự) |
| Primitive Rust | `_run_one_pinned_cap_v2` × 2 | `_run_one_pinned_cap_v2` × 1 (cùng primitive) |

Khác biệt thật nằm ở cách chọn vùng ghim / vùng mở và ở bước Ruin. Nếu layout không có khoảng rỗng giữa dải, `wp22_cavity` không hơn End-Cap.

**Ca synthetic (hand-over §5, 1 seed, demo cơ chế).** Giải N bộ 14 s, rồi đẩy mọi mảnh có tâm > `gap_at` × độ dài sang phải G mm (vẫn hợp lệ):

| Ca | gốc | có khoảng rỗng | `endcap_like` | `cavity` |
|---|---:|---:|---:|---:|
| `mg_A02` s42, G 600 @ 35 % | 11502 | 12102 | 11571 (chưa đóng) | **11406** |
| `mg_A01` s7, G 500 @ 40 % | 10958 | 11458 | 11336 | **10982** |

**Điểm móc (Phase 3.5, `trial_wallpaper.py:1810`).** Sau vòng Phase 3 (squeeze, Track W/ExplPin, Track B, Rescue), trước SLP Phase 4.
- `squeeze_deadline` sớm hơn `wp22_cavity_s + 1` = 21 s (`cavity_reserve_s`, `:502`) để có 20 s mà vẫn giữ nguyên `slp_reserve` 5 s và `work_deadline`.
- Cổng thuần `cavity_can_run(rem, cavity_s, slp_reserve)`: còn < 25 s thì bỏ, ghi event `wp22_cavity_skip` (`reason = no_time`).
- Không có dải N+1 trong (L, L·1,045] thì cũng bỏ (`reason = no_strip_in_reach`).
- Kết quả tốt hơn vào `best_strip_all[N+1]` với nguồn `p3_cavity`, nên SLP Phase 4 có thể siết tiếp. Nếu ≤ L thì `try_adopt`.
- Cờ profile: `wp22_cavity` (mặc định tắt), `wp22_cavity_s` = 20, `wp22_cavity_order` = `area_desc`.
- **Base:** `wp21_cleanfix`. Bảng variant không có variant "Universal End-Cap ExplPin" riêng; `wp21_cleanfix` đã chạy ExplPin (`expl_pin: True`).
- Payload GHA: `cavity_lns.py` chỉ được thêm vào config khi wave có `wp22_cavity` (`needs_cavity_module`). Config cũ sinh lại vẫn y hệt (đã kiểm `plan/config_confirm5.json`: `git diff` rỗng).

**Unit test.** `experiments/wallpaper_router/test_wp22_cavity.py` (4 test): profile = `wp21_cleanfix` + 3 khóa, mọi variant khác có `cavity_reserve_s = 0` (deadline không đổi); cổng thời gian; luật tệp riêng cho `--cases`/`--variants` ở cả `confirm5` lẫn `mini_garment`; payload chỉ có `cavity_lns.py` ở wave Cavity. Cộng 7 test của module (`pytest experiments/wp22_opus_r2/cavity/test_cavity_lns.py`).

**Smoke** (`mini_smoke_r2.py`, Mode Z, 60 s, seed 8675309, 1 tiến trình, spyrrow có `pin_first_n` = `bench/work/spy_bj`). Ở 60 s Phase 1A bị bỏ (vì dự trữ 21 s), nhưng Phase 3 vẫn chạy trên chuỗi `quick1`, nên Phase 3.5 tới được:

| Ca (DEV30) | checker + margin | Event | Cavity | Kết quả |
|---|:---:|---|---|---|
| `set_000836` | ✓ (gap 1,0084) | `wp22_cavity_skip` (`no_strip_in_reach`) | — | Track B đã adopt n = 30, chưa có dải 31 |
| `set_000650` | ✓ (gap 1,0100) | `wp22_cavity_found` → `wp22_cavity_done` | cửa sổ 2024–2524 mm (tâm 37 %), ruin 58, phải 321 | `no_gain` (6122 → 6275), bị từ chối |
| `set_000384` | ✓ (gap 1,0100) | `wp22_cavity_found` → `wp22_cavity_done` | cửa sổ 2767–3166 mm (tâm 49 %), ruin 23, phải 119 | `no_gain` (6009 → 6100), bị từ chối |

Smoke chứng minh: không crash, checker hợp lệ, cổng bỏ qua có event, Rust Recreate chạy hết 20 s, và lời giải dài hơn bị từ chối. Smoke **không** chứng minh lợi: chưa lượt nào `wp22_cavity_repaired`. Layout 60 s còn lỏng; dải GHA sau Razor + SLP mới là đầu vào thật.

**Wave GHA `wp22_cavity_vs_endcap`.** DEV30 (không UNSEEN): `set_000650`, `000836`, `000384`, `000850` (4 ca sát mép 1,5–5,5 mm ở log GHA). Seed chưa chạy local: 235711, 693147, 101325. `wp21_cleanfix` và `wp22_cavity`, mỗi bên vs V1, cùng ca và cùng seed. Tổng **24 cặp**. Sinh thử: `Wrote plan_wp22r2-cavity-vs-endcap.json (24 pairs)`.

```bash
python experiments/wallpaper_router/build_wp21_configs.py --suite confirm5 \
    --cases set_000650 set_000836 set_000384 set_000850 --variants wp21_cleanfix wp22_cavity \
    --seeds 235711 693147 101325 --run-tag wp22r2-cavity-vs-endcap
python -m tools.gha_orchestrator prepare  --config experiments/wallpaper_router/config_wp22r2-cavity-vs-endcap.json
python -m tools.gha_orchestrator dispatch --config experiments/wallpaper_router/config_wp22r2-cavity-vs-endcap.json
python -m tools.gha_orchestrator watch    --config experiments/wallpaper_router/config_wp22r2-cavity-vs-endcap.json --interval 45
```

**Đọc kết quả.** Đếm `wp22_cavity_found`, `wp22_cavity_repaired`, `wp22_cavity_skip` (theo `reason`); xem `wp22_cavity_done.gain_mm`, `best_next_len`, `n`, invalid. Giá là Phase 3 ngắn đi 21 s, nên đọc cả cặp mà `wp22_cavity` thua `wp21_cleanfix`.
- **Luật DEFER:** nếu `wp22_cavity_repaired` ≈ 0 trên layout thật (≤ 1/12 lượt), thì không có khoảng rỗng giữa dải để đóng. DEFER hướng (b).
- **Luật GO tiếp:** có `repaired` và không mất cặp nào so với `wp21_cleanfix`. Khi đó mở DEV30 đầy đủ.

## 5. Hướng (c) — chỉ trên Mini Garment v2

### 3a · Two-Stage Big-First + Small-Pocket-Filler: GO opt-in `wp22_bigfirst` (Commit 4), GHA đo

`probes/p3_bigfirst.py`: cùng N = ub − 1, cùng 30 s tổng, 3 worker. `one` = giải thẳng tất cả mảnh. `big1st` = 18 s chỉ các loại mảnh lớn (≥ 80% diện tích bộ), rồi ghim chúng và nhét mảnh nhỏ vào hốc bằng `optimize_pinned_cap` 12 s.

| Bài (Group C v2) | Tỉ lệ diện tích | Mode | `one` | `big1st` | Δ |
|---|---:|:---:|---:|---:|---:|
| `mg_C01_jumpsuit_v2` (N = 10) | 18,5× | S | **11848,1** | 12017,2 | +169,1 |
| `mg_C01_jumpsuit_v2` | 18,5× | B | **11578,0** | 11666,0 | +88,0 |
| `mg_C06_panel_dress_v2` (N = 12) | 14,6× | S | 13714,0 | **13371,3** | −342,7 |
| `mg_C06_panel_dress_v2` | 14,6× | B | 12508,3 | **12307,6** | −200,7 |

- Cơ chế chạy được end-to-end và hợp lệ 4/4. Đó là mức luật chủ cho phép đo ở local. Chênh lệch độ dài (n = 4, 30 s, `one` có thể chưa hội tụ) không đủ để kết luận; GHA đo. P3 chạy **cấu hình khác solver**: 3 worker so với 1, `exploration_s` 3 so với 2, seed 42. Vì vậy nó không phải bằng chứng trực tiếp cho đường 1 worker ở Phase 1A.

**Variant opt-in `wp22_bigfirst` (Commit 4).** `wp22_bigfirst` = `wp21_flat_only` + `big_first: True` + `big_first_min_ratio: 10.0`. Mọi variant khác không có khóa này.
- **Điểm móc: Phase 1A, CPU 2**, chỗ mà `wp21_flat_only` dựng `Flat(k_lo)` (`trial_wallpaper.py`, nhánh `k_p2 is None`). Không nằm sau cổng Phase 2 (`:967`). Phase 1A chạy khi còn ≥ `p1a_sec + 30` giây, nên lượt 60 s thấy được cả hai giai đoạn. Lượt 20–30 s thì không, vì Phase 1A bị bỏ qua.
- **Khi nào chạy:** `wl.big_first_eligible`: tỉ lệ diện tích mảnh lớn/nhỏ ≥ 10× và `target_n · per_set ≤ 400`. Ngược lại, CPU 2 dựng `Flat(k_lo)` như cũ.
- **Làm gì:** `wl.two_stage_big_first` (mới, `wallpaper_lib.py`, đã có trong payload GHA) giải thẳng `best_n + 1` bộ.
  - Stage 1 (60 % giây): build + squeeze chỉ các loại mảnh lớn, tức tới ≥ 80 % diện tích bộ (`big_first_split`).
  - Stage 2: ghim mảnh lớn, xếp mảnh nhỏ thành 1 hàng bên phải, rồi cho `optimize_pinned_cap` explore-enabled kéo chúng vào hốc.
  - Lời giải qua `validate_layout`. Nếu dài ≤ L thì `try_adopt` (nguồn `p1a_bigfirst`). Nó cũng vào `best_strip_all[best_n + 1]`, nên Phase 3 (Track B / Rescue) có thể siết tiếp.
- **Giá (đánh đổi):** trên bài đủ điều kiện, tile `Flat(k_lo)` bị **thay**, không phải bổ sung. Nó không vào `lib_all`, nên Phase 2 `top_a` và DP chuỗi Flat mất một tile. Vì vậy so với `wp21_flat_only`. Khi đọc wave, xem cả cặp thua có `wp22_bigfirst_done.adopted = false`.
- **Unit test** `experiments/wallpaper_router/test_wp22_bigfirst.py` (4 test): profile = `wp21_flat_only` + 2 khóa, tilt 0; `big_first_split`; `big_first_eligible` (ngưỡng tỉ lệ, trần mảnh, `target_n = 0`); lọc `--cases` Group C cho `mini_garment`.
- **Mini-smoke** (`experiments/wp22_opus_r2/mini_smoke_r2.py`, 1 tiến trình; SHA checker trước = sau). Mỗi ca chạy **60 s, cố ý vượt mức 20–30 s của chủ**, vì dưới 60 s Phase 1A bị bỏ qua (cổng `:781` cần ≥ `p1a_sec + 30`). Smoke **chưa chạm đường adopt** (`adopted = false` cả hai ca) và chưa chạy với budget 300 (`p1a_sec = 65`). Mỗi lượt có cả `wp22_bigfirst_start` và `wp22_bigfirst_done` với thời gian từng giai đoạn:

| Bài, mode, seed | checker + margin + khóa góc | `target_n` | Stage 1: mảnh lớn (mm, s) | Stage 2 (s) | Dải 2 giai đoạn (mm) | adopt |
|---|:---:|---:|---|---:|---:|:---:|
| `mg_C06_panel_dress_v2` B 577215 | ✓ (gap 1,0100) | 12 | 10869,4 / 9,4 | 6,1 | 12503,1 | không (> L) |
| `mg_C01_jumpsuit_v2` S 662607 | ✓ (gap 1,0100) | 10 | 10180,1 / 9,9 | 6,1 | 12068,7 | không (> L) |

  Ở 60 s, Stage 2 chỉ có 6 s, nên `adopted = false` là đương nhiên. Các số mm này không dùng để kết luận. Chuyện có adopt hay không, và có thêm bộ hay không, chỉ GHA 300 s trả lời (Phase 1A 65 s: ~39 s + ~26 s).
- **Đội GHA cần xem** trong `trial/events.jsonl`: `wp22_bigfirst_start` (có nghĩa là bài đủ điều kiện), `wp22_bigfirst_done` (`ok`, `stage1_len`, `final_len`, `adopted`), `done.best_source` (`p1a_bigfirst` nghĩa là lời giải cuối đến từ hướng này, hoặc nguồn Phase 3 nếu dải này được siết tiếp).

### 3b · Mode B {0°, 180°} khóa cứng 0°: DEFER cho wave `mg18-v2`

`probes/p4_modeb.py`: cùng `k` của `choose_p2_k`, 25 s, 1 worker mỗi nhánh, chạy song song như Phase 1A. Khóa góc Flat kiểm độc lập bằng `check_orientation_compliance`: 3/3 hợp lệ.

| Bài | L | `k` | ρ Flat | ρ p2 | Gap | Ước số bộ Flat → p2 |
|---|---:|---:|---:|---:|---:|---|
| `mg_A01_trousers_f_v2` | 12000 | 3 | 0,8389 | 0,8450 | +0,61 pp | 11 → 12 |
| `mg_B01_tee_SMLx_v2` | 13000 | 1 | 0,8550 | 0,8802 | +2,52 pp | 7 → 7 |
| `mg_C02_coat_pants_v2` | 12000 | 1 | 0,8909 | 0,9110 | +2,01 pp | 10 → 10 |

- p2 dày hơn Flat ở cả 3 bài, nhưng trên BTC60 Mode B, gap +1,6..+20 pp vẫn ra 6 thắng / 7 thua ở nhánh Wall (mục 3). Gap ρ không dự báo được thắng thua, nên không có ngưỡng "vượt mạnh" nào để dựa vào.
- "Nắp cuối rời rạc sâu hơn (2 bộ đuôi)": `cap_bump = 1` (pincap2) đã có và chạy ở 8/9 ca sát mép, nhưng thua pincap ở 8/8 (vd `765`: 6017,62 so với 6001,47). Nắp sâu hơn không giúp.
- Nếu giả thuyết thuế CPU Flat (6/13) và "Track W không chạy" (`347`) đúng, một luật "chỉ bật p2 khi vượt mạnh" vẫn trả thuế Phase 1A. DEFER: wave `mg18-v2-calib-3seed` (`bench/data/mini_garment/VALIDATION.md:129`, `wp21_cleanfix` vs `wp21_flat_only`, Z/B/S, 3 seed) đã có Mode B, nên không lập wave riêng. Tới khi có số, Mode B/S vẫn dùng `wp21_flat_only`. Khi trích log wave đó, nên lấy thêm `done.best_source` và event Phase 3 của cả hai variant. Mục đích: hiểu vì sao Mode B khóa 0° thua (vd vì sao Track W không chạy ở `347`).

**Công cụ trích (Commit 4):** `experiments/wp22_opus_r2/analysis/modeb_extract.py`. Nó quét đệ quy thư mục kết quả GHA đã giải nén. Mỗi cặp của `bs_pair_runner` có `pair.json` + `v1/events.jsonl` (base = `wp21_flat_only`) + `trial/events.jsonl` (variant). Với mỗi cặp Mode B, nó lấy của **cả hai bên**: `done.best_n`, `done.best_source`, `best_next_len`, `phase2_done.mode`, danh sách nguồn `incumbent`, mọi event `phase3_*` / `phase4_slp_compact`, số lần Track W.

```bash
python experiments/wp22_opus_r2/analysis/modeb_extract.py <thu_muc_ket_qua_mg18-v2> --mode B --out modeB_extract.json
```

Phần tóm tắt in ra trả lời câu hỏi "vì sao Mode B giữ 0° mà vẫn thua":
- `trial_best_source_by_result` / `base_best_source_by_result`: lời giải thắng của `flat_only` ở các cặp thua đến từ đâu (Phase 1A, 2 hay 3).
- `trial_phase2_mode_by_result`: thua ở nhánh Flat (giả thuyết thuế CPU) hay ở nhánh Wall.
- `losses_wall_without_track_w`: các cặp thua mà `wp21_cleanfix` đi Wall nhưng Track W không chạy (kiểu `347`).

Unit test `experiments/wp22_opus_r2/test_modeb_extract.py` chạy trên fixture nhỏ: 3 cặp B, 1 cặp S, 1 cặp `mode` lạ, 1 dòng JSON hỏng. Từ Commit 5: cặp thiếu `dn` hoặc thiếu event `done` ở một bên được tính là `error`, không phải hòa (liệt kê trong `errors`). Cặp có `mode` ngoài Z/B/S được báo trong `unknown_mode_pairs` và stderr, không bỏ lặng lẽ. Script chưa chạy trên số thật vì wave `mg18-v2` chưa có kết quả trong repo.

## 6. Nhãn split và ca UNSEEN đã dùng

- **DEV30:** `set_000153`, `000650`, `000836`, `000384`, `000850`, `000649`, `000174`, `000347`, `000465`.
- **UNSEEN_BTC30:** `set_000138`, `000203`, `000765`, `000662`, `000405`, `000845`. Lưu ý một lượt `set_000153` s42 cũng mang nhãn UNSEEN trong file (mục 2.1).
- **UNSEEN đã chạy local:** `set_000765` (P1 × 2, P2 × 2, mini-smoke 60 s × 1), `set_000662` (P1 × 2). Không chỉnh tham số nào theo các ca này. Không có variant nào được tạo.
- **Bộ đo sạch đề xuất cho GHA:** chỉnh trên DEV30 + Mini Garment v2. Xác nhận một lần trên UNSEEN_BTC30 với seed chưa dùng (vd 577215, 662607). `val` giữ làm holdout cuối.

## 7. Lệnh cho đội GHA (11 acc, 1 wave ~14 phút)

Một wave duy nhất: `set_000153` (DEV30), `wp21_cleanfix` và `wp22_remfix`, mỗi bên ghép cặp với V1-300s như `confirm5`. Seed mới 577215, 662607, 160217, 299792 được đếm. Seed 42 và 314159 là **đối chứng, không đếm** (42 đã lẫn DEV30/UNSEEN, 314159 là seed `153` từng hòa). Tổng **12 cặp** (2 variant × 6 seed). Sinh thử không dispatch: `Wrote plan_wp22r2-remfix-153.json (12 pairs)`. Hai tệp được commit kèm. `--cases` ghi ra `plan_/config_<run-tag>.json`, không ghi đè `plan_confirm5.json` / `config_confirm5.json`. Chạy không `--cases` thì ra tệp y hệt bản đã commit (đã kiểm: `git diff` rỗng sau khi sinh lại `bolt-z-wp21-cleanfix-c6`).

```bash
python experiments/wallpaper_router/build_wp21_configs.py --suite confirm5 --cases set_000153 \
    --variants wp21_cleanfix wp22_remfix --seeds 577215 662607 160217 299792 42 314159 \
    --run-tag wp22r2-remfix-153
python -m tools.gha_orchestrator prepare  --config experiments/wallpaper_router/config_wp22r2-remfix-153.json
python -m tools.gha_orchestrator dispatch --config experiments/wallpaper_router/config_wp22r2-remfix-153.json
python -m tools.gha_orchestrator watch    --config experiments/wallpaper_router/config_wp22r2-remfix-153.json --interval 45
```

- `state_dir` vẫn là `bench/work/wallpaper_router` chung; trạng thái tách theo `run_tag`.
- **Đọc kết quả:** so `n` của `wp22_remfix` với `wp21_cleanfix` trên 4 seed mới (cặp nào cũng vs V1). Đọc cả **cặp thua**: xem `phase2_done.rem_best` để biết tile `k1` bị bỏ có phải nguyên nhân không. Kiểm event ở mục 2.2 (`need_per_rem = true` ở lượt Wall). 4 seed × 1 ca là cỡ mẫu nhỏ: wave này chỉ trả lời "cơ chế có kích hoạt và có kéo `153` về 29 không". Nếu có tín hiệu, wave sau là DEV30 đầy đủ để kiểm không mất ca thắng.
- W2 của Commit 2 (Mini Garment Mode B) đã bỏ vì trùng `mg18-v2-calib-3seed`.

**Wave `wp22_bigfirst` (Commit 4):** 6 bài Group C v2 × Mode B, S × 3 seed mới (577215, 662607, 160217; không đếm lại 42, 271828, 314159 của `mg18-v2`) = **36 cặp** `wp22_bigfirst` vs `wp21_flat_only`. Sinh thử, không dispatch: `Wrote plan_wp22r2-bigfirst-mgC.json (36 pairs)`; 6 cặp mỗi (mode, seed). `--cases` giờ dùng được cho cả `mini_garment`, và ghi ra `plan_/config_<run-tag>.json` riêng. Mode Z bỏ, vì rập thật quyết định ở B/S (Vòng 1 §4).

```bash
python experiments/wallpaper_router/build_wp21_configs.py --suite mini_garment --variant wp22_bigfirst \
    --base-variant wp21_flat_only --modes B S --seeds 577215 662607 160217 \
    --cases mg_C01_jumpsuit_v2 mg_C02_coat_pants_v2 mg_C03_hood_levels_v2 mg_C04_fitted_asym_v2 mg_C05_turtle_levels_v2 mg_C06_panel_dress_v2 \
    --run-tag wp22r2-bigfirst-mgC
python -m tools.gha_orchestrator prepare  --config experiments/wallpaper_router/config_wp22r2-bigfirst-mgC.json
python -m tools.gha_orchestrator dispatch --config experiments/wallpaper_router/config_wp22r2-bigfirst-mgC.json
python -m tools.gha_orchestrator watch    --config experiments/wallpaper_router/config_wp22r2-bigfirst-mgC.json --interval 45
```

**Tiêu chí merge `wp22_bigfirst`:** 0 invalid, 0 timeout, khóa góc 36/36. Số cặp thắng `n` ≥ số cặp thua; khi hòa `n`, trung bình `d_next_len_mm < 0`. Chỉ opt-in cho rập có tỉ lệ diện tích ≥ 10×; không đổi mặc định.

**Tiêu chí merge `wp22_remfix`:** trên DEV30 đầy đủ, 0 cặp thua mới so với `wp21_cleanfix`, 0 invalid, 0 timeout; `set_000153` hòa V1 nhiều seed hơn `wp21_cleanfix`. Variant chỉ opt-in; không đổi mặc định.

**Lệnh GHA Cavity:** xem mục 4.1 (`wp22r2-cavity-vs-endcap`, 24 cặp).

**Unit test (Commit 5):** `wp22_opus_r2` 3/3 (2 helper P1 + 1 `test_modeb_extract.py`), `wallpaper_router` 21/21 (9 cũ + 4 `test_wp22_remfix.py` + 4 `test_wp22_bigfirst.py` + 4 `test_wp22_cavity.py`), `periodic_x` 5/5, `bigjump_v3` 4/4, `scripts` 18/18, `cavity` 7/7 (pytest).

## 8. Tái lập

```bash
# spyrrow vá (Windows: bench/work/build_bj.cmd của worktree; Linux: experiments/bigjump_v3/build_spyrrow_bigjump.sh)
export SPYRROW_PATCHED_DIR=<dir spyrrow vá>
python experiments/wp22_opus_r2/analysis/log_audit.py        # bảng mục 1-2 từ log GHA
python experiments/wp22_opus_r2/analysis/log_audit2.py       # 90 lượt sát mép + Mode B
python experiments/wp22_opus_r2/analysis/modeb_347.py        # số học set_000347
python experiments/wp22_opus_r2/probes/p1_null_squeeze.py bench/data/dev/set_000850.json 42 20 12 12 10
python experiments/wp22_opus_r2/probes/p2_cavity_lns.py   bench/data/dev/set_000153.json 42 0.85 20 3 0.2
python experiments/wp22_opus_r2/probes/p3_bigfirst.py     bench/data/mini_garment/mg_C01_jumpsuit_v2.json 42 S 0 30 0.80
python experiments/wp22_opus_r2/probes/p4_modeb.py        bench/data/mini_garment/mg_A01_trousers_f_v2.json 42 25
python experiments/wp22_opus_r2/probes/p5_flat_k.py       bench/data/dev/set_000153.json 141421 25 29
python experiments/wp22_opus_r2/probes/p6_remfix_smoke.py bench/data/dev/set_000153.json 577215 16
python experiments/wp22_opus_r2/mini_smoke_r2.py --spyrrow "$SPYRROW_PATCHED_DIR" --budget 60 --seed 577215 \
    --case bench/data/mini_garment/mg_C06_panel_dress_v2.json --modes B --variants wp22_bigfirst --out experiments/wp22_opus_r2/smoke/bigfirst_C06_B
python -m unittest discover -s experiments/wp22_opus_r2 -p "test_*.py"
python -m unittest discover -s experiments/wallpaper_router -p "test_*.py"
```

## 9. Chưa kiểm / rủi ro

- Mọi số local là Windows, 20–40 s, n = 2–12. Đây là tín hiệu cơ chế, không phải thống kê.
- P2 dùng layout tự tạo; Razor ở P2 có lợi vì dải gốc chưa siết. Trên dải đã siết sát mép như GHA, khoảng cách có thể nhỏ hơn. Vì vậy (b) là "chưa kết luận".
- Lý do Track W không chạy ở `347` Mode B chưa xác định (thiếu log Phase 3).
- `wp22_remfix`: không có mini-smoke 60 s qua `trial_wallpaper.py`, vì lượt ≤ 60 s không vào Phase 2 (mục 0). Thay vào đó là unit test cổng + smoke gọi thẳng P6.
- `analysis/log_audit.py` cứng `WORK_DEADLINE = 294.5` (budget 300 s); cột thời gian trống chỉ đúng với 300 s.
- Mini-smoke 60 s duy nhất (`smoke/base_s271828`, `wp21_cleanfix`, 3 ca, trước khi đổi phạm vi): 3/3 hợp lệ, `gap_lb` ≥ 1,0100 mm.
