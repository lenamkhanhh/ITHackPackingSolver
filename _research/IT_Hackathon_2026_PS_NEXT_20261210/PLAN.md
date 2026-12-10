# Kế hoạch 10 ngày trước proposal

Đây là kế hoạch thực nghiệm, không phải kết quả hay cam kết cải thiện. Chỉ ngày đầu có screening triển khai trong giai đoạn này; các benchmark/operator bên dưới chưa chạy. Giữ current làm baseline, checker nguyên SHA và hard120. Chạy compute trên Kaggle, không trên laptop.

## Hai tuyến chính, một tuyến có điều kiện

- **Hình học/heuristic:** thao tác theo mảnh thiếu/vật cản và điều khiển restart/target; tận dụng native engine, adapter và runner đã có. Phải có đối chứng random và ablation từng thay đổi.
- **ML chọn thao tác:** model nhỏ từ đặc trưng hình học/trạng thái để chọn operator. Tạo nhãn từ checker + WA + timing. Không dùng tên/hash input, output tương lai hoặc lookup nghiệm làm feature.
- **Deep/RL có điều kiện:** kiểm pretrained rl_nester và CGAL wheel; tối đa nửa ngày chẩn đoán tích hợp trước khi quyết định mở nhánh thử nghiệm. Không tự động tiêu GPU quota hoặc train từ đầu. Có pretrained chạy đúng ràng buộc mới bench đối chứng.

Dependency rl_nester đã pin NumPy <2, trong khi môi trường benchmark hiện tại
dùng NumPy 2.3.5. Nếu tích hợp, phải dùng môi trường riêng và giao tiếp JSON,
không hạ dependency của checker/baseline. Reward occupancy của nguồn cũng
không tự tương đương số bộ đầy đủ: cần adapter demand/no-mirror/gap và kiểm
đầu ra bằng checker gốc. Hiện chưa xác minh wheel/weights Drive truy cập được.

## Lịch theo mốc

| Ngày | Công việc | Đầu ra kiểm chứng được |
|---|---|---|
| 1 | Prior art, audit khả năng ML từ benchmark cũ; thiết kế operator và split | RESEARCH, screening có source/hash/model/protocol, phân biệt oracle/replay/fresh run |
| 2–3 | Prototype operator, kiểm checker; pilot trên development | current / warm / random phá / phá theo hình học; log thao tác thật, không thay checker |
| 4–5 | Khóa thư viện action, sinh nhãn training; model tabular và luật đơn giản | Dataset nhãn có input/source/seed/timing/hash; model cố định, grouped validation |
| 6–7 | Ablation chọn N/chia thời gian/operator; pretrained RL chỉ khi assets hợp lệ | Bảng các yếu tố và chi phí training; giữ cả kết quả âm |
| 8 | Chốt cấu hình, model, source và protocol | Freeze trước khi mở evaluation mới; không tiếp tục tune trên test |
| 9 | Evaluation nhiều input/seed, cùng VM theo block | Raw outputs, certificates, timings, checker verdicts, CI và W/T/L |
| 10 | Tái chấm/kiểm hash, cập nhật README và nội dung proposal | Kết luận bounded, demo CLI, bảng baseline/ablation, giới hạn và hướng tiếp |

## Data và chống rò rỉ

40 input lịch sử chỉ là tuning/replication. Từ 960 input còn lại, dự kiến 200 training, 60 development và 120 evaluation; phần còn lại dự phòng. Đây chưa phải danh sách ID đã khóa: phải audit duplicate/family trước. Các biến thể cùng contour/family phải ở cùng split; không chỉ tách theo seed hay filename. Nếu số group không cho phép đủ quota, điều chỉnh và công bố số thực trước khi chạy.

Nhãn training là điểm của action trên cùng input, không phải optimum. Không fit scaler/feature selection/model trên evaluation. Đặc trưng có thể gồm tỉ lệ diện tích bộ, số mảnh, độ lõm, aspect ratio và phân bố kích thước; trạng thái online chỉ lấy từ thời điểm ra quyết định. Ghi thời gian tạo feature/inference trong 120s.

## Budget rút gọn theo yêu cầu chạy nhanh hơn

