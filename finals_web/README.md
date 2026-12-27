# Giác sơ đồ và lập kế hoạch cắt

Web app vòng chung kết IT Hackathon 2026 của đội **Khô Gà Xé Sợi**. Từ khổ vải, đơn hàng và bộ rập, trang phối cỡ, giác từng sơ đồ, so sánh ít nhất 3 phương án và xuất kế hoạch cắt. `index.html` là trang giới thiệu, `ban-cat.html` là phần mềm.

> Trang gọi thuật toán của đội qua máy chủ `finals_api`. Bộ xếp JavaScript trong `js/solver.js` chỉ còn dùng cho nút gợi ý số bộ, trang giới thiệu và bài kiểm tra.

## Chạy

Chạy từ gốc repo, sau khi [cài đặt](../README.md#cài-đặt-windows-python-313):

```powershell
.venv\Scripts\python.exe -m finals_api
```

Muốn có thêm địa chỉ công khai thì dùng `chay-web.ps1` ở gốc repo.

Mở <http://127.0.0.1:8151/ban-cat.html>. `serve.py` chỉ phục vụ tệp tĩnh: xem trang và mở JSON kết quả được, nhưng không tính được.

## Kiểm tra

```sh
cd finals_web
node --test
```

Bài kiểm tra gồm ví dụ 1 của đề, từng lỗi ở mục 6, và 10 bộ dữ liệu của ban tổ chức với ba nhóm thiết lập. Cần Node 22 trở lên, không phải cài thêm gói nào.

## Chức năng theo đề

| Mục | Trên trang |
| --- | --- |
| 1.2 | Lập kế hoạch cắt, so sánh phương án, tự chọn phương án hợp lệ có hiệu suất cao nhất |
| 1.2, 3.1 | Nhập số lớp tối đa, số bộ tối đa, chiều dài bàn cắt; ô trống thì trang đề xuất; khổ vải khóa theo tệp |
| 1.2, 4 | Ba chế độ chiều hướng, góc gốc θ chung do phần mềm tự chọn; đặt 0° hoặc 180° so với θ cho từng chi tiết ở chế độ tự do |
| 1.2 | Ba phương án chính: Ít vải nhất, Ít sơ đồ, Ít lớp vải |
| 1.2 | Kéo, xoay, khóa, bỏ ra, hoàn tác, giác lại phần chưa khóa, báo bộ thiếu chi tiết |
| 1.3 | Giác một sơ đồ theo số bộ tự nhập hoặc được gợi ý |
| 3.2 | Hình sơ đồ, 8 chỉ tiêu, JSON kết quả, báo cáo HTML in được ra PDF |
| | Đo khe giữa hai chi tiết, soi vải thừa |
| | Giác trực tiếp: mỗi bản tốt hơn bay lên bàn cắt ngay lúc đang tính, có đường hiệu suất, nhật ký và nút tua lại (`js/live.js`) |
| | Chạy thử xưởng: diễn cả kế hoạch, trải từng bàn, cắt, chia thùng theo cỡ, số còn thiếu đếm về 0 (`js/factory.js`) |
| | Danh sách các lần chạy trong phiên, bấm để mở lại |
| 6 | Kiểm tra mọi điều kiện, sai số 0,01 mm; mở lại được JSON kết quả để kiểm tra |

## Nối với thuật toán

`js/api-client.js` gửi việc tới `finals_api` rồi hỏi trạng thái đều đặn. Máy chủ trả sẵn dạng dữ liệu của trang: `placed: [{ type, set, turned, x, y, locked }]`, cùng góc gốc `theta` của phương án.

| Trang | `finals_core` |
| --- | --- |
| Lập kế hoạch cắt | `choose_theta`, rồi `solve_order` với profile `max` |
| Giác theo tỷ lệ cỡ | `choose_theta`, rồi `nest_single_marker` |
| Giác lại phần chưa khóa | `renest_with_locks`, bắt đầu từ vị trí đang có trên bàn |
| Dừng, lấy phương án tốt nhất | sự kiện `stop` của `solve_order` |
| `one`, `set`, `free` | `one_way`, `bundle_one_way`, `free_180` |

Trang luôn chấm lại mọi phương án bằng `check()` trong `js/plan.js`, không tin sẵn máy chủ. `python finals_web/tools/parity.py` (chạy từ gốc repo) đối chiếu bộ kiểm tra này với `finals_core/checker.py`; chạy lại khi một trong hai thay đổi.

**Khổ vải:** ô "Khổ vải (mm)" khóa theo `W` trong tệp. Bấm "Khách yêu cầu khổ khác" để nhập khổ mới, bấm lại để về khổ trong tệp. Tệp kết quả không ghi khổ vải, nên khi mở lại hoặc chấm phải dùng đúng khổ đã tính.

**Góc gốc θ:** BTC cho phép góc gốc khác 0°, và phần mềm luôn tự chọn. Tệp kết quả không có trường ghi góc, nên trang đo lại θ từ các đỉnh khi mở tệp.

`js/worker.js` là cách chạy bộ xếp JavaScript cũ, hiện trang không dùng.

## Mã nguồn có sẵn và AI

- Từ sản phẩm vòng loại của đội ([xep-rap-song-song](https://github.com/VinhTg/xep-rap-song-song)): phông chữ, màu sắc, bố cục trong `style.css` và cảnh vải 3D trong `js/cloth.js`; cách kể chuyện theo thanh cuộn của trang giới thiệu.
- Vải, bìa rập, phấn, da và chỉ trong `js/fabric.js` vẽ bằng mã, không dùng ảnh ngoài.
- Thư viện: [three.js](https://threejs.org) (MIT). Phông: Bricolage Grotesque và Shrikhand VN (OFL). Giấy phép kèm trong `vendor/` và `fonts/`.
- Dữ liệu: [dataset-FinalHackathon](https://github.com/miqua2308/dataset-FinalHackathon) của ban tổ chức, bản `988dae4`.
- AI (khai báo đầy đủ ở [README gốc](../README.md#công-cụ-ai)): Claude Code viết phần lớn mã giao diện, trang giới thiệu, bộ kiểm tra, bộ xếp tạm và bài kiểm tra theo yêu cầu của đội.
