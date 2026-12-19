# HYBRID V3 · thiết kế, lý do chọn và so sánh với V1

**Trạng thái (19/12/2026):** bản nghiên cứu. **V1 vẫn là bản dùng cho báo cáo.** Mã tìm kiếm của V3 giống V1 từng byte. Thay đổi nằm ở lớp điều phối, đồng hồ, cách chia CPU và một nhánh xếp mới cho rập dạng khung. Các phép đo cặp đủ mẫu đang chạy; mục 7 ghi rõ đã đo gì, chưa đo gì.

Tài liệu nguồn: [đối chiếu 5.010 ca với mọi đội](../../results/landscape/report.html) · [bản nghiên cứu SOTA](../../docs/research/IT_Hackathon_2026_V3_20261219/SOTA_MEMO.md) · [bản phân tích đội khác](../../docs/research/IT_Hackathon_2026_V3_20261219/COMPETITORS_MEMO.md) · [nhật ký](../../docs/research/IT_Hackathon_2026_V3_20261219/PROGRESS.md).

## 1. Ý tưởng chính

1. **Không để ca nào bị 0 bộ vì quá giờ.** Đồng hồ tính từ lúc tạo tiến trình. Không chấm lại những sơ đồ đã được nhánh kiểm trước khi ghi. Đến giờ thì giết tiến trình và ghi file đã có.
2. **CPU phải đi theo nhánh có lợi.** Phần lớn ca thua đậm xảy ra khi nhánh thắng chỉ có 1 CPU. V3 tách luật chia CPU ra `policy.py` để đo cách chia khác trên cùng máy trước khi chọn luật mới.
3. **Thêm một kiểu tìm kiếm mà Sparrow không có.** Với rập dạng khung chữ U, cần đặt mảnh vào đúng các vị trí tiếp xúc. Sparrow lấy mẫu ngẫu nhiên nên gần như không gặp các vị trí đó. Nhánh NFP-BLF tự viết lấy chính các đỉnh tiếp xúc làm ứng viên.
4. **Đo trước, chọn sau.** Mọi thay đổi chạy theo cặp trên cùng máy, cùng mẫu, cùng seed kế hoạch, và đọc theo từng nhóm rập. Không cộng mức tăng giữa các đợt khác nhau.

## 2. Phản biện cấu trúc V1

V1 tìm kiếm mạnh: 108.533 bộ trên 5.010 ca, BTC ngang VinhTg. Các vấn đề dưới đây nằm ở lớp điều phối và cách đo, không nằm ở chất lượng tìm kiếm.

### 2.1 Đồng hồ không phải 120 giây thật, và lượt chấm cuối nằm ngoài lịch

`frozen/compare.py` đặt `t0` sau khi đã import numpy, shapely, checker. Thời gian khởi động Python và import, khoảng 0,5 s, nằm ngoài đồng hồ. Wrapper `run.py` chuẩn bị thư mục cũng ngoài đồng hồ. Ban tổ chức đo từ lúc mở tiến trình.

Sau mốc join nhánh ô ở 116,5 s, V1 còn chấm checker cộng margin ba lần: `grade(target)`, `grade(vp)` và `grade(dest)`. Lần `grade(base)` đã chạy trước đó. Chi phí một lần chấm tăng theo kích thước sơ đồ. Đo trên máy thử, dùng `bench/xp/time_grade.py`:

| Ca | Bộ | Mảnh trên tấm | Checker | Margin |
|---|---:|---:|---:|---:|
| `lt_bien_nhieu_dinh_008` | 92 | 2.484 | 2,03 s | 2,98 s |
| `lt_bien_nhieu_dinh_043` | 81 | 2.916 | 1,19 s | 1,70 s |
| `set_000000` | 31 | 372 | 0,14 s | 0,20 s |

Hậu quả đo được:

- Actions full5010: `set_000125` mất 120,86 s nên bị tính 0 bộ, mất 23 bộ. Ca hợp lệ chậm nhất là `lt_bien_nhieu_dinh_043`, 119,47 s, chỉ dư 0,5 s.
- Máy thử, đã kiểm cùng mã đóng băng và cùng seed, trên 131 ca: số bộ hình học gần như bằng Actions (3.840 so với 3.838; thắng/hòa/thua 15/99/17). Nhưng 3 ca `lt_bien_nhieu_dinh` quá giờ và bị tính 0 bộ. Trên Actions các ca này chạy 117,0, 118,7 và 119,5 s.

