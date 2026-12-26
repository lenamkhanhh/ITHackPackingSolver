# BOLT Finals — Giải thích thuật toán E2E (bản dành cho dân CP / ICPC)

> Mục tiêu tài liệu: đọc 5 phút là hiểu **từ đầu đến cuối** hệ thống giải quyết bài toán Chung kết IT Hackathon 2026 như thế nào — dùng trực giác CP/ICPC, sơ đồ trực quan và công thức ngắn gọn, **không chứng minh dài dòng**.

---

## 0. Cập nhật commit mới nhất (19:44 VN, 26/12/2026)

| Nhánh | Commit | Trạng thái ngắn gọn |
|---|---|---|
| `finals/bolt-core` *(Vinh)* | `358eb01e` | **Champion hiện tại: `86,53%`** gộp 3 mode (4 CPU GHA, 240s, `θ=0°`, 60/60 strict valid: `one_way 84,97%` · `bundle 86,85%` · `free_180 87,82%`). Đã sửa lỗi rập nhỏ (`3f3d4360`: Ví dụ 2 đề `72,7% → 93,0%`). **Mới nhất (`358eb01e`, seq 8):** Vinh phản hồi giữ **tự chọn góc `0°/90°`** mặc định trên Web/API (cần xin BTC xác nhận bằng văn bản trước khi nộp); đồng ý `max` dùng `optimizer.py` + `finisher.py`, `demo_fast`/`deep` giữ R3.2, Khánh làm `renest_with_locks`. |
| `finals/r4-push90` *(Claude)* | `632bb8be` | Đã xác nhận native AVX2 `+0,83 pp` trên 5 mã khó (Ryzen 7, 240s), vá lỗi `modulo by zero` ở `bundle_one_variant`, đang test `bundle_sym`, `bundle_one_variant`, `sparrow_tail_disrupt.patch`. |
| `finals/v1-cop-nesting` *(Khánh)* | `2856d14c` | R3.2 `demo_fast` (20s): **`83,35%`** · `deep` (90s): **`85,27%`** (33/33 valid). Đã đẩy `docs/sync/FROM_KHANH.md` seq 8. |
| `main` | `09a16496` | Chứa `bolt_final_26/` (Thành, `86,00%` `free` ở 295s) + tài liệu `geo-sweeps`. Chưa merge `finals_core/`/`finals_api/`/`finals_web/`. |

---

## 1. Hiểu đề trong 30 giây (theo ngôn ngữ CP)

Cho:
- Khổ vải cố định `W` (đọc từ file; đa số `1500 mm`, riêng `9968.json` là `1390 mm`).
- Đơn hàng 4 cỡ $\mathbf{D} = (D_S, D_M, D_L, D_{XL})$ (cỡ nào = 0 thì không cắt).
- Với mỗi cỡ, một **bộ** (1 sản phẩm hoàn chỉnh) gồm nhiều đa giác 2D không lồi (mỗi đa giác có `quantity` bản sao).

Phải xuất các **sơ đồ (marker)** $m = 1, 2, \dots$ kèm số lớp $H_m$ và tọa độ đặt mọi mảnh sao cho:
- Mỗi mảnh chỉ xoay **`0°` hoặc `180°`** (không lật gương, giữ nguyên thứ tự đỉnh):
  - `one_way`: mọi mảnh đều `0°`.
  - `bundle_one_way`: các mảnh **cùng một bộ `(marker_id, set_id)`** cùng `0°` hoặc cùng `180°`.
  - `free_180`: từng mảnh tự do chọn `0°` hoặc `180°`.
- Không đè lên nhau, nằm trong $[0, \infty) \times [0, W]$ (đề cho dung sai `0,01 mm`; solver kiểm nghiêm `strict` chặt hơn nhiều).
- Đúng tuyệt đối đơn hàng: $\sum_m H_m \mathbf{c}_m = \mathbf{D}$ (không thừa, không thiếu 1 chiếc).

