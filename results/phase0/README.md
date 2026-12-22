# Phase 0

Smoke 90 giây hoàn tất, đủ năm phương án hợp lệ. Đây là kiểm chức năng trên
một ca, không suy ra xếp hạng chất lượng.

Lượt khảo sát đầy đủ gồm 25 ca BTC phân tầng × 5 phương án, seed 42,
3 CPU và 1.800 giây mỗi lượt. Giới hạn 20 job đồng thời mỗi tài khoản.
Mã, cấu hình và các giới hạn phương pháp xem tại
[experiments/phase0](../../experiments/phase0/README.md).

Trạng thái khởi chạy được lưu trong DISPATCH.json. Khi đủ kết quả, bộ theo dõi
sẽ ghi REPORT.md, summary.json và rows.jsonl tại đây. Không đưa số smoke vào
tổng kết chính.
