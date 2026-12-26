# Chia việc cho 10 phiên Codex

**Bổ sung cho phiếu 01–10.** Đọc [bản đồ mã và kiểm tra API](QUALIFICATION_TO_FINALS.md) cùng [thí nghiệm theo phiên](FIELD_NOTES.md). Phiên 02 có thể tái lập bảng từ JSON trước khi có code mới. Phiên 05 phải xác nhận warm-start thật trước khi đo. Giữ nguyên quyền sở hữu bên dưới.

[Đọc kiến trúc](ARCHITECTURE.md) · [Mã thí nghiệm J1–J8](BIG_JUMP.md) · [Nguồn tham khảo](RESEARCH.md) · [Lỗi tái hiện](CLEANUP.md)

## Cách bắt đầu

Người điều phối lấy một SHA chung bằng `git fetch origin integration/finals-hub` rồi `git rev-parse origin/integration/finals-hub`. Gửi **cùng SHA đã chốt** cho mọi người. Mỗi phiên có thư mục làm việc riêng. Ví dụ phiên 03 chạy từ repo gốc sau khi thay SHA và đường dẫn cho đúng máy.

```bash
git worktree add -b finals/lab-03 ../lab-03 SHA_CHUNG
cd ../lab-03
```

Nếu có 6 phiên, mở 01, 02, 03, 04, 05, 06 trước. Khi có thêm người, mở 07–10. Các phiên bắt đầu bằng fixture nhỏ, không cần đợi nhau. Người phụ trách 01 ghép sau khi từng đề xuất đã được duyệt. Khi có commit mới từ Claude hoặc web, ghi SHA vào nhật ký rồi kiểm tra lại với mốc chung trước khi đổi nền.

## Prompt dùng chung

```text
Bạn phụ trách DUY NHẤT phiếu NN ở docs/CODEX.md trên SHA_CHUNG của repo private ITHackPackingSolver. Đọc README, tài liệu kiến trúc, BIG_JUMP, CLEANUP và code đang chạy trước khi sửa. Xác nhận SHA, nhánh riêng, phạm vi file và nêu một phản ví dụ có thể làm ý tưởng thất bại. Không sửa file phiên khác, main, nhánh Claude, web gốc, checker, dữ liệu, kết quả gốc hay mặc định. Không tự chạy benchmark lớn hoặc dispatch Actions. Không gửi rập hoặc khóa ra ngoài.
Làm một thay đổi có thể bật/tắt. Tạo test độc lập trong finals_core/tests/test_lab_NN.py hoặc test web tương ứng. Dùng dữ liệu giả nhỏ cho test nhanh. Không giảm tiêu chuẩn để test qua. Nếu chưa có adapter, dùng fixture và mô tả chính xác điểm nối. Không thay pipeline trừ phiên 01. Kết quả tạm ở runs/NN/. Chỉ commit phần sở hữu trên nhánh riêng. Ghi docs/lab/NN.md gồm SHA, lệnh, test, kết quả thật, ca xấu, cách tắt, phần chưa đo và đề nghị ghép hoặc bỏ. Trả hash và đường dẫn cho người điều phối, không merge.
```

Thay NN và SHA_CHUNG, sau đó dán thêm dòng công việc tương ứng. Ví dụ phiên 03 nhận yêu cầu “Làm J1. Trả tập tỷ lệ cỡ theo giới hạn thật và chi phí ước lượng. Chứng minh trên ví dụ có số dư rằng cột bổ sung vẫn được giữ”.