**Thứ tự chấm (so sánh `pair`/`tuple` từ điển):**
1. Ít bộ dữ liệu bị `INVALID` hơn (1 lỗi = loại cả đơn đó).
2. Hiệu suất gộp cao hơn:
$$\eta_{\text{all}} = \frac{\sum_d A_{\text{order}}^{(d)}}{\sum_d W^{(d)} F^{(d)}} \times 100\%, \qquad F = \sum_m H_m L_m$$
   Với $A_{\text{order}}$ cố định, **tối đa hóa $\eta_{\text{all}}$ chính là tối thiểu hóa tổng chiều dài vải $F$**.
3. Nếu $|\Delta F| \le 10\text{ mm}$: tổng thời gian xử lý ngắn hơn thắng.

**Tư duy CP cốt lõi:** Bài này là **2 bài NP-hard lồng nhau**:

```text
[BÀI TOÁN NGOÀI - MACRO]  Unbounded Knapsack / Coin Change 4 chiều
    Chọn các "đồng xu" = vector tỷ lệ cỡ c_m = (S, M, L, XL) và số lần dùng H_m
    để sum(H_m * c_m) == D  và  min sum(H_m * L(c_m))

[BÀI TOÁN TRONG - MICRO]  2D Irregular Strip Packing (hàm đen tốn 4–15 giây/lần gọi!)
    Cho multiset đa giác của 1 tỷ lệ c_m, xếp vào băng rộng W để min chiều dài L(c_m)
```

> Khó nhất không phải là không có thuật toán, mà là **mỗi lần tính $L(\mathbf{c})$ tốn vài giây CPU** → không thể thử hết hàng nghìn tỷ lệ $\mathbf{c}$! Toàn bộ kiến trúc của đội xoay quanh việc **chọn đúng ~7 tỷ lệ đáng tiền nhất, dồn CPU nén sâu bằng engine nhanh gấp đôi, rồi ép tinh bằng LP chính xác**.

---

## 2. Sơ đồ kiến trúc E2E (nhìn 1 phát hiểu toàn bộ)

```mermaid
flowchart TD
    IN["Input JSON: W, order D, polygons"] --> SEED["Tầng 0: Shelf Fallback (vài ms)\nXếp cột bounding-box cho từng cỡ đơn\n→ Có nghiệm hợp lệ ngay từ giây 0"]
    SEED --> LOOP

    subgraph LOOP["Vòng lặp Plan-and-Nest (profile max: ~220 s đầu trên 4 CPU)"]
        direction TB
        M["LengthModel (Ridge 7 feature)\nDự đoán 1/η cho tỷ lệ chưa đo"] --> POT["Tính chiều dài tiềm năng L_pot\n(giống UCB trong Bandit)"]
        POT --> ILP_POT["Giải ILP (HiGHS, ~0.4 s)\nTìm kế hoạch lạc quan nhất"]
        ILP_POT --> PICK["Chọn tỷ lệ có stake lớn nhất\n(plies × length × expected_gain)"]
        PICK --> NEST["Chạy song song: 2 luồng × slots\nSpyrrow AVX2+SIMD (x1.9 tốc độ)\n6 seed đầu mới, sau đó continue_from Top-3"]
        NEST --> CHK["Strict Checker (0 lỗi)"]
        CHK -->|"Cập nhật pool & fit lại"| M
        CHK -->|"ILP trên chiều dài ĐÃ ĐO"| INC["Incumbent Plan\n(luôn hợp lệ, luôn đủ đơn)"]
    end

    INC --> FIN["Tầng 4: Finisher (~8% thời gian cuối)\nTop sơ đồ nặng nhất (≥15% vải):\nExact NFP-LP ↔ Spyrrow Restart ↔ LP"]
    FIN --> PLANS["Tầng 5: Sinh ≥ 3 phương án khác nhau\nChia bàn trải đều theo max_plies\nStrict Check + Xuất OUT.json"]
    PLANS --> OUT["OUT.json (2 key: markers, placements)\n+ Web 3D / Báo cáo / Chỉnh tay khóa mảnh"]
```

