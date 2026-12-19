# HYBRID V3 · bản thử nghiệm, chưa thay V1

V3 giữ nguyên mã tìm kiếm của V1 đóng băng. Thay đổi nằm ở lớp điều phối, cách chia CPU và một nhánh xếp mới cho rập dạng khung. Số liệu đo đang chạy, chưa có kết luận.

## Khác V1 ở đâu

| Phần | V1 (`hybrid_v1/frozen/compare.py`) | V3 (`src/bolt.py`) |
|---|---|---|
| Đồng hồ | Bắt đầu sau khi import xong (~0,5 s sau khi mở tiến trình) | Tính từ lúc tạo tiến trình |
| Chấm lại cuối lượt | Checker + margin tới 4 lần sau giây 116 | Không chấm lại nhánh khối (nhánh đã kiểm trước khi ghi). Nhánh ô được chấm nền trong lúc chạy, chỉ chấm layout có thể thắng |
| Hạn giờ | Ca nặng vượt 120 s trên máy chậm hơn Actions (3/7 ca `lt_bien_nhieu_dinh` trên máy thử) | Lịch giữ như V1 (ô 113,3 s, khối 116,3 s), giết tiến trình theo giờ, luôn ghi output trước ~117,3 s |
| Ca nặng | Ghi điểm đúng hạn hoặc 0 | Hạn nhánh ô lùi sớm theo thời gian chấm dự đoán |
| Chia CPU | Luật cố định | `src/policy.py`: `BOLT_POLICY=v1` (mặc định, giống V1), `block3`, `tile3`, `b2t1`, `b1t2` |
| Rập dạng khung | Chỉ Sparrow | `BOLT_BLF=1`: nhánh NFP-BLF tự viết (`src/nfpblf.py`) chạy song song 30–40 s, chỉ khi phát hiện khung |

## Chạy

```bash
python experiments/hybrid_v3/assemble.py /tmp/v3        # dựng cây chạy từ frozen V1 + src/
python /tmp/v3/bolt.py --input in.json --output out.json  # Linux: cần spyrrow đã vá như V1
```

`assemble.py` thực hiện một lần các biến đổi mà `compare.py` của V1 làm lúc chạy (entry poly/disk, pace kernel). Cây đã dựng có `assembled.json` ghi SHA-256 từng tệp. Trên Windows, harness `bench/xp` dùng bản build Sparrow, libfast và spyrrow cho Windows cùng `bench/xp/winshim/sitecustomize.py`.

## Trạng thái

- Đã kiểm trên Windows: chạy đúng, ghi output hợp lệ, `chenh_kich_thuoc_053` đạt 33 bộ với `BOLT_BLF=1` (V1 28).
- Chưa kiểm trên Linux. Chưa có phép đo cặp đủ mẫu. Kết quả sẽ ghi ở `results/hybrid_v3/`.
- Nhánh NFP-BLF chạy riêng chỉ thắng V1 ở 1/50 ca `chenh_kich_thuoc` đầu tiên. Cần đo trong pipeline trước khi bật mặc định.
