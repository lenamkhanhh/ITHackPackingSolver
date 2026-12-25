# BOLT: Xếp bộ rập lên vải

> [!IMPORTANT]
> **Branch `research/v3-lattice-bitgrid` — Hướng Big-Jump E2E mới (vượt `Resonance / Seamphony` `85,70%` trên `BTC-1000`):**
> Đọc đầy đủ phân tích, 5 điểm yếu của `Resonance`, 5 đòn cải tiến (`Exact-Snap Staggered Lattice + Y-Band DP + Target-(N+1)-First + Super-Dimer + 2-Level CPU Bit-Grid 4mm→1mm`), kiến trúc crate Rust, lộ trình 5 stage Go/No-Go và 5 Luật Đỏ tại **[docs/CLAUDE_V3_LATTICE_BITGRID_E2E.md](docs/CLAUDE_V3_LATTICE_BITGRID_E2E.md)**.
> Mọi code mới đặt riêng trong `experiments/lattice_bitgrid/`; không sửa `main`, `checker/`, hay các thư mục đóng băng.

BOLT (Block Optimization and Layout Tightening) xếp nhiều **bộ rập hoàn chỉnh** nhất lên một tấm vải trong thời gian cho phép. Mảnh được xoay theo luật đầu vào, cấm lật gương và co giãn, nằm trọn trong tấm và cách nhau ít nhất 1 mm. Bộ thiếu dù chỉ một mảnh không được tính.

