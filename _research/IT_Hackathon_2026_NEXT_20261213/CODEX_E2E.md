# Giao việc cho Codex: làm engine E2E đến bản nộp

Ngày 13/12/2026. Đọc kèm `NEXT_DIRECTIONS.md` trong cùng thư mục. File đó giải thích lý do của từng bước. File này nói làm gì, theo thứ tự nào, khi nào dừng.

## 0. Mục tiêu và điểm xuất phát

### Mục tiêu
Trên cùng máy (Actions, 3 CPU, 120 s), vượt minhkoytech v11 trên 40 ca tham chiếu. Sau đó thay mặc định bằng bản đã qua đủ cổng ở mục 3.

| | Số bộ trên 40 ca tham chiếu |
|---|---:|
| minhkoytech v11 | **805** |
| Bản tốt nhất của mình | 788 |
| Bản mặc định hiện tại | 782 |

40 ca tham chiếu:
- 20 ca `set_000000…950`, bước 50.
- 20 ca `set_000025…975`, bước 50.

Plan nằm ở `geo-sweeps/lib/m_run/PLAN_MINH40.json`. Rows tham chiếu nằm ở `docs/khanh/so-voi-minhkoytech-40ca.jsonl` trong repo Vinh.

### Điểm xuất phát

**Mặc định đang nộp**
- `packingsolver/_research/IT_Hackathon_2026_FINAL_20261213/solve.py`
- 1.000 ca BTC được 18.606 bộ.
- Không sửa file này cho đến bước 8.

**Engine nghiên cứu**
- `geo-sweeps/lib/m_arch/sblocks.py`: Sparrow xếp khối, ghép bằng DP, trượt khối.
- Bản thích ứng k4 của Codex (bước 3.1 lần 4, commit `f1399f8` trên geo-sweeps). Trên dev hơn bản khối cũ 12 bộ, nhưng **không tăng bộ nào trên ca BTC**.

**Hai lỗ hổng đã đo được**
1. Bước nén n+1 gần như không chạy: 27/40 ca không có giờ, lần 4 chỉ 2/8 ca được ≥ 25 s.
2. Khối xếp tuần tự, Sparrow để mặc định, không có SIMD.

## 1. Luật bắt buộc

Vi phạm là dừng lại hỏi anh Khánh.

### Code
1. Không chép code, patch hay bảng hằng số của repo `minhkoytech/it-hackathon-2026-nesting`, `ChiThanh-07/IT-Hackathon-2026` hay bất kỳ repo đối thủ nào khác. Các repo này đều không có LICENSE. Chỉ dùng ý tưởng.
2. Mọi thứ viết trên Sparrow gốc (JeroenGar, MIT, commit 6186a79), jagua-rs (MPL-2.0) và code của mình. Ghi nguồn vào `NOTICE`.
3. Không sửa checker. Không nới margin. Đầu ra luôn qua `margin_audit` ≥ 1,0001 mm và `micro_jitter`, có fallback về bản mặc định.

### Máy chạy
4. Không chạy solver trên laptop.
5. Bench được dùng 6 repo hiện có: `lenamkhanhh/geo-sweeps`, `wibulord2k7/geo-sweeps`, `KenGieth/geo-sweeps`, `thegayaic-cpu/geo-sweeps`, `lenamkhanh070820072-cloud/geo-sweeps`, `user07080403-lab/geo-sweeps`.
6. Anh Khánh đã cho phép thêm 3 acc trên trong chat: “dùng lun đi ko cấm đâu”. Gỡ giới hạn 3 acc cũ; không tạo thêm repo public. Lượt đã xong giữ nguyên; BTC790 chia 6 acc, checker/seed/budget không đổi.
7. Push vào repo người khác chỉ bằng cách merge thêm file, không ghi đè lịch sử.

### Data
8. Chỉ chỉnh trên **dev**. Val dùng để duyệt, mỗi bước tối đa **1 lần**. Không đọc `test_locked` cho đến bước 8.
9. 40 ca tham chiếu chỉ dùng để so với minhkoytech ở bước 7, không dùng để chỉnh.

