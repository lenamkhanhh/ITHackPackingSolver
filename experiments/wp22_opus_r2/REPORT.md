# WP22 Vòng 2 · Commit 2 — Phản biện log GHA thật + chấm Go/No-Go Big-Jump (Claude Opus, máy cá nhân)

Nhánh: `research/wp22-opus-r2-bigjump`, nối sau Commit 1 `e0cd4b89` (Mini Garment v2). Đề: [docs/CLAUDE_OPUS_ROUND2_BRIEF.md](../../docs/CLAUDE_OPUS_ROUND2_BRIEF.md). Phạm vi đã đổi giữa chừng theo chủ dự án: không chạy 9 ca sát mép tuần tự; mỗi hướng chỉ 2–3 ca × 20–30 s để chứng minh cơ chế; không làm lại `tight_y` cho p2, SLP Phase 4 dài hơn, Universal End-Cap ExplPin (đội GHA đã có).

**Kết luận ngắn**

| Hướng | Bằng chứng (local, cỡ mẫu) | Quyết định |
|---|---|:---:|
| (a) Zero-Loss Router cho `set_000153` | Nguyên nhân không phải cổng định tuyến: cả nhánh Flat (thua 2/3 lượt) lẫn nhánh Wall (thua 3/4 lượt) đều thua. Cùng seed 42 có lượt 28 và lượt 29 trên 2 wave GHA. Kho Flat 1 cỡ `k` làm chuỗi N = 29 dài hơn 61–119 mm so với 3 cỡ `k` (P5, n = 2 seed) | **NO-GO** (router); ghi đề xuất "đa cỡ k cho phần dư" để đội GHA quyết |
| (a′) Lỗi `after: null` sau Track W | P1: 3/12 lượt squeeze cả dải trả null ở mọi mức relief khi đỉnh p2 vượt `W − 0,02`; bản hộp cao theo đỉnh thật: 0/12 null | **Trùng** `tight_y` của đội GHA; không làm variant |
| (a″) Cổng `flat_guard` bị nhiễm bởi chính Wall | `set_000650` s271828: `flat_next_len` = bản trải p2 `6019,29 ≤ 6020` nên đóng cổng Wall; 1/20 lượt có log | Ghi nhận; không làm (không phải nguyên nhân `153`) |
| (b) Cavity / Window LNS | P2: Razor đạt mốc nhân tạo 5/5; Window 3/5; Ruin-Recreate 2/5; Razor ngắn hơn ở 5/5 | **REJECT** |
| (c-3a) Two-Stage Big-First + Small-Filler | P3 trên Group C v2 (2 bài × 2 mode, 30 s): thua 2/2 ở bài ratio 18,5× (+88, +169 mm), thắng 2/2 ở bài ratio 14,6× (−201, −343 mm) | **NO-GO** (tín hiệu trái chiều, ngược điều kiện > 15×) |
| (c-3b) Mode B khóa 0° | P4 trên Mini Garment v2 (3 bài, 25 s): p2 hơn Flat +0,61..+2,52 pp, nhưng ước số bộ chỉ hơn 1/3 bài | **NO-GO** (để wave `mg18-v2` đo `wp21_cleanfix` vs `wp21_flat_only`) |

Không hướng nào đạt GO, nên commit này **không thêm variant**. `wp21_cleanfix` và `wp21_flat_only` không đổi (không sửa file nào trong `experiments/wallpaper_router/`). Commit chỉ có báo cáo, probe, số đo.

---

## 0. Tuân thủ 5 Luật Đỏ và cách đo