[Đề thi và tài liệu BTC](https://drive.google.com/drive/folders/1qbiFZDVQR2JTLp1Ldg--HhynToMFABuj) · [Báo cáo 5.100 ca (PDF)](docs/proposal/ITHackathon_5100.pdf) · [Docs chính](https://docs.google.com/document/d/1SlCEXWrLN_4wvJboAZExR6BKYkx-PgC5nmmBeCqXxaQ/edit) · [Sổ tay Big-Jump](docs/HANDOFF_BIGJUMP.md) · [Lịch sử phát triển](docs/DEVELOPMENT.md) · [Nguồn và giấy phép](THIRD_PARTY.md)

## 1. Chạy bản nộp Chung kết (`v2.6`)

Mọi đề thi (Mode Z, B, S, mảnh tròn `radius`, tấm xoay `W > L`) dùng chung một lệnh:

```bash
python experiments/wallpaper_router/finals_solve.py input.json output.json --budget 300 --seed 42 --mode auto --tilt 0
```

Chương trình tự đọc trường `rotation` (`Z`/`B`/`S`), tự tính cận tổng số mảnh `ub × per_set`, chọn đúng biến thể đã qua kiểm chứng, rồi chấm lại đầu ra bằng `checker/checker.py` gốc (SHA-256 `532d81a2...`) và `safety.margin_audit >= 1,0001 mm`.

| Chế độ đầu vào | Điều kiện | Biến thể được chạy | Lý do chọn |
|---|---|---|---|
| **Mode Z** (`360°` tự do) | Mọi ca | `wp22_final_z` | Thắng sạch trên `BTC-1000`, `BTC60` 6 seed, `Mini Garment v2` và `RealGarment v2` Mode Z. |
| **Mode B** (`{0°, 180°}`) | Khóa `0,00°`, `ub × per_set ≤ 320` | `wp26_bs_direct` | Thắng `2W/60T/0L` (`+0,2398 pp`, hòa rút `−58,2 / −46,5 mm`) trên `RealGarment v2` qua 2 seed. |
| **Mode B** (`{0°, 180°}`) | Khóa `0,00°`, `ub × per_set > 320` | `wp22_final_z` | Tránh hồi quy nhánh `macro` trên bài kiểu BTC nhiều bộ. |
| **Mode S** (`{0°}`) | Khóa `0,00°`, `ub × per_set ≤ 320` | `wp26_bs_direct` | Thắng `3W/59T/0L` (`+0,4184 pp`, hòa rút `−16,1 / −26,1 mm`) trên `RealGarment v2` qua 2 seed. |
| **Mode S** (`{0°}`) | Khóa `0,00°`, `ub × per_set > 320` | `wp21_flat_only` | Không chạy wallpaper hay macro khi `0°` cố định và nhiều bộ. |
| **Mode B / S** | BTC cho nghiêng canh sợi `--tilt 1` hoặc `2` | `wp22_flat_tilt1` / `wp22_flat_tilt2` | `+1,5021 pp` (`27W/0L`) trên `DEV30` Mode S và `+0,6815 pp` trên Mode B khi cho `±2°`. |

**Kiểm tra đóng gói trên Linux 3-CPU** ([report_finals_smoke_5cases.json](results/wallpaper_router/report_finals_smoke_5cases.json), `budget=300s`, seed `42`): cả **5/5 ca** thoát mã `0`, qua `checker.py`, qua `margin_audit` (`gap ≥ 1,0100 mm`), đúng luật góc và xong trong `272,9` đến `283,5` giây:

- `mode_z_poly` (`6000×1500`): `wp22_final_z`, `8` bộ, phủ `79,65%`.
- `mode_b_poly` (`9000×1800`): `wp26_bs_direct`, `9` bộ, phủ `82,40%`, `ori_ok 72/72`.
- `mode_s_poly` (`15000×1450`): `wp26_bs_direct`, `9` bộ, phủ `75,07%`, `ori_ok 99/99`.
- `circle_radius` (`6000×1500`): `wp22_final_z`, `9` bộ, phủ `86,72%`, `gap=1,0100 mm`.
- `w_gt_l_rot` (`1450×6000`, tấm xoay `W > L`): `wp22_final_z`, `13` bộ, phủ `84,67%`.

## 2. Kết quả kiểm chứng chính

### 2.1. Bản Chung kết 300 giây (`v2.6`, 3 CPU, GitHub Actions)

Mỗi ca chạy đối chứng theo cặp trên cùng runner Linux 3-CPU, chấm lại bằng `checker.py` gốc và ngưỡng khe nội bộ `≥ 1,0001 mm`.

| Bộ test | Cấu hình so sánh | Cặp / Ca | W / T / L (thua ≥2) | Δ bộ | Độ phủ đối chứng → mới | Δ phủ và độ tin cậy | Báo cáo |
|---|---|---:|---:|---:|---:|---|---|
| **BTC-1000** (seed `42`) | `wp22_final_z` vs `V1-300s` | 1.000 | `112 / 855 / 33` (`0`) | `+79` *(19.379 → 19.458)* | `83,6138% → 83,9298%` | `+0,3160 pp`, CI95 `[+0,213; +0,420]`, `P>0=100%`, dương 4/4 split | [JSON](results/wallpaper_router/report_wp22_final_z_btc1000_s42.json) · [Rows](results/wallpaper_router/rows_wp22_final_z_btc1000_s42.jsonl) |
| **BTC60 × 6 seed** | `wp22_final_z` vs `V1-300s` | 359 | `44 / 305 / 10` (`0`) | `+34` | `83,7885% → 84,2079%` | `+0,4194 pp`, CI95 `[+0,242; +0,604]`, `P>0=100%`, dương 6/6 seed | [JSON](results/wallpaper_router/report_wp22_final_z_btc60_6seed.json) |
| **Mini Garment v2** (Mode Z) | `wp22_final_z` vs `wp21_flat_only` | 54 | `3 / 51 / 0` (`0`) | `+3` | `83,1777% → 83,5558%` | `+0,3780 pp` (`P>0=95,5%`), hòa rút `−61,9 mm` | [JSON](results/wallpaper_router/report_mg18_v2_suite.json) |
| **Mini Garment v2** (Mode B khóa `0°`) | `wp22_final_z` vs `wp21_flat_only` | 54 | `7 / 46 / 1` (`0`) | `+6` | `80,9092% → 81,7166%` | `+0,8075 pp`, CI95 `[+0,119; +1,574]`, Group C `6W/0L` | [JSON](results/wallpaper_router/report_mg18_v2_suite.json) |
| **RealGarment v2** (Mode Z, 2 seed) | `wp22_final_z` vs `V1-300s` | 62 | `3 / 58 / 1` (`0`) | `+2` *(528 → 530)* | `82,5766% → 82,8808%` | `+0,3042 pp` (`P>0=87,6%`), nhóm `rg` `2W/40T/0L (+0,4491 pp)` | [JSON](results/wallpaper_router/report_wp22_final_z_rg2_z_vs_v1_62pairs.json) |
| **RealGarment v2** (Mode S khóa `0°`, 2 seed) | `wp26_bs_direct` vs `wp21_flat_only` | 62 | `3 / 59 / 0` (`0`) | `+3` | `74,48% → 74,90%` | `+0,4184 pp`, `0L`, `62/62 ori_ok`, hòa rút `−16,1 / −26,1 mm` | [s42](results/wallpaper_router/report_wp26_bs_direct_rg2.json) · [s271828](results/wallpaper_router/report_wp26_bs_direct_rg2_s271828.json) |
| **RealGarment v2** (Mode B khóa `0°/180°`, 2 seed) | `wp26_bs_direct` vs `wp22_final_z` | 62 | `2 / 60 / 0` (`0`) | `+2` | `79,88% → 80,12%` | `+0,2398 pp`, `0L`, `62/62 ori_ok`, hòa rút `−58,2 / −46,5 mm` | [s42](results/wallpaper_router/report_wp26_bs_direct_rg2.json) · [s271828](results/wallpaper_router/report_wp26_bs_direct_rg2_s271828.json) |
| **DEV30 Tilt `±2°`** (Mode S) | `wp22_flat_tilt2` vs `wp21_flat_only` | 90 | `27 / 63 / 0` (`0`) | `+27` | `76,5240% → 78,0261%` | `+1,5021 pp`, CI95 `[+0,977; +2,098]`, `P>0=100%`, `90/90 ori_ok` | [JSON](results/wallpaper_router/report_wp22_tilt_bs_dev30.json) |
| **DEV30 Tilt `±2°`** (Mode B) | `wp22_flat_tilt2` vs `wp21_flat_only` | 90 | `17 / 71 / 2` (`0`) | `+15` | `80,3864% → 81,0680%` | `+0,6815 pp`, CI95 `[+0,311; +1,082]`, `P>0=99,98%`, `90/90 ori_ok` | [JSON](results/wallpaper_router/report_wp22_tilt_bs_dev30.json) |

Toàn bộ các ca chạy trên `BTC-1000`, `BTC60`, `Mini Garment v2` và `RealGarment v2` đều đạt 0 lỗi hình học, 0 quá giờ và 100% đúng luật xoay. Riêng `BTC-1000` so với bản Vòng loại `120s` (`19.236` bộ, `83,0177%`) tăng `+222` bộ (`+0,9121 pp`).

### 2.2. Mốc Vòng loại 120 giây (`HYBRID V1 time-guard`, 5.100 ca)

Một lượt mỗi ca, seed `42`, 3 CPU, giới hạn 120 giây. Dữ liệu vòng loại giữ nguyên để đối chiếu với báo cáo cũ.

| Tập | Ca | Hợp lệ đúng hạn | Tổng bộ | Độ phủ TB |
|---|---:|---:|---:|---:|
| BTC | 1.000 | 1.000 | 19.236 | 83,018% |
| BoundStress | 1.000 | 1.000 | 37.978 | 77,984% |
| Syn-Morph | 1.000 | 1.000 | 17.683 | 76,686% |
| Syn-Adv | 2.000 | 2.000 | 34.920 | 62,140% |
| Syn-Disk | 100 | 100 | 1.969 | 81,283% |
| **Toàn bộ** | **5.100** | **5.100** | **111.786** | **72,568%** |

Chi tiết từng tập: [full5100](results/hybrid/full5100/README.md) · [guard1000](results/hybrid/guard1000/README.md) · [full5010](results/hybrid/full5010/REPORT.md). Lệnh tái hiện bản `120s` đóng băng:

```bash
python experiments/hybrid_v1/run.py --verify-only --variant time-guard
python experiments/hybrid_v1/run.py --prepare-runtime
python experiments/hybrid_v1/run.py --input bench/data/btc/set_000000.json --output out.json --variant time-guard
python checker/checker.py --input bench/data/btc/set_000000.json --output out.json
```

Kiểm lại số liệu đã lưu mà không chạy solver:

```bash
python results/hybrid/verify.py
python results/hybrid/guard1000/verify.py
```

## 3. Cách thuật toán hoạt động (`BOLT-Z-WALLPAPER v2.6`)

Lõi xếp hình dùng `spyrrow v0.10.0` (`sparrow b8ef0331`, biên dịch `--release --features simd`) kèm bản vá Rust sạch cho tuần hoàn trục X (`periodic.rs`, `periodic_p2.rs`) mà không sửa `jagua-rs`. Trên dải vải cấm lật gương (`det = +1`), hình học 2D chỉ có đúng **2 nhóm đối xứng Frieze 1D dọc trục X**: `p1` (tịnh tiến thuần túy) và `p2` (xoay `180°` xen kẽ quanh trục `y = W/2`).

```mermaid
flowchart LR
    A["Input JSON (L, W, rotation, pieces)"] --> B["finals_solve.py Router"]
    B -->|"Z or (B locked, ub*pcs > 320)"| C["wp22_final_z (Flat + p1 + p2)"]
    B -->|"B/S locked, ub*pcs <= 320"| D["wp26_bs_direct (Direct + Slates)"]
    B -->|"S locked, ub*pcs > 320"| E["wp21_flat_only (Flat only)"]
    B -->|"B/S with --tilt 1 or 2"| F["wp22_flat_tilt1 / tilt2"]
    C --> G["Phase 3: OptCut + ExplPin + Track B/A + Razor"]
    D --> G
    E --> G
    F --> G
    G --> H["Phase 4: HiGHS SLP + checker.py + margin_audit"]
```

Các giai đoạn trong ngân sách 300 giây:

1. **Quick Baseline (`0–3s`):** Dựng nhanh 1 bộ để luôn có nghiệm hợp lệ an toàn trên đĩa.
2. **Phase 1A (`3–68s`, `65s × 3 CPU`):**
   - Mode Z (`wp22_final_z`): chạy song song 3 hình học gồm `Flat(guess)`, `p1(k_p1)` (3 bản sao `[-P, 0, +P]`) và `p2(k_p2)` (5 bản sao `m ∈ {-2..+2}`).
   - Mode B/S khóa góc nhỏ (`wp26_bs_direct`): thay nhánh yếu bằng dựng trực tiếp `target_n` bộ không đường nối để bỏ hẳn phần vải thừa ở ranh giới tile.
3. **Phase 1B (`68–96s`, `28s × 3 CPU`):**
   - Mode Z: nén xoay liên tục `360°` cho cả `[Flat, p1, p2]` rồi đo mật độ thực.
   - Mode B/S khóa góc nhỏ: chạy thêm biến thể **pair slates** cố định góc (ghép cặp 2 mảnh lõm lớn hợp lệ ở `0°` hoặc `0°/180°`, giải rã đại số rồi nén lại).
4. **Phase 2 (`96–176s`, `80s × 3 CPU`):** Dồn 2 lõi cho đối xứng thắng (`p1` hoặc `p2`) và 1 lõi dựng mảnh dư (`rem_rebuild_quick` sửa lỗi tile dư `quick1`); nếu nhánh phẳng hơn thì chạy `Flat` sâu + ghép `2k`. Ở `wp26_bs_direct`, dồn 2 lõi dựng trực tiếp `target_n` bộ.
5. **Phase 3 (`176–290s`):** Cắt dải tối ưu bằng minimax `φ*` (`OptCut`, trên `[0, P)` cho `p1` và `[0, 2P)` cho `p2`), khóa cứng lõi tuần hoàn `0,000 mm` drift rồi làm phẳng 2 đầu có exploration cục bộ (`ExplPin` + `tight_y_rescue`), sau đó chạy Track B (tan mối nối), Track A (dải rời rạc) và nén mịn (Razor Rescue). Có `safe_deadline` để không vượt 300 giây.
6. **Phase 4 (`290–294,5s`):** Chạy HiGHS SLP vi chỉnh `(dx, dy, dθ)` đồng thời khi dải `N+1` chỉ còn dư `≤ 18 mm`.

**Ghi chú về trần vật lý (`DEV30`):** Trung bình 1 bộ rập chiếm `5,57%` tấm vải, nên lấy phần nguyên số bộ làm mất tự nhiên khoảng `2,78%` bất kể mật độ lõi. Ngay cả khi cả 30 ca đạt mật độ lõi `90%`, trung bình bộ nguyên cũng chỉ là `87,05%`. Trong chiến dịch `BTC-1000`, mật độ lõi của `wp22_final_z` đã đạt trung bình `87,10%`. Riêng trên `DEV30`, 3 family đã phá trần Oracle 660 lượt cũ: `set_000650` (`16 → 17`, `90,09%`), `set_000384` (`18 → 19`, `84,19%`), `set_000465` (`34 → 35`, `88,14%`).

## 4. Bảng Go / No-Go toàn bộ các hướng 300 giây đã thử

Bảng này lưu cả hướng giữ lại lẫn hướng đã loại để tránh lặp lại thí nghiệm cũ.

| Hướng | Nơi lưu mã | Kết quả đo đối chứng | Quyết định |
|---|---|---|---|
| Periodic-X `p1` + `ExplPin` | [experiments/periodic_x/](experiments/periodic_x/) | `v2b/v2d`: `3W/26T/1L` (`+0,396 pp`), `ExplPin` cắt `−60` đến `−193 mm` | **Giữ** (lõi `wp22_final_z`) |
| Alternating `p2` 5-copy + `OptCut φ*` | [experiments/bigjump_v3/](experiments/bigjump_v3/) | Hơn mật độ `p1` trên `16/29` family `DEV30`; `OptCut` cắt tới `−104 mm` | **Giữ** (lõi `wp22_final_z`) |
| `tight_y_rescue` + `rem_rebuild_quick` + `safe_deadline` | [trial_wallpaper.py](experiments/wallpaper_router/trial_wallpaper.py) | Xóa `30/30` lỗi trần `p2`, vá tile dư `quick1`, `0` quá giờ trên 1.000 ca BTC | **Giữ** (`wp22_final_z`) |
| Grainline Tilt `±1° / ±2°` | [report_wp22_tilt_bs_dev30.json](results/wallpaper_router/report_wp22_tilt_bs_dev30.json) | `DEV30` Mode S `+1,5021 pp` (`27W/0L`), Mode B `+0,6815 pp` | **Giữ** (chỉ bật bằng `--tilt 1\|2`) |
| `wp26_bs_direct` (`Direct` + `Fixed-Angle Slates`) | [wallpaper_lib.py](experiments/wallpaper_router/wallpaper_lib.py) | `RG2` 2 seed: `5W/119T/0L` (`+0,329 pp`, S `+0,418`, B `+0,240`). `DEV30` Mode S (`macro`): `1W/56T/3L` (`−0,132 pp`) | **Giữ có cổng `ub × per_set ≤ 320`** |
| `fixed_box.rs` (khóa khung `[0, 6000]`) | [experiments/bigjump_v3/fixed_box.rs](experiments/bigjump_v3/fixed_box.rs) | `0 / 33` ca hội tụ ([JSON](results/wallpaper_router/report_bigjump34_dev30.json)) | **Bác bỏ** |
| `wp3_router_direct_smalln` (Mode Z) | [wallpaper_lib.py](experiments/wallpaper_router/wallpaper_lib.py) | Trên `DEV30`, `target_n × per_set` rơi vào `252–420`, không hơn `wp2` ([JSON](results/wallpaper_router/report_wallpaper_v1_dev30.json)) | **Opt-in** |
| `wp21_multistart` (`2×32s` + `rem_tax`) | [report_wp21_confirm5_150pairs.json](results/wallpaper_router/report_wp21_confirm5_150pairs.json) | 5 seed `DEV30`: `11W/130T/9L` (`+0,034 pp`, `P>0=60,7%`) | **Bác bỏ** |
| `wp22_bigfirst` (Two-Stage Big-First) | [report_wp22_opus_r2_and_ablations.json](results/wallpaper_router/report_wp22_opus_r2_and_ablations.json) | Group C `Mini Garment v2`: `1W/33T/2L` (`−0,166 pp`) | **Bác bỏ** |
| `wp22_cavity` (Cavity Ruin-and-Recreate) | [experiments/wp22_opus_r2/](experiments/wp22_opus_r2/) | H2H `0W/12T/0L`, `0/11` lần sửa ngắn hơn | **Bác bỏ** |
| `wp23_p3smart` (tinh chỉnh Phase 3) | [report_wp23_p3smart_v2_btc60.json](results/wallpaper_router/report_wp23_p3smart_v2_btc60.json) | H2H vs `wp22_final_z`: `3W/114T/3L` (`+0,022 pp`) | **Opt-in** |
| `wp23_cc_z` / `p33` / `p33x` (Rust `continuous_compact.rs`) | [experiments/wp23_opus_rust/](experiments/wp23_opus_rust/) | `p33` `BTC60`: `7W/111T/2L` (`DEV30 +6`, `UNSEEN30 −1`); `MG2`: `Z 1/52/1`, `B 0/52/2` ([REPORT](experiments/wp23_opus_rust/REPORT.md)) | **Opt-in** |
| `wp24_bj_div` (đa dạng pool + nới tầm bộ lớn) | [report_wp24_bj_div_btc60.json](results/wallpaper_router/report_wp24_bj_div_btc60.json) | H2H `BTC60`: `6W/107T/7L` (`−0,085 pp`, `P>0=23,4%`), hòa `−6,04 mm` | **Opt-in** |
| `wp25_geonest_unpin` (GeoNest *arXiv:2609.38863*) | [report_wp25_geonest_btc60.json](results/wallpaper_router/report_wp25_geonest_btc60.json) | `BTC60`: `3W/115T/2L` (`+0,033 pp`); `RG2`: `1W/91T/1L` (`+0,087 pp`), `0` thắng trực tiếp ([RG2 JSON](results/wallpaper_router/report_wp25_geonest_rg2_93pairs.json)) | **Opt-in** |
| `wp26_fine_angle` (học góc Phase 1B cho Phase 2) | [report_wp26_fine_angle_btc60.json](results/wallpaper_router/report_wp26_fine_angle_btc60.json) | `BTC60`: `5W/109T/6L` (`−0,039 pp`, `P>0=36,3%`), hòa `−5,33 mm` | **Opt-in** |

<details>
<summary>Lịch sử nghiên cứu giai đoạn 120 giây (PackingSolver → G2 → M1 → HYBRID V1)</summary>

| Phương án | Hạn mỗi ca | Hợp lệ đúng hạn | Tổng bộ (BTC-1000) | Độ phủ TB |
|---|---:|---:|---:|---:|
| PackingSolver gốc + lớp thử số bộ | 120 s | 1.000 | 17.842 | 77,1702% |
| G2 (ghép khối) | 120 s | 1.000 | 18.952 | 81,7870% |
| HYBRID V1 gốc | 120 s | 999 | 19.217 | 82,9629% |
| HYBRID V1 `time-guard` (mốc vòng loại) | 120 s | 1.000 | 19.236 | 83,0177% |
| HYBRID V1 kéo dài mốc | 300 s | 1.000 | 19.379 | 83,6138% |

Tài liệu chi tiết và đối chiếu: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md), [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md), [docs/research/bolt300/BOLT_300S_TONG_HOP.md](docs/research/bolt300/BOLT_300S_TONG_HOP.md), [docs/research/bolt300/BTC_FRONTIER.pdf](docs/research/bolt300/BTC_FRONTIER.pdf), [results/ps_g2_btc1000/README.md](results/ps_g2_btc1000/README.md). Các branch cũ đã được lưu bằng Git tag `archive/2026-12-18/*` và `archive/2026-12-25/*` trước khi dọn.