### Báo cáo vào repo private `lenamkhanhh/ITHackPackingSolver`
10. Mỗi bước chỉ 1 file `.md` dưới 60 dòng, kèm 1 file rows `.jsonl`.
11. Metadata, preflight và hash để trong repo private `ITHackPackingSolver`, thư mục `_research/IT_Hackathon_2026_NEXT_20261213/runs/`.

### Commit và push
12. Theo yêu cầu trực tiếp “pushs repo của mình đừng push của vinh nx”: code/báo cáo/metadata push vào repo private của Khánh; không push vào Vinh. Sáu repo Actions đã cho phép chỉ đồng bộ runtime phục vụ bench, giữ nguyên lịch sử.
13. Tạo repo public mới, đổi mặc định hoặc nộp bài: **phải hỏi anh Khánh trước**.

## 2. Cách bench tiết kiệm

Áp dụng cho mọi bước.

**Tập dev chuẩn** gồm 40 ca lấy từ dev của bộ MVP:
- ≥ 28 ca BTC, ≤ 12 ca của Vinh, chia đều theo các nhóm.
- 1 seed, cố định danh sách ngay từ đầu, ghi vào `runs/DEV40.json`.
- Không lặp nhiều seed trên ít ca. Thêm seed không thêm ca độc lập.

**Thước đo cho bước chỉ đổi khối**
- Dùng **mm mỗi bộ** của khối, tức độ dày liên tục, trên cùng khối và seed.
- Không dùng tổng số bộ, vì số bộ bị làm tròn nên quá thô.

**Thước đo cho bước đổi cả pipeline**
- Số bộ và vải thừa (WA).
- So cặp với bản trước trên cùng runner.
- Bootstrap theo ca, 10.000 lần.

**Luật dừng của mỗi bước**
- Mỗi bước được tối đa **2 lần chỉnh** trên DEV40.
- Lần thứ 2 vẫn không qua cổng thì ghi "không lợi", giữ code sau cờ tắt, rồi sang bước sau.
- Không lặp lần 3, 4 trên cùng tập.

**Bắt buộc ghi riêng kết quả trên ca BTC.** Bước nào chỉ lợi trên ca của Vinh thì coi như không lợi.

## 3. Cổng chấp nhận chung

Một bước được giữ khi đạt đủ:
1. DEV40: không kém bản trước, và tốt hơn ở ca BTC, hoặc ở mm mỗi bộ với bước chỉ đổi khối.
2. Val, chạy 1 lần: CI của WA không chứa 0 theo hướng tốt, và không có ca thua quá 1 bộ.
3. 100% hợp lệ, wall lớn nhất ≤ 110 s, margin ≥ 1,0001.

## 4. Các bước

Làm đúng thứ tự. Mỗi bước bắt đầu từ bản đã qua cổng của bước trước.

### Bước 1: nén n+1 đúng nghĩa

Làm lại 3.1 cho đúng mục tiêu.

**Việc cần làm**
- Đặt giờ riêng cho bước nén n+1, tối thiểu 35 s, tính từ cuối ngân sách ngược về.
- Xếp khối chỉ được dùng phần còn lại.
- Sau khi ghép n bộ:
  1. Dựng dải n+1 bộ ngắn nhất bằng `compose_exact`.
  2. Trượt các khối sát nhau.
  3. Chạy Sparrow có `SPARROW_TARGET_WIDTH = L`, warm start từ dải đó.
- Điều kiện bỏ: dải n+1 dài hơn L quá 4% thì bỏ n+1 và trả giờ cho khối.
- Bản thích ứng k4 giữ lại như một tùy chọn, mặc định tắt. Chỉ bật nếu chứng minh được lợi trên ca BTC.

**Log mỗi ca phải có**
- `grow_seconds`
- `excess_mm_before`, `excess_mm_after`
- `n_plus_1_success`

**Đạt khi:** ≥ 90% ca có `grow_seconds` ≥ 30, và đạt cổng ở mục 3.

### Bước 2: SIMD và xếp khối song song

**Việc cần làm**
- Build thêm Sparrow gốc bản SIMD:
  - `RUSTC_BOOTSTRAP=1`
  - `RUSTFLAGS="-C target-cpu=x86-64-v3"`
  - `--features simd`
  - đặt `CARGO_TARGET_DIR` riêng
