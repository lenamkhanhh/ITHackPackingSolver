# Claude · Chạy benchmark trên 10 repo geo-sweeps

**26/12/2026, giờ Việt Nam.** Cả 10 tài khoản dưới đây đều đạt **20/20 job cùng lúc**. Tổng cộng 200/200 job thành công. Theo thời điểm bắt đầu và kết thúc trong log Python, cả 200 job cùng chạy trong 54,12 giây. Mỗi job giữ 3 CPU logic bằng affinity và chờ 60 giây trên Ubuntu 24.04. Phép thử xác nhận khả năng cấp máy tại thời điểm đo. Tốc độ solver, RAM và khả năng giải mã cần kiểm tra trên job thật.

**Dùng đúng danh sách dưới đây.** Bỏ [SkyHappyyy](https://github.com/SkyHappyyy/geo-sweeps/actions/runs/51311362612) ở đợt này vì lần chạy lại vẫn `queued`, chưa tạo job lúc kiểm tra 17:21. Cả 10 repo có quyền push cho phiên `lenamkhanhh` và đều có tên secret `MVP_ARTIFACT_KEY`. Chưa xác nhận giá trị khóa qua phép thử cấp máy.

| Owner | Đỉnh đồng thời | Log GitHub Actions ngày 26/12 |
|---|---:|---|
| lenamkhanhh | 20/20 | [Lần 2](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/51311200570/attempts/2) |
| KenGieth | 20/20 | [Lần 2](https://github.com/KenGieth/geo-sweeps/actions/runs/51311199841/attempts/2) |
| lenamkhanh070820072-cloud | 20/20 | [Lần 2](https://github.com/lenamkhanh070820072-cloud/geo-sweeps/actions/runs/51311199784/attempts/2) |
| thegayaic-cpu | 20/20 | [Lần 2](https://github.com/thegayaic-cpu/geo-sweeps/actions/runs/51311199835/attempts/2) |
| user07080403-lab | 20/20 | [Lần 2](https://github.com/user07080403-lab/geo-sweeps/actions/runs/51311200606/attempts/2) |
| wibulord2k7 | 20/20 | [Lần 2](https://github.com/wibulord2k7/geo-sweeps/actions/runs/51311200536/attempts/2) |
| khanhdz36667 | 20/20 | [Lần 2](https://github.com/khanhdz36667/geo-sweeps/actions/runs/51311200470/attempts/2) |
| Nhan-cpp | 20/20 | [Lần 2](https://github.com/Nhan-cpp/geo-sweeps/actions/runs/51311200033/attempts/2) |
| huypham1042007-alt | 20/20 | [Lần 2](https://github.com/huypham1042007-alt/geo-sweeps/actions/runs/51311200016/attempts/2) |
| KhangCloudOps | 20/20 | [Lần 2](https://github.com/KhangCloudOps/geo-sweeps/actions/runs/51311355297/attempts/2) |

## 1. Nạp danh sách vào bộ điều phối

Mở PowerShell ở thư mục gốc của repo ITHackPackingSolver. Cần có `tools/gha_orchestrator` và `experiments/bigjump_v3/repos_9acc.py`. Dùng đúng cấu hình thí nghiệm đã duyệt và kiểm tra `base_dir`. Trên máy Khánh, khóa local có sẵn ở đường dẫn dự phòng bên dưới. Trên máy khác, đặt `MVP_ARTIFACT_KEY_FILE` trỏ tới tệp khóa đã được cấp trước khi chạy.

```powershell
if (!(Test-Path -LiteralPath 'tools/gha_orchestrator')) { throw 'Chạy ở thư mục gốc của repo' }
$env:GEO_SWEEPS_OWNERS = 'lenamkhanhh,KenGieth,lenamkhanh070820072-cloud,thegayaic-cpu,user07080403-lab,wibulord2k7,khanhdz36667,Nhan-cpp,huypham1042007-alt,KhangCloudOps'
if (!$env:MVP_ARTIFACT_KEY_FILE) {
    $env:MVP_ARTIFACT_KEY_FILE = 'D:\Code\Code\AIO\Code\ZaloAIC\_publish\packingsolver\.git\ithack-mvp-dataset-20261213-artifact.key'
}
if (!(Test-Path -LiteralPath $env:MVP_ARTIFACT_KEY_FILE)) { throw 'Thiếu file khóa local' }
$ov = Join-Path $env:TEMP 'geo10.local.json'
@'
import json, os, sys
from pathlib import Path
from experiments.bigjump_v3.repos_9acc import build_weighted_repos

repos = build_weighted_repos(respect_measured_cap=False)
names = [r["owner"] for r in repos]
assert names == os.environ["GEO_SWEEPS_OWNERS"].split(",")
assert len(names) == len(set(names)) == 10 and "SkyHappyyy" not in names
assert all(r["max_parallel"] == 20 and r["weight"] == 1 for r in repos)
Path(sys.argv[1]).write_text(json.dumps({"repos": repos}, indent=2), encoding="utf8")
print("10 repos x 20 =", sum(r["max_parallel"] for r in repos))
'@ | python -B - $ov
if ($LASTEXITCODE -ne 0) { throw 'Không tạo được danh sách geo10' }
```

Tệp `geo10.local.json` chỉ thay mục `repos`. Cần truyền `--override` ở mọi bước. Nếu đã có override riêng cho thí nghiệm, ghép mục `repos` vào bản sao của override đó để giữ các thiết lập còn lại.

**Vì sao phải ghi đè?** `pre.py` cũ chỉ có 9 owner. `repos_9acc.py` mặc định thêm cả SkyHappyyy. Hàm `build_repo_entries(max_parallel=20)` vẫn áp số đo ngày 23/12 cho ba tài khoản lần lượt là 11, 11 và 10. Dùng `build_weighted_repos(respect_measured_cap=False)` như trên để áp số đo mới. Mỗi repo vẫn có trần 20 job. Nếu launcher khác đọc trực tiếp `pre.owners` thì phải truyền danh sách trên vào chỗ chia job thật của launcher đó.

## 2. Kiểm trước khi gửi

- Chỉ chạy benchmark Khánh giao. Lấy `$cfg` là đường dẫn JSON của thí nghiệm đã duyệt, `$tag` là mã lượt mới, duy nhất. Không chạy lại các ví dụ cũ. Giữ seed, số CPU, checker, thời hạn và tập đánh giá của nhiệm vụ. Số 3 CPU ở trên chỉ mô tả lượt đo.
- Kiểm tra quyền, trạng thái Actions, khóa và lượt đang chạy trên từng repo. Nếu có đợt khác cùng chia máy, trừ phần đang dùng hoặc đợi. Khi một repo chưa sẵn sàng, chia lại phần chưa gửi theo số máy còn trống. Ghi lại danh sách thực dùng.
- Các repo này là **public**. Chỉ đưa gói đã mã hóa lên nhánh riêng. Kiểm cả workflow và log để tránh lộ code, dữ liệu, khóa hoặc token. Nếu cấu hình không bật mã hóa thì dừng trước khi gửi. Không ghi khóa vào JSON hay commit.
- Soát bản chia thử. Với 200 job cùng tải và đủ máy, kết quả phải là 10 × 20. Nếu ít ca hơn thì để máy dư. Nếu nhiều hơn thì chạy nhiều đợt. Với job có chi phí khác nhau, bộ chia cân bằng theo thời gian dự kiến. Kiểm mỗi `batch_id` xuất hiện đúng một lần.

```powershell
if (!$cfg -or !$tag) { throw 'Cần đặt $cfg và $tag của benchmark đã duyệt' }
$runArgs = @('--config', $cfg, '--override', $ov, '--run-tag', $tag)
python -B -m tools.gha_orchestrator dispatch @runArgs --dry-run
```

## 3. Gửi một lần và thu kết quả

Chỉ sau khi duyệt bản chia thử và kiểm tra mã hóa mới chạy hai lệnh dưới. Khi tiếp tục một lượt đã gửi, dùng lại `$cfg`, `$ov`, `$tag` và thư mục trạng thái của lượt đó, rồi chạy thẳng `watch`.

```powershell
python -B -m tools.gha_orchestrator dispatch @runArgs
if ($LASTEXITCODE -ne 0) { throw 'Kiểm tra các repo đã nhận job trước khi gửi tiếp' }
python -B -m tools.gha_orchestrator watch @runArgs --interval 30
```

Kiểm bước giải mã đầu vào và mã hóa đầu ra trên từng repo. Ghi URL, commit, mã băm input, solver, checker và trạng thái từng job. Đối chiếu danh sách ca, chế độ và seed với kế hoạch. Chỉ chạy bù phần thực sự thiếu sau khi loại trừ job còn chạy, lỗi tải artifact và kết quả trùng. Báo riêng các ca quá giờ hoặc sai checker.

Tham khảo mã tại [loader](../../experiments/bigjump_v3/repos_9acc.py), [bộ điều phối](../../tools/gha_orchestrator/README.md), [bộ chia việc](../../tools/gha_orchestrator/scheduler.py). Dùng đúng **attempt 2** trong bảng trên khi kiểm chứng lần đo ngày 26/12.