</details>

## 5. Dữ liệu, luật kiểm định và bộ test

- **BTC:** `1.000` ca gốc (`6.000 × 1.500 mm`), tập phát triển `BTC60` = `DEV30` + `UNSEEN_BTC30` (giữ nguyên `bench/data/val/` và `bench/data/locked/` không đụng vào).
- **Mini Garment v2:** `18` ca rập may thật từ GarmentCode tại [bench/data/mini_garment/](bench/data/mini_garment/), qua 8/8 cổng kiểm định (`L = 12–14 m`, `ub = 8..16`).
- **RealGarment v2:** `93` ca rập công nghiệp (`31 Z / 31 B / 31 S`, gồm `62` ca nâng cấp từ [RealGarment-100](RealGarment-100/), `25` ca CAD FreeSewing 4.10.2, `6` ca nội thất/túi xách, `7` ca mảnh tròn `radius`, 17 khổ cuộn nhà máy `W=1100..1800, L=6000..15000`) tại [bench/data/realgarment_v2/](bench/data/realgarment_v2/), qua 5/5 cổng kiểm định.
- **Chính sách dữ liệu:** Các tập tổng hợp cũ (NestBench, stress nhân tạo) đã ngừng dùng cho việc chọn bản Chung kết.
- **Checker bất biến:** `checker/checker.py` giữ nguyên SHA-256 `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`, kiểm thêm `safety.margin_audit >= 1,0001 mm` và kiểm góc xoay độc lập cho Mode B/S.