| Ca | Actions | Máy thử, đồng hồ V1 | Máy thử, cả tiến trình |
|---|---:|---:|---:|
| `_008` | 117,0 s · 94 bộ | 125,8 s · 0 bộ | 129,9 s |
| `_020` | 118,7 s · 74 bộ | 122,4 s · 0 bộ | 125,8 s |
| `_043` | 119,5 s · 80 bộ | 121,1 s · 0 bộ | 124,1 s |

Kết luận: nếu máy chấm chậm hơn Actions chừng 5–10%, V1 mất cả ca ở các nhóm sơ đồ lớn như `bien_nhieu_dinh`, `dinh_thang_hang`, mảnh vụn và đĩa nhỏ số lượng lớn. Đây là kiểu thua đậm nhất có thể xảy ra, vì 0 bộ thay cho 80–94 bộ.

### 2.2 Một sơ đồ bị kiểm nhiều lần

Mọi đường ghi của nhánh khối đã kiểm trước khi ghi nguyên tử bằng `parity.check_with_margin`, tức checker cộng khe ≥ 1,0001 mm. Các đường ghi đó là incumbent của `solve.py`, `tryit` trong `tail.py` và `extend.py`. Rồi `compare.py` kiểm lại cùng file đó. Thời gian chấm thừa chính là phần đẩy ca lớn qua 120 s.

### 2.3 Driver benchmark tự sửa mã solver lúc chạy

Mỗi ca, `compare.py` ghi đè `solver/parity_i1/parity_i1.py` bằng bản vá poly hoặc disk, ghi `analytic.py` từ `pace_kernel.py` rồi đặt biến môi trường. Logic solver nằm lẫn trong driver đo, nên không có điểm vào nộp bài thật. README của V1 cũng ghi `run.py` chưa phải điểm vào 120 s. Ghi vào thư mục cài đặt lúc chạy dễ lỗi khi thư mục chỉ đọc hoặc khi hai lượt chạy song song.

### 2.4 Luật chia CPU cố định, không theo bằng chứng từng nhóm

Luật V1: nhánh khối được 2/3 CPU nếu bộ có ≤ 8 mảnh hoặc tổng đỉnh × số lượng > 1.800, còn lại 1 CPU. Số liệu full5010 cho thấy luật này chia sai ở vài nhóm:

| Nhóm | Khối được 2 CPU | Ô thắng / khối thắng | Đối chứng 3–4 CPU hơn V1 |
|---|---:|---:|---|
| BTC | 18/1.000 | 330 / 14 | VinhTg (ô, 4 vCPU) hơn ở 60 ca, thua 62 |
| `lt_rap_trai_phai` | 81/91 | 31 / 9 | VinhTg hơn ở 17/91, 6 ca từ 2 bộ |
| `lt_rang_long` | 69/91 | 45 / 17 | VinhTg hơn ở 15/91 |
| `lt_bien_nhieu_dinh` | 82/91 | 4 / 64 | G2 (khối, 3 CPU) hơn ở 26/91 |
| `LNK_82PCT_DENSITY_CLIFF` | 2/250 | 33 / 73 | G2 hơn ở 38/250 |

Ở `rap_trai_phai`, bộ chỉ có 4 mảnh nên luật trao 2 CPU cho nhánh khối, nhưng nhánh ô mới là nhánh thắng. Báo cáo stability cũng ghi trong 204 ca G2 thắng V1, nhánh khối của V1 chỉ có 1 CPU ở 170 ca.

### 2.5 Cả hai nhánh cùng một kiểu tìm kiếm

Cả hai nhánh đều dùng Sparrow, tức tách chồng lấn bằng lấy mẫu liên tục. Với khung chữ U thành mỏng, vị trí "luồn" một cạnh khung vào khe của khung khác chỉ có khoảng 1 mm dung sai trong hàng trăm mm, nên mẫu ngẫu nhiên gần như không trúng.