Áp dụng sàng lọc 20s → 60s → 120s, chỉ giữ ứng viên tốt để lên vòng sau.
20/60s không được quảng cáo là kết quả đúng budget cuộc thi. Xếp hạng có thể
đổi theo budget, nên cấu hình được chọn phải qua development 120s trước final.
Tối đa hai action sau sàng lọc được tạo nhãn đầy đủ 120s cho ML; không coi nhãn
20s là nhãn 120s, không điền điểm giả cho action chưa chạy.

| Pha | Lịch tối đa dự kiến | Run | VM-giờ trần solver |
|---|---|---:|---:|
| Pilot | 8 input × 4 cách × 2 seed × 20s | 64 | 0,36 |
| Sàng lọc thư viện | 200 training × 4 action × 1 seed × 20s | 800 | 4,44 |
| Nhãn ML đầy đủ | 200 training × 2 action đã chọn × 1 seed × 120s | 400 | 13,33 |
| Development ngắn | 60 input × 3 cách × 1 seed × 60s | 180 | 3 |
| Development xác nhận | 60 input × 3 cách × 1 seed × 120s | 180 | 6 |
| Main khóa | 120 input × 2 finalist × 3 seed × 120s | 720 | 24 |
| Ablation khóa | 60 input chọn trước × 2 control bổ sung × 3 seed × 120s | 360 | 12 |
| **Tổng trần dự kiến** | 20s/60s/120s báo riêng | **2.704** | **63,13** |

So với lịch ban đầu 108,8 VM-giờ, giảm khoảng **42% chi phí solver dự kiến**
trên giấy; chưa phải engine đo được nhanh hơn 42%. Nếu tám VM độc lập khả dụng
thì khoảng 7,9 giờ solver lý thuyết, so 13,6 giờ trước; chưa gồm queue/setup,
training, IO/rejudge hoặc việc phải loại một candidate. Không cam kết tám slot
luôn trống. Kiểm owner, quota, active sessions trước cấp phát; không dùng GPU
cho PackingSolver chỉ để kỳ vọng CPU code tự nhanh hơn. Không chạy hai phía
tranh CPU trên cùng VM. Pilot chỉ tái dùng khi source/data/seed/protocol trùng.

## Đối chứng và cổng quyết định

- Pilot: current, warm nguyên trạng, random phá, phá theo hình học; cùng repair runner và cap. Nếu chỉ perturb initial thì ghi đúng tên, không gọi fixed-item LNS.
- Main chỉ current và candidate tốt nhất được chọn trên development (heuristic hoặc ML). Ablation trên 60 input chốt trước bổ sung random phá matched và một đối chứng khác (heuristic tĩnh hoặc policy luật). So mọi control trên cùng tập 60; không suy thành đo đủ 120 input cho control chỉ chạy 60. Nếu ML/RL không đạt điều kiện thì báo loại, không thay test sau khi xem điểm.
- Mọi phía dùng checker cũ, 1 mm, không mirror, ba logical CPU và external hard120 gồm startup/preprocess/search/feature/inference/output. Giữ best valid incumbent. Timeout/nonzero/invalid chấm n=0, WA=diện tích vải; không cứu output trễ.
- Cùng input/seed, các cách chạy trên cùng VM theo block tuần tự; xoay thứ tự. Không chạy hai solver chia CPU cùng lúc trên một VM.
- Primary metric: tổng WA theo input/seed; thêm utilization, W/T/L, invalid/timeout, wall time và anytime trace. Các đường anytime cần instrumentation, không suy từ final certificate.
- Bootstrap theo **input/family**, gộp seed trong input; không coi ba seed là ba hình học độc lập. Dùng paired 95% CI cho chênh lệch WA.
- Nhận candidate nếu không có thất bại, tổng WA thấp hơn current, CI chênh lệch loại 0, WA thấp hơn ở từng root và không quá 10% input thua ở mỗi root. Công bố cổng trước evaluation; nếu không đạt thì giữ current và giữ nguyên kết quả âm.

## Dừng sớm để không lãng phí

- Nếu oracle của thư viện action gần như không hơn current: bổ sung operator có giá trị trước khi train selector lớn hơn.
- Nếu replay ML không thắng cấu hình cố định: chưa có lý do tăng lên DL chỉ vì mô hình nhỏ không thắng; xem dữ liệu/feature/thư viện action trước.
- Nếu pretrained thiếu weights/wheel hoặc adapter chưa qua checker: hạ thành research artifact, không gọi là benchmark chạy thành công.
- Không đưa mục tiêu “giảm X%” thành kết quả proposal trước khi có measurement đúng protocol.