- Lúc chạy, kiểm `avx2` trong `/proc/cpuinfo`. Không có thì dùng bản thường.
- Xếp khối song song: mỗi cỡ khối là một tiến trình Sparrow 1 luồng, 3 tiến trình cùng lúc.
- Cỡ khối nhắm khoảng 24–40 mảnh. Bỏ giới hạn tối đa 4 giá trị k.

**Đạt khi:** mm mỗi bộ của khối giảm, cùng khối và seed, và đạt cổng ở mục 3.

### Bước 3: chỉnh tham số Sparrow cho lượt chạy 40–60 s

**Việc cần làm**
- Viết patch riêng trên Sparrow gốc để đọc các hằng số trong `src/config` từ cờ dòng lệnh.
- Dò ngẫu nhiên 15–25 hằng số:
  - patience khám phá
  - bước rút độ dài
  - `eps` chồng lấn
  - số poles
  - số mẫu đặt thử
  - các tham số GLS
- Mỗi lượt lấy 1 khối của ca **dev**, chạy 5 cài đặt song song trên cùng khối và seed, đo độ dài khối.
- Hồi quy tuyến tính để ra tác dụng của từng hằng số. Chọn bộ ghép, rồi so trực tiếp với mặc định trên ≥ 300 cặp (khối, seed) mới.
- Ngân sách: ≤ 2 lượt dò rộng + 1 lượt xác nhận.

**Đạt khi:** CI của độ dài khối không chứa 0, và đạt cổng ở mục 3.

### Bước 4: ghép cặp mảnh trước khi xếp

Hướng có cửa vượt minhkoytech.

**Việc cần làm**
1. Với mỗi cặp loại mảnh, xét các góc 0, 180 và góc MRR. Tìm vị trí đặt sát nhau (khe ≥ 1,02) sao cho tỉ lệ `diện tích hai mảnh / diện tích bao lồi` lớn nhất.
   - Có thể dùng NFP từ jagua-rs.
   - Hoặc quét vị trí trên lưới rồi tinh chỉnh.
2. Giữ các cặp có điểm ≥ ngưỡng, khởi đầu 0,85, chỉnh trên dev.
3. Ghép cặp sao cho mỗi bộ vẫn đủ mảnh. Phần lẻ để làm mảnh rời.
4. Đưa siêu mảnh vào Sparrow. Xếp xong thì tách ra, rồi cho Sparrow nén thêm một lượt ngắn với mảnh rời.
5. Chọn theo từng ca có ghép hay không:
   - chạy cả hai ở pha khối, giữ bản cho mm mỗi bộ tốt hơn;
   - hoặc dùng luật theo đặc trưng của ca.

**Kiểm**
- Khe 1 mm bên trong siêu mảnh.
- Phân bố lợi theo nhóm: số loại mảnh, độ lồi, mảnh tròn.

**Đạt khi:** đạt cổng ở mục 3. Ghi rõ lợi ở những nhóm nào.

### Bước 5: phá rồi xếp lại vùng thưa nhất (LNS)

**Việc cần làm**
1. Trên dải n+1, đo mật độ theo từng cửa sổ x.
2. Chọn cửa sổ thưa nhất, rộng 600–1200 mm.
3. Gỡ các mảnh trong cửa sổ, cố định các mảnh xung quanh, rồi cho Sparrow xếp lại trong cửa sổ. Cần patch để có mảnh cố định hoặc biên cố định.
4. Chạy song song nhiều cửa sổ không chồng nhau.
5. Kéo dải sát lại sau mỗi lượt, lặp đến hết giờ.

**So với:** bước nén của Bước 1, tính bằng số mm rút được mỗi giây trên các dải n+1 đã lưu từ dev.

**Đạt khi:** rút nhanh hơn rõ, và đạt cổng ở mục 3.

### Bước 6: gộp thành một solver

- Gộp thành `packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/solve_next.py`, chung giao diện với `solve.py` cũ: `--input`, `--output`, `--budget`, `--seed`.
- Thứ tự fallback:
  1. engine mới;
  2. nếu lỗi hoặc không hợp lệ thì dùng `FINAL_20261213/solve.py`;
  3. nếu vẫn lỗi thì dùng nghiệm an toàn tối thiểu.
- Viết test cho:
  - ca 1 mảnh;
  - ca mảnh tròn;
  - ca rất nhiều mảnh nhỏ;
  - ca không có AVX2;
  - ca Sparrow chết giữa chừng.