*(Ghi chú: ở bản chạy nhanh `demo_fast` 20s và `deep` 90s của nhánh `finals/v1-cop-nesting`, hệ thống dùng pipeline R3.2 scout → polish theo slot song song để trả nhanh hơn trên sân khấu; cấu trúc hình học bên trong giống hệt.)*

---

## 3. Giải thích từng tầng (đơn giản, chuẩn CP)

### Tầng 1 — Lập kế hoạch cắt bằng ILP (`optimizer.py` · `least_fabric`)

Giả sử ta đã có tập các tỷ lệ $\mathcal{C}$ (mỗi tỷ lệ $j$ có vector số bộ $\mathbf{a}_j = (a_{j,S}, a_{j,M}, a_{j,L}, a_{j,XL})$ và chiều dài $L_j$). Ta giải bài **Integer Linear Programming** bằng HiGHS (`scipy.optimize.milp`):

$$\min \sum_{j \in \mathcal{C}} H_j L_j \qquad \text{s.t.} \qquad \sum_{j \in \mathcal{C}} H_j a_{j,s} = D_s \;\;(\forall s), \qquad H_j \in \{0, 1, \dots, U_j\}$$

trong đó $U_j = \min_{a_{j,s}>0} \lfloor D_s / a_{j,s} \rfloor$.

- **Mẹo cực ăn điểm ở commit `3f3d4360`:** Khi không phạt số lượng sơ đồ, **KHÔNG cần thêm biến nhị phân $y_j \in \{0,1\}$** ("có dùng sơ đồ $j$ không?"). Chỉ có biến nguyên $H_j$ và đúng 4 ràng buộc đẳng thức → HiGHS giải nhanh hơn hẳn! Trước đó có thêm biến $y_j$, giới hạn `0,4s` khiến solver hay trả về nghiệm tệ gấp đôi trên rập nhỏ (sửa xong Ví dụ 2 đề thi nhảy từ `72,7% → 93,0%`).
- **Tách bàn trải không đổi $F$:** Khi người dùng giới hạn mỗi bàn tối đa $P$ lớp (`max_plies`), cần cắt $H$ lớp của 1 sơ đồ thì chỉ việc chia đều thành $k = \lceil H / P \rceil$ bàn: phần nguyên `H // k` và `H % k` bàn cộng thêm 1. Tổng $H_m L_m$ giữ nguyên tuyệt đối!

---

### Tầng 2 — Điều phối Plan-and-Nest kiểu Multi-Armed Bandit / UCB (`optimizer.py`)

Hãy hình dung mỗi tỷ lệ cỡ $\mathbf{c}$ là **một cái máy đánh bạc (arm)**. Chưa biết $L(\mathbf{c})$ thật là bao nhiêu cho tới khi bỏ `4–15 s` ra chạy `spyrrow`. Nếu dàn trải đều thời gian cho 17 tỷ lệ thì tỷ lệ chính (chiếm `60%+` vải cả đơn) không được nén sâu → thua đậm!

```mermaid
sequenceDiagram
    participant M as LengthModel (Ridge)
    participant P as ILP (HiGHS)
    participant W as Worker Pool (2t × slots)
    loop Tới hết ~92% thời gian
        M->>P: Chiều dài tiềm năng L_pot(c) của mọi tỷ lệ
        P-->>W: Giao tỷ lệ c có stake lớn nhất (chưa ai làm hoặc cần nén sâu)
        W->>W: Nếu mới (<6 lần): seed mới.<br/>Nếu đã có top-3: continue_from bản tốt nhất!
        W->>M: Trả chiều dài thật L(c) đã qua strict check
        M->>P: Fit lại Ridge + giải ILP trên chiều dài ĐÃ ĐO → cập nhật Incumbent
    end
```

Chỉ cần nhớ đúng **3 công thức**:

