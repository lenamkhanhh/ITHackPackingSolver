# Vòng 5 — kết quả và VAL ngoại lệ (đã dừng)

5A đã đo trên output cũ; mốc 684/700 được xác nhận. Rows thực: 15 ca thua, 18 ca hòa.
Giữ checker, seed 42, 3 CPU, budget 120s, margin ≥1,0001 và wall ≤110s; mặc định không đổi, locked chưa mở.
Cổng ban đầu, trước ngoại lệ bên dưới: DEV/VAL giữ A/A Vòng 4, VAL đồng thời giữ mục 3 (CI WA âm, thua ≤1 bộ); chỉ sửa tối đa một lỗi cài đặt mỗi thành phần, không dò thêm tham số Sparrow.
Mục 9–10 mới đã được lưu cùng báo cáo; hạn 23:59 ngày 16/12 (Asia/Saigon).

5A hoàn tất từ output cũ, không chạy lại solver: 684/700 bộ; 15 ca thua, 18 ca hòa (sửa số 18 ca thua trong giao việc).
12/15 ca thua không đủ diện tích ở đuôi để bù số bộ thiếu; 3/15 chỉ đủ điều kiện diện tích, chưa chứng minh đặt được hình học.
Vấn đề chính cần giải là mật độ/khả năng tận dụng lỗ bên trong, không chỉ lấp đuôi; kết quả này được dùng để triển khai 5B rồi 5C.
DIAG.json có chiều dài đuôi, mật độ, số khối và k/khối từ stdout hoặc DP tái dựng; chiều dài làm tròn và nén toàn dải làm số khối chỉ là kế hoạch trước nén.
Không đọc code đối thủ hoặc chép hằng số; dùng output/stdout đã lưu, đoán hình học được ghi rõ giới hạn.

**5B — chèn trọn bộ vào lỗ, mảnh cũ cố định.**
DEV40: 986→986 (Δ+0), BTC +0, CI tổng95% [0.0, 0.0], thua tối đa 0; FAIL A/A; wall 106.92s.
DEV1 Δ+1, wall 112.91s; sửa đúng một lỗi kiểm lặp/thiếu giờ chấm. Chèn lỗ: thử 38/40 ca, thêm 0 bộ so với layout trước chèn; không quy Δ do nhiễu cho cơ chế này.
VAL và 33 tham chiếu/BTC790: không chạy vì DEV chưa qua cổng; không bật thành phần này.
Thành phần để OFF; giữ stack trước đó. Không dùng reference/locked để chỉnh; mặc định giữ nguyên.

**5C — khối chung k=1..4, dải theo hình học và nén khối lâu hơn.**
DEV40: 991→995 (Δ+4), BTC +0, CI tổng95% [-4.0, 16.0], thua tối đa 1; FAIL A/A; wall 107.59s.
196/203 khối lạnh hợp lệ; nén 37 ca khoảng 39s/khối, 36 khối chọn nén ngắn hơn; chưa chuyển thành đủ số bộ tăng. Không đổi khe/tham số Sparrow; giữ output atomic.
DEV không qua cổng; VAL sau đó chạy đúng một lần theo ngoại lệ bên dưới. Không chạy 33 tham chiếu/BTC790.
Thành phần để OFF; giữ stack trước đó. Không dùng reference/locked để chỉnh; mặc định giữ nguyên.

Mục tiêu 10.5 chưa đạt: không stack nào đủ cổng để chạy mới 33 tham chiếu/BTC790; số 684/700 vẫn chỉ là mốc cũ.
Hai thiết kế ban đầu chưa qua cổng; sau VAL phát hiện lỗi ghép nhánh 5C, Khánh duyệt sửa riêng và đo lại theo mục cuối.
Đề xuất phá–sửa cục bộ trong NEXT_ACTION_PROPOSAL.json đã bị Khánh từ chối; không triển khai hoặc chạy.