Chạy toàn bộ bộ test local (không chạy benchmark 300s trên laptop):

```bash
python -m pytest -q experiments/wallpaper_router experiments/wp23_opus_rust scripts/test_mini_garment.py scripts/test_realgarment_v2.py
```

Kết quả ở bản `v2.6`: `468 passed, 4 skipped`.

## 6. Hạ tầng GitHub Actions

Bộ điều phối nằm tại [tools/gha_orchestrator/](tools/gha_orchestrator/) (đóng gói manifest SHA-256, mã hóa AES-256-CBC qua secret `MVP_ARTIFACT_KEY`, chạy watcher nền, không lưu token trong repo). Đội tài khoản sống hiện có **8 tài khoản (142 slot/wave)**:

- **6 tài khoản core (`120` slot, dùng mặc định cho mọi wave ≤ 120 job):** `lenamkhanhh`, `KenGieth`, `lenamkhanh070820072-cloud`, `thegayaic-cpu`, `user07080403-lab`, `wibulord2k7`.
- **2 tài khoản phụ (`+22` slot khi wave 121–142 job):** `khanhdz36667` (`11`), `Nhan-cpp` (`11`).
- **3 tài khoản tạm tắt Actions (không dùng):** `huypham1042007-alt`, `KhangCloudOps`, `SkyHappyyy`.