Thử nghiệm trên `lt_chenh_kich_thuoc_053`: Sparrow xếp từ đầu 36 khung và 36 đĩa, 55 s, 1 worker, ra dải dài **7.814 mm**, cần ≤ 6.000. Pha dựng NFP-BLF của dpvinh đạt 33 bộ trong 12 s, kết quả cuối 36. V1 đạt 28. Lỗi này không sửa được bằng thêm thời gian nén.

### 2.6 Chỉ chạy được trên Linux

`taskset`, `os.killpg`, `os.sched_*affinity` và SIGINT gửi tới Sparrow đều là API chỉ có trên Linux. Khi Actions bị chặn vì thanh toán, như `docs/reports/PUBLISH_HYBRID.md` ghi, nhóm không có chỗ nào để đo lại.

## 3. Cấu trúc V3

```
experiments/hybrid_v3/
  assemble.py          dựng cây chạy: frozen V1 (byte gốc) + mã sinh một lần + src/
  src/
    bolt.py            ĐIỂM VÀO SOLVER: --input --output; điều phối, đồng hồ, chọn kết quả
    policy.py          luật chia CPU và bật nhánh BLF (BOLT_POLICY, BOLT_BLF)
    solver/solve_v3.py điểm vào nhánh khối, chọn entry poly/disk theo BOLT_ENTRY
    v3_tile.py         nhánh ô VinhTg: hạn giờ theo epoch, ghi meta n
    v3_blf.py          nhánh NFP-BLF: kiểm checker + margin trước khi ghi
    nfpblf.py          NFP bottom-left fill tự viết (shapely/GEOS)
    compare.py         chỉ dùng khi đo: gọi bolt.py, giết ở 120 s, chấm sau khi kết thúc
bench/xp/              harness đo cục bộ (Linux hoặc Windows)
  batch.py             chạy plan theo slot CPU, tiếp tục được, chụp mã mỗi lượt (_tree)
  queue_runs.py        hàng đợi nhiều lượt; ext_batch.py chạy solver đội khác (chỉ binary)
  compare_runs.py      so cặp theo nhóm; policy_study.py so các cách chia CPU
  make_plan.py         chọn mẫu phân tầng theo hash, loại BTC khóa
  winshim/sitecustomize.py  ánh xạ API hệ điều hành trên Windows, không đổi logic tìm kiếm
```

Một lượt `bolt.py` với 3 CPU:

```
bolt.py (T0 = thời điểm tạo tiến trình)
 ├─ v3_tile.py      CPU theo policy   hạn tìm 113,3 s (sớm hơn nếu sơ đồ lớn)   ghi tile.json + meta
 │    └─ TileGrader (luồng trong bolt.py): chấm layout ô mới, chỉ khi số bộ có thể thắng
 ├─ v3_blf.py       (khi phát hiện khung, BOLT_BLF=1) tới 30–40 s              ghi blf.json đã kiểm
 └─ chuỗi khối      solve_v3.py → tail.py (khi có đĩa) → extend.py              giết sau 116,3 s
join ô 116,7 s · nhận kết quả chấm tới 117,2 s · finalize(): khối ≥ ô ≥ BLF → output (~117,3 s)
```

## 4. Từng cải tiến và lý do chọn

### 4.1 Đồng hồ tiến trình, bỏ chấm lại, chấm nền nhánh ô

