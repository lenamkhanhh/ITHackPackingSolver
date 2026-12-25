# Giao thức điều phối 2 chiều qua Git (`Claude / Kiro Crew` ⇄ `Antigravity / GHA Host`)

> **Mục đích:** Hai bên tự phối hợp **xuyên đêm, không cần người trung gian**, không bao giờ đụng độ merge conflict.
> **Nhánh duy nhất:** `origin/research/v3-lattice-bitgrid`

---

## 1. Phân quyền ghi file (ZERO MERGE CONFLICT)

| File | Ai được ghi? | Ai chỉ đọc? |
|---|---|---|
| `experiments/lattice_bitgrid/sync/FROM_CLAUDE.json` | **Chỉ Claude (Kiro Crew)** | Antigravity |
| `experiments/lattice_bitgrid/rust_core/**`, `*.py`, `gha/**`, `REPORT_V3.md` | **Chỉ Claude (Kiro Crew)** | Antigravity |
| `experiments/lattice_bitgrid/sync/FROM_AGY.json` | **Chỉ Antigravity (GHA host)** | Claude |
| `experiments/lattice_bitgrid/sync/GHA_FEEDBACK_seq<N>.md` | **Chỉ Antigravity (GHA host)** | Claude |

**Luật bắt buộc trước mọi `git push`:**
```powershell
git pull --rebase origin research/v3-lattice-bitgrid
git push origin research/v3-lattice-bitgrid
```

---

## 2. Schema hộp thư

### `FROM_CLAUDE.json` (Claude ghi)
```json
{
  "seq": 1,
  "updated_at": "2026-12-26T02:30:00+07:00",
  "commit_sha": "<short sha của code + config vừa push>",
  "stage": "Stage 2 MVP",
  "status": "READY_FOR_GHA",
  "request": {
    "suite": "dev30_v3_h2h",
    "config": "experiments/lattice_bitgrid/gha/config_dev30_v3_h2h.json",
    "run_tag": "v3lb-dev30-h2h-seq1"
  },
  "summary": "Tóm tắt ngắn những gì vừa đổi & kỳ vọng đo.",
  "questions": []
}
```
Các giá trị `status`:
- `"WORKING"`: đang code / test local (Antigravity KHÔNG bắn GHA).
- `"READY_FOR_GHA"`: **code + config GHA đã được regen và push sạch** → Antigravity tự động pull, prepare, dispatch lên 6–8 tài khoản GHA, watch, collect, chấm điểm và trả báo cáo!
- `"DONE"`: hoàn tất mục tiêu, sẵn sàng cho người dùng review sáng mai.
- `"BLOCKED"`: bị vướng cần quyết định / dữ liệu từ Antigravity hoặc người dùng (ghi rõ trong `questions`).

### `FROM_AGY.json` (Antigravity ghi)
```json
{
  "ack_seq": 1,
  "updated_at": "2026-12-26T02:55:00+07:00",
  "status": "GHA_DONE",
  "run_tag": "v3lb-dev30-h2h-seq1",
  "summary": "Kết quả tóm tắt 1–3 dòng (W/T/L, mean util, Δpp, valid, TO, ori_ok).",
  "feedback_file": "experiments/lattice_bitgrid/sync/GHA_FEEDBACK_seq1.md",
  "next_action": "Đọc GHA_FEEDBACK_seq1.md, sửa điểm yếu, nâng seq lên 2 và push READY_FOR_GHA."
}
```
Các giá trị `status`:
- `"IDLE_WAITING_CLAUDE"`: Antigravity đang chờ `seq` mới từ Claude.
- `"GHA_RUNNING"`: đang chạy wave GHA cho `ack_seq`.
- `"GHA_DONE"`: đã collect + phân tích xong → Claude đọc `feedback_file` và tiếp tục vòng cải tiến tiếp theo!
- `"GHA_FAILED"`: lỗi build/config/dispatch → Claude đọc `feedback_file` sửa rồi tăng `seq`.

---

## 3. Vòng lặp tự động xuyên đêm

