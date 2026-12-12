# Step 0 — an toàn khe, tạm dừng khi chưa đủ cohort

**Checkpoint 13/12: dừng theo yêu cầu để chuyển Actions.** Đã thu 29/36 case = 145/180 lượt đủ block, 0 lỗi nội bộ; sáu session Kaggle đã hủy. Xem `HANDOFF_PAUSED_20261213.md`. Phần dưới giữ báo cáo pilot; main chưa có kết luận cuối.

Chưa qua cổng G; chưa triển khai B/C/D/E và chưa đổi solver mặc định.

## Điều kiện cố định

- Dùng lại 4 development case và 36 evaluation case đã có, không tạo/augment data.
- Checker nguyên bản SHA-256 `532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b`.
- Hạn ngoài 120 s, 3 logical CPU; tất cả native/timed runs trên Kaggle CPU.
- Seed 42. Pilot: 4 case × 2 profile × 2 lần lặp = 16 lượt. Main: 36 case × 5 profile = 180 lượt.
- `reference120` giữ budget engine gốc 120 s. `reference105` và các ứng viên dùng engine 100 s + dự trữ 5 s hậu xử lý. Chênh lệch gap đo với `reference105`; cầu nối với 120 s báo riêng.
- Khe dựng: 1,005 / 1,01 / 1,02 mm; xoay rigid xác định tối đa 1e-6 rad. Chỉ nhận perturbation qua checker cũ và audit khoảng hở ≥ 1,0001 mm.
- Một block case/seed/repeat chạy tuần tự trên cùng VM. Lưu cả các lần lỗi, instance/certificate/log và hash manifest.
- Nguồn điều kiện chi tiết: `STEP_0_PROTOCOL.json`, `DATA_PLAN.json`, `SOURCE_FREEZE.json`, `BUNDLE_PIN.json`.

## Đã xác minh

- Mock/IO/fresh-process tests: **18/18 pass** cả local và ba VM Kaggle của revision R2. Local không chạy binary/benchmark.
- Coverage cloud trước R2: **99,34%** trên `safety.py` + `solver_v2.py` (17 tests); cần phân biệt với full benchmark.
- Native smoke đầu tiên: 18 bộ, checker hợp lệ, native spacing 1,01 mm; bound khoảng hở 1,009997500001133 mm.
- Worker website đúng SHA `707eb94db130da8a1c61be21bbfdb58a635995837cc1f74e9ec36fbf0e9707a2` đã chạy trên Kaggle sau khi người dùng cho phép. Smoke trước/sau jitter đều valid và 18 bộ. Đây là implementation website công bố, chưa xác nhận checker chấm chính thức.
- Harness diagnostic bên ngoài SHA `99c86fba453eac476fbe26def38a353f277b29ddfa5e098404887f561aef301a`; không đưa JS bên thứ ba vào repo, không nộp website.

## Lỗi kỹ thuật được giữ lại

Pilot R0 phát hiện entry phục hồi `sys.path` trước khi controller lazy-import `solver`; các tiến trình dừng trước native. Đã giữ source bundle, output 0, log và traceback. Hai block đầu (4 lượt) được ingest; thêm một block (2 lượt) đã thu raw. Các lỗi vẫn là lỗi ở revision R0, không chuyển thành điểm hợp lệ và không trộn vào kết luận R2.

Sửa: preload đúng controller dưới đường dẫn gốc trước khi phục hồi search path. Thêm test tiến trình mới (RED tái hiện lỗi, GREEN sau sửa). Chạy lại **toàn bộ** lịch pilot với mã job `r2_...`, không chọn lại riêng các kết quả kém. Một lỗi đường dẫn tương đối của script diagnostic cũng được giữ log và sửa trước phép đối chiếu thành công.

Main gặp một race của collector: tar snapshot được tạo trước khi job ghi xong `DONE`, nhưng lần hỏi trạng thái sau đó đã thấy job completed; bản collector cũ đưa case `set_000852` vào hàng đợi lại. Đã hủy job trùng sau khoảng 105 s, trước khi có block đủ năm profile; giữ nguyên toàn bộ partial/log. Snapshot cuối của **lần hoàn tất đầu tiên** được kéo lại, kiểm SHA và manifest rồi ingest đủ năm profile; không chọn giữa các lần theo điểm. Runner native/engine/data/budget không thay đổi.

Sửa riêng điều phối bằng `orchestrate_live.py`: khi trạng thái terminal mới hơn snapshot, thu thêm một snapshot cuối trước khi phân loại thiếu kết quả. Có test tái hiện RED, sau sửa **19/19 local mock/IO tests pass**. Archive timed vẫn giữ SHA cũ; không sửa `orchestrate.py` đã pin. Event và chunk gốc/trùng lưu trong `orch_r2/state.json` và `JOBS.json`. Các lần gọi thừa không được tính vào 180 lượt chính.

## Trạng thái

**Pilot R2 đã hoàn tất và thu đủ 8 block / 16 lượt, kiểm manifest cả trước và sau chuyển máy.** Main đã tạm dừng ở 145/180 lượt đủ block, chưa đủ số để chọn khe. Không dùng acc4. Chỉ đi tiếp B/C/D/E sau báo cáo đủ dữ liệu và cổng G.