- **Làm gì:** `T0 = psutil.Process().create_time()`. Lịch tìm giữ như V1 tính từ lúc mở tiến trình: ô 113,3 s, khối 116,3 s, join 116,7 s. Layout của chuỗi khối được tin vì người ghi đã kiểm. Layout của nhánh ô được `TileGrader` chấm trong lúc các nhánh còn chạy. Layout ô chưa chấm xong trước 117,2 s thì bị bỏ, dùng bản đã chấm trước đó. `finalize()` chạy trong `finally`, nên kể cả khi có lỗi vẫn có output, ít nhất là sơ đồ rỗng hợp lệ.
- **Vì sao chọn cách này:** nó bỏ đúng nguyên nhân quá giờ, tức các lượt chấm thừa, mà không bớt thời gian tìm của các ca bình thường.
- **Phương án đã cân nhắc:** branch `codex/hybrid-time-guard` rút lịch xuống ô 108 s, khối 110 s, join 110,5 s và dùng lại kết quả chấm khi file trùng byte. Cách đó an toàn hơn V1 nhưng mất 5–6 s tìm kiếm ở mọi ca, trong khi chỉ ca sơ đồ lớn mới cần. Với ca sơ đồ lớn, các lượt chấm `vp` và `dest` vẫn còn.
- **Vì sao vẫn chấm nhánh ô:** nhánh ô dùng bộ kiểm của VinhTg, khác checker của nhóm. Trong full5010, bộ chấm của nhóm chưa từng loại một layout ô có tồn tại: 93 ca `tile_ok=False` đều là thiếu file. Dù vậy, V3 vẫn chấm, vì một sơ đồ sai thì cả ca bị 0 bộ.
- **Vì sao chỉ chấm layout có thể thắng:** số bộ của chuỗi khối chỉ tăng theo thời gian. Layout ô không vượt được số bộ khối hiện tại thì không bao giờ được chọn, nên chấm nó chỉ tốn CPU.

### 4.2 Hạn nhánh ô thích nghi theo chi phí chấm

- **Làm gì:** dự đoán thời gian chấm là `0,05 + 2,2e-5 × n × (tổng đỉnh × số lượng + 20 × số mảnh mỗi bộ)`, với n bằng 0,9 lần cận diện tích. Hạn tìm của ô là `min(113,3; 117,2 − 0,4 − 1,35 × dự đoán)`.
- **Vì sao:** hệ số đo trên máy đang chạy 4 ca cùng lúc là khoảng 1,6e-5. Dùng 2,2e-5 nhân hệ số an toàn 1,35 cho dư gần gấp đôi. Ca BTC thường dự đoán khoảng 0,5 s nên hạn vẫn là 113,3 s. Chỉ ca sơ đồ lớn mới bị lùi hạn.

### 4.3 `assemble.py` thay cho sửa mã lúc chạy

- **Làm gì:** sinh `parity_i1.py` (poly) và `parity_i1_disk.py` một lần bằng đúng các phép biến đổi của `compare.py`: `inject.patch`, warm file khi có đĩa, `max_excess=0.04`. `analytic.py` là bản sao `pace_kernel.py`. `solve_v3.py` chọn entry qua `BOLT_ENTRY`. Mỗi lượt đo, harness chụp cây đã dựng vào `_tree`, nên sửa mã giữa chừng không lẫn vào lượt đang chạy.
- **Vì sao:** giữ nguyên đường đi của mã V1, có SHA-256 từng tệp trong `assembled.json`, và solver không ghi vào thư mục của chính nó lúc chạy.

### 4.4 Luật chia CPU tách riêng và đo các cách chia khác

- **Làm gì:** `BOLT_POLICY=v1` (mặc định, giống V1), `block3`, `tile3`, `b2t1`, `b1t2`. Đang chạy `v1`, `block3` và `tile3` trên cùng 232 ca để biết với từng ca cách chia nào tốt nhất, rồi tìm luật đơn giản theo đặc trưng của đề.
- **Vì sao chọn hướng này đầu tiên:** đây là ý tưởng hạng 1 trong bản SOTA và cũng là kết luận của bản phân tích đội khác. Nó có bằng chứng trực tiếp ở mục 2.4, rẻ để làm vì chỉ đổi Python, và tác động tới nhiều nhóm cùng lúc.
- **Vì sao chưa học selector ngay:** dữ liệu full5010 chỉ có một cách chia cho mỗi ca, và nhánh được 2 CPU luôn có lợi thế, nên không suy ra được kết quả của cách chia khác. Nghiên cứu về chọn thuật toán cũng cảnh báo selector dễ khớp theo tên nhóm và hỏng ở nhóm lạ. Vì vậy V3 đo các cách chia trước, chỉ chấp nhận luật một hai ngưỡng có lợi ở nhiều nhóm và không hại nhóm nào, rồi kiểm lại trên một mẫu mới.

### 4.5 Nhánh NFP bottom-left fill cho rập dạng khung

