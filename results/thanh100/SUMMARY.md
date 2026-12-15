# THANH100 Benchmark Summary (`default` vs `legacy`)

- **Code solver**: `main` tại commit `fa10601` (`default`: `python solver/solve.py`, `legacy`: `python solver/solve_legacy.py`).
- **Dữ liệu**: 100 ca cố định (`THANH100_CASES.json`, 21 nhóm) từ `ChiThanh-07/IT-Hackathon-2026` tại commit `dc26d6e` (`dc26d6e65710f26633b783b8ed2b14dff08260e1`).
- **Kiểm tra đầu vào trước khi chạy**: `checker/validate_inputs.py` đạt **100/100 hợp lệ, 0 trùng lặp** ([run 49596314090](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49596314090)).
- **Cấu hình chạy ghép cặp**: cùng runner Ubuntu 24.04 cho mỗi ca, seed `42`, pin `3 CPU`, budget cứng `120 s`, checker gốc + `margin_audit` ≥ `1,0001 mm`, đảo thứ tự chạy theo `case_idx % 2`.
- **Các lượt chạy Actions (6 repo `geo-sweeps`, `source_ref` = `a8188c6`)**:
  - `lenamkhanhh/geo-sweeps` (24 ca): [49596632593](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49596632593)
  - `wibulord2k7/geo-sweeps` (24 ca): [49596642007](https://github.com/wibulord2k7/geo-sweeps/actions/runs/49596642007)
  - `KenGieth/geo-sweeps` (24 ca): [49596652286](https://github.com/KenGieth/geo-sweeps/actions/runs/49596652286)
  - `thegayaic-cpu/geo-sweeps` (10 ca): [49596662503](https://github.com/thegayaic-cpu/geo-sweeps/actions/runs/49596662503)
  - `lenamkhanh070820072-cloud/geo-sweeps` (10 ca): [49596673245](https://github.com/lenamkhanh070820072-cloud/geo-sweeps/actions/runs/49596673245)
  - `user07080403-lab/geo-sweeps` (8 ca): [49596684705](https://github.com/user07080403-lab/geo-sweeps/actions/runs/49596684705)

## 1. Tổng mỗi bản (100 ca)

| Bản | Tổng bộ (`n`) | Độ phủ TB | Hợp lệ (`valid` & margin ≥ 1,0001 mm) | Crash | Timeout | Wall p50 (s) | Wall p99 (s) | Wall max (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `default` (`solve.py`) | **1,639** | 66.10% | 100/100 | 0 | 0 | 98.14 | 102.48 | 103.18 |
| `legacy` (`solve_legacy.py`) | **1,358** | 58.23% | 100/100 | 0 | 0 | 89.87 | 91.17 | 91.31 |

- Tổng cận diện tích trên 100 ca: `ΣU = 2,462` bộ (`default` đạt 66.57% tổng `U`, `legacy` đạt 55.16% tổng `U`).

## 2. Δ ghép cặp (`default − legacy`)

| Chỉ số | Giá trị |
| --- | --- |
| Tổng Δ bộ (`default − legacy`) | **+281** bộ |
| Khoảng tin cậy 95% bootstrap theo ca (10.000 lần, seed 0) | **[+179.0, +387.0]** bộ |
| Δ độ phủ trung bình | **+7.88 pp** (95% CI: [+4.81, +11.05] pp) |
| Thắng / Hòa / Thua (theo số bộ `n`) | **38 / 41 / 21** |

## 3. Bảng theo nhóm (21 nhóm)

| Set | Nhóm (`class`) | Số ca | `default` hợp lệ | `default` độ phủ TB | `default` tổng bộ | `default` ca tệ nhất | `legacy` hợp lệ | `legacy` độ phủ TB | `legacy` tổng bộ | `legacy` ca tệ nhất | Δ bộ (`def−leg`) |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- | ---: |
| `Gen_test` | `ANTI_SOLVER_TRAPS` | 5 | 5/5 | 71.57% | 122 | `gen_0953.json` (22/35, 62.6%) | 5/5 | 46.41% | 75 | `gen_0887.json` (8/35, 22.2%) | +47 |
| `Gen_test` | `CONCAVE_HOST_GUEST` | 5 | 5/5 | 69.78% | 130 | `gen_0276.json` (21/32, 64.0%) | 5/5 | 31.89% | 59 | `gen_0320.json` (10/39, 25.6%) | +71 |
| `Gen_test` | `HIGH_VERTEX_CURVED` | 5 | 5/5 | 76.91% | 36 | `gen_0056.json` (8/10, 74.4%) | 5/5 | 74.19% | 35 | `gen_0033.json` (5/7, 67.9%) | +1 |
| `Gen_test` | `LONG_THIN_SLIVERS_INTERLOCK` | 5 | 5/5 | 71.84% | 43 | `gen_0695.json` (6/8, 67.8%) | 5/5 | 75.30% | 45 | `gen_0742.json` (7/9, 71.3%) | -2 |
| `Gen_test` | `MICRO_FRAGMENTS` | 5 | 5/5 | 86.31% | 145 | `gen_0426.json` (17/20, 83.6%) | 5/5 | 86.84% | 146 | `gen_0426.json` (17/20, 83.6%) | -1 |
| `Gen_test` | `MULTI_SCALE_CIRCLES` | 5 | 5/5 | 78.38% | 54 | `gen_0210.json` (9/11, 76.7%) | 5/5 | 76.67% | 53 | `gen_0210.json` (8/11, 68.2%) | +1 |
| `Gen_test` | `OBLIQUE_TILTED_NON_ORTHO` | 5 | 5/5 | 71.82% | 82 | `gen_0611.json` (12/17, 69.2%) | 5/5 | 78.48% | 90 | `gen_0542.json` (9/12, 73.3%) | -8 |
| `Gen_test` | `WEIRD_STAR_ORGANIC_HYBRID` | 5 | 5/5 | 66.04% | 55 | `gen_0861.json` (4/6, 62.1%) | 5/5 | 62.96% | 50 | `gen_0791.json` (14/28, 49.2%) | +5 |
| `Gen_test_2` | `DPV_MANY_TYPES_NFP_EXPLOSION` | 8 | 8/8 | 61.30% | 139 | `dpv_0751.json` (17/30, 56.2%) | 8/8 | 40.26% | 91 | `dpv_0751.json` (10/30, 33.0%) | +48 |
| `Gen_test_2` | `DPV_NON_90_ANGLE_TRAP` | 6 | 6/6 | 66.89% | 101 | `dpv_0130.json` (12/19, 60.9%) | 6/6 | 52.83% | 76 | `dpv_0124.json` (7/29, 24.1%) | +25 |
| `Gen_test_2` | `DPV_OUTWARD_SIMPLIFY_SERRATION` | 6 | 6/6 | 35.27% | 38 | `dpv_0450.json` (8/27, 28.7%) | 6/6 | 44.03% | 45 | `dpv_0450.json` (8/27, 28.7%) | -7 |
| `Gen_test_2` | `DPV_POLYLABEL_THIN_CAVITY_TRAP` | 6 | 6/6 | 43.55% | 77 | `dpv_0649.json` (11/28, 38.9%) | 6/6 | 21.17% | 38 | `dpv_0649.json` (5/28, 17.7%) | +39 |
| `Gen_test_2` | `LNK_82PCT_DENSITY_CLIFF` | 6 | 6/6 | 43.61% | 128 | `lnk_0035.json` (19/48, 39.1%) | 6/6 | 22.09% | 65 | `lnk_0035.json` (10/48, 20.6%) | +63 |
| `Gen_test_2` | `LNK_DIRECT_TRIG_HIGH_VERTEX` | 6 | 6/6 | 57.42% | 50 | `lnk_0430.json` (7/15, 45.8%) | 6/6 | 58.88% | 52 | `lnk_0430.json` (7/15, 45.8%) | -2 |
| `Gen_test_2` | `LNK_LONG_THIN_SWARM_360` | 6 | 6/6 | 75.85% | 159 | `lnk_0980.json` (15/21, 68.9%) | 6/6 | 82.02% | 171 | `lnk_0980.json` (17/21, 78.1%) | -12 |
| `Gen_test_2` | `LNK_MULTI_SCALE_CIRCLES_CONCAVE` | 6 | 6/6 | 68.76% | 87 | `lnk_0620.json` (13/20, 63.8%) | 6/6 | 56.22% | 73 | `lnk_0620.json` (8/20, 39.3%) | +14 |
| `gen_circle_test` | `BIMODAL_LARGE_TINY` | 2 | 2/2 | 78.00% | 14 | `circle_0026.json` (7/9, 76.0%) | 2/2 | 78.00% | 14 | `circle_0026.json` (7/9, 76.0%) | +0 |
| `gen_circle_test` | `MICRO_SWARM_HIGH_QTY` | 2 | 2/2 | 81.87% | 75 | `circle_0087.json` (40/50, 79.5%) | 2/2 | 81.87% | 75 | `circle_0087.json` (40/50, 79.5%) | +0 |
| `gen_circle_test` | `MULTI_SCALE_APOLLONIAN` | 2 | 2/2 | 85.00% | 46 | `circle_0044.json` (9/10, 84.6%) | 2/2 | 85.00% | 46 | `circle_0044.json` (9/10, 84.6%) | +0 |
| `gen_circle_test` | `NEAR_W_GAP_TRAPS` | 2 | 2/2 | 82.36% | 25 | `circle_0077.json` (6/7, 77.9%) | 2/2 | 82.36% | 25 | `circle_0077.json` (6/7, 77.9%) | +0 |
| `gen_circle_test` | `UNIFORM_HEX_PACKING` | 2 | 2/2 | 77.11% | 33 | `circle_0019.json` (16/21, 75.4%) | 2/2 | 79.47% | 34 | `circle_0002.json` (17/21, 78.9%) | -1 |

## 4. Danh sách mọi ca có vấn đề

Tiêu chí: không hợp lệ, crash, timeout, ra `0` bộ khi `U ≥ 1`, hoặc độ phủ `< 50%`.

- **Tổng quan**: `0` ca không hợp lệ, `0` crash, `0` timeout, `0` ca ra 0 bộ (với cả hai bản). Toàn bộ **59 lượt** có vấn đề (**19** lượt của `default`, **40** lượt của `legacy`) đều là **độ phủ `< 50%`**.

### 4.1. `default` (19 lượt)

| # | Set | Nhóm | File | Vấn đề | `n/U` | Độ phủ | Wall (s) | Lý do đọc từ log |
| ---: | --- | --- | --- | --- | ---: | ---: | ---: | --- |
| 12 | `Gen_test_2` | `DPV_OUTWARD_SIMPLIFY_SERRATION` | `dpv_0327.json` | util<50% | 7/17 | 40.20% | 60.41 | source=baseline; C1 vòng 1 hết 59.8s không tìm được nghiệm cải thiện/hợp lệ (c2=0s, c3=0s, c1_ext=False) |
| 13 | `Gen_test_2` | `DPV_OUTWARD_SIMPLIFY_SERRATION` | `dpv_0341.json` | util<50% | 6/18 | 31.73% | 60.37 | source=baseline; C1 vòng 1 hết 59.8s không tìm được nghiệm cải thiện/hợp lệ (c2=0s, c3=0s, c1_ext=False) |
| 14 | `Gen_test_2` | `DPV_OUTWARD_SIMPLIFY_SERRATION` | `dpv_0372.json` | util<50% | 7/19 | 35.32% | 60.24 | source=baseline; C1 vòng 1 hết 59.9s không tìm được nghiệm cải thiện/hợp lệ (c2=0s, c3=0s, c1_ext=False) |
| 15 | `Gen_test_2` | `DPV_OUTWARD_SIMPLIFY_SERRATION` | `dpv_0450.json` | util<50% | 8/27 | 28.67% | 60.16 | source=baseline; C1 vòng 1 hết 59.9s không tìm được nghiệm cải thiện/hợp lệ (c2=0s, c3=0s, c1_ext=False) |
| 16 | `Gen_test_2` | `DPV_OUTWARD_SIMPLIFY_SERRATION` | `dpv_0462.json` | util<50% | 5/14 | 35.56% | 60.26 | source=baseline; C1 vòng 1 hết 59.9s không tìm được nghiệm cải thiện/hợp lệ (c2=0s, c3=0s, c1_ext=False) |
| 17 | `Gen_test_2` | `DPV_OUTWARD_SIMPLIFY_SERRATION` | `dpv_0497.json` | util<50% | 5/12 | 40.15% | 60.21 | source=baseline; C1 vòng 1 hết 59.9s không tìm được nghiệm cải thiện/hợp lệ (c2=0s, c3=0s, c1_ext=False) |
| 19 | `Gen_test_2` | `DPV_POLYLABEL_THIN_CAVITY_TRAP` | `dpv_0555.json` | util<50% | 14/35 | 39.73% | 98.81 | source=c2_blocks (c1_r1=57.7s, c2=0.7s, c1_r2=38.7s, c3_ran=False); không cải thiện thêm vượt 50% (n=14/35) |
| 20 | `Gen_test_2` | `DPV_POLYLABEL_THIN_CAVITY_TRAP` | `dpv_0629.json` | util<50% | 12/26 | 44.76% | 97.71 | source=c2_blocks (c1_r1=58.3s, c2=0.3s, c1_r2=38.1s, c3_ran=False); không cải thiện thêm vượt 50% (n=12/26) |
| 21 | `Gen_test_2` | `DPV_POLYLABEL_THIN_CAVITY_TRAP` | `dpv_0649.json` | util<50% | 11/28 | 38.87% | 101.43 | source=c2_blocks (c1_r1=58.1s, c2=0.3s, c3_s=42.7s, c3_ran=True); không cải thiện thêm vượt 50% (n=11/28) |
| 22 | `Gen_test_2` | `DPV_POLYLABEL_THIN_CAVITY_TRAP` | `dpv_0728.json` | util<50% | 12/26 | 45.68% | 97.47 | source=c2_blocks (c1_r1=57.6s, c2=0.3s, c1_r2=38.6s, c3_ran=False); không cải thiện thêm vượt 50% (n=12/26) |
| 23 | `Gen_test_2` | `DPV_POLYLABEL_THIN_CAVITY_TRAP` | `dpv_0732.json` | util<50% | 10/24 | 40.63% | 97.60 | source=c2_blocks (c1_r1=58.4s, c2=0.2s, c1_r2=38.4s, c3_ran=False); không cải thiện thêm vượt 50% (n=10/24) |
| 24 | `Gen_test_2` | `LNK_82PCT_DENSITY_CLIFF` | `lnk_0024.json` | util<50% | 24/53 | 44.65% | 97.28 | source=c2_blocks (c1_r1=57.9s, c2=0.4s, c1_r2=37.9s, c3_ran=False); không cải thiện thêm vượt 50% (n=24/53) |
| 25 | `Gen_test_2` | `LNK_82PCT_DENSITY_CLIFF` | `lnk_0035.json` | util<50% | 19/48 | 39.10% | 101.33 | source=c2_blocks (c1_r1=58.1s, c2=0.3s, c3_s=42.4s, c3_ran=True); không cải thiện thêm vượt 50% (n=19/48) |
| 26 | `Gen_test_2` | `LNK_82PCT_DENSITY_CLIFF` | `lnk_0072.json` | util<50% | 22/49 | 44.37% | 102.12 | source=c3_i1d (c1_r1=57.5s, c2=0.6s, c3=43.1s); đạt tối đa n=22/49 trong ngân sách |
| 27 | `Gen_test_2` | `LNK_82PCT_DENSITY_CLIFF` | `lnk_0158.json` | util<50% | 23/51 | 44.97% | 101.41 | source=c2_blocks (c1_r1=57.5s, c2=0.8s, c3_s=41.9s, c3_ran=True); không cải thiện thêm vượt 50% (n=23/51) |
| 28 | `Gen_test_2` | `LNK_82PCT_DENSITY_CLIFF` | `lnk_0193.json` | util<50% | 19/39 | 47.77% | 97.72 | source=c2_blocks (c1_r1=57.8s, c2=0.2s, c1_r2=38.9s, c3_ran=False); không cải thiện thêm vượt 50% (n=19/39) |
| 29 | `Gen_test_2` | `LNK_82PCT_DENSITY_CLIFF` | `lnk_0204.json` | util<50% | 21/51 | 40.79% | 97.21 | source=c2_blocks (c1_r1=57.8s, c2=0.2s, c1_r2=38.7s, c3_ran=False); không cải thiện thêm vượt 50% (n=21/51) |
| 30 | `Gen_test_2` | `LNK_DIRECT_TRIG_HIGH_VERTEX` | `lnk_0314.json` | util<50% | 9/18 | 49.42% | 60.64 | source=baseline; C1 vòng 1 hết 59.8s không tìm được nghiệm cải thiện/hợp lệ (c2=0s, c3=0s, c1_ext=False) |
| 33 | `Gen_test_2` | `LNK_DIRECT_TRIG_HIGH_VERTEX` | `lnk_0430.json` | util<50% | 7/15 | 45.82% | 60.25 | source=baseline; C1 vòng 1 hết 59.8s không tìm được nghiệm cải thiện/hợp lệ (c2=0s, c3=0s, c1_ext=False) |

### 4.2. `legacy` (40 lượt)

| # | Set | Nhóm | File | Vấn đề | `n/U` | Độ phủ | Wall (s) | Lý do đọc từ log |
| ---: | --- | --- | --- | --- | ---: | ---: | ---: | --- |
| 0 | `Gen_test_2` | `DPV_MANY_TYPES_NFP_EXPLOSION` | `dpv_0760.json` | util<50% | 10/20 | 47.67% | 90.33 | kẹt ở baseline_n=10 (research_search 89.5s/100s, rot=hybrid không cải thiện thêm) |
| 1 | `Gen_test_2` | `DPV_MANY_TYPES_NFP_EXPLOSION` | `dpv_0848.json` | util<50% | 10/25 | 39.90% | 90.26 | kẹt ở baseline_n=10 (research_search 89.5s/100s, rot=hybrid không cải thiện thêm) |
| 2 | `Gen_test_2` | `DPV_MANY_TYPES_NFP_EXPLOSION` | `dpv_0857.json` | util<50% | 15/35 | 41.94% | 89.73 | kẹt ở baseline_n=15 (research_search 89.3s/100s, rot=hybrid không cải thiện thêm) |
| 3 | `Gen_test_2` | `DPV_MANY_TYPES_NFP_EXPLOSION` | `dpv_0944.json` | util<50% | 11/26 | 40.75% | 89.81 | kẹt ở baseline_n=11 (research_search 89.4s/100s, rot=hybrid không cải thiện thêm) |
| 4 | `Gen_test_2` | `DPV_MANY_TYPES_NFP_EXPLOSION` | `dpv_0966.json` | util<50% | 12/30 | 39.76% | 89.87 | kẹt ở baseline_n=12 (research_search 89.4s/100s, rot=hybrid không cải thiện thêm) |
| 5 | `Gen_test_2` | `DPV_MANY_TYPES_NFP_EXPLOSION` | `dpv_0977.json` | util<50% | 11/27 | 40.56% | 89.86 | kẹt ở baseline_n=11 (research_search 89.4s/100s, rot=hybrid không cải thiện thêm) |
| 8 | `Gen_test_2` | `DPV_NON_90_ANGLE_TRAP` | `dpv_0124.json` | util<50% | 7/29 | 24.06% | 89.45 | kẹt ở baseline_n=7 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 9 | `Gen_test_2` | `DPV_NON_90_ANGLE_TRAP` | `dpv_0130.json` | util<50% | 6/19 | 30.46% | 89.47 | kẹt ở baseline_n=6 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 11 | `Gen_test_2` | `DPV_NON_90_ANGLE_TRAP` | `dpv_0247.json` | util<50% | 14/38 | 36.57% | 89.56 | kẹt ở baseline_n=14 (research_search 89.2s/100s, rot=hybrid không cải thiện thêm) |
| 12 | `Gen_test_2` | `DPV_OUTWARD_SIMPLIFY_SERRATION` | `dpv_0327.json` | util<50% | 7/17 | 40.20% | 90.11 | kẹt ở baseline_n=7 (research_search 89.6s/100s, rot=hybrid không cải thiện thêm) |
| 13 | `Gen_test_2` | `DPV_OUTWARD_SIMPLIFY_SERRATION` | `dpv_0341.json` | util<50% | 6/18 | 31.73% | 90.13 | kẹt ở baseline_n=6 (research_search 89.5s/100s, rot=hybrid không cải thiện thêm) |
| 14 | `Gen_test_2` | `DPV_OUTWARD_SIMPLIFY_SERRATION` | `dpv_0372.json` | util<50% | 7/19 | 35.32% | 89.65 | kẹt ở baseline_n=7 (research_search 89.3s/100s, rot=hybrid không cải thiện thêm) |
| 15 | `Gen_test_2` | `DPV_OUTWARD_SIMPLIFY_SERRATION` | `dpv_0450.json` | util<50% | 8/27 | 28.67% | 89.52 | kẹt ở baseline_n=8 (research_search 89.3s/100s, rot=hybrid không cải thiện thêm) |
| 18 | `Gen_test_2` | `DPV_POLYLABEL_THIN_CAVITY_TRAP` | `dpv_0535.json` | util<50% | 10/34 | 28.67% | 89.66 | kẹt ở baseline_n=10 (research_search 89.2s/100s, rot=hybrid không cải thiện thêm) |
| 19 | `Gen_test_2` | `DPV_POLYLABEL_THIN_CAVITY_TRAP` | `dpv_0555.json` | util<50% | 8/35 | 22.70% | 89.70 | kẹt ở baseline_n=8 (research_search 89.2s/100s, rot=hybrid không cải thiện thêm) |
| 20 | `Gen_test_2` | `DPV_POLYLABEL_THIN_CAVITY_TRAP` | `dpv_0629.json` | util<50% | 5/26 | 18.65% | 89.34 | kẹt ở baseline_n=5 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 21 | `Gen_test_2` | `DPV_POLYLABEL_THIN_CAVITY_TRAP` | `dpv_0649.json` | util<50% | 5/28 | 17.67% | 89.31 | kẹt ở baseline_n=5 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 22 | `Gen_test_2` | `DPV_POLYLABEL_THIN_CAVITY_TRAP` | `dpv_0728.json` | util<50% | 5/26 | 19.03% | 89.32 | kẹt ở baseline_n=5 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 23 | `Gen_test_2` | `DPV_POLYLABEL_THIN_CAVITY_TRAP` | `dpv_0732.json` | util<50% | 5/24 | 20.31% | 89.33 | kẹt ở baseline_n=5 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 24 | `Gen_test_2` | `LNK_82PCT_DENSITY_CLIFF` | `lnk_0024.json` | util<50% | 12/53 | 22.33% | 89.46 | kẹt ở baseline_n=12 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 25 | `Gen_test_2` | `LNK_82PCT_DENSITY_CLIFF` | `lnk_0035.json` | util<50% | 10/48 | 20.58% | 89.36 | kẹt ở baseline_n=10 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 26 | `Gen_test_2` | `LNK_82PCT_DENSITY_CLIFF` | `lnk_0072.json` | util<50% | 11/49 | 22.19% | 89.66 | kẹt ở baseline_n=11 (research_search 89.2s/100s, rot=hybrid không cải thiện thêm) |
| 27 | `Gen_test_2` | `LNK_82PCT_DENSITY_CLIFF` | `lnk_0158.json` | util<50% | 12/51 | 23.46% | 89.74 | kẹt ở baseline_n=12 (research_search 89.3s/100s, rot=hybrid không cải thiện thêm) |
| 28 | `Gen_test_2` | `LNK_82PCT_DENSITY_CLIFF` | `lnk_0193.json` | util<50% | 9/39 | 22.63% | 89.29 | kẹt ở baseline_n=9 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 29 | `Gen_test_2` | `LNK_82PCT_DENSITY_CLIFF` | `lnk_0204.json` | util<50% | 11/51 | 21.37% | 89.29 | kẹt ở baseline_n=11 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 33 | `Gen_test_2` | `LNK_DIRECT_TRIG_HIGH_VERTEX` | `lnk_0430.json` | util<50% | 7/15 | 45.82% | 89.88 | kẹt ở baseline_n=7 (research_search 89.4s/100s, rot=hybrid không cải thiện thêm) |
| 42 | `Gen_test_2` | `LNK_MULTI_SCALE_CIRCLES_CONCAVE` | `lnk_0584.json` | util<50% | 9/20 | 43.37% | 89.41 | kẹt ở baseline_n=9 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 43 | `Gen_test_2` | `LNK_MULTI_SCALE_CIRCLES_CONCAVE` | `lnk_0620.json` | util<50% | 8/20 | 39.28% | 89.41 | kẹt ở baseline_n=8 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 47 | `Gen_test_2` | `LNK_MULTI_SCALE_CIRCLES_CONCAVE` | `lnk_0730.json` | util<50% | 6/15 | 39.87% | 89.40 | kẹt ở baseline_n=6 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 48 | `Gen_test` | `ANTI_SOLVER_TRAPS` | `gen_0887.json` | util<50% | 8/35 | 22.24% | 89.70 | kẹt ở baseline_n=8 (research_search 89.2s/100s, rot=hybrid không cải thiện thêm) |
| 49 | `Gen_test` | `ANTI_SOLVER_TRAPS` | `gen_0915.json` | util<50% | 10/39 | 25.31% | 89.64 | kẹt ở baseline_n=10 (research_search 89.2s/100s, rot=hybrid không cải thiện thêm) |
| 52 | `Gen_test` | `ANTI_SOLVER_TRAPS` | `gen_0953.json` | util<50% | 8/35 | 22.75% | 89.81 | kẹt ở baseline_n=8 (research_search 89.3s/100s, rot=hybrid không cải thiện thêm) |
| 53 | `Gen_test` | `CONCAVE_HOST_GUEST` | `gen_0276.json` | util<50% | 11/32 | 33.53% | 89.85 | kẹt ở baseline_n=11 (research_search 89.3s/100s, rot=hybrid không cải thiện thêm) |
| 54 | `Gen_test` | `CONCAVE_HOST_GUEST` | `gen_0320.json` | util<50% | 10/39 | 25.56% | 89.30 | kẹt ở baseline_n=10 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 55 | `Gen_test` | `CONCAVE_HOST_GUEST` | `gen_0331.json` | util<50% | 12/32 | 36.82% | 89.41 | kẹt ở baseline_n=12 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 56 | `Gen_test` | `CONCAVE_HOST_GUEST` | `gen_0366.json` | util<50% | 13/43 | 29.67% | 89.41 | kẹt ở baseline_n=13 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 57 | `Gen_test` | `CONCAVE_HOST_GUEST` | `gen_0373.json` | util<50% | 13/38 | 33.87% | 89.44 | kẹt ở baseline_n=13 (research_search 89.2s/100s, rot=hybrid không cải thiện thêm) |
| 84 | `Gen_test` | `WEIRD_STAR_ORGANIC_HYBRID` | `gen_0791.json` | util<50% | 14/28 | 49.22% | 89.42 | kẹt ở baseline_n=14 (research_search 89.1s/100s, rot=hybrid không cải thiện thêm) |
| 98 | `Gen_test_2` | `DPV_MANY_TYPES_NFP_EXPLOSION` | `dpv_0750.json` | util<50% | 12/31 | 38.49% | 90.00 | kẹt ở baseline_n=12 (research_search 89.4s/100s, rot=hybrid không cải thiện thêm) |
| 99 | `Gen_test_2` | `DPV_MANY_TYPES_NFP_EXPLOSION` | `dpv_0751.json` | util<50% | 10/30 | 33.04% | 89.87 | kẹt ở baseline_n=10 (research_search 89.4s/100s, rot=hybrid không cải thiện thêm) |