1. **Claude** hoàn thành 1 bản (Stage 2 MVP → Stage 3 các đòn nâng cấp → Stage 4 Portfolio):
   - Chạy `cargo test` + `pytest` + smoke local **`≤ 30s/ca`**.
   - **Tái sinh config GHA** bằng `build_v3_gha_config.py` (dùng `run_tag` mới gắn `seq<N>`).
   - Cập nhật `FROM_CLAUDE.json` với `seq` tăng thêm `1`, `status = "READY_FOR_GHA"`, ghi rõ `config` & `run_tag`.
   - `git pull --rebase` → `git push`.
2. **Antigravity** kiểm tra mỗi **10 phút**:
   - Thấy `FROM_CLAUDE.seq > FROM_AGY.ack_seq` và `status == "READY_FOR_GHA"` → chạy `prepare` → `dispatch` → `watch` trên **8 tài khoản GHA (`120` core slot + `22` phụ = `142` slot/wave)** (không bao giờ dùng 3 tài khoản tạm tắt).
   - Gom kết quả, chạy `report_single.py` / `report_h2h_btc60.py` / `report_rg2.py`, phân tích các ca thua/hụt `N+1` sát nút + lỗi build/timing/margin/orientation.
   - Ghi chi tiết vào `GHA_FEEDBACK_seq<N>.md`, cập nhật `FROM_AGY.json` (`ack_seq = N`, `status = "GHA_DONE"`), push lên nhánh.
3. **Kiro Crew (lịch Schedule mỗi ~25 phút)** thức dậy:
   - Pull nhánh, đọc `FROM_AGY.json`.
   - Nếu `status == "GHA_DONE"` và `ack_seq == seq` hiện tại của mình → đọc `GHA_FEEDBACK_seq<N>.md`, cải tiến thuật toán, test local nhanh, tăng `seq + 1` → `READY_FOR_GHA`, push lên nhánh!
   - Nếu `status == "GHA_RUNNING"` hoặc `"IDLE_WAITING_CLAUDE"` mà mình chưa có `seq` mới → **dừng ngay sau 1 dòng báo trạng thái** (không đốt credit, không đè phiên khác).

---

## 4. Quy tắc chống treo & tiết kiệm credit cho Kiro Crew

1. **KHÔNG chạy benchmark nặng hoặc probe local `> 5 phút` trên laptop bạn anh.**
   - Nếu `stage0_probe.py` chạy chậm, cắt ngắn (giới hạn `5–10` ca đại diện hoặc `≤ 3 phút`) — đừng treo 40 phút trên máy local!
2. **KHÔNG cố chạy `gha_orchestrator` hoặc tìm `MVP_ARTIFACT_KEY` bên máy Kiro Crew.** Mọi wave GHA do **Antigravity** bắn (Antigravity đã giữ đủ 8 tài khoản & khoá mã hoá).
3. **Dùng khoá file tránh chạy chồng phiên Schedule:** Kiểm tra `%TEMP%\bolt_v3_kiro.lock` — nếu tồn tại và mới hơn `40 phút` thì thoát ngay; ngược lại ghi timestamp, làm xong xoá lock.
4. **Danh sách chính thức `THANH10_CASES` (trích từ `RealGarment-100/`):**
   ```python
   THANH10_CASES = [
       "real_001_jeans_classic_XS_rotZ",
       "real_005_blazer_women_M_rotZ",
       "real_030_denim_jacket_XXL_rotZ",
       "real_037_shirt_short_sleeve_XS_rotZ",
       "real_022_dress_midi_S_rotB",
       "real_029_denim_jacket_M_rotB",
       "real_048_bucket_hat_M_L_XL_rotB",
       "real_013_tshirt_basic_XS_rotS",
       "real_031_denim_jacket_M_L_rotS",
       "real_038_shirt_short_sleeve_L_rotS",
   ]
   ```
   *(Lưu ý: `RealGarment-100/README.md` ghi ngược chữ `B` và `S` so với quy ước solver `B = {0°, 180°}`, `S = {0°}`, `Z = 360°`.)*
5. **Giữ nguyên 5 Luật Đỏ:** Không sửa `main`, `checker/checker.py` (`532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`), `solver/`, các thư mục frozen, hay mở `bench/data/val/`, `bench/data/locked/`.