- **Làm gì:** NFP(A,B) = A ⊕ (−B) tính bằng tam giác hóa ràng buộc (`shapely.constrained_delaunay_triangles`) rồi hợp các tổng Minkowski lồi theo cặp. Vùng khả thi bằng hình chữ nhật đặt được trừ hợp các NFP, giữ cả lỗ và kênh. Ứng viên là các đỉnh của vùng đó. Mảnh được nới D = 0,5025 mm với góc mitre (chứa trọn vùng nới tròn), nên khe thật ≥ 1,005 mm, trên mức margin 1,0001.
  Khung được xếp trước trong một dải dài. Độ dài theo tiền tố cho biết số khung tối đa vừa tấm. Các mảnh còn lại được xếp trên tiền tố đó, trong phạm vi tấm.
  BLF rất nhạy với thứ tự, nên nhánh chạy một portfolio có seed: tiêu chí trái/phải, hoán vị 4 góc, phá hòa ngẫu nhiên. Trên `_053`, 30 s chạy được 1.141 biến thể.
- **Vì sao NFP-BLF:** đây là kỹ thuật kinh điển (Burke 2006; Bennell & Oliveira 2008) và đúng là thứ cần để luồn khung. Mã tự viết, không chép của dpvinh vì repo của họ không có license. Nhánh chỉ bật khi phát hiện khung: một loại mảnh chiếm ≥ 35% diện tích bộ và lấp ≤ 45% bao lồi. Không có ca BTC nào kích hoạt. Kích hoạt ở 145 ca: 91 `chenh_kich_thuoc`, 25 `tron_trong_rap_L`, 17 `POLYLABEL`, cùng vài ca khác.
- **Kết quả:** `_053` đạt 33 bộ sau 1,6 s, qua checker và margin, khe nhỏ nhất 1,005 mm. V1 đạt 28. Chạy trong pipeline V3: khối 28, BLF 33, output 33, xong ở 115,5 s.
- **Giới hạn, nói thẳng:** chạy riêng trên 50 ca `chenh` đầu tiên, BLF thắng V1 ở 1 ca, hòa 8, thua 41. Dạng khung có tam giác mảnh dày 1 mm (`_040`, `_090`) vẫn cần Sparrow, và G2 có 3 CPU đạt 24 ở đó. Vì vậy BLF chỉ là thành viên portfolio, mặc định tắt (`BOLT_BLF=0`) cho tới khi lượt `v3_blf_frames` đo xong.
- **Thử nghiệm phụ:** nén dải 34 bộ của BLF bằng Sparrow, 23 s, 1 CPU, còn 6.106 mm, chưa xuống 6.000. Phần này để sau cờ `BOLT_BLF_SQUEEZE`.

### 4.6 Host/guest cho đĩa tí hon

Đĩa có diện tích dưới 0,2% bộ, như 22 "nút" r = 1 mm mỗi bộ ở `_053`, tức 792 mảnh ở 36 bộ, không đưa vào BLF. Sau khi xếp mảnh lớn, chúng được thả lên lưới lục giác trong vùng trống. Vùng cấm của đĩa nới thêm hệ số `1/cos(π/16)`, vì GEOS xấp xỉ cung tròn bằng dây cung nội tiếp. Ý tưởng tách host/guest lấy từ mô tả của Thanh nest9; mã do nhóm tự viết.

### 4.7 Harness đo trên Windows

- **Làm gì:** build Sparrow, libfast và spyrrow đã vá cho Windows bằng Rust GNU, rồi ánh xạ API hệ điều hành qua `winshim`. Chạy 4 slot × 3 CPU logic `[0,2,4] [6,8,10] [1,3,5] [7,9,11]`, mỗi lõi vật lý chia cho hai slot, gần với runner SMT.
- **Một lỗi đã phát hiện và loại bỏ:** `python.exe` của venv trên Windows chỉ là launcher. Đặt affinity lên PID launcher thì tiến trình thật vẫn thấy đủ 3 CPU, nên cả hai nhánh cùng chạy 3 luồng và tranh CPU. Lượt đo đầu bị bỏ (`v1_base_tainted`). Harness luôn gọi interpreter gốc, và mỗi row ghi affinity thật của từng tiến trình con (`aff_probe`).
- **Độ tin cậy:** 131 ca V1 đo lại khớp Actions, như mục 2.1.

## 5. Ý tưởng đã cân nhắc nhưng chưa làm

