# Tốc độ thuần trên 10 khối k = 2

CLI -e 16 -c 3, hard cap 20 s, seed 42, 3 worker, pad_warm và STEP3 tune giống nhau. evals/s lấy từ log cuối pha EXPL. Không bao gồm compression và I/O trong mẫu số evals/s.

| Bản | Evals/s TB | Tỉ lệ tốc độ so G, trung vị ghép cặp | Chiều dài cuối TB (mm) |
|---|---:|---:|---:|
|G|861200|1.0000|828.049|
|M|789900|0.9522|828.958|
|P|862100|1.0000|827.867|
|MM|816200|0.9843|829.098|

40/40 binary chạy xong không lỗi/timeout. P gần G, M chậm hơn trên mẫu này. MM cải thiện so M nhưng chưa bằng P. Số đánh giá/giây có thể thay đổi theo đường tìm kiếm. Đây là mười instance và một seed, chưa phải kết luận số bộ solver trên 200 ca.

[Rows](micro_rows.jsonl). Chỉ số vòng separator cấp debug không có trong release nên để null. Tốc độ dùng đúng số đánh giá/giây mà Sparrow tự ghi.
