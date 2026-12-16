# PackingSolver — Thử nghiệm GAP 12/16 (B, E, T, L và B+L)

## 1. Phiên bản, hash & link chạy CI

- **Base**: `be1ceda6388eb3b1d0894c7768fe947a9a1e0ea8` (musl static binaries, C1 60 s).
- **Nhánh nghiên cứu**: `research/gemini-gap-1216`, commit code đóng băng: `f903291`.
- **Worktree riêng**: `D:/Code/Code/AIO/Code/ZaloAIC/_publish/wt_gemini_gap`.
- **Overlay `geo-sweeps`**: nhánh `bench/gap-1216`, commit `1969a37c159f`.
- **Binary SHA256 (không đổi so với `be1ceda`)**:
  - `sparrow_i1`: `f7cfebb1668366abbaf4b2650261445e07d7ca65adefe37a899375e9101688d7`
  - `rebuilt_irregular`: `f92b744b7a6ca4dd0574fc410ff025d911ba0e7c68003b36205709f34b33e0f4`
  - `warm_runner`: `cbdde1da43b46bec5591a72a09fda885ae1695722fe63c19190b5367861b8f5c`
- **Unit test (`pytest solver/ checker/`)**: **113/113 PASSED** (Windows cục bộ + Linux Actions [49745219513](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49745219513)).
- **Sàng lọc 40 ca (6 nhánh ghép cặp trên cùng runner, seed 42, 3 CPU, 120 s, đảo thứ tự, 1 ca/job)**:
  - `lenamkhanhh/geo-sweeps` (20 job): run **`49745240606`** — [https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49745240606](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49745240606) (`success`)
  - `wibulord2k7/geo-sweeps` (20 job): run **`49745263053`** — [https://github.com/wibulord2k7/geo-sweeps/actions/runs/49745263053](https://github.com/wibulord2k7/geo-sweeps/actions/runs/49745263053) (`success`)
- **Tập dữ liệu đóng băng** (từ `fe_pace/manifest.json`, loại 10 ca trùng `ref33` còn 190 dev): `screen40` = 40 ca đầu đã sắp xếp (`set_000006`..`set_000124`), `confirm150` = 150 ca còn lại (`set_000126`..`set_000774`), `ref33` = 33 ca. Không đụng `test_locked` / 210 ca khóa.

## 2. Kết quả sàng lọc 40 ca (C vs B / E / T / L / B+L)

| Nhánh | Cờ bổ sung trên C | Tổng bộ (`n`) | Δ vs C | CI 95% (10.000, seed 0) | W/T/L | Hợp lệ | Crash/TO | Mật độ TB | Độ dư `n+1` TB | Wall TB (s) | p50 (s) | p99 (s) | Max (s) |
| --- | --- | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`C`** | `--early-exit-excess 0.01` | **786** | +0 | — | — | 40/40 | 0/0 | 81.73% | 2.948% | 72.70 | 60.19 | 103.72 | 103.82 |
| **`B`** | `+ --gap-b` | **783** | -3 | [-7.0, +0.0] | 0/37/3 | 40/40 | 0/0 | 81.34% | 2.778% | 74.65 | 61.87 | 102.83 | 102.86 |
| **`E`** | `+ --gap-e` | **784** | -2 | [-6.0, +2.0] | 1/36/3 | 40/40 | 0/0 | 81.47% | 2.890% | 73.23 | 60.85 | 101.79 | 101.94 |
| **`T`** | `+ --gap-t` | **784** | -2 | [-7.0, +3.0] | 2/34/4 | 40/40 | 0/0 | 81.35% | 2.910% | 74.21 | 60.99 | 104.07 | 104.52 |
| **`L`** | `+ --gap-l` | **786** | +0 | [-4.0, +4.0] | 2/36/2 | 40/40 | 0/0 | 81.68% | 3.051% | 73.22 | 61.03 | 103.87 | 104.22 |
| **`BL`** | `+ --gap-b --gap-l` | **784** | -2 | [-6.0, +2.0] | 1/36/3 | 40/40 | 0/0 | 81.39% | 2.895% | 72.20 | 62.01 | 103.41 | 103.49 |

- **Mọi nhánh đều 40/40 hợp lệ (`margin >= 1.0001 mm`), 0 crash, 0 timeout, max wall `101.94–104.52 s` (≤ 110 s).**

## 3. Tín hiệu chẩn đoán theo từng hướng (mật độ, độ dư `n+1`, cơ chế)

- **B (đa dạng block, `gap_b.py`)**: giữ trung bình `8.50` ứng viên/ca (`<= 3/k`). DP chi phí ghép thực rút ngắn được dải `n+1` trên **11/40** ca (TB `1.08 mm`, tối đa `11.65 mm`; `BL`: `10/40` ca, tối đa `15.67 mm`), giảm độ dư `n+1` TB từ **`2.948%` xuống `2.778%`** (`-0.170 pp`). Tuy nhiên việc tách 20% ngân sách C1 (`~12 s`) cho đợt seed song song làm giảm chất lượng block 3-luồng chính ở vài ca nên tổng bộ giảm (`-3`, `0/37/3`).
- **E (nén 2 giai đoạn, `gap_e.py`)**: chạy C3 trên `14` ca — Stage 1 thắng sớm `2` ca (`~85–87 s`), Stage 2 (hình chính xác + `pad_warm` + `io_reserve=3`) kích hoạt trên `11` ca sát đích (`<= 0.8%`), hợp lệ **100%** (0 lỗi rò rỉ) và **cứu thành công 1 ca** (`set_000074`, từ `6004.12 mm` xuống `<= 6000 mm`), wall max thấp nhất (`101.94 s`). Tuy nhiên chia ngân sách Stage 1 còn 60% (`~22 s`) khiến tổng bộ giảm nhẹ (`-2`, `1/36/3`).
- **T (chia thời gian thích nghi, `gap_t.py`)**: phân nhánh `{'early_exit': 23, 'focused_r2': 4, 'c3': 13}`. Nhánh `focused_r2` chạy trên 4 ca sát biên (`1.53%–1.85%`) và rút giảm độ dư `n+1` trên 3/4 ca (`set_000010`: `1.67%→1.47%`, `set_000104`: `1.71%→1.25%`, `set_000114`: `1.85%→1.46%`) trong `73–79 s`, nhưng chưa kéo xuống `<= 1.1%` để thêm bộ, trong khi co C1 xuống `54 s` ở ca `U` nhỏ làm mất 1 bộ ở `set_000030` (tổng `-2`, `2/34/4`).
- **L (phá & tái xếp cục bộ, `gap_l.py`)**: chạy trên 40/40 ca (TB `0.81 s`/ca) nhưng **`blocks_improved = 0/40` (`0.00 mm` tiết kiệm)**. Các block C1 từ Sparrow trên BTC đã nén chặt (`~82%`) nên không còn lỗ rỗng nội bộ đủ lớn để tái chèn nhóm biên bằng lưới `12 mm` + 8 góc rời rạc trong `0.65 s`/block. Kết quả `786` (`+0`, `2/36/2`, chậm hơn `C` `+0.52 s`) hoàn toàn là nhiễu chạy lại của Sparrow đa luồng.
- **B+L (`BL`)**: kết hợp chạy đúng kỹ thuật (40/40 hợp lệ, wall TB thấp nhất `72.20 s`), nhưng thừa hưởng việc tách C1 của B và `0` cải thiện từ L nên đạt `784` (`-2`, `1/36/3`).

## 4. Quyết định cổng & giới hạn

- **Nhánh thắng**: **Không có** (kết quả âm rõ ràng sau sàng lọc 40 ca).
  - `B` (`-3`), `E` (`-2`), `T` (`-2`), `BL` (`-2`) đều giảm tổng bộ so với `C` (`786`).
  - `L` hòa tổng bộ (`786`, `Δ=+0`, `W/T/L=2/36/2`) nhưng chậm hơn `C` (`73.22 s` vs `72.70 s`), mật độ TB thấp hơn (`81.68%` vs `81.73%`), độ dư `n+1` cao hơn (`3.051%` vs `2.948%`), và thực tế **`0/40` block được cải thiện** (`0.00 mm` tiết kiệm — tương đương no-op cộng `+0.81 s` overhead).
- **Hành động theo đúng spec**: chốt kết quả âm và **dừng trước bước xác nhận 150 ca và `ref33 × 3`**, không sửa cờ/ngưỡng sau khi xem số, không chạy tốn 300 lượt xác nhận cho một nhánh không tạo cải thiện.
- **Mốc đối chiếu lịch sử** (chỉ ghi nhận tham khảo, không chạy mới đối thủ và không suy diễn vượt): `C` trên `ref33` ở lượt `fe_pace` đạt `690` bộ (`67.45 s` TB) so với mốc lịch sử Minh v16 trung bình `698.67` bộ/33 ở lượt độc lập trước đó.
- **Giới hạn rút ra từ số đo**:
  1. Cắt bớt thời gian 3-luồng của C1 (như B lấy 20% hay T cắt xuống 54 s ở `U` nhỏ) gây thiệt hại block đơn lớn hơn lợi ích ghép profile (~1 mm) hoặc r2 ngắn.
  2. Nén hình chính xác 2 giai đoạn (E) đạt độ an toàn 100% và cứu được ca rất sát (`0.07%` dư), nhưng cần tránh cắt quá sâu ngân sách Stage 1.
  3. Phá và tái xếp rời rạc trên Python/Shapely (L) không đủ tinh để cải thiện block đã qua 15 s tối ưu liên tục của Sparrow.

## 5. Lệnh tái lập

```bash
# Unit tests (113 tests, không gọi Sparrow)
python -m pytest -v solver/ checker/

# Chạy 1 ca cụ thể theo từng nhánh trên Linux (3 CPU, 120s, seed 42)
python solver/solve.py --input <case.json> --output out_C.json --seed 42 --early-exit-excess 0.01
python solver/solve.py --input <case.json> --output out_B.json --seed 42 --early-exit-excess 0.01 --gap-b
python solver/solve.py --input <case.json> --output out_E.json --seed 42 --early-exit-excess 0.01 --gap-e
python solver/solve.py --input <case.json> --output out_T.json --seed 42 --early-exit-excess 0.01 --gap-t
python solver/solve.py --input <case.json> --output out_L.json --seed 42 --early-exit-excess 0.01 --gap-l
python solver/solve.py --input <case.json> --output out_BL.json --seed 42 --early-exit-excess 0.01 --gap-b --gap-l
```
