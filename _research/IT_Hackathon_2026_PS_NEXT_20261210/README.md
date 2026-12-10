# Research và screening trước proposal

## Trạng thái

Đã hoàn tất prior-art scan, thiết kế protocol 10 ngày và một thử nghiệm ML
chọn cấu hình bằng **offline replay** trên kết quả lịch sử. Chưa triển khai
operator phá–sửa mới, chưa chạy benchmark hình học mới và chưa train DL/RL.
Current solver/checker/budget và raw benchmark trước đó giữ nguyên.

- [Prior art, ma trận khả năng và ba giả thuyết](RESEARCH.md).
- [Kế hoạch 10 ngày, split/ablation/gate và budget rút gọn](PLAN.md).
- [Bảng screening sinh từ run](artifacts/screening/result/SCREENING.md).
- [JSON có từng fold và lựa chọn từng input](artifacts/screening/result/SCREENING.json).
- [Xác minh tải về](COLLECTION_VERIFIED.json).

## Thử nghiệm ML thực sự đã chạy

Dùng 36 input evaluation lịch sử × ba root seed × bốn cách = 432 run đã đo.
Gộp điểm ba seed thành một vector nhãn cho mỗi input, tránh tách seed của cùng
hình sang hai phía. Feature chỉ từ input: diện tích bộ/vải, số loại/số mảnh,
convexity, độ lấp hộp bao, aspect ratio, độ phức tạp và phân bố kích thước.
Không đưa ID/hash input hoặc điểm solver làm feature.

ExtraTrees dự đoán chênh lệch WA tương đối so current cho từng cách. Sáu fold
theo input, năm lần lặp, fit riêng trong mỗi training fold; 128 trees,
max_depth=4, min_samples_leaf=3, n_jobs=1. Không tune hyperparameter bằng kết quả
các fold này. Luật thận trọng chỉ rời current khi model dự đoán giảm WA >1%.

| Policy | Giảm WA so current, TB năm lần lặp | Kết luận trong replay |
|---|---:|---|
| Chọn cấu hình cố định tốt nhất trên training fold | 0% | Chọn current |
| ExtraTrees chọn theo dự đoán | **−0,2473%** | WA tăng; chưa thắng |
| ExtraTrees thận trọng | 0% | Cả năm lần đều giữ current cho 36 input |
| Oracle biết trước nhãn test, chọn một cách/input qua cả ba seed | +1,1565% | Chỉ là trần hindsight, không phải policy triển khai |

ExtraTrees từng lần lặp đạt 0%; −0,3017%; −0,3165%; 0%; −0,6182% giảm WA.
Không chọn một lần tốt nhất để báo. Trần oracle cho thấy thư viện bốn cách
cũ có dư địa giới hạn; trước mắt cần tạo operator tốt hơn thay vì chỉ tăng
độ lớn model chọn trong thư viện cũ.

Đây là kiểm tra khả thi với **36 mẫu hình học đã dùng trước**, không phải 180
mẫu độc lập hay đánh giá holdout mới. Family hình học chưa được audit để group;
candidate library đã từng được chọn trên development. Không chạy lại solver,
không tính feature/inference vào các run cũ, nên không dùng replay làm điểm
hard120 mới. Kết quả này cũng không chứng minh ML nói chung không có ích.

## Tái lập trên worker, không chạy trên laptop

Môi trường đã đo: Python 3.13.18, NumPy 2.1.3, Shapely 2.2.0,
scikit-learn 1.6.1. Dùng môi trường riêng, không sửa dependency benchmark cũ.

```bash
cd _research/IT_Hackathon_2026_PS_NEXT_20261210
python -m pip install -r requirements-screen.txt
python screen_selector.py --data artifacts/screening/data.json --out /tmp/screen_reproduction_new
```

Output dir phải mới. `test_screen_selector.py` đã chạy trên Kaggle: **8/8 pass**,
coverage statement **93,33%**; sáu contract ban đầu fail đúng NotImplementedError
trước khi triển khai. XML RED/GREEN, coverage JSON, payload và source đúng byte
đều nằm trong artifacts/screening, có MANIFEST và SHA256.

## Compute và collection

Acc2 owner phattruongpo344 được xác minh. Batch CPU version 4 kẹt QUEUED khoảng
10 phút, không có child log; đã dừng đúng phiên đó và xác nhận hết active event.
Sau đó chạy cùng tài khoản/CPU bằng interactive draft, import notebook test
rồi notebook screening. Đây là draft execution, không giả vờ là output của
committed version 4 đã bị cancel.

ZIP kết quả 172.484 byte được tải qua UI và kiểm SHA/inventory trước khi tắt
draft. SHA ZIP:
`13205984aacaa0102c21112f105da033de98202a8666eed2d8dd203086e645c8`.
Không lưu worker bootstrap/credential, iframe URL hoặc notebook project khác.
Sau collection đã xác nhận Draft Session off; không còn job screening chạy.
