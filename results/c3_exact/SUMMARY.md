# Nén chính xác cuối C3 trên 30 dải T1

**Cả hai biến thể không qua cổng.** E1 tăng 2 ca vừa tấm, E2 tăng 3 trên nhóm 19. Mỗi biến thể chỉ hợp lệ 26/30 (86,67%), dưới 95% trên toàn bộ phép thử. Nếu chỉ xét tính hợp lệ trong nhóm 19 thì riêng E1 đạt 19/19. Không đổi mặc định.

| Biến thể | Fits nhóm 19 | Fits toàn bộ | Fits nhóm prep ≤1% | Hợp lệ nhóm 19 | Hợp lệ toàn bộ | Wall nén tối đa |
|---|---:|---:|---:|---:|---:|---:|
| E0 | 4/19 | 4/30 | 3/8 | 18/19 | 26/30 | 44,35 s |
| E1 | 6/19 | 6/30 | 6/8 | 19/19 | 26/30 | 43,88 s |
| E2 | 7/19 | 8/30 | 6/8 | 18/19 | 26/30 | 44,59 s |

| So sánh | Δ saved_mm TB trên 30 [CI 95%] | Trên 19 [CI 95%] |
|---|---:|---:|
| E1 − E0 | +0,49 [−4,15, +5,86] | −2,66 [−6,82, +1,16] |
| E2 − E0 | +0,81 [−4,04, +6,24] | −2,23 [−6,92, +1,96] |

Bootstrap ghép cặp theo dải, 10.000 lần, seed 0, percentile. Mọi CI chứa 0. T1 tính saved_mm = 0 khi nghiệm sai. Cả 12 lỗi đều là BOUNDARY trước jitter. Margin thấp nhất ở nghiệm hợp lệ là 1,00417 mm. Dải chưa vừa được kiểm trên tấm kéo dài như T1, chỉ tính fits khi qua kiểm trên L thật.

E1 chuyển sang hình chính xác 27 lần, vừa ở 3 lần. E2 chuyển 8 lần, chỉ vừa ở set_000155. Bảy ca vừa khác của E2 không chuyển. E0 và E2 khác kết quả ngay cả ở nhánh thường nên chưa thể quy toàn bộ mức tăng cho hình chính xác.

## Tái lập

- [Rows](rows.jsonl) ghi run, prep gốc, excess, thời gian từng pha và checker. Dùng đúng 30 artifact prep từ T1, không dựng lại. Nhóm 19 theo c3_initial_excess REF33/DEV40 của parity tại db30f6c như t1_summarize. Dải prep thực có 8 ca dư ≤1%.
- Cùng runner từng bộ ba, 3 CPU, seed 42, pad_warm một lần, sep 1,005. E0 tối đa 45 s, E1 chia 33 + 12 s từ nghiệm cuối đã pad, E2 theo dõi log sau 8 s và restart exact nếu chưa rút được chiều rộng. Dừng khi chiều rộng có pad đạt mục tiêu. Chừa khoảng 1 s cho I/O mỗi pha. Như T1, checker và jitter đo ngoài wall nén. Tính cả chấm lâu nhất 46,09 s.
- Checker có cùng blob 3294d76e với main. Dùng [workflow](../../experiments/c3_exact/c3.yml), [runner](../../experiments/c3_exact/exact.py) và [tổng hợp](../../experiments/c3_exact/summary.py). Chỉ lấy loạt c3-b đủ 90 rows, không ghép loạt c3-a do 3 job bị ngắt giữa lúc ghi JSON.
- Actions [1](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49606761489), [2](https://github.com/wibulord2k7/geo-sweeps/actions/runs/49606733850), [3](https://github.com/KenGieth/geo-sweeps/actions/runs/49606734619), [4](https://github.com/thegayaic-cpu/geo-sweeps/actions/runs/49606738002), [5](https://github.com/lenamkhanh070820072-cloud/geo-sweeps/actions/runs/49606745545), [6](https://github.com/user07080403-lab/geo-sweeps/actions/runs/49606749358).