1. **Mô hình ước lượng `LengthModel` (hồi quy tuyến tính có phạt Ridge, học ngay trên chính đơn đó):**
   $$\frac{1}{\hat{\eta}(\mathbf{c})} = \frac{W \cdot \hat{L}(\mathbf{c})}{A(\mathbf{c})} = w_0 + w_1 \cdot \frac{1}{1 + \text{mét}} + w_2 \cdot \frac{\text{số mảnh}}{100} + \sum_s w_s \cdot \text{tỷ trọng diện tích}_s$$
   Và luôn chặn dưới vật lý:
   $$\hat{L}(\mathbf{c}) = \max\!\left(\hat{L}_{\text{ridge}}(\mathbf{c}),\; \max_{\text{mảnh } p \in \mathbf{c}} \text{length}(p)\right)$$
   *(Chặn dưới này ngăn mô hình đoán "4 bộ tí hon dài 15 mm" trong khi riêng 1 mảnh đã rộng 72 mm!)*

2. **Chiều dài tiềm năng $L_{\text{pot}}$ (tư duy Optimism in the Face of Uncertainty / UCB):**
   - Chưa thử lần nào: trừ bớt độ bất định của mô hình → $\max(\hat{L} \cdot (1 - 0.3 \cdot \text{err}),\; L_{\min\text{\_piece}})$.
   - Đã thử $k$ lần (tốt nhất hiện tại là $L_{\text{best}}$, độ lệch giữa các seed là $\sigma$):
     $$L_{\text{pot}} = L_{\text{best}} \cdot \left(1 - \underbrace{\frac{1.2\,\sigma}{1 + k/3}}_{\text{expected\_gain}(k)}\right)$$
     *Thử càng nhiều, kỳ vọng rút ngắn thêm càng nhỏ → tự động cân bằng explore / exploit!*

3. **Chọn tỷ lệ nào chạy tiếp?**
   $$\text{stake}(\mathbf{c}) = H_{\mathbf{c}} \cdot L_{\mathbf{c}} \cdot \text{expected\_gain}(\mathbf{c})$$
   *(Ưu tiên nhân trực tiếp với **số lớp $H_{\mathbf{c}}$**: bớt `10 mm` trên sơ đồ trải `190` lớp lời `1,9 m`, trong khi trên sơ đồ đuôi `5` lớp chỉ lời `5 cm`!)*

**3 mẹo thực dụng giúp tăng `+1,20 pp` (đã đo GHA):**
- **Ít tỷ lệ (~7 thay vì ~17) + lượt ngắn (`4–15 s`):** trên máy 4 CPU trong 240s chỉ chạy được ~40 lượt nest → tập trung đánh sâu vài tỷ lệ mạnh nhất.
- **2 luồng/lượt (`THREADS_PER_NEST = 2`):** trên 4 CPU chạy **2 lượt song song × 2 luồng** thắng sạch `1×4`, `1×3`, `4×1`.
- **Tiến hóa `continue_from` (giữ Top-3 bố cục):** 6 lượt đầu chạy từ đầu (`seed` khác nhau) để phủ nhiều cấu hình; các lượt sau nạp lại bố cục tốt nhất để nén tiếp (và ở `free_180` còn thử cả bố cục sinh từ `bundle_one_way` rồi nới góc!).

---

### Tầng 3 — Lõi xếp hình 2D `spyrrow` (`sparrow + jagua-rs`) & Bản build AVX2

Nếu bạn là dân CP chưa từng nghe `sparrow`, cứ hiểu nó như sau:

```text
1. Dựng bố cục ban đầu trên băng chiều dài L đủ lớn.
2. Lặp cho tới hết giờ:
   a) [Shrink]  Thu nhỏ chiều dài L một chút (lúc này sẽ có vài mảnh đè nhau).
   b) [Explore] Ruin-and-Recreate: chọn mảnh đang đè nhau, tạm rút ra,
                thử đặt lại (dựa trên hàm phạt = tổng diện tích chồng lấn)
                để tìm vị trí hết chồng lấn.
   c) [Compress] Khi hết chồng lấn (valid!), tiếp tục ép L nhỏ thêm nữa.
```

