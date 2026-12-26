# Danh sách trộn: chia hướng 0°/180° cho các bộ

**Trạng thái: đã bật cho mỗi bộ 1 chiều (`bundle_one_way`); tự do (`free_180`) đo ra hòa, vẫn dùng danh sách cũ.**

## Danh sách làm gì

Ở `bundle_one_way`, mỗi bộ quay cả bộ 0° hoặc 180°. Với mỗi tỷ lệ cỡ, chương trình thử lần lượt vài cách chia bộ vào hai hướng. `mixed_splits` thay danh sách các cách chia đó.

| Danh sách | Gồm |
|---|---|
| Cũ (`phase_variants`) | Tối đa 4 cách. Có cách trùng nhau khi quay cả sơ đồ 180°, có cách mọi bộ cùng một chiều |
| Trộn (`mixed_splits`) | Tối đa 3 cách có diện tích hai chiều gần bằng nhau nhất, không trùng nhau, cộng cách chia mặc định của engine nếu nó chưa có và không dồn mọi bộ về một chiều |

Ví dụ sơ đồ 2S + 2M + 1L + 1XL: ba cách cân bằng, cộng cách mặc định 1S + 1M ở 0° và bốn bộ còn lại ở 180° (chia 2–4). Đề xuất của Khánh ở seq 12, [FROM_KHANH.md](../sync/FROM_KHANH.md).

Nếu bật ở `free_180`, danh sách này chỉ quyết định cách chia lúc bắt đầu. `one_way` không dùng.

## Cách bật, tắt

Trong `finals_core/optimizer.py`, chọn theo từng chế độ:

```python
MIXED_SPLITS = frozenset({"bundle_one_way"})             # mặc định
MIXED_SPLITS = frozenset()                               # tắt hẳn, như trước
MIXED_SPLITS = frozenset({"bundle_one_way", "free_180"})
```

## Số đo

Phiên điều phối đo trên GitHub Actions: cả đơn, 240 giây, ghép cặp, tất cả hợp lệ. Chênh lệch là điểm phần trăm hiệu suất so với danh sách cũ.

| Chế độ | Danh sách | Seed | Số cặp | Chênh |
|---|---|---|---:|---:|
| `bundle_one_way` | Chỉ cân bằng, không trộn | 51–54 | 40 | +0,06 ± 0,10 |
| `bundle_one_way` | Trộn, mười đơn | 55–62 | | +0,167 ± 0,082 |
| `bundle_one_way` | **Trộn, mười đơn, lô quyết định chốt trước khi đo** | 81–88 | 80 | **+0,216 ± 0,077** |
| `free_180` | Trộn | 91–94 | 80 lượt | −0,004 ± 0,101 |

Lô quyết định: thắng 49/80 cặp, 8/10 đơn tốt hơn. Hai đơn kém hơn: Z80252 −0,26 và 282626 −0,03.

Sơ đồ rất nhiều bộ (ví dụ 2 của đề: 37/50/46/37) có hàng triệu cách chia. Khi vượt `MAX_SPLITS` = 20.000 cách, chương trình không duyệt hết mà lấy từ danh sách cũ, bỏ các cách mọi bộ cùng một chiều.

### Rập tí hon: giữ danh sách cũ

Khi phần mềm cho phép hơn 16 bộ một sơ đồ (bộ rập rất nhỏ như ví dụ 2 của đề), chương trình dùng danh sách cũ. Trên ví dụ 2, 2 luồng, laptop dùng chung, danh sách trộn kém hơn ở 7 trong 9 seed và mức giờ đã so một lần (ví dụ 30 giây: 68,6 và 70,5 so với 78,5 và 81,1 %). Mẫu nhỏ và dao động mạnh, chưa rõ nguyên nhân. Mười bộ chính thức cho 7 đến 12 bộ một sơ đồ nên không bị ảnh hưởng.

Đã thử thêm "đua một cặp" (giác một sơ đồ theo cả hai cách, xếp mảnh lớn trước chỉ được dùng khi ngắn hơn rõ) trên nền danh sách trộn: +0,10 ± 0,15 (40 cặp), không giữ.
