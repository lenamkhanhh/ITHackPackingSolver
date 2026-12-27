# Thuật toán BOLT

[Trang chính](../README.md) · [Kiến trúc](ARCHITECTURE.md) · [Số đo và các hướng đã thử](lab/optimizer.md)

Trên 10 bộ dữ liệu của ban tổ chức × 3 chế độ × 4 lượt, 240 giây, máy 4 CPU: **86,46 %**, 120/120 hợp lệ. Trên 10 đơn ngẫu nhiên có giới hạn bàn, 80 lớp và khổ tối đa 1450 mm: **85,17 %**, 10/10 hợp lệ ([chi tiết](lab/limits.md)).

## Ý tưởng chính

Tổng vải = Σ (số lớp × chiều dài sơ đồ). Muốn chọn sơ đồ thì phải biết chiều dài, mà muốn biết chiều dài thì phải giác thử. BOLT không làm hai việc nối tiếp mà **lập kế hoạch và giác trong cùng một vòng**, kế hoạch luôn chỉ ra sơ đồ nào đáng giác tiếp.

## Các bước

1. **Chọn góc gốc.** Giác thử vài bộ ở 0° và 90°, ít hơn khi bàn ngắn. Chỉ chọn 90° khi ngắn hơn ít nhất 2 %. Sơ đồ đã giác được dùng lại.
2. **Có kế hoạch đủ đơn ngay từ đầu.** Mỗi cỡ một sơ đồ xếp nhanh, nên dừng lúc nào cũng có kết quả hợp lệ.
3. **Vòng lặp chính.**
   - Mỗi tỷ lệ cỡ có một *chiều dài tiềm năng*: chưa giác thì ước bằng mô hình học từ chính đơn hàng, giác rồi thì lấy số đo trừ phần còn có thể rút.
   - Quy hoạch nguyên (HiGHS) giải trên chiều dài tiềm năng để tìm tỷ lệ đáng giác nhất, tính theo số mét vải tiết kiệm được.
   - Giác tỷ lệ đó: 6 lần đầu xếp mới, sau đó chủ yếu **xếp tiếp từ các sơ đồ tốt nhất**.
   - Quy hoạch nguyên giải lại trên chiều dài **đã đo**, đúng số lượng từng cỡ, để cập nhật kế hoạch đang giữ.
4. **Nén cuối.** Quy hoạch tuyến tính trên đa giác không chồng (NFP) dời mọi mảnh cùng lúc, rồi cho động cơ xếp tiếp lần nữa ở sơ đồ tốn vải nhất.
5. **Kiểm tra nghiêm** mọi điều kiện của đề, trả về ít nhất 3 phương án khác nhau khi có: ít vải nhất, ít sơ đồ (bớt một sơ đồ nếu tốn thêm không quá 0,5 % vải), ít lớp vải (bớt một lớp nếu tốn thêm không quá 40 mm).

## Vì sao tốt hơn bản đầu (85,33 %)

| Cải tiến | Tăng | Độ chắc |
|---|---:|---|
| Động cơ giác biên dịch riêng (AVX2, SIMD), nhanh gấp ~1,9 lần | +0,52 ± 0,10 | 30 ca, một seed |
| Ít tỷ lệ cỡ hơn, lượt giác ngắn hơn, cộng nén cuối mới | +0,51 ± 0,20 | 20 ca; phần dồn giờ thắng ở hai seed |
| Sửa luật dừng sớm | +0,12 | trong nhiễu |

Số "±" là sai số chuẩn. Cách đo, số liệu gốc và các hướng thất bại: [nhật ký tối ưu](lab/optimizer.md).

## Mã nguồn

| Phần | Tệp |
|---|---|
| Vòng tìm kiếm | [`finals_core/optimizer.py`](../finals_core/optimizer.py) |
| Chọn góc, dừng sớm, nén cuối, trả kết quả | [`finals_core/pipeline.py`](../finals_core/pipeline.py) |
| Gọi động cơ, xếp tiếp | [`finals_core/nesting/spyrrow_engine.py`](../finals_core/nesting/spyrrow_engine.py) |
| Nén cuối | [`finals_core/nesting/finisher.py`](../finals_core/nesting/finisher.py), [`nfp_lp.py`](../finals_core/nesting/nfp_lp.py) |
| Động cơ biên dịch riêng | [`engine/`](../engine/README.md) |
| Kiểm tra hợp lệ | [`finals_core/checker.py`](../finals_core/checker.py) |

## Phần nào của đội, phần nào có sẵn

- **Có sẵn:** động cơ giác `sparrow`/`spyrrow` (MIT) và `jagua-rs` (MPL-2.0), HiGHS qua SciPy, Shapely. Đội biên dịch lại động cơ và thêm một bản vá nhỏ để tạo lời giải từ Python.
- **Của đội, viết cùng trợ lý AI:** vòng lập kế hoạch và giác, mô hình chiều dài, cách xếp tiếp, nén cuối, chọn góc, checker, máy chủ và web.
- Đây là tối ưu hóa và tìm kiếm heuristic. **Không dùng học máy**, không dựng sẵn kết quả cho bộ dữ liệu nào.

## Giới hạn

- 90 % trung bình chưa tới. Dồn 15 phút cho riêng một sơ đồ ở sáu bộ thử cũng không ca nào chạm 90 %.
- Yếu nhất: 9968 và 228 ở chế độ một chiều, dưới 80 %.

## Chạy

```powershell
.venv\Scripts\python.exe -m finals_core.pipeline finals_data\228.json --mode free_180 --profile max --theta auto --out OUT.json --report REPORT.json
```