- **Xử lý 3 chế độ hướng cực gọn:**
  - `one_way`: mỗi mảnh đưa vào với `allowed_orientations = [0]`.
  - `bundle_one_way`: với cỡ $s$ có $c_s$ bộ, chia $k_s$ bộ vào nhóm `#s@0` (`[0]`) và $c_s - k_s$ bộ vào nhóm `#s@180` (`[180]`). Xếp xong chia mảnh về từng `set_id` tương ứng → đảm bảo cả bộ cùng chiều!
  - `free_180`: đưa vào `[0, 180]`, đồng thời hỗ trợ warm-start từ nghiệm `bundle_one_way`.
- **Tại sao bản build `engine/` nhanh gấp `1,9×`?**
  Cùng thuật toán `spyrrow 0.10.0`, nhưng biên dịch lại với `-C target-cpu=x86-64-v3` (AVX2 + FMA), `opt-level=3`, `lto=fat`, `codegen-units=1`, và `feature sparrow/simd` → số lượt thử va chạm/giây tăng **`1,90× – 2,00×`** (`+0,52 ± 0,10 pp` trên toàn đơn hàng 240s!). Kèm 15 dòng `constructors.patch` cho phép tạo thẳng `StripPackingSolution` từ Python.
- **Xử lý bẫy số học `float32` (`continue_from` + `7a72c23d`):** Engine lưu vị trí kiểu `f32`, khi nạp lại cùng khe `sep` có thể bị lệch `~0,0005 mm` dẫn tới báo "va chạm". Cách sửa: mỗi lần `continue_from` tự giảm `sep` đi `0,002 mm`, và nếu bị từ chối do đơn giản hóa biên thì **chỉ riêng lần đó** nạp lại bằng đường viền chính xác (`poly_simpl_tolerance=None`) — cứu `14/14` bố cục bị mất trên rập lạ!

---

### Tầng 4 — Ép tinh cuối: Exact NFP-LP ↔ Spyrrow Restart (`finisher.py` + `nfp_lp.py`)

Đây là vũ khí hình học đẹp nhất trong repo — dành `~8%` thời gian cuối cho các sơ đồ nặng (chiếm `≥ 15%` vải cả đơn), **thắng SLP cũ `30/30` sơ đồ** (`0,483%` TB, max `2,084%` trong 10s với engine native!).

#### Ý tưởng 1: NFP (No-Fit Polygon) — dịch sang ngôn ngữ CP hình học
Cho 2 đa giác cố định hướng $A$ và $B$. Định nghĩa vùng cấm:
$$\text{NFP}(A, B) = A \oplus (-B) = \{\, t \in \mathbb{R}^2 \;|\; \text{int}(A) \cap \text{int}(B + t) \ne \emptyset \,\}$$
→ **$A$ và $B$ không chồng lấn** $\iff$ vectơ hiệu vị trí **$t = T_B - T_A$ nằm ngoài đa giác cấm $\text{NFP}(A, B)$**.

```text
   B không đè A  <==>  điểm t = T_B - T_A ở NGOÀI vùng gạch chéo NFP(A, B)

            /-----------\
           /  NFP(A, B)  \    <-- vùng cấm (chồng lấn)
          /   (cấm vào)   \
          \---------------/
                      •  t = T_B - T_A   (hợp lệ!)
                     /  \
                    |    kẻ nửa mặt phẳng tiếp tuyến gần nhất:
                    |    n · (T_B - T_A) >= b  (miền lồi 100% an toàn!)
```

#### Ý tưởng 2: Cắt nửa mặt phẳng lồi → giải 1 bài LP đẩy MỌI mảnh cùng lúc!
- Giữ nguyên góc (`0°`/`180°`), chỉ cho dịch chuyển $(T_x, T_y)$ trong hộp tin cậy `|t - d| <= reach`.
- Quanh vị trí tương đối hiện tại $d = T_B - T_A$, `convex_cuts` chọn các cạnh gần nhất của $\text{NFP}(A, B)$ tạo ra ràng buộc tuyến tính $\mathbf{n} \cdot (T_B - T_A) \ge b$.
- Giải **1 bài LP (HiGHS, chỉ ~15 ms!)**:
  $$\min L \qquad \text{s.t.} \qquad \mathbf{n} \cdot (T_B - T_A) \ge b,\quad 0 \le x_i,\; x_i + w_i \le L,\quad 0 \le y_i,\; y_i + h_i \le W$$
