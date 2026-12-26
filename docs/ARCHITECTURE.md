# Từ đơn hàng đến bàn cắt

[Trang chính](../README.md) · [Đề và yêu cầu](https://docs.google.com/document/d/1BrpsByQTJB5BOQNtbVwdt5wnYKi7borzgIzL2y0qc6k/edit?tab=t.0) · [Đặc tả ban đầu của Claude](CLAUDE_FINALS_COP_NESTING_E2E.md)

## 1. Đọc đúng bài

Vòng loại cố lấy thêm bộ trên một tấm cố định. Vòng này đơn hàng đã chốt số lượng theo cỡ. Xưởng cần biết ghép những cỡ nào trên cùng sơ đồ (marker), mỗi lần trải bao nhiêu lớp và tổng cộng phải lấy bao nhiêu mét vải. Bố cục khít chỉ có ích khi đi kèm kế hoạch cắt đủ đơn.

Gọi `c[m,s]` là số bộ cỡ s trên **một lớp** của sơ đồ m. `H[m] = sum(spreads[m])` là tổng số lớp qua các lần trải. `L[m]` tính từ gốc đến đỉnh xa nhất theo chiều dài. Với mọi cỡ s phải có `sum_m H[m] × c[m,s] = order[s]`. Cần giảm `F = sum_m H[m] × L[m]`. Rút 10 mm trên sơ đồ dùng 65 lớp tiết kiệm 650 mm. Rút 100 mm trên sơ đồ chỉ dùng 2 lớp tiết kiệm 200 mm. Đây là lý do phải xét số lớp khi chia thời gian.

Ví dụ của đề có `W = 1500` mm. Sơ đồ chứa S, S, M dài 184 mm, `spreads = [30]`. Cắt được 60 S và 30 M, dùng 5.520 mm vải. Nếu mỗi bàn chỉ cho 20 lớp thì có thể chia thành `[20,10]`, số sản phẩm và lượng vải giữ nguyên. Ví dụ minh họa phép đếm, chưa nói lên bố cục tốt nhất.

| Trường | Điều cần giữ |
|---|---|
| `W`, `order`, `pieces` | Khổ cố định theo đơn, đơn vị mm. Đọc mẫu bằng cặp `(size,id)`. `quantity` là số bản của chi tiết trong một bộ. |
| `markers` | Mỗi sơ đồ có `marker_id` riêng và danh sách `spreads`. Mỗi phần tử tuân thủ giới hạn lớp. Kiểm tra riêng số bộ trên sơ đồ và chiều dài bàn. |
| `placements` | Mỗi bản của một mảnh có một dòng. Trong sơ đồ, cùng `set_id` phải cùng cỡ và đủ tất cả chi tiết. Số lớp không làm nhân bản các dòng JSON. |
| Xoay | `one_way` giữ 0°. `bundle_one_way` chọn 0° hoặc 180° cho cả bộ. `free_180` cho từng chi tiết chọn một trong hai góc và phải tôn trọng chỉ định của người dùng. |
| Hình học | Giữ thứ tự đỉnh, không phản chiếu. Tịnh tiến bằng `t + p`, xoay 180° bằng `t − p`. Cho phép chạm. Chấm nghiêm trước, đối chiếu mức dung sai 0,01 mm riêng. |

Khi người dùng bỏ trống một giới hạn, hiển thị giá trị đề xuất và lý do. Giữ nguyên các giới hạn họ đã nhập. Mỗi phương án cần qua kiểm tra sau khi ghi rồi đọc lại JSON. Đối chiếu quy tắc xếp hạng ở đề khi hai kết quả lệch không quá 10 mm. Khi so sánh tập dữ liệu dùng `η_all = 100 × Σ diện tích đơn / Σ(W × F)` với cùng đơn vị. Phải công bố số ca hợp lệ trước khi so độ phủ.

## 2. Đường chạy hiện tại

```mermaid
flowchart LR
  A[Đơn hàng] --> B[Đề xuất giới hạn]
  B --> C[Sinh tỷ lệ cỡ]
  C --> D[Chọn kế hoạch bằng MILP]
  D --> E[Xếp từng tỷ lệ một lần]
  E --> F[Đo chiều dài và kiểm tra]
  F --> G[Giải lại kế hoạch]
  G --> H[So phương án đủ đơn]
  H --> I[Thử rút ngắn]
  I --> J[Kiểm tra và xuất JSON]
```

1. [Schema](../finals_core/schema.py) và [chiến lược](../finals_core/cop/strategies.py) đọc đơn, tách giới hạn đề xuất khỏi giới hạn thực dùng. Một **cột** trong bài toán lập kế hoạch là một cách phối cỡ trên một lớp. Cột `(2,1,0,0)` đại diện 2 S, 1 M. Một cột có thể có nhiều bố cục khác nhau.
2. [COP](../finals_core/cop) ước chiều dài khi chưa xếp thật. MILP chọn số lớp nguyên sao cho vừa đủ mỗi cỡ. `min_markers` ưu tiên ít sơ đồ, `high_eff_ratio` ưu tiên tiết kiệm vải, `max_synergy_long` tìm cách phối trên sơ đồ dài, `balanced_factory` cân bằng vận hành, `single_size_baseline` tách từng cỡ. Nhiều tên chiến lược có thể dẫn đến cùng một kế hoạch.
3. [Pipeline](../finals_core/pipeline.py) gom tỷ lệ trùng, chia thời gian, gọi [Spyrrow](../finals_core/nesting/spyrrow_engine.py). [Chia hướng](../finals_core/nesting/bundle_split.py) quyết định bộ nào được quay. [Phương án xếp hàng](../finals_core/nesting/fallback.py) giúp có kết quả khi tìm kiếm thất bại. Luôn kiểm tra cả chiều dài bàn.
4. `replan_with_real` thay số dự đoán bằng chiều dài thật ở các cột đã đo. Khi kế hoạch mới dùng cột chưa đo, phải xếp lại và tính đủ chi phí trước khi so với phương án đang giữ.
5. `full_check_ranked` ưu tiên tìm phương án đứng đầu qua kiểm tra. `slp_pass` dùng [bộ dịch chuyển giữ góc](../finals_core/nesting/compact_finisher.py) và [hàm SLP dùng lại từ vòng loại](../experiments/bolt_z300/slp_compact.py). SLP giải liên tiếp các bài toán tuyến tính nhỏ để kéo các mảnh lại gần nhau. Kiểm tra hình học thật sau mỗi lần nhận kết quả.
6. [Checker](../finals_core/checker.py) và [báo cáo](../finals_core/transparency.py) phục vụ hai mục đích khác nhau. File nộp có đúng `markers` và `placements`. Báo cáo phục vụ giải thích giới hạn, số sơ đồ, số lần trải, bộ theo cỡ, chiều dài, độ phủ, vải thừa và thời gian.

## 3. Khoảng cách từ CLI đến sản phẩm

| Trên web | Điểm nối Python | Điều kiện nghiệm thu |
|---|---|---|
| [Worker JS](../finals_web/js/worker.js) gọi [solver JS](../finals_web/js/solver.js) | `solve_order` | Hiện rõ engine. Mỗi lựa chọn hiển thị phải có JSON tương ứng qua checker. Tránh đếm trùng kế hoạch chỉ đổi số thứ tự. |
| Tạo một sơ đồ | `nest_single_marker` | Chấp nhận tỷ lệ tự nhập hoặc gợi ý, hiển thị số bộ trên một lớp. Phân biệt với trạng thái đã đủ đơn. |
| Kéo và khóa mảnh | [lock_renest](../finals_core/nesting/lock_renest.py) | Giữ đúng từng bản mảnh, kể cả `quantity > 1`. Kiểm lại giới hạn và toàn đơn sau khi thay sơ đồ. Nếu không hợp lệ, giữ bản cũ. |
| [Đọc và xuất](../finals_web/js/plan.js) | Đọc lại output và gọi checker | Cả JS và Python cùng kiểm file tải xuống, cùng đơn vị. Cấm gắn nhãn thành công chỉ vì tiến trình đã kết thúc. |

**Các điểm cần kiểm trước khi demo.** Mã hiện tại có cách phá hòa nội bộ dựa vào số lần trải. Khi so điểm theo đề phải dùng tiêu chí thời gian cho trường hợp sát nhau. Không mặc định mọi phương án phụ đều đã qua kiểm tra toàn đơn. CLI có thể tạo tệp ngay cả khi kết quả bị đánh dấu không hợp lệ. Lớp web cần kiểm tra lại trước khi cho xuất.

**Hợp đồng đề xuất, chưa triển khai.** Web gửi `POST /jobs` với đơn gốc, mode, limits, seed, profile, khóa và góc. Server trả `job_id`. Web đọc `GET /jobs/{id}` để hiện trạng thái và các phương án đã xác thực. `DELETE /jobs/{id}` hủy đúng tác vụ. Worker cách ly từng đơn, giới hạn CPU/RAM, kích thước tệp và thời gian. Không nhận đường dẫn tùy ý từ client. Chỉ giữ dữ liệu cần thiết, xóa theo thời hạn, không ghi rập của xưởng vào log công khai.

## 4. Diễn tập theo tiêu chí chấm

Ưu tiên buổi trình bày (40 điểm). Mở URL đã triển khai, chọn một đơn, giải thích vì sao đổi số lớp lại thay đổi mức tiết kiệm, so ba phương án hợp lệ khác nhau nếu có, khóa một mảnh, xếp lại rồi tải JSON. Nếu chỉ tìm được ít phương án, hiển thị số thực và lý do. Chuẩn bị ví dụ đủ ba phương án cho buổi demo. Hiện tên đội và thông tin thành viên theo đề.

Với kỹ thuật/AI, khả thi và sản phẩm (mỗi phần 15 điểm), cho xem ràng buộc, đối chứng cùng tài nguyên và thao tác khi nhập sai. Phần sáng tạo (10 điểm) dùng ví dụ 65 lớp ở trên cùng kết quả đo thực. Phần trách nhiệm (5 điểm) nêu nguồn thư viện, cách bảo vệ rập và quyền người dùng duyệt trước khi cắt. Kiểm lại bản đề cuối trước khi nộp.