Máy pilot: Kaggle CPU, 4 CPU logic Xeon @ 2,20 GHz, pin 3 CPU `[0,1,2]`; Python 3.13.18, NumPy 2.3.5, Shapely 2.1.2, psutil 7.2.2. Ba VM: acc2/slot1, acc3/slot1–2. Bốn case `set_000376`, `set_000181`, `set_000046`, `set_000563`, mỗi case lặp seed 42 hai lần; mỗi cặp phương án cùng VM.

| Pilot, 8 lượt mỗi bản | reference105 | gap101 + jitter |
|---|---:|---:|
| Tổng bộ | 162 | 162 |
| Tổng WA (mm²) | 15.926.858,29065 | 15.926.858,29065 |
| WA thay đổi | — | 0,00% |
| Lỗi execution / checker nội bộ | 0 / 0 | 0 / 0 |
| Wall lớn nhất (s) | 91,481 | 92,592 |
| Bound khoảng hở nhỏ nhất (mm) | 1,0000135764 | 1,0099982009 |

Không có chênh số bộ/WA giữa hai lần lặp trên bốn case. 6/8 nghiệm tham chiếu không đạt **ngưỡng tăng cường 1,0001 mm**; điều này không phải lỗi checker gốc, vốn yêu cầu 1 mm. Ứng viên 8/8 đạt ngưỡng tăng cường.

Đối chiếu worker website, 24 phép kiểm trên đúng byte nghiệm đã đo:

| Nghiệm | Valid | Bị báo GAP_VIOLATION |
|---|---:|---:|
| reference105, cuối | 0/8 | 8/8 |
| gap101, trước jitter | 2/8 | 6/8 |
| gap101, sau jitter | 8/8 | 0/8 |

Các nghiệm website chấp nhận đều giữ đúng số bộ nội bộ, không có lỗi thực thi diagnostic. Đây là bằng chứng bất đồng giữa hai checker trên pilot và tác dụng của perturbation; **không phải kết quả chấm chính thức** hay bảo đảm trên tập ẩn. Pilot bốn case quá nhỏ để thay cho main 36 case. CI bootstrap quan sát bằng 0 vì toàn bộ cặp hòa, không có nghĩa sai số tổng quát bằng 0.

Số liệu máy đọc: `results/pilot_summary.json`, `results/pilot_site.jsonl`, `results/pilot_site_summary.json`. Snapshot timed R2: archive SHA-256 `fcd7c273ef47817bb4e98148a1455684a36fc319ed1b7e5ec26c7c6e566f3580`; giữ nguyên cho main. Archive 8 block bằng chứng đã chuyển Kaggle và kiểm SHA `00931fb0d9553486d6bfbb7f27447aa9fd5deb3b462eb6d0ef7aa5498e8a241c`.

### Giới hạn nghiệm vừa khít cần giữ ở bước F

Stress cũ có `STRESS_20261211/v2/inputs/gap_exact.json`: một bộ gồm hai chữ nhật 2999,5 × 1500 mm. `2999,5 + 1 + 2999,5 = 6000`; nghiệm một bộ với khe đúng 1 mm hợp lệ. Mảnh cao bằng tấm nên không có phép xoay nhỏ nào giữ nó trong tấm; nâng khe cứng lên bất kỳ giá trị > 1 mm làm mất cả bộ. Đây là chứng minh từ kích thước input có sẵn, chưa phải một timed run mới.

Vì vậy tăng khe toàn cục không thể tự thay thế lưới an toàn F. Khi ghép kiến trúc, phải phân biệt **chuẩn thật 1 mm của checker** với **biên tăng cường để nhận perturbation**: nếu không có perturbation đạt biên tăng cường, giữ incumbent checker-valid theo hợp đồng của `micro_jitter`, không bỏ nghiệm chỉ vì không xoay được. Phải kiểm lại case vừa khít và báo trường hợp không áp dụng jitter trước khi đổi mặc định. Protocol và các lượt main hiện tại không đổi; standalone profile khe tăng có thể thua trên loại input này.

### Báo theo nhóm

`ANALYSIS_GROUPS.json` khai báo nhóm mô tả trước khi phân tích điểm main: nhãn diện tích có sẵn trong DATA_PLAN, số loại 1–3 / 4–10 / 11+, có hình tròn, và tỉ lệ cạnh polygon đầu vào thẳng trục (cân theo quantity). Ngưỡng phân nhóm chỉ dựa vào input; không đổi gate chính, seeds, budget hay nghiệm. Bảng nhóm giữ cả WA phạt của lượt bị loại. Source phân tích main sẽ có SHA riêng vì bổ sung bảng nhóm; công thức tổng WA, bootstrap và gate giữ nguyên. Hai test nhỏ kiểm diện tích tròn giải tích, cân cạnh theo quantity và không bỏ lượt lỗi; tổng local tests hiện **21/21 pass**. Chưa phải 21 test cloud trên snapshot timed cũ, vốn đã qua 18 test.

## Lệnh kiểm tra chính

```powershell
python -m pytest tests -q --tb=short --junitxml=qualification/green_r2_18.xml
python bench.py pilot
python bench.py main
python ..\prepare_arch_bundle.py green  # chạy tại root packingsolver, trước timed R2
```

Cloud dùng owner-guard `arch_remote.py` với account, slot và RPC session chính xác. Các thao tác đã chạy: inventory/quota/capacity; push archive; giải nén, đối chiếu hash; pytest với coverage; native smoke; fetch worker đúng SHA; diagnostic Node timeout 30 s; background `queue_run.py`; kéo và kiểm manifest. Pipeline/solver/binary/checker gốc không chỉnh sửa.