- Vì giao các nửa mặt phẳng nằm hoàn toàn ngoài NFP, **mọi nghiệm LP đều hợp lệ 100%** (không cần dò bước line-search!). Lặp 5–9 lần tới khi không rút ngắn được nữa.

#### Ý tưởng 3: Vòng lặp `LP → spyrrow restart → LP` (và mẹo hình chữ nhật giả)
- Đẩy LP xong, các mảnh dính chặt vào nhau → nạp đúng bố cục đó (khe siêu nhỏ `0,0005 mm`, đường viền chính xác) quay lại `spyrrow` (`1s` explore + phần còn lại compress) để mảnh tự đổi chỗ lách qua thế kẹt, rồi lại ép LP lần nữa!
- *Mẹo chạy được trên cả PyPI chưa vá:* tạo 1 bài toán giả gồm $n$ hình chữ nhật tí hon, solve `max_evaluations=1` trong vài ms để lấy đối tượng `StripPackingSolution`, rồi dịch gốc từng đa giác thật theo `off - base` để đánh lừa engine tiếp nhận đúng tọa độ mong muốn.
- Mọi bước đều đi qua **strict checker**; chỉ nhận kết quả khi thực sự ngắn hơn và hợp lệ.

---

### Tầng 5 — Đa phương án, Chỉnh tay khóa mảnh & Kiểm định 2 lớp

1. **Tạo `≥ 3` phương án thực sự khác nhau** (từ cùng kho bố cục đã đo):
   - `max_efficiency`: ít vải nhất (Incumbent, không phạt số sơ đồ).
   - `min_markers`: phạt mạnh `marker_cost` → ít sơ đồ nhất, dễ quản lý xưởng.
   - `balanced_factory`: giới hạn `≤ 4` bộ/sơ đồ → sơ đồ ngắn, dễ trải bàn.
   - `single_size_baseline` / `alternative_*`: mỗi sơ đồ 1 cỡ hoặc cấm dần cột lớn nhất cho tới khi đủ 3 phương án.
2. **Chỉnh tay + khóa mảnh (`renest_with_locks`):** giữ bất biến tuyệt đối tọa độ & góc các mảnh bị khóa, xếp lại phần còn lại quanh chúng, báo ngay nếu thiếu chi tiết trong bộ.
3. **Kiểm tra nghiêm trước khi xuất:** ghi ra đúng 2 khóa `{"markers": [...], "placements": [...]}` rồi **đọc lại và chấm lại** ở cả phía Python (`finals_core/checker.py`) và phía Web JS (`finals_web/js/plan.js`, đối chiếu bằng `parity.py`).

---

## 4. Bảng tiến hóa & kết quả thực đo (10 đơn BTC × 3 mode, `θ = 0°`)

| Phiên bản | Ngân sách / Máy | `one_way` | `bundle` | `free_180` | **Gộp 3 mode** | Hợp lệ |
|---|---|---:|---:|---:|---:|---:|
| V1 (`54755a01`) | 20s · laptop | 79,30% | 80,97% | 81,77% | `80,67%` | 33/33 |
| R3.2 (`f4e06812`) | 20s · laptop | — | 83,47% | — | **`83,35%`** *(R3.1)* | 33/33 |
| R3.2 `deep` (`9e740f9f`) | 90s · laptop | 83,38% | 85,69% | 86,81% | **`85,27%`** | 33/33 |
| `max` đầu (`bf8bcfda`, PyPI) | 240s · 4 CPU GHA | 83,70% | 85,63% | 86,72% | `85,33%` | 60/60 |
| `max` + Native AVX2 (`0ea8137c`) | 240s · 4 CPU GHA | 84,59% | 86,20% | 87,27% | `86,01%` | 30/30 |
| **`max` + Finisher + Focus (`3f3d4360`)** | **240s · 4 CPU GHA** | **84,97%** | **86,85%** | **87,82%** | **`86,53%`** | **60/60** |