- Mọi test phải đạt.

### Bước 7: duyệt lớn

**Bỏ ra mọi ca thuộc `test_locked`.** Các ca này chỉ chạy ở Bước 8. Nghĩa là bỏ 7 ca trong 40 ca tham chiếu và 210 ca trong 1.000 ca BTC.

Chạy theo thứ tự, mỗi tập 1 lần:
1. **Holdout 100 ca** (`HOLDOUT_20261212/PLAN.json`): so cặp với mặc định cũ.
2. **33 ca tham chiếu** (40 ca trừ 7 ca locked): chạy cùng `minh:3` để so với minhkoytech trên cùng máy. Dùng workflow `minh.yml` đã có trên geo-sweeps, trong đó code của họ chỉ clone lúc chạy.
3. **790 ca BTC** (1.000 ca trừ 210 ca locked): chia đều 3 tài khoản.

Mốc so sánh lấy từ các hàng đã có của mặc định cũ và của `minh:3`, tính trên **đúng tập con này**. Không chạy lại mặc định cũ.

**Đạt khi:**
- Holdout: CI không chứa 0, không có ca thua quá 1 bộ.
- 790 ca: 100% hợp lệ, tổng bộ lớn hơn tổng của mặc định cũ trên cùng 790 ca.
- 33 ca: tổng bộ ≥ tổng của `minh:3` trên cùng 33 ca.

Qua Bước 7 thì **đóng băng code**: ghi commit hash. Sau mốc này không sửa gì nữa.

### Bước 8: chốt

- Chạy bằng đúng commit đã đóng băng, **1 lần duy nhất**, gồm:
  - toàn bộ `test_locked` (210 ca BTC và 90 ca bổ sung);
  - 7 ca tham chiếu thuộc locked, chạy cùng `minh:3`.
- Ghép với kết quả Bước 7 để ra số đủ 1.000 ca (so với 18.606) và đủ 40 ca (so với 805). Số này chỉ dùng để báo cáo, không dùng để quyết định chỉnh tiếp.
- Không chỉnh gì sau khi thấy kết quả này.
- Viết báo cáo tổng, 1 trang, vào `docs/khanh/` của repo private `lenamkhanhh/ITHackPackingSolver`. Báo cáo từng bước nằm trong thư mục NEXT, metadata/rows trong `runs/`.
- **Dừng và hỏi anh Khánh** trước khi:
  - đổi mặc định;
  - tạo repo public để khai báo theo Điều 9 trước 26/12;
  - đưa bất cứ thứ gì vào proposal.

## 5. Ghi chú cho proposal (họp 17–18/12)

Mỗi bước qua cổng thì thêm 2–3 dòng vào `runs/PROPOSAL_NOTES.md`:
- Ý tưởng là gì.
- Số đo trên holdout.
- Nguồn gốc: tự viết, hay dựa trên Sparrow, jagua-rs.

Bước 4 và 5 là phần sáng tạo của nhóm. Ghi rõ khác minhkoytech ở chỗ nào.

## 6. Vòng 2 (thêm ngày 14/12)

Vòng 1 không qua Bước 7. Kết quả của bản control90 có fallback:
- 790 ca BTC: 14.737 so với 14.627 (+110), nhưng `set_000169` mất 8 bộ.
- 33 ca tham chiếu: 683 so với 702 của `minh:3`.

Vòng 2 làm 3 việc dưới đây, đúng thứ tự, bắt đầu từ bản control90 có fallback. Mọi luật ở mục 1–3 vẫn giữ.

### Việc R1: chuyển sang fallback sớm

**Lỗi cần sửa:** ở `set_000169`, khối cold chạy tới giây 93,3 mới thất bại. Fallback chỉ còn 10,4 s, không đủ cho một lượt search PS nào.

**Cách sửa:**
- Đặt mốc cắt: nếu tới mốc mà khối chưa có lời giải hợp lệ thì bỏ nhánh khối, chuyển sang fallback ngay.
- Fallback phải còn ít nhất 35 s.
- Chọn mốc cắt trên DEV40, thử nhiều nhất 2 giá trị, ví dụ 55 s và 65 s.
- Ghi vào log: `block_abort_s`, `fallback_seconds`, `fallback_used`.