| Ý tưởng | Lý do chưa làm |
|---|---|
| Đặt đĩa vào khe chữ U vừa khít ở `tron_trong_rap_L`, khe 1,000002 mm (46/91 ca) | Dưới margin 1,0001 mm của nhóm. Không hạ quy tắc an toàn khi chưa có bằng chứng về checker chính thức |
| Đơn giản hóa đường biên ra ngoài cho mảnh nhiều đỉnh | jagua-rs đã dùng bề mặt thay thế nằm trong mảnh. Nới ra ngoài làm mất diện tích. Chưa thấy nghẽn tốc độ |
| Học selector ngay từ full5010 | Thiếu dữ liệu phản thực tế, như mục 4.4 |
| Lưới kép (double lattice) cho cụm bộ | Chỉ có lý thuyết cho hình lồi. Nhánh ô đã đo bước lặp thực tế. Để sau khi xong phần CPU |
| Dùng solver hoặc mã của đội khác trong bài nộp | Không có license. Chỉ chạy binary của họ để đối chứng trong `bench/xp/ext_batch.py` |

## 6. Phạm vi đối chiếu

Bảng đối chiếu (`results/landscape`) lấy số bộ hợp lệ lớn nhất mỗi ca từ G2, VinhTg TileSqueeze 18/12, Minh v16, Thanh Nest9.6 và v8, dpvinh, và Vinh HV72. Có 85 ca V1 thua đậm, tức thua ≥ 2 bộ hoặc ≥ 8%:

| Nhóm | Số ca |
|---|---:|
| `lt_chenh_kich_thuoc` | 13 |
| `lt_tron_trong_rap_L` | 11 |
| `lt_rap_trai_phai` | 10 |
| BTC, gồm ca quá giờ | 7 |
| `lt_bien_nhieu_dinh` | 7 |
| `WEIRD_STAR` | 7 |
| `DIRECT_TRIG` | 6 |

Các nhóm Syn-* mới chỉ có G2 và vài ca Minh/Vinh để đối chiếu, nên đang chạy dpvinh trên 111 ca Syn-* để bổ sung.

## 7. Đã đo và đang đo

| Lượt | Mẫu | Trạng thái |
|---|---|---|
| V1 đóng băng trên máy thử (`v1_base`) | 232 ca: 148 phân tầng + 85 ca thua đậm | 131/232 xong: số bộ hình học +2 so Actions, 3 ca quá giờ |
| V3 luật v1 | 232 ca | Trong hàng đợi |
| V3 `block3`, V3 `tile3` | 232 ca | Trong hàng đợi |
| dpvinh, 110 s, 3 luồng | 111 ca Syn-* | Trong hàng đợi |
| V3 + NFP-BLF 30 s | 145 ca có khung | Trong hàng đợi |

Tiêu chí nhận một thay đổi:
- không có ca quá giờ;
- tổng bộ trên mẫu không giảm;
- không nhóm nào giảm vượt mức dao động đã đo, tức chênh 1 bộ ở ca nhỏ và tới 4 bộ ở vài ca `chenh` giữa hai lượt V1;
- số ca thua đậm giảm;
- kiểm lại trên một mẫu phân tầng mới chưa dùng để chọn luật.

Chưa kiểm V3 trên Linux.

## 8. Chạy

```bash
python experiments/hybrid_v3/assemble.py /tmp/v3
python /tmp/v3/bolt.py --input in.json --output out.json              # BOLT_POLICY=v1, BOLT_BLF=0 mặc định
BOLT_BLF=1 BOLT_BLF_END=30 python /tmp/v3/bolt.py --input in.json --output out.json
```

Đo cặp trên máy cục bộ:

```bash
python bench/xp/make_plan.py --per-group 4 --btc 24 --seed 1 --out plan.jsonl
python bench/xp/batch.py --variant v3 --plan plan.jsonl --out bench/work/runs/x --slots 0,2,4:6,8,10
python bench/xp/compare_runs.py bench/work/runs/v1_base bench/work/runs/x
```

Trên Windows cần các bản build trong `bench/work/runtime`. Cách dựng ghi trong [nhật ký](../../docs/research/IT_Hackathon_2026_V3_20261219/PROGRESS.md).
