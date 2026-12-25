# REPORT_V3 — BOLT v3 `Lattice + Bit-Grid` (nhánh `research/v3-lattice-bitgrid`)

Đặc tả: [docs/CLAUDE_V3_LATTICE_BITGRID_E2E.md](../../docs/CLAUDE_V3_LATTICE_BITGRID_E2E.md). Mọi số liệu trong file này đều chấm lại bằng `checker/checker.py` gốc (SHA-256 `532d81a2...`) + `safety.margin_audit >= 1,0001 mm` + kiểm góc Mode B/S.

## Trạng thái các stage

| Stage | Nội dung | Trạng thái |
|---|---|---|
| 0 | Probe mật độ `p1/p2` + lợi ích `Y-Band DP` trên `DEV30` | đang chạy |
| 1 | Lõi Rust `geom + lattice + bitgrid + snap` + `cargo test` + 8 ca local | nền `geom/layout/instance` xong; các module đang làm |
| 2 | MVP `Target-N-First + Elastic Release` + runner/config GHA `DEV30` | chưa bắt đầu |
| 3 | 5 đòn + ablation + config `BTC60 × 2 seed` (120 job), `RealGarment v2` (93 job) | chưa bắt đầu |
| 4 | Portfolio `Finals v3.0 = max(n)` | chưa bắt đầu |

## Stage 0 — Probe hình học `DEV30`

*(chờ kết quả probe)*

## Stage 1 — Lõi Rust

### Nền chung (`rust_core/src/geom.rs`, `layout.rs`, `instance.rs`)

- Khoảng cách chính xác `f64` đa giác–đa giác, đa giác–tròn, tròn–tròn (0 khi giao hoặc lồng nhau).
- **Quét tịnh tiến chính xác:** với mảnh trượt theo `t·d`, tập `t` mà hai mảnh cách nhau `≤ g` tính theo từng cặp cạnh bằng hình bình hành Minkowski `M ⊕ disk(g)` (giao đường thẳng với 4 đường tròn đỉnh và 4 cạnh dời `±g`). Đây là phép tính dùng cho chu kỳ lưới (`last_exit`) và đẩy khít (`first_contact`), không qua lưới bit.
- Khe tiếp xúc `GAP = 1,006 mm`; ngưỡng chặn chuyển động `GAP − 2e−6` (cho phép trượt dọc một tiếp xúc), ngưỡng hợp lệ `GAP − 1e−5`. checker cần `1,0 mm`, `margin_audit` cần `1,0001 mm`.
- `cos/sin` chính xác tại bội số `90°`, nên Mode B/S ra đúng `0°/180°`.
- Đầu ra chỉ ghi các bộ đủ mảnh (`solution_value`), ghi file nguyên khối (`write_atomic`).
- `cargo test --lib`: **16/16 xanh** (khoảng cách, chứa trong, đẩy khít đúng `GAP`, trượt dọc tiếp xúc, mảnh tròn, chu kỳ hình chữ C, lọt vào chỗ lõm, 200 cặp tam giác ngẫu nhiên khớp với quét số).

Hợp đồng module và luật làm việc: [rust_core/CONTRACTS.md](rust_core/CONTRACTS.md).

## Nhật ký quyết định

| Ngày | Quyết định | Lý do |
|---|---|---|
| 26/12 | Crate chỉ phụ thuộc `serde_json`, luồng dùng `std::thread` | build lạnh nhanh trên runner GHA và Windows, ít RAM khi nhiều build chạy cùng lúc |
| 26/12 | Lưới bit chỉ đề xuất vị trí; mọi quyết định hợp lệ là hình học `f64` chính xác | tránh thuế sai số lưới (đòn 1) |
