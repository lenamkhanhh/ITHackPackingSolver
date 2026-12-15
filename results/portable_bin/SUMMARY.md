# Tương thích binary trên Linux x86-64

**Đề xuất dùng bộ portable khi chưa biết hệ điều hành máy chấm.** Bản main trả exit code 0 và output hợp lệ trên Ubuntu 20.04 nhưng chỉ chạy shelf trong 0,33–0,38 s. Bộ portable khôi phục nhánh C2 và đạt thêm 6 và 3 bộ. Chưa thay binary trong solver.

## Yêu cầu thư viện

| Binary | Main | Portable |
|---|---|---|
| sparrow_i1 | GLIBC_2.34 | musl static PIE, không có NEEDED |
| rebuilt_irregular | GLIBC_2.38, GLIBCXX_3.4.32, CXXABI_1.3.13 | GLIBC_2.25, không cần libstdc++ và libgcc_s động |
| warm_runner | GLIBC_2.38, GLIBCXX_3.4.32, CXXABI_1.3.13 | GLIBC_2.25, không cần libstdc++ và libgcc_s động |

[Symbol và SHA-256](abi.txt) đo bằng objdump -T trên symbol nhập, readelf -d và file. Hai binary PS còn cần libz, libpthread, libm và libc. 2.25 là phiên bản symbol cao nhất, môi trường cũ nhất đã chạy là glibc 2.31. Chưa kiểm tra CPU đời cũ hay tập lệnh CPU.

## Hai ca set_000000 / set_000001

| Container | glibc | Lỗi nạp main | Main n / nhánh | Portable n / nhánh |
|---|---|---|---|---|
| [Ubuntu 20.04](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49607403293) | 2.31 | cả ba | 24 / 20 shelf | 30 / 23 C2 |
| [Ubuntu 22.04](https://github.com/wibulord2k7/geo-sweeps/actions/runs/49607455330) | 2.35 | hai PS | 31 / 23 C2 | 30 / 23 C2 |
| [Ubuntu 24.04](https://github.com/KenGieth/geo-sweeps/actions/runs/49606976106) | 2.39 | không | 30 / 23 C2 | 30 / 23 C2 |
| [Debian 12](https://github.com/thegayaic-cpu/geo-sweeps/actions/runs/49607107039) | 2.36 | hai PS | 31 / 23 C2 | 31 C2 profile+1 / 23 C2 |

C2 là c2_blocks. Portable không có lỗi nạp ở bốn image. Kiểm tra ldd riêng từng file vì nhánh mặc định có thể ra kết quả nhờ Sparrow mà không gọi PS. Đây là kiểm tra solver đầu cuối và phụ thuộc động, không chứng minh riêng chất lượng tìm kiếm của warm_runner.

## Mười cặp riêng trên Ubuntu 24.04

**Đạt 10/10 trong ±1 bộ**, tổng 209 → 209. set_000000 giảm 31 → 30, set_000005 tăng 22 → 23. Tám ca còn lại bằng nhau. Chỉ một seed, không kết luận tương đương trên toàn BTC. Sự khác nhau giữa hai lượt main ở set_000000 ngay trên Ubuntu 24.04 cho thấy có nhiễu.

[36 rows](rows.jsonl) gồm 16 lượt container và 20 lượt so cặp. Cùng máy trong từng cặp, main trước portable, Python 3.12.16, kiểm đủ phiên bản requirements.lock.txt, 3 CPU, seed 42, budget 120 s. 36/36 rc=0, checker hợp lệ, margin ≥1,0001 mm, wall tối đa 102,197 s. Hai run bổ sung [5](https://github.com/lenamkhanh070820072-cloud/geo-sweeps/actions/runs/49607107768) và [6](https://github.com/user07080403-lab/geo-sweeps/actions/runs/49607107869).

[Build và artifact mã hóa](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49605705908) giữ 30 ngày. Sparrow 6186a79 cùng Cargo.lock, combined.patch, tune_patch và C4 từ 40777b4. PackingSolver b8653b9 cùng wrapper từ 7f06be0, manylinux_2_28 với -static-libstdc++ -static-libgcc. [Script và cách tái lập](../../experiments/portable_bin/README.md).
