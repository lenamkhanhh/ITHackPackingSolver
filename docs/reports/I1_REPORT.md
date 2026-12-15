# Báo cáo I1 / I2 (`exp/parity`)

## 1. Phần A — I2 (30 dải `prep` T1, 35 s, `sep = 1.005`)
- I2 dùng `jump_to_target` (chia `deficit` theo khoảng hở profile C2) + `pad_warm(1.005)` + tách bề rộng cố định (`-e 33 -c 0`, `SPARROW_TARGET_WIDTH = L + 2*sep`).
- Kết quả: **0/19** `fits` nhóm excess ≤ 1% (**0/30** tổng, **0/30** hợp lệ; 27/30 ca còn `final_loss` `24.7 K..1.22 M`, 3/30 ca đạt `min_l = 0` nhưng `explore.rs` chỉ lưu `best` khi `current_width < best_width`). So với `V2p-s1005` (3/19) và `V2p-60` (5/19), I2 không đạt cổng ≥ 8/19 → **không đưa I2 vào I1, dùng `V2p-s1005` cho `I1d`**.

## 2. Phần B — `parity_i1.py` (4 cờ `I1a–I1d`, không sửa `parity.py`/`solver/`/`checker/`)
- `I1a`: 23 tham số STEP3 (`selected.json`, sha256 `d392e806`) cho bước dựng khối C1; `I1b`: `strip_height = W + 2*sep` + `unpad` + kiểm `[0, W]`; `I1c`: budget nội bộ 109 s / `final_reserve` 3 s (mục tiêu ~105 s, trần 110 s, giây thêm cho C3); `I1d`: C3 dùng `V2p-s1005` (`-e 0`, `pad_warm`, `sep = 1.005`, `micro_jitter`).
- Test bắt buộc ([test_parity_i1.py](../../experiments/e2e_engine/lib/m_arch/test_parity_i1.py)): **4/4 pass** (tổng suite **30/30 pass**).

## 3. Phần C — Đo kiểm (`results/i1/`)
| Tập / Phương pháp | Seed 42 | Seed 43 | Seed 44 | TB 3 seed | vs `control90` | vs `minh` (700) | Hợp lệ & Margin | Wall max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| REF33 `parity_i1` | 687 | 689 | 689 | **688.33** | +3.33 | −11.67 | 99/99 (100%) | 107.16 s |
| REF33 `control90` | 685 | 687 | 683 | **685.00** | 0.00 | −15.00 | 99/99 (100%) | 98.83 s |
| DEV40 `parity_i1` vs `control90` | **995** vs 987 | — | — | — | **+8** (5/33/2) | — | 40/40 (100%) | 109.84 s |

- W/T/L của `parity_i1` vs `minh:3` (REF33): s42 `2/16/15`, s43 `1/20/12`, s44 `2/18/13` (ca thua nhất **−1** trên cả 3 seed, so với `control90` **−2**).
- **Ablation REF33 (seed 42):** `parity_i1` full **687** | `no_i1a` **687** (`I1a: +0`, 3/27/3) | `no_i1b` **689** (`I1b: −2`, 4/27/2) | `no_i1d` **687** (`I1d: +0`, 0/33/0); 99/99 hợp lệ, wall max 107.63 s.

## 4. Kết luận cổng & khác biệt so với spec
- **Cổng khóa (REF33 TB ≥ 690, 100% hợp lệ + margin ≥ 1,0001, wall ≤ 110 s, DEV40 ≥ `control90`):** **FAIL** — đạt 3/4 điều kiện (139/139 hợp lệ & margin, wall max 109.84 s, DEV40 +8), nhưng trung bình REF33 × 3 seed đạt **688.33 < 690**. Dừng theo spec, không tinh chỉnh tiếp.
- **Khác spec:** (1) Phần A dùng `-e 33 -c 0` với `SPARROW_TARGET_WIDTH = L + 2*sep` (CLI không có cờ separate riêng nhưng `combined.patch` giữ nguyên bề rộng `L + 2*sep` trong pha explore); (2) build 1 binary `sparrow_i1` gộp `combined.patch` + `e2e26/tune_patch.py` + `parity_c4_patch.py` (không truyền `--tune-file` giữ nguyên mặc định gốc); (3) `results/i1/logs/*.log` không commit theo `.gitignore`.
- Chi tiết: [I1_SUMMARY.md](../../results/i1/I1_SUMMARY.md) · [REF33x3_ROWS.jsonl](../../results/i1/REF33x3_ROWS.jsonl) · [DEV40_ROWS.jsonl](../../results/i1/DEV40_ROWS.jsonl) · [ABLATION_ROWS.jsonl](../../results/i1/ABLATION_ROWS.jsonl) · [I2_ROWS.jsonl](../../results/i1/I2_ROWS.jsonl).
