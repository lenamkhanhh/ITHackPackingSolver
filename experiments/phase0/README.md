# Phase 0 — khảo sát 25 ca BTC trên năm phương án

## Thiết lập

Mỗi phương án nhận 1.800 giây tính từ khởi động và ba lõi CPU, seed 42.
Giữ checker SHA-256 532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b
và phép kiểm margin gốc, ngưỡng 1,0001 mm. Không thay solver mặc định.
Tất cả solver chạy trên Actions. Máy cá nhân đóng gói, thu và phân tích.

25 ca được lấy cố định trong năm nhóm số bộ và năm phân vị độ lõm mỗi nhóm.
Mỗi ô lấy một ca với seed lấy mẫu 20261222. Trọng số mỗi ca bằng tỷ lệ
quần thể thuộc ô đó. Đây là dữ liệu phát triển đã xem, chưa phải kiểm thử mù.
125 lượt chia 21/21/21/21/21/20 vào sáu geo-sweeps, max-parallel 20 mỗi tài khoản.
Các phương án cùng ca chạy trên runner riêng. So sánh số bộ theo ID. Tốc độ
khác máy chỉ dùng mô tả. Không gọi đây là so cặp cùng runner.

## Những phương án thực sự triển khai

| Mã | Cách chạy |
|---|---|
| hybrid | V1 gốc với C1/C3/hạn hai nhánh nhân từ 300 lên 1.800 giây. Giữ các ngân sách nhỏ cố định. |
| continuous_tile | Nhánh tìm ô V1 trên ba CPU. Mọi lần dựng ô cho xoay liên tục. Kho ô và cách ghép của V1 giữ nguyên để đo riêng thay đổi hướng đặt và lịch dùng ba CPU. |
| coarse_to_fine | Rút mảnh nhỏ dưới 2,5% diện tích bộ, cạnh bao dài dưới 35% khổ. Dựng toàn bộ mảnh lớn của n+1 bằng Sparrow, rồi đặt mảnh nhỏ theo tiếp xúc/lưới và tám góc. Chưa có hấp thụ tràn và nén lại toàn tấm. |
| columns | Sinh dải đơn loại bằng Sparrow với một tới bốn lần số lượng của loại đó trong bộ. MILP chọn số lần mỗi dải để đúng lượng mảnh của n+1. Ghép nối tiếp và kiểm hình thật. Đây là kho cột tăng dần, chưa có pricing theo biến đối ngẫu hoặc dải ghép hai loại. |
| periodic | Dùng lại gf_free có ảnh lặp thật và gradient XY/góc từ kernel Rust. Dựng dải khởi đầu, tối ưu một hoặc hai bộ trong chu kỳ, trải đủ số mảnh và kiểm lại trên tấm hữu hạn. Chưa có đối xứng p2. |

Bốn phương án mới cùng có xếp hàng đầy đủ làm nghiệm ban đầu, độc lập với
output BTC cũ. Chỉ kết quả qua checker và margin mới ghi đè. Không dùng
nghiệm 300 giây đã lưu làm điểm khởi đầu. Vì thế có thể thấp hơn V1 nếu
hướng mới không tìm được nghiệm tốt. Giữ cả các kết quả đó trong phân tích.

## Mã và log

- plan.py cùng plan.json ghi rõ 25 ID, nhóm, trọng số và thứ tự phân bổ.
- methods.py triển khai bốn hướng, events.py ghi thời gian, số bộ, seed,
  số mảnh, độ dài dải, trạng thái MILP và diễn biến tối ưu chu kỳ.
- worker.py dùng Linux affinity ba CPU, diệt cả nhóm tiến trình ở hạn cứng,
  lưu CPU user/system, RAM đỉnh, stdout, grade và rows.
- launch_local.py dùng hạ tầng vận chuyển mã hóa đã có. Thêm log ô và chuỗi
  vào source đóng băng chỉ trong payload. Hash mọi tệp và input trước khi chạy.
- monitor.py thu artifact, đòi đủ năm phương án hợp lệ và nhánh đặc thù thực sự
  được gọi ở smoke rồi mới ghi cổng qua. Lượt đầy đủ kiểm hash methods khớp smoke.
- analyze.py chỉ xếp hạng khi đủ 125 job duy nhất. watch_local.py thu kết quả,
  tạo báo cáo, giữ log và push nhánh codex/phase0. Không merge hoặc push main.

Mỗi phương án dừng tìm trước hạn để ghi/kiểm tra kết quả. Chấm độc lập sau
đồng hồ solver, không tính thời gian cài thư viện hoặc tải payload vào 1.800 giây.
Một seed trên mẫu này chỉ đánh giá hướng đáng đầu tư, không chứng minh trần tối ưu.

## Lệnh vận hành

Từ thư mục repo, không chạy solver trên laptop.

```sh
python -m unittest discover -s experiments/phase0 -p test_phase0.py -v
python experiments/phase0/launch_local.py smoke
python experiments/phase0/monitor.py phase0-smoke-v3
python experiments/phase0/launch_local.py full
python experiments/phase0/monitor.py phase0-full-v1
```

Artifacts đầy đủ và manifest nằm trong thư mục local PHASE0_25. Bộ theo dõi
cần máy cá nhân còn hoạt động. Actions tiếp tục khi máy sleep, nhưng việc
thu, phân tích và push tự động phải chờ máy hoạt động trở lại.
