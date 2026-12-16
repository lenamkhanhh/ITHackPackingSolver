# Sparrow build A/B

**Khuyến nghị P cho lần đổi binary tiếp theo, chờ duyệt.** P giữ tốc độ thuần gần G, đủ 3642 bộ như G trên mẫu này và chạy thật được trên Ubuntu 20.04. Main chưa thay đổi.

M chậm hơn G khoảng 4,8% theo trung vị tỉ lệ tốc độ ghép cặp, nhưng chỉ giảm 1 bộ trên 200 ca, CI chứa 0. MM nhanh hơn M trên mẫu tốc độ, song mức +1 bộ so G cũng có CI chứa 0. Chưa có bằng chứng thắng chất lượng ổn định hoặc bằng chứng musl giải thích toàn bộ mức giảm −16 BTC790 và −13 Thanh100 của lượt đêm qua. Đợt này chỉ kiểm 200 BTC, một seed; không đo lại Thanh100.

Main be1ceda, chỉ thay binary Sparrow. BTC790 vị trí 301–500 (case_index 300–499), 200 ca ghép cùng runner, seed 42, 3 CPU, 120 s. Thứ tự G/M/P/MM xoay theo chỉ số ca.

| Bản | Tổng bộ | Δ so G [CI 95%] | W/T/L | Hợp lệ + margin | Wall TB / max |
|---|---:|---|---|---:|---|
|G|3642|+0 [+0.0; +0.0]|0/200/0|200/200|99.404 / 103.272|
|M|3641|-1 [-9.0; +7.0]|7/185/8|200/200|99.397 / 103.272|
|P|3642|+0 [-6.0; +5.0]|4/192/4|200/200|99.498 / 103.327|
|MM|3643|+1 [-7.0; +9.0]|8/185/7|200/200|99.266 / 102.770|

Bootstrap ghép cặp 10.000 lần, seed 0, lấy mẫu theo ca và báo CI cho tổng Δ 200 ca. W/T/L từ phía bản tương ứng so G. Lượt sai/timeout được tính 0 bộ.

| Bản | Evals/s TB trên 10 khối | Tỉ lệ ghép cặp với G (trung vị) | Chiều dài cuối TB | Timeout / lỗi |
|---|---:|---:|---:|---|
|G|861200.0|1.000|828.049|0 / 0|
|M|789900.0|0.952|828.958|0 / 0|
|P|862100.0|1.000|827.867|0 / 0|
|MM|816200.0|0.984|829.098|0 / 0|

Micro dùng đúng cùng input k=2, pad_warm, STEP3 tune, seed 42, 3 worker, -e 16 -c 3, cap 20 s. evals/s do Sparrow ghi ở cuối EXPL. Đây là tốc độ trong pha exploration, không chia bằng wall cả compression/I/O. Chỉ 10 instance, không coi là tốc độ phổ quát.

| Ubuntu 20.04 | Ca | n | Hợp lệ + margin | --help rc / solver rc | Nhánh | Wall |
|---|---|---:|---|---|---|---:|
|P|set_000384|18|True|0 / 0|c2_blocks|97.318|
|MM|set_000384|18|True|0 / 0|c2_blocks|97.251|
|P|set_000383|6|True|0 / 0|c2_blocks|100.735|
|MM|set_000383|6|True|0 / 0|c2_blocks|100.736|

[Rows](rows.jsonl) và [run IDs](runs.json). [Mã điều phối](../../experiments/sparrow_build_ab/README.md). Binary chỉ ở artifact mã hóa; không đổi main.

800/800 lượt solver hợp lệ và margin ≥1,0001; không crash hoặc timeout. 40/40 micro và 4/4 kiểm Ubuntu 20.04 hoàn tất không lỗi. Wall trong bảng solver tính cả khởi động tiến trình và I/O, bỏ thời gian build và chấm.

[Build và artifact mã hóa P/MM](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49695037542), giữ 30 ngày. [Fingerprint G/M/P/MM](binaries.json), [toolchain](build_provenance.json), [ABI P](P.abi.txt), [ABI MM](MM.abi.txt), [lock diff P](P.lock_diff.json), [lock diff MM](MM.lock_diff.json). P dùng Zig 0.13.0, cargo-zigbuild 0.25.0, Rust 1.100.1, symbol glibc cao nhất 2.17. MM liên kết tĩnh, thêm mimalloc 0.1.48 và libmimalloc-sys 0.1.49, không đổi dependency cũ.

Lỗi mạng khi đọc API đã được khôi phục bằng cách thu artifact cũ. Không chạy lại solver để chọn kết quả. Chỉ thêm hai thư mục được giao, không đọc test_locked, không đổi main. Có khác biệt toolchain/đích liên kết giữa binary lịch sử và bản build mới, nên kết luận về allocator riêng cần thận trọng.