**Ngoại lệ Khánh duyệt 14/12 — chỉ dùng lại bản 5C đã đóng băng.**
Không triển khai phá–sửa cục bộ. Cho phép đúng 1 VAL49 dù DEV chưa qua A/A; giữ seed 42, 3 CPU, budget 120s và mọi byte thuật toán/native của DEV.
Cổng VAL riêng: tổng Δn>0, thua tối đa 2, 100% hợp lệ, margin ≥1,0001mm, wall ≤110s; CI báo cáo riêng, không dùng làm cổng và không gọi là thắng nếu chứa 0.
Qua cổng mới chạy 33 tham chiếu cùng minh:3 và BTC790, mỗi tập 1 lần; không qua thì dừng. Xong dừng, không mở hướng mới; locked/mặc định giữ nguyên.

**VAL49 theo ngoại lệ**
1246→1261 bộ (Δ+15), W/T/L=[8, 34, 7], thua tối đa 5; hợp lệ+margin 49/49, wall max 107.67s.
CI95% tổng Δn=[-7.0, 42.0]; ΔWA=+2549657.92mm², CI95% ΔWA=[-4527811.74, 10998205.92]. CI chứa 0: chưa chứng minh tốt hơn.
FAIL điều kiện ngoại lệ → dừng, không chạy 33 tham chiếu/BTC790.

Đã hoàn tất ngoại lệ đúng số lượt được duyệt và dừng; không triển khai phá–sửa cục bộ hoặc mở hướng mới.

**5C — sửa ghép nhánh theo duyệt mới của Khánh.**
Dựng baseline đầy đủ khe 1,02 trước khối, ghi atomic; chọn max nghiệm qua margin và dành ≥35s cho fallback, rút nén khối nếu cần. Không đổi thuật dựng khối/native/checker.
Smoke duy nhất lt_dinh_thang_hang_021: 92 bộ, margin 1,0197287mm, wall 95,78s; baseline an toàn 90, fallback nâng 92. 7 unit test qua, 1 native test bỏ qua trên laptop.
Đóng băng sau smoke; VAL49 mới chỉ 1 lượt, cổng ngoại lệ cũ; CI báo cáo riêng, không mở locked/đổi mặc định. Metadata/rows: runs/ROUND5/5C_BRANCH_REPAIR/.

**VAL49 sửa ghép nhánh**
1245→1290 bộ (Δ+45), W/T/L=[10, 33, 6], thua tối đa 2; hợp lệ+margin 49/49, wall max 96.64s. BTC Δ-2.
CI95% Δn=[3.0, 113.0]; ΔWA=-6774150.23mm², CI95% ΔWA=[-20894517.261172608, 1656465.4736034407]. CI báo cáo trên tập đã tái sử dụng; không suy rộng thành thắng tổng quát. PASS cổng ngoại lệ; chạy 33 tham chiếu và BTC790 mỗi tập 1 lần.

**33 tham chiếu sau sửa, với minh:3**
701→680 bộ (Δ-21), W/T/L=[0, 14, 19], thua tối đa 2; hợp lệ+margin 33/33, wall max 93.38s.
CI95% Δn=[-28.0, -14.0]; ΔWA=+7420214.44mm², CI95% ΔWA=[4975937.695891375, 10023531.181811715]. CI báo cáo trên tập đã tái sử dụng; không suy rộng thành thắng tổng quát. Đã xong lượt đối chiếu được duyệt; dừng sau BTC790, không mở hướng mới.

Actions: 5 fork bị GitHub tự tắt để giảm compute; đã bật lại bằng phiên chủ repo, xác nhận Actions Enabled trên cả 5. Sáu repo sẵn sàng; giữ nguyên lượt BTC đang chạy để không lặp ca.

**BTC790 sau sửa, với control90**
14742→14669 bộ (Δ-73), W/T/L=[30, 652, 108], thua tối đa 1; hợp lệ+margin 790/790, wall max 96.40s.
CI95% Δn=[-97.0, -49.0]; ΔWA=+26689144.16mm², CI95% ΔWA=[16020152.117335087, 36845017.912770845]. CI báo cáo trên tập đã tái sử dụng; không suy rộng thành thắng tổng quát. Chưa đạt mục tiêu 10.5; hoàn tất và dừng, không mở locked/đổi mặc định. Max chỉ bảo toàn baseline/fallback thực chạy; không bảo đảm bằng một lượt control90 riêng đủ ngân sách.