- Không sửa `checker/checker.py`, `solver/safety.py`, `jagua-rs`, `solver/solve.py`, `experiments/hybrid_v1/`, `bench/splits/manifest.jsonl`. SHA-256 `checker/checker.py` = `532d81a2…0f2b` trước và sau mọi lượt chạy (mini-smoke tự kiểm; ghi lại lúc chốt).
- Chỉ đọc `bench/data/dev/set_*.json` và `bench/data/mini_garment/*_v2.json`. Không mở `val`/`locked`/`test_locked`, không `lt_*`/Vinh/NestBench. Không chạy 300 s.
- spyrrow vá: build lại từ `experiments/bigjump_v3/patch_spyrrow_bigjump.py` trong `bench/work/bj_build/` của worktree này (37 s, `--release --features simd`). Bản chung trong `D:\.Code\ITHackPackingSolver\bench\work\build\` là bản vá HYBRID V1, thiếu `periodic` override, nên không dùng được cho p2.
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
| `765` s271828 (UNSEEN) | 6001,47 | **null cả 4** (2 s) | 235,6 → 288,6 s: reroll | 6001,47 → **6000,22** (4,05, chạm trần 4 s) |
| `836` s271828 (DEV30) | — | 6043 → 6001,51 | 0 | 6001,51 → **6000,34** (4,0) |
| `650` s271828 (DEV30) | 6004,47 | 6001,96 | 0 | 6001,96 → 6001,73 (4,1) |
| `384` s271828 (DEV30) | 6013,49 | 6001,97 | 0 | 6001,97 → **6000,40** (2,3, tự dừng) |
| `662` s42 (UNSEEN) | 6008,0 | 6002,43 | 0 | 6002,43 → **6000,59** (4,0) |
| `405` s271828 (UNSEEN) | 6009,66 | 6003,43 | 0 | 6003,43 → 6001,33 (4,0) |
| `384` s314159 (DEV30) | 6003,88 | **null cả 4** | 227,4 → 287,5 s | 6003,88 → 6003,11 (2,3) |
| `836` s141421 (DEV30) | 6005,08 | **null cả 4** | 227,5 → 287,3 s | 6005,08 → 6004,58 (4,0) |
| `850` s141421 (DEV30) | 6005,50 | **null cả 4** | 229,7 → 287,8 s | 6005,50 → 6005,04 (3,7) |

- **4/9 ca** có Track B, Deep-Rescue × 3 đều `after: null` ngay sau Track W p2, mất ~2 s. Sau đó ~60 s rơi vào Step 3.4 reroll (`trial_wallpaper.py:1645`) mà không cải thiện dải N+1.
- P1 tìm ra nguyên nhân: hộp squeeze cả dải cao `W − HEIGHT_TRIM` = 1499,98 mm (`tile_v2.py:875`), nhưng dải p2/ExplPin chạm tới y = 1499,99 (`wallpaper_lib.py:248, :327` dùng hộp `max(W − HEIGHT_TRIM, top_y)`). sparrow đòi khe ≥ sep tới biên hộp, nên khi đỉnh vượt quá `SQUEEZE_RELIEF + relief` thì mọi mức relief đều bị từ chối. Đây đúng là lỗi đội GHA đã vá bằng `tight_y` (30 → 0 lỗi `deep_rescue`). Số P1 chỉ là xác nhận độc lập:

| P1 (`probes/p1_null_squeeze.py`, 6 family × 2 seed = 12 tile p2+ExplPin, mỗi squeeze 10 s) | Hộp cũ `W − 0,02` | Hộp theo đỉnh thật |
|---|---:|---:|
| Lượt squeeze trả null (cả fwd lẫn rev) | **3/12** (đỉnh vượt +0,0083..+0,0125 mm; 9–10 lần relief đều hỏng) | **0/12** |
| Số lần relief bị từ chối khi đỉnh vượt +0,0054..+0,0065 mm | 6–8 (khe phải nới về 1,0026 mm) | 1–2 |
| Độ dài khi cả hai chạy được (9/12) | — | hộp mới dài hơn −0,3..+10,0 mm (không tốt hơn; chỉ khác ở chỗ chạy được) |

- **SLP Phase 4 không phải chỗ hỏng.** Sau SLP, 4 ca chỉ còn dư +0,22 / +0,34 / +0,40 / +0,59 mm (`best_next_len` trong `done` ghi số *trước* SLP). SLP đã dừng ở sàn khe `target_gap = 1,0006` / `min_accept_gap = 1,0003`. Cho thêm thời gian không giúp, khớp với kết quả 0/180 của đội GHA khi kéo SLP lên 10 s.
- **Thời gian trống:** `done` ở 283,5–294,3 s; trước `work_deadline` = 294,5 s còn 0,2–11,0 s (sát mép: 1,8–8,9 s). Khoảng này nhỏ hơn một lượt Rescue (≥ 8 s, `trial_wallpaper.py:1598-1601`) và SLP đã tự dừng, nên không dùng được. Chỗ phí thật là 60 s reroll ở 4 ca null, đã được `tight_y` lấy lại.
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

**(a) Go/No-Go:** Zero-Loss Router **NO-GO**, vì nguyên nhân `153` không nằm ở cổng định tuyến. Hướng sửa đúng nguyên nhân là **đa cỡ `k` cho phần dư Flat**: ở nhánh Wall Phase 2, CPU Flat dựng `rem_missing[0]` của `pick_rem_candidates(t1)` (như nhánh Flat đã làm ở `:1158`) thay vì dựng lại `k1`. Hướng này chưa có bằng chứng E2E. Mini-smoke ≤ 60 s không tới được Phase 2 (Phase 2 cần ≥ 60 s còn lại, `:967`), nên không chứng minh được ở local. Vì vậy chưa code. Nếu đội GHA muốn, đây là 1 variant ~10 dòng để bắn DEV30.

## 3. Phát hiện C — Mode B (13 thua, 7 thắng)

- Theo `phase2_mode`: thua 6 `flat_champion` + 6 `wallpaper_champion_p2` + 1 `p1`; thắng 1 + 5 + 1.
- **Không so được `best_source` cuối như đề yêu cầu:** `modeB_diagnostics.json` không có `best_source`, cũng không có event của `wp21_flat_only`. Chỉ có `phase2_mode`, ρ, `best_next_len`, `track_w_events`. Cần đội GHA trích thêm 2 trường này.
- **6 thua ở `flat_champion`** (`836` × 3, `633`, `650`, `772`): Wall không được chọn, nên đây là thuế CPU Flat như mục 2 (172–332 so với 516 CPU·s). Cần chú ý `633` (Flat hơn Wall 9,35 pp) cũng thua.
- **Nghịch lý `set_000347`** (`analysis/modeb_347.py`): p2 `k = 2`, P = 319,3 mm (ρ 0,877); N = 37 = 18 × 2 + 1. Lõi 18 bản sao dài 5747 mm, còn 253 mm cho 1 bộ dư cần ρ ≥ 0,553; Flat 1 bộ ở ρ 0,676 chỉ tốn ~207 mm. Về số học thì 37 bộ vừa. Log ghi `track_w_events = []` ở **cả 2 lượt thua** (s314159, s42), còn mọi lượt thắng Mode B đều có Track W. ExplPin ở các lượt thắng cắt 59–320 mm (vd `465` s42: 6304 → 5984). Vậy `347` thua vì **Track W không chạy**. Không phải vì "ExplPin thiếu xoay 360°": ExplPin đã chạy ở cả 7/7 lượt thắng Mode B. Lý do Track W không chạy không đọc được từ file (thiếu event Phase 3). Ứng viên trong code là điều kiện `raw_est < cur_flat_len − core_margin_mm` (`trial_wallpaper.py:1374`) hoặc `tried_wall` (`:1361`).
- ρ của tile chỉ là chỉ báo: `465` s271828 có ρ_p2 − ρ_flat = +13,3 pp vẫn thua; `745` s271828 chỉ +2,3 pp lại thắng.

## 4. Hướng (b) — Cavity Ruin-and-Recreate / Pinned-Window: REJECT

**Khác End-Cap ở đâu.** End-Cap / ExplPin (`wallpaper_lib.pinned_core_endcap_flatten_v2`) chỉ chạy trên tile tuần hoàn p1/p2. Nó ghim lõi gồm các bản sao giống hệt nhau (`pin_copies`), chỉ mở 1–4 **bản sao** ở hai đầu, và dựng rào `free_x_min` ở mép lõi. Probe P2 chạy trên **dải bất kỳ** (kể cả chuỗi Flat hay dải giải thẳng N bộ). Nó mở một **cửa sổ theo số mảnh** (20% mảnh có tâm x lớn nhất), không có rào lõi:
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

- Razor ngắn hơn Window 3,5–28,7 mm và ngắn hơn Ruin-Recreate 6,4–102,1 mm ở 5/5 lượt. Mọi kết quả qua `validate_layout`.
- Vì sao thua: whole-strip squeeze (Razor) cho cả ~450–780 mảnh cùng dịch. Cửa sổ 20% phải chen vào khe của 80% mảnh bị ghim. Ruin còn phá lời giải tốt rồi phải dựng lại trong 20 s.
- Theo luật "probe Python GO mới làm Rust": không viết Rust.

## 5. Hướng (c) — chỉ trên Mini Garment v2

### 3a · Two-Stage Big-First + Small-Pocket-Filler: NO-GO

`probes/p3_bigfirst.py`: cùng N = ub − 1, cùng 30 s tổng, 3 worker. `one` = giải thẳng tất cả mảnh. `big1st` = 18 s chỉ các loại mảnh lớn (≥ 80% diện tích bộ), rồi ghim chúng và nhét mảnh nhỏ vào hốc bằng `optimize_pinned_cap` 12 s.

| Bài (Group C v2) | Tỉ lệ diện tích | Mode | `one` | `big1st` | Δ |
|---|---:|:---:|---:|---:|---:|
| `mg_C01_jumpsuit_v2` (N = 10) | 18,5× | S | **11848,1** | 12017,2 | +169,1 |
| `mg_C01_jumpsuit_v2` | 18,5× | B | **11578,0** | 11666,0 | +88,0 |
| `mg_C06_panel_dress_v2` (N = 12) | 14,6× | S | 13714,0 | **13371,3** | −342,7 |
| `mg_C06_panel_dress_v2` | 14,6× | B | 12508,3 | **12307,6** | −200,7 |

- Bài thỏa điều kiện của đề (> 15×) thua 2/2. Bài thắng 2/2 lại dưới ngưỡng. Ở 30 s với 240–310 mảnh, `one` có thể chưa hội tụ, nên lợi thế của `big1st` ở C06 có thể chỉ là lợi thế ngân sách ngắn. Mọi lượt hợp lệ. Tín hiệu trái chiều trên 2 bài thì chưa đủ cho variant E2E.

### 3b · Mode B {0°, 180°} khóa cứng 0°: NO-GO

`probes/p4_modeb.py`: cùng `k` của `choose_p2_k`, 25 s, 1 worker mỗi nhánh, chạy song song như Phase 1A. Khóa góc Flat kiểm độc lập bằng `check_orientation_compliance`: 3/3 hợp lệ.

| Bài | L | `k` | ρ Flat | ρ p2 | Gap | Ước số bộ Flat → p2 |
|---|---:|---:|---:|---:|---:|---|
| `mg_A01_trousers_f_v2` | 12000 | 3 | 0,8389 | 0,8450 | +0,61 pp | 11 → 12 |
| `mg_B01_tee_SMLx_v2` | 13000 | 1 | 0,8550 | 0,8802 | +2,52 pp | 7 → 7 |
| `mg_C02_coat_pants_v2` | 12000 | 1 | 0,8909 | 0,9110 | +2,01 pp | 10 → 10 |

- p2 dày hơn Flat ở cả 3 bài, nhưng trên BTC60 Mode B, gap +1,6..+20 pp vẫn ra 6 thắng / 7 thua ở nhánh Wall (mục 3). Gap ρ không dự báo được thắng thua, nên không có ngưỡng "vượt mạnh" nào để dựa vào.
- "Nắp cuối rời rạc sâu hơn (2 bộ đuôi)": `cap_bump = 1` (pincap2) đã có và chạy ở 8/9 ca sát mép, nhưng thua pincap ở 8/8 (vd `765`: 6017,62 so với 6001,47). Nắp sâu hơn không giúp.
- Vì nguyên nhân thua Mode B là thuế CPU Flat (6/13) và Track W không chạy (`347`), nên một luật "chỉ bật p2 khi vượt mạnh" vẫn trả thuế Phase 1A. Đề nghị: Mode B/S tiếp tục dùng `wp21_flat_only`. Wave `mg18-v2` của đội GHA (`wp21_cleanfix` vs `wp21_flat_only`, Mode B) sẽ cho số thật.

## 6. Nhãn split và ca UNSEEN đã dùng

- **DEV30:** `set_000153`, `000650`, `000836`, `000384`, `000850`, `000649`, `000174`, `000347`, `000465`.
- **UNSEEN_BTC30:** `set_000138`, `000203`, `000765`, `000662`, `000405`, `000845`. Lưu ý một lượt `set_000153` s42 cũng mang nhãn UNSEEN trong file (mục 2.1).
- **UNSEEN đã chạy local:** `set_000765` (P1 × 2, P2 × 2, mini-smoke 60 s × 1), `set_000662` (P1 × 2). Không chỉnh tham số nào theo các ca này. Không có variant nào được tạo.
- **Bộ đo sạch đề xuất cho GHA:** chỉnh trên DEV30 + Mini Garment v2. Xác nhận một lần trên UNSEEN_BTC30 với seed chưa dùng (vd 577215, 662607). `val` giữ làm holdout cuối.

## 7. Lệnh cho đội GHA (11 acc, tùy chọn, ~14 phút/wave)

Không có variant mới. Hai wave dưới đây chỉ là chẩn đoán để quyết định bước sau. Chạy tuần tự từng `run_tag`.

```bash
# W1 — set_000153 có thật sự là ca mép? DEV30 x 5 seed wp21_cleanfix (+ tight_y của đội GHA nếu đã vào payload), giữ events.jsonl
python experiments/wallpaper_router/build_wp21_configs.py --suite confirm5 --variant wp21_cleanfix \
    --seeds 42 141421 161803 173205 271828 --run-tag wp22r2-diag-153-noise
