# Spyrrow biên dịch riêng (AVX2 + SIMD)

Cùng thuật toán với bản PyPI `spyrrow==0.10.0`, chạy khoảng 1,9 đến 2,0 lần số lượt thử vị trí mỗi giây.
Sau 12 giây xếp, hiệu suất một sơ đồ tăng trung bình 0,76 ± 0,09 điểm phần trăm.

## Bật

Windows, Python 3.13 (giải nén một lần ở gốc repo, không cần pip, rồi đặt biến trước khi mở chương trình):

    python -m zipfile -e engine/wheels/spyrrow-0.10.0-cp313-cp313-win_amd64.whl engine/native
    $env:FINALS_SPYRROW_DIR = "$PWD\engine\native"

Linux, Python 3.12 (cần glibc >= 2.34):

    python -m zipfile -e engine/wheels/spyrrow-0.10.0-cp312-cp312-manylinux_2_34_x86_64.whl engine/native
    export FINALS_SPYRROW_DIR="$PWD/engine/native"

Từ bản này `finals_core` **tự bật** bản biên dịch riêng (kiểm mã băm, kiểm AVX2, không hợp thì dùng bản PyPI), không cần làm hai lệnh trên. Đặt `FINALS_SPYRROW_DIR=pypi` để ép dùng bản PyPI.

Kiểm tra: `finals_core.nesting.spyrrow_engine.engine_info()["module"]` phải trỏ vào `engine/native`. Số bản vẫn là 0.10.0
nên nhãn engine trong báo cáo vẫn ghi `spyrrow-pypi-0.10.0`. Nếu biến trỏ vào thư mục không tồn tại, chương trình lặng lẽ
dùng bản PyPI. Bỏ biến là quay về bản PyPI.

CPU phải có AVX2 và FMA. Máy không có sẽ dừng cả tiến trình (illegal instruction), Python không bắt được lỗi này.

## Nguồn, cờ biên dịch, giấy phép

| Thành phần | Bản | Giấy phép |
|---|---|---|
| [spyrrow](https://github.com/PaulDL-RS/spyrrow) | v0.10.0, commit `32a8866e73db28ddf6eb1e55ab4a44ea3c697862` | MIT, `LICENSE-spyrrow.txt` |
| [sparrow](https://github.com/JeroenGar/sparrow) | commit `b8ef03312b7a195895f6c5332c6674dd78420ede` | MIT, `LICENSE-sparrow.txt` |
| [jagua-rs](https://crates.io/crates/jagua-rs/2.0.0) | 2.0.0 từ crates.io, không sửa | MPL-2.0, mã nguồn ở liên kết bên |

Các thư viện Rust khác theo `Cargo.lock` của spyrrow, danh sách nằm trong `sboms/` của mỗi wheel.

- Trình biên dịch: rustc 1.100.1. Cờ: `-C target-cpu=x86-64-v3`, `opt-level=3`, `lto=fat`, `codegen-units=1`, `panic=unwind`,
  feature `sparrow/simd` (cần `RUSTC_BOOTSTRAP=1`).
- Sửa mã duy nhất: `constructors.patch` cho phép tạo `PlacedItem(id, (x, y), rotation, reflected=False)` và
  `StripPackingSolution(width, items)` từ Python, để bắt đầu từ bố trí tự ghép (`NestRequest.warm_start`).
  Với cùng seed và cùng `max_evaluations`, bản có và không có bản vá cho cùng chiều dài và cùng vị trí (thử trên 2 đơn).
- Biên dịch lại: `bash engine/build_spyrrow_native.sh [thư mục tạm] [thư mục ra]`, cần Rust >= 1.90. Các wheel ở đây do
  GitHub Actions dựng: [run 51925012092](https://github.com/VinhTg/bolt-bench/actions/runs/51925012092), nhánh `engine-build`.
- Bộ kiểm thử của spyrrow: 128 đạt, 2 bỏ qua. Loại ra `test_explicit_max_conseq_failed_attempts_stops_exploration` (2 biến thể):
  phép thử này đòi một lần chạy dùng ít hơn nửa số lượt thử của lần kia. Bản SIMD làm tròn khác nên ra 1,128 triệu so với
  ngưỡng 1,070 triệu.

## Đo

4 đơn 9968, 228, V3207-BLUE, PPJ-QJM-002-100CT; `one_way` và `free_180`; `poly_simpl_tolerance=1e-4` như
`finals_core/optimizer.py`. Chênh lệch ghép cặp theo seed, ± là sai số chuẩn. "simd" là bản chưa có `constructors.patch`.

| Lượt thử mỗi giây so với PyPI | 1 luồng | 2 luồng | thấp nhất đến cao nhất |
|---|---|---|---|
| GitHub Actions, simd | 2,00 | 1,97 | 1,68 đến 2,44 |
| GitHub Actions, wheel giao | 1,93 | 1,90 | 1,74 đến 2,12 |
| GitHub Actions, bản vá cũ của xep-rap-song-song | 1,88 | 1,85 | 1,69 đến 2,06 |
| Laptop i5-13420H, simd (2 đơn, `free_180`) | 1,93 | 1,86 | 1,71 đến 2,04 |

| Hiệu suất, 2 luồng một lần xếp | Chênh so với PyPI (điểm %) | Số cặp | Số ô tăng |
|---|---|---|---|
| simd, 12 giây, S1-M1-L1-XL1 và S2-M2-L1-XL1 | +0,755 ± 0,089 | 160 | 16/16 |
| simd, 5 giây, S1-M1-L1-XL1 | +1,312 ± 0,127 | 128 | 8/8 |
| wheel giao, 12 giây, S2-M2-L1-XL1 | +0,567 ± 0,125 | 80 | 8/8 |
| bản vá cũ, 12 giây, S2-M2-L1-XL1 | +0,503 ± 0,125 | 80 | 7/8 |

Lấy bố trí tốt nhất trong 10 seed của mỗi ô, bản simd hơn 0,97 ± 0,22 điểm. Mọi bố trí đều qua checker nghiêm ngặt.
Chênh lệch này là của từng sơ đồ, chưa đo trên cả kế hoạch 240 giây.

Nối tiếp bố trí (`continue_from`): 0 lỗi trên 128 lần với mỗi bản. Với `poly_simpl_tolerance` mặc định 1e-3 thì đơn 9968 có
lỗi ở cả bản PyPI, nên giữ 1e-4.

Số luồng một lần xếp, cùng 4 CPU và 12 giây (48 khối, so bố trí tốt nhất của khối với 2 lần xếp x 2 luồng):
4 x 1 luồng −0,86 ± 0,15; 1 x 3 luồng −0,45 ± 0,15; 1 x 4 luồng −0,38 ± 0,14. Giữ 2 luồng.

Không có lợi ích rõ (64 cặp, 12 giây): `n_container_samples` 25 (+0,28 ± 0,17) và 100 (−0,12 ± 0,17), `n_focussed_samples`
12 (+0,17 ± 0,16) và 50 (+0,23 ± 0,14), `poly_simpl_tolerance` 1e-3 (+0,26 ± 0,15) và 3e-4 (+0,29 ± 0,17).
Biên dịch theo hồ sơ chạy (PGO) nhanh thêm khoảng 3% trên GitHub Actions, 0% trên laptop. `tune-cpu=alderlake`: 0%.

`bench_engine.py` là chương trình đo, chạy từ gốc repo.