*Chi tiết 10/10 đơn ở bản `86,53%` (trung bình 2 seed; số trong ngoặc là best seed):*

| Mã hàng | Khổ | `one_way` | `bundle_one_way` | `free_180` |
|---|---:|---:|---:|---:|
| `Z80252` | 1500 | **90,02%** (`90,34`) | **89,93%** (`90,26`) | **90,48%** (`90,81`) |
| `282626` | 1500 | 88,97% (`89,43`) | **90,04%** (`90,13`) | **90,45%** (`90,46`) |
| `IN51` | 1500 | 86,88% (`87,35`) | 88,38% (`88,63`) | 89,55% (`89,57`) |
| `44720` | 1500 | 88,40% (`88,53`) | 88,40% (`88,76`) | 89,35% (`89,57`) |
| `54304` | 1500 | 87,13% (`87,17`) | 87,76% (`88,27`) | 88,82% (`88,94`) |
| `PPJ-QJM-002-100CT` | 1500 | 83,82% (`83,93`) | 86,73% (`87,03`) | 88,03% (`88,24`) |
| `232161` | 1500 | 85,45% (`85,83`) | 86,39% (`86,79`) | 87,54% (`87,97`) |
| `V3207-BLUE` | 1500 | 83,66% (`83,67`) | 85,00% (`85,23`) | 86,15% (`86,65`) |
| `228` | 1500 | 79,64% (`80,44`) | 83,84% (`84,88`) | 84,86% (`85,20`) |
| `9968` | 1390 | 77,55% (`77,94`) | 82,70% (`82,89`) | 83,58% (`83,95`) |

- **Ví dụ 2 đề thi (`PPJ001`, 4 lượt 240s sau bản sửa `3f3d4360`):** `72,69%` → **`93,02%`**.
- **Rập ngoài BTC (`FinalGarment-100`, 28 mẫu rập gốc):** **`28/28` hợp lệ**, đủ `≥ 3` phương án.

### Vì sao kiến trúc dừng gọn ở đây? (Các hướng đã thử & loại)

| Hướng đã thử | Kết quả đo | Kết luận |
|---|---|---|
| Chỉnh knob nội bộ `spyrrow` (288 + 64 cặp) | Không gì thắng mặc định; `poly_simpl=1e-3` còn gây lỗi `9968` | Giữ mặc định + `1e-4` |
| Dồn 100% thời gian cho 1 tỷ lệ / thêm seed / phạt nặng (vòng 2) | `−0,22` đến `+0,08 pp` (trong nhiễu) | Dừng tune |
| Gạch tuần hoàn `p1`/`p2` (160 lượt 20s & 60s) | Không đạt ngưỡng `+1 pp` (`free_180 ≈ 0`) | NO-GO |
| Ghép cụm 4 mảnh lớn đại trà | 2.160 mẫu chỉ `10/60` thắng ở bước 8 mảnh | NO-GO |
| Ép song song 2 kế hoạch (`polish_dual`) / dự phóng (`lead_rank`) | `−0,25 pp` / `−0,21 pp` | Tắt |
| Trọng lực khi hết chồng lấn (`clear_gravity`) | `−0,12 ± 0,19 pp` | NO-GO |

---

## 5. Đọc code theo đúng thứ tự này (nếu bạn muốn hiểu sâu trong 10 phút)

1. `finals_core/schema.py` — cấu trúc dữ liệu `Instance`, `Piece`, `Placement` và phép xoay `0°/180°`.
2. `finals_core/optimizer.py` — trái tim điều phối: `LengthModel`, `least_fabric`, `potential`, `next_key`, `optimise`.
3. `finals_core/nesting/spyrrow_engine.py` + `engine/README.md` — cầu nối Rust AVX2 (`1,9×`), `build_specs` (3 mode) và `continue_from`.
4. `finals_core/nesting/nfp_lp.py` + `finals_core/nesting/finisher.py` — NFP Minkowski, `convex_cuts`, LP đồng thời và mẹo dummy-rectangle restart.
5. `finals_core/checker.py` — trọng tài nghiêm ngặt cuối cùng.