python -m tools.gha_orchestrator prepare  --config experiments/wallpaper_router/config_confirm5.json
python -m tools.gha_orchestrator dispatch --config experiments/wallpaper_router/config_confirm5.json
python -m tools.gha_orchestrator watch    --config experiments/wallpaper_router/config_confirm5.json --interval 45

# W2 — 3b trên Mini Garment v2, chỉ Mode B (18 x 3 seed = 54 cặp); bỏ qua nếu mg18-v2 đã có Mode B
python experiments/wallpaper_router/build_wp21_configs.py --suite mini_garment --variant wp21_cleanfix \
    --base-variant wp21_flat_only --modes B --seeds 42 271828 314159 --run-tag wp22r2-mg2-modeB
python -m tools.gha_orchestrator prepare  --config experiments/wallpaper_router/config_mini_garment.json
python -m tools.gha_orchestrator dispatch --config experiments/wallpaper_router/config_mini_garment.json
python -m tools.gha_orchestrator watch    --config experiments/wallpaper_router/config_mini_garment.json --interval 45
```

Trường cần trích thêm cho lần phản biện sau: `done.best_source` và toàn bộ event Phase 3 của cả `wp21_cleanfix` lẫn `wp21_flat_only` ở Mode B (để giải vì sao Track W không chạy ở `347`).

**Tiêu chí merge commit này:** chỉ thêm `experiments/wp22_opus_r2/**` (báo cáo, probe, số đo). Không đổi hành vi solver. Unit test cũ xanh: `wallpaper_router` 9/9, `periodic_x` 5/5, `bigjump_v3` 4/4, `scripts` 18/18, mới `wp22_opus_r2` 2/2.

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
python -m unittest discover -s experiments/wp22_opus_r2 -p "test_*.py"
```

## 9. Chưa kiểm / rủi ro

- Mọi số local là Windows, 20–40 s, n = 2–12. Đây là tín hiệu cơ chế, không phải thống kê.
- P2 dùng layout tự tạo; Razor ở P2 có lợi vì dải gốc chưa siết. Trên dải đã siết sát mép như GHA, khoảng cách có thể nhỏ hơn, nhưng thứ tự 5/5 khó đảo.
- Lý do Track W không chạy ở `347` Mode B chưa xác định (thiếu log Phase 3).
- Không chạy mini-smoke cho variant vì không có variant. Mini-smoke 60 s duy nhất (`smoke/base_s271828`, `wp21_cleanfix`, 3 ca, trước khi đổi phạm vi): 3/3 hợp lệ, `gap_lb` ≥ 1,0100 mm.
