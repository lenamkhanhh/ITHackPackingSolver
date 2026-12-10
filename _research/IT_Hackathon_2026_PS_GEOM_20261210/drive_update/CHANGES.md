# Đối chiếu tài liệu BTC ngày 10/12/2026

Đối chiếu ba file hiện tại trong [thư mục BTC](https://drive.google.com/drive/folders/1qbiFZDVQR2JTLp1Ldg--HhynToMFABuj)
với bản đã lưu ngày 05/12. Không chỉ dựa vào ngày sửa: đã tải file, kiểm MD5
của hai DOCX, trích paragraph từ XML và diff nội dung. Mẫu DOC được đọc
read-only, macro tắt, không sửa file gốc. Raw hiện tại/text/diff nằm cạnh báo cáo.

| Tài liệu | Sửa lần cuối, giờ Việt Nam | Kích thước hiện tại |
|---|---|---:|
| [02 Đề thuật toán](https://drive.google.com/file/d/1njmnKPSuhtUYkZwaulVTtCOkXdtalkSG/view) | 08/12/2026 10:59 | 204.519 byte |
| [03 Thể lệ](https://drive.google.com/file/d/1jIezSsPTNhp5ivj2uzhcDu2BRN-9w39J/view) | 07/12/2026 19:41 | 3.480.197 byte |
| [01 Mẫu đăng ký](https://drive.google.com/file/d/1MsSBKgikpohKFWonOSFVT1WQr196bjm5/view) | 07/12/2026 19:37 | 139.776 byte |

Drive revision API chỉ trả một revision hiện tại/file, previousRevisionId=null.
Vì thế đây là so với **snapshot local**, không giả vờ đã lấy được revision cũ
từ Drive. Tên người sửa chỉ là revision-level metadata, không quy thành tác
giả từng câu. Không ghi email/photo/permission ID hoặc download URL tạm.

## Các thay đổi ảnh hưởng trực tiếp

1. **Đổi cách ghi nhận khi có vi phạm.** Bản cũ ghi một vi phạm làm cả lời giải
   không hợp lệ, n=0. Bản mới ghi số bộ cuối cùng được tính sau khi trừ các bộ
   bị vi phạm. Điều này ảnh hưởng đánh giá nghiệm lỗi/thiếu đỉnh. Phần cuối đề
   vẫn nói test không hợp lệ hoặc quá 2 phút có WA=diện tích vải. Chưa rõ thế
   nào là lỗi bộ riêng và lỗi toàn test; hai bộ va chạm sẽ bỏ cả hai hay chọn
   một bộ cũng chưa được quy định tường minh.
2. **Đề hiện tại là đề vòng loại.** Cả ba tài liệu nhấn mạnh sản phẩm chung kết
   phải kế thừa vòng loại và phát triển thêm; phần phát triển thêm được công
   bố trước khi bắt đầu chung kết. Không mặc định hai vòng có yêu cầu y hệt.
3. **Vòng loại chọn tối đa 10 đội**, thay cho số [30] trong bản cũ.
4. **Deadline đăng ký/vòng loại:** 20/12/2026 lúc 23:59 giờ VN; chấm sơ bộ
   21/12, công bố danh sách 22/12. Bảng lịch vẫn ghi 26–27/12 cho chung kết và
   đánh dấu dự kiến ở các mốc lập trình/nộp bài.
5. **Thời lượng chung kết đổi từ 24 sang 24+ giờ.** BTC quyết định phần giờ
   cộng thêm và thông báo trước khi bắt đầu. Các mục nộp hồ sơ, chứng nhận,
   hỗ trợ tại chỗ và mô tả tiêu chí kỹ thuật cũng đổi tương ứng.
6. **Mô tả train được sửa:** polygon 4–96 đỉnh, khớp audit đã có; bỏ cam kết
   đường kính quanh trọng tâm tối đa 583 mm. Dòng 8–40 mảnh/bộ trong tài liệu
   vẫn khác tối thiểu 9 quan sát được; đó là mô tả khoảng, không phải lỗi
   schema buộc phải sửa data.
7. **Bỏ mô tả website hiển thị leaderboard**, thay bằng dùng bộ test chấm sau
   khi vào chung kết. Không suy ra đã có benchmark/leaderboard chính thức
   truy cập được lúc này.
8. **Mẫu S1:** thêm các lưu ý vòng loại/kế thừa; bỏ các trường CCCD, ngày/nơi
   cấp và thông tin tài khoản/ngân hàng của trưởng nhóm so với mẫu cũ.

## Các điểm cốt lõi giữ nguyên

6000×1500 mm; mục tiêu tối đa bộ đầy đủ/min WA; quay tự do nhưng không mirror;
khe giữa mảnh 1 mm và không áp khe với biên vải; epsilon 1e-6 mm; tối đa 30
loại, 40 mảnh/bộ, 3–256 đỉnh; thời gian tối đa hai phút; định dạng JSON và
1000 train input. Các phép đo thời gian chi tiết vẫn chờ công bố.

Hồ sơ chung kết vẫn có repo/README, slide tối đa 12 trang, video tối đa ba phút;
thuyết trình/hỏi đáp vẫn theo Điều 12. Các nghĩa vụ khai báo AI và nguồn mở
vẫn còn. Quy định kế thừa vòng loại tồn tại cùng điều khoản mã viết sẵn trước
cuộc thi: nên hỏi BTC cách tính phần tự làm của prototype vòng loại/private
repo, không tự suy ra phải mở public hoặc toàn bộ code hiện có sẽ được tính.
Repo project giữ private theo yêu cầu chủ repo.

## Xử lý trong nghiên cứu / pilot

- **Không sửa checker cũ.** v1.0.1 vẫn là cổng an toàn nội bộ, đòi toàn bộ
  output hợp lệ. Ghi rõ gate này nghiêm hơn cách trừ bộ mô tả mới, không gọi
  nó là checker BTC mới.
- So current và candidate bằng output hoàn toàn hợp lệ, cùng gate/budget.
  Với output như vậy, cách trừ bộ không thay n/WA; 492 run hợp lệ trước vẫn
  có giá trị theo các ràng buộc hình học giữ nguyên. Không tuyên bố các ca lỗi
  trong corpus cũ có điểm chính thức đúng với mô tả mới.
- Chưa tự thiết kế phép salvage lỗi. Chỉ tạo evaluator mới, tách phiên bản,
  khi có quy tắc giải quyết lỗi liên bộ hoặc checker chính thức đủ rõ.
- 20/60s là screening, 120s là phép đối chứng gần budget đề; cả ba chưa phải
  kết quả trên bộ test/thiết bị chấm BTC.

Các câu hỏi BTC cần làm rõ: lỗi nào trừ một bộ/lỗi nào loại toàn test; va
chạm giữa hai set xử lý ra sao; cách đo thời gian và giới hạn CPU; prototype
vòng loại/mã viết sẵn được kế thừa và tính điểm kỹ thuật thế nào.