| NN | Quyền sửa ngoài test và báo cáo riêng | Việc phải giao | Kiểm tra quyết định |
|---|---|---|---|
| 01 | `finals_core/pipeline.py`, `finals_core/lab_adapter.py` | Tích hợp, cờ mặc định tắt, giữ phương án đủ đơn đã kiểm, ghi thời gian và lý do thay thế. | Bật từng cờ độc lập. Nếu bước cuối lỗi hoặc hết giờ vẫn trả được bản hợp lệ trước. |
| 02 | `tools/finals_eval/` | Ghép hàng theo khóa, báo 10+1 đơn riêng, đối chiếu 80,67% và 81,42%, bootstrap theo đơn. Dùng lại rows. | Từ chối khóa trùng, thiếu, sai mode hoặc khác limits khi so thuật toán. Cho so hai cấu hình giới hạn khi ghi rõ khác biệt. |
| 03 | `finals_core/cop/ratio_pool.py` | J1, sinh cột ngắn và dài, dự đoán chi phí bằng số mảnh. | Đơn chỉ có M, số lượng lẻ, max_sets=1, max_sets=6 và bàn quá ngắn. |
| 04 | `finals_core/cop/feedback_lab.py` | J2, giải trên kho đã đo và nhánh có phạt. Tái hiện hai lỗi COP trước khi đề nghị thay đổi. | Trường hợp toàn cột chưa đo, MILP trả None, dự đoán quá tốt và kế hoạch bị tách vụn. |
| 05 | `finals_core/nesting/race_lab.py` | J5, đánh ưu tiên bằng mét tiết kiệm mỗi giây, chia luồng và dừng đúng hạn. | 1, 3, 4, 12 workers. Không trả về 0 nhánh, không vượt tổng lõi. Giữ nghiệm ngắn nhất đã kiểm. |
| 06 | `finals_api/` | Cầu nối Python theo hợp đồng API, kiểm mọi phương án trước khi xuất. Cung cấp JSON giả cho web. | Hủy job, giới hạn đầu vào, thiếu cỡ, sai góc, xử lý 2 đơn đồng thời và khóa có quantity > 1. |
| 07 | `finals_core/nesting/orient_lab.py` | J6, gọi biến thể hướng thật, loại trùng theo hình và ràng buộc. | Bộ có hai mảnh bắt buộc cùng góc, khóa mâu thuẫn, cỡ có chung id, một bộ duy nhất. |
| 08 | `finals_core/cop/pricing_lab.py`, `finals_core/cop/exchange_lab.py` | J3 rồi J4. Sàng cột theo đối ngẫu và đổi hai tỷ lệ bảo toàn vector đơn. | So với liệt kê hết ở bài nhỏ, kiểm đơn bằng số nguyên. Không dùng giá dự đoán để tuyên bố thắng. |
| 09 | `finals_core/nesting/contact_lab.py`, `tools/finals_profile/` | J7 và đo J8, tìm điểm nghẽn xếp hàng IN51 và Z80252, thử sửa vùng cuối. | Khóa giữ nguyên, không mất mảnh, kiểm tiếp xúc và sai số sau đọc lại. Chưa thay Rust khi chưa có profile. |
| 10 | `finals_web/js/api-client.js`, `finals_web/test/api-client.test.js` | Adapter web với fixture của 06. Hiện tên engine, trạng thái và so phương án. Bàn giao đoạn nối cho chủ web. | Server mất kết nối, hủy, kết quả cũ đến muộn, phương án không hợp lệ, tải lại JSON. |

## Giao diện đề nghị để ghép

- 03 và 08 trả danh sách tỷ lệ theo tên cỡ và nguồn sinh. 04 nhận các cột cùng chiều dài mm đã kiểm hoặc `None`, trả kế hoạch và lý do loại. Kế hoạch gồm tỷ lệ và số lớp, không gắn giả một bố cục cho cột chưa đo.
- 05 nhận danh sách yêu cầu, worker, hạn tuyệt đối theo đồng hồ đơn điệu và hàm xếp do 01 cung cấp. 07 chỉ tạo hướng hợp lệ. 09 nhận bản sao bố cục và danh sách khóa. Mọi ứng viên trả về đều qua cổng kiểm của 01.
- 06 và 10 thống nhất fixture trước, trạng thái `queued/running/ready/failed/cancelled`. ID phương án liên kết trực tiếp với bản JSON đã chấm. Không tự đổi sang engine khác khi gặp lỗi.
- 02 lưu mỗi dòng gồm `commit, case, input_sha256, mode, seed, limits, profile, workers, variant, wall_s, valid, strict_ok, fabric_m, order_area_mm2, fabric_area_mm2, output_sha256, reason`. Thiếu trường lịch sử thì đánh dấu thiếu, không điền số giả.

**Thứ tự ghép**. 01 và 02 chốt log, 06 và 10 chốt giao diện, 03 và 04 thử riêng rồi ghép, tiếp đến 05 và 07. Chỉ mở 08 và 09 vào bản tích hợp khi có cải thiện độc lập. Bất kỳ phương án nào sai đơn, vượt hạn hay đổi mảnh khóa đều bị loại. Quyền thay mặc định và lịch đo lớn thuộc trưởng nhóm.