**Đạt khi:**
- DEV40 không ca nào thua bản mặc định quá 1 bộ.
- Tổng DEV40 không kém control90.

Sau khi đạt, chạy lại đúng 46 ca BTC790 đã thua ở vòng 1, **1 lần**, để xác nhận đã hết ca mất nhiều bộ. Ghi rõ 46 ca này là tập đã dùng; không chỉnh tiếp theo kết quả của nó.

### Việc R2: khe dựng nhỏ hơn

**Ý tưởng:** repo ChiThanh-07 dựng với khe 1,006 mm, và 1,010 mm khi có mảnh tròn. Mình và minhkoytech đều dùng 1,02 mm. Theo minhkoytech, khe chiếm khoảng 1,4% hao hụt.

**Cách thử:**
- Chỉ đổi khe dùng khi **dựng** lời giải.
- Không đổi checker, không nới ngưỡng `margin_audit` ≥ 1,0001 mm. Luật 3 giữ nguyên.
- Quét trên DEV40, 1 lượt: khe 1,02 / 1,01 / 1,006. Ca có mảnh tròn hoặc mảnh xấp xỉ cung tròn thì dùng nhiều nhất 1,01.
- Ghi vào log:
  - khe nhỏ nhất thật đo bằng checker;
  - số ca `micro_jitter` phải sửa;
  - số ca rớt về fallback vì margin.

**Đạt khi:**
- 100% hợp lệ.
- Khe nhỏ nhất thật ≥ 1,0001 mm trên mọi ca.
- Số ca phải fallback vì margin không tăng.
- DEV40 tốt hơn ở ca BTC.

Nếu 1,006 mm chỉ qua cổng nhờ `micro_jitter` sửa nhiều ca thì chọn 1,01 mm.

### Việc R3: lát lặp theo chu kỳ

**Ý tưởng:** xếp dày một dải ngắn rồi lặp lại cho kín chiều dài. Repo ChiThanh-07 có ý này. Tự viết lại, không đọc code của họ.

**Cách làm:**
1. Với m = 2, 3: xếp k bộ vào dải dài 6000/m × 1500 mm bằng Sparrow strip packing. Bài nhỏ đi nhiều nên chạy nhanh hơn.
2. Tịnh tiến nguyên dải đó m lần dọc chiều dài, giữ khe giữa các dải.
3. Phần đuôi còn lại thì lấp bằng nén n+1 hoặc bằng nhánh khối hiện có.
4. Bỏ qua m nào cho m·k vượt ngưỡng mật độ ước lượng (dùng chặn trên diện tích).
5. Chạy song song với nhánh khối. Lấy lời giải tốt hơn sau `margin_audit`.

**Thước đo:**
- mm mỗi bộ của dải lặp so với khối hiện tại, trên cùng ca và seed.
- Số bộ cuối cùng.

**Đạt khi:** qua cổng chung ở mục 3, với tối đa 2 lần chỉnh trên DEV40.

Ghi vào `runs/PROPOSAL_NOTES.md` cho cả việc đạt lẫn không đạt. Đây là ý khác hẳn cách xếp khối của minhkoytech, nên đáng đưa vào proposal làm hướng nghiên cứu.

### Duyệt lớn của vòng 2

Gộp các việc R1–R3 đã qua cổng. Việc nào không qua thì để sau cờ tắt.

Chạy lại như Bước 7, mỗi tập 1 lần:
- holdout 100 ca;
- 33 ca tham chiếu cùng `minh:3`;
- 790 ca BTC.

Ghi rõ đây là lần dùng thứ 2 của các tập này. Cổng giữ như Bước 7.

Nếu qua cổng, ghi commit hash rồi làm Bước 8 như cũ: chạy 300 ca locked đúng 1 lần, sau đó dừng lại hỏi anh Khánh.

Nếu không qua cổng, giữ mặc định cũ, viết báo cáo ngắn rồi dừng.

## 7. Khi nào dừng hẳn

- Hết các bước.
- Hoặc tới 24/12 mà bản mới chưa qua Bước 7: giữ mặc định cũ và chỉ báo cáo.
- Hoặc gặp bất kỳ việc nào ở luật 13.