Mỗi thời điểm chỉ chạy một wave, xong `watch` mới gửi wave kế tiếp.

## 7. Cấu trúc kho mã

| Đường dẫn | Vai trò |
|---|---|
| [experiments/wallpaper_router/](experiments/wallpaper_router/) | Solver Chung kết `v2.6`, entrypoint `finals_solve.py`, router, smoke runner và unit test |
| [experiments/periodic_x/](experiments/periodic_x/) | Engine Rust Periodic-X `p1` và Pinned-Core End-Cap Flattener |
| [experiments/bigjump_v3/](experiments/bigjump_v3/) | Engine Rust Periodic-X `p2` 5-copy và `fixed_box.rs` (đã loại) |
| [experiments/bolt_z300/](experiments/bolt_z300/) | Nền `BOLT-Z300` (tile library, Viterbi DP, HiGHS SLP, orientation policy) |
| [experiments/wp22_opus_r2/](experiments/wp22_opus_r2/), [experiments/wp23_opus_rust/](experiments/wp23_opus_rust/) | Nghiên cứu cộng tác vòng 2 và vòng 3 (giữ làm tham chiếu và kiểm chứng opt-in) |
| [experiments/hybrid_v1/](experiments/hybrid_v1/) | Gói đóng băng bản `120s` dùng cho báo cáo vòng loại |
| [results/wallpaper_router/](results/wallpaper_router/) | Toàn bộ JSON báo cáo GHA của chiến dịch `v2.x` và smoke test `5/5` |
| [results/hybrid/](results/hybrid/), [results/ps_g2_btc1000/](results/ps_g2_btc1000/) | Kết quả vòng loại `5.100` ca và đối chứng PackingSolver vs G2 |
| [bench/data/realgarment_v2/](bench/data/realgarment_v2/), [bench/data/mini_garment/](bench/data/mini_garment/) | Hai bộ rập may thật đã qua kiểm định |
| [RealGarment-100/](RealGarment-100/) | Bộ 100 ca CAD gốc (PR #8) |
| [checker/](checker/), [solver/](solver/) | Checker chính thức (không sửa) và bộ giải mặc định lịch sử |
| [tools/gha_orchestrator/](tools/gha_orchestrator/) | Bộ điều phối GitHub Actions đa tài khoản |
| [docs/](docs/) | Handoff, brief nghiên cứu, báo cáo và lịch sử dọn kho |

Repo private của team. BOLT dùng tối ưu hình học và tìm kiếm heuristic, không dùng ML, DL hay RL.
