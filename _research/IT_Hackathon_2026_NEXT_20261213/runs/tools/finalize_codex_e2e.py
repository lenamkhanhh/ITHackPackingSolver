"""Publish the complete nonlocked audit; failed gates must preserve locked data."""
import hashlib,json,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent;PRIVATE=P/'packingsolver';N=PRIVATE/'_research/IT_Hackathon_2026_NEXT_20261213';R=N/'runs'
read=lambda name:json.loads((R/name).read_text(encoding='utf8'))


def main():
    state=read('E2E_STATE.json')
    assert state['step7_all_cohorts_completed'] and not state['step7_passed']
    assert not state['test_locked_used'] and not state['default_changed'] and not state['proposal_written']
    for path,digest in state['guards'].items():assert hashlib.sha256((PRIVATE/path).read_bytes()).hexdigest()==digest
    pinned=read('STEP7_FIXED_SOLVER.json')
    manifest=json.loads((P/'benchpub/e2e26/SOURCES.json').read_text())
    assert all(manifest[k]==v for k,v in pinned['files'].items())
    h=read('STEP7_HOLDOUT_SUMMARY.json');ref=read('STEP7_REFERENCE_SUMMARY.json');btc=read('STEP7_BTC_SUMMARY.json')
    assert [h['cases'],ref['cases'],btc['cases']]==[100,33,790]
    a=h['comparisons']['cached_default'];m=ref['comparisons']['same_runner_minh33'];b=btc['comparisons']['cached_default']
    fmt=lambda value:f'{value:,.0f}'.replace(',','.')
    ci=lambda pair:'['+'; '.join(f'{x:,.2f}'.replace(',','X').replace('.',',').replace('X','.') for x in pair)+']'
    step7=f'''# Bước 7 — duyệt lớn xong, chưa qua cổng thay mặc định

Checker giữ nguyên;seed42;3CPU/lượt;hard120s;nội bộ≤105s. Không chạy lại mặc định cũ.
Ứng viên:control90+cổng an toàn/fallback;mọi hướng1–5đã bị loại đều tắt.
Giữ nguyên80file engine trong cả đợt;chỉ đổi chia job và data package sau khi anh cho phép6acc.

| Tập | Mốc | Ứng viên | Δbộ | Hợp lệ/margin | Maxwall |
|---|---:|---:|---:|---:|---:|
| Holdout100/cacheFINAL |{a['reference_kits']}|{a['candidate_kits']}|{a['kit_delta']:+d}|{h['accepted']}/{h['margin_ok']}|{h['max_wall']:.2f}s|
| Tham chiếu33/minh:3cùng máy |{m['reference_kits']}|{m['candidate_kits']}|{m['kit_delta']:+d}|{ref['accepted']}/{ref['margin_ok']}|{ref['max_wall']:.2f}s|
| BTC790/cacheFINAL cùng790ca |{b['reference_kits']}|{b['candidate_kits']}|{b['kit_delta']:+d}|{btc['accepted']}/{btc['margin_ok']}|{btc['max_wall']:.2f}s|

Holdout:WTL{'/'.join(map(str,a['WTL']))},thua nhất{a['worst_kit_delta']}bộ.
CI95% ΔWA trung bình/ca{ci(a['mean_WA_ci95'])}mm²,còn chứa0→không đạt.
95ca bỏDEV:Δ{h['comparisons']['exclude_DEV40']['kit_delta']:+d}bộ;CI{ci(h['comparisons']['exclude_DEV40']['mean_WA_ci95'])}.
91ca bỏDEV+VAL:Δ{h['comparisons']['exclude_DEV40_VAL49']['kit_delta']:+d}bộ;CI{ci(h['comparisons']['exclude_DEV40_VAL49']['mean_WA_ci95'])}.
Không gọi toàn bộ100ca là chưa từng dùng;đã công bố5DEV+4VAL trùng trước đọc kết quả.

Minh33:cache700,fresh{m['reference_kits']};cả33đầu ra đối chứng hợp lệ.
Ứng viên thắng/hòa/thua {'/'.join(map(str,m['WTL']))}; không thắng tổng bộ → không đạt.
BTC790: ΔWA tổng {fmt(b['total_WA_delta'])} mm²; nghiệm rỗng={btc.get('empty_output_cases',0)}.
Thắng/hòa/thua BTC={b['WTL'][0]}/{b['WTL'][1]}/{b['WTL'][2]}; ca thua nhất {b['worst_kit_delta']} bộ (`set_000169`:27 so35).
Ca này không giữ được khối sau93,3s;fallback chỉ còn10,4s(5,4s engine),không có lượt searchPS nào.
Đây là chẩn đoán từ artifact,không sửa/rerun theo kết quả audit.
BTC chia132/132/132/132/131/131ca trên6repo hiện có;không tạo tài khoản/repo mới.
So với cache có khác runner;chỉ lượtminh33 là ghép cặp vật lý cùng máy. Không suy thành kết quả testẩn.

Mỗi tập chạy1lần;100và33nằm trong790nên không cộng thành923ca độc lập.
Đầu vào790khớp byte với nguồn benchmark cũ;90BTC trongMVP khớp JSON sau bỏ định dạng.
Đã giữ đủ raw layout trên Actions,inventory/hash và hàng chấm độc lập trong repo private.

**Kết luận:**không quaBước7;giữ nguyênFINAL_20261213/solve.py;không promote research entry.
**Bước8không chạy:**300locked(210BTC+90bổ sung,trong đó7ca tham chiếu)chưa mở.
Không ghép ra số1.000/40mới;không chỉnh theo audit;không đưa kết quả vào proposal.

[Holdout](./runs/STEP7_HOLDOUT_SUMMARY.json) · [33ca](./runs/STEP7_REFERENCE_SUMMARY.json) · [790ca](./runs/STEP7_BTC_SUMMARY.json) · [Rows](./STEP7_ROWS.jsonl).
'''
    assert len(step7.splitlines())<60;(N/'STEP7.md').write_text(step7,encoding='utf8')
    joined=''.join((R/f'STEP7_{name}_ROWS.jsonl').read_text() for name in ['HOLDOUT','REFERENCE','BTC'])
    assert len(joined.splitlines())==956
    (N/'STEP7_ROWS.jsonl').write_text(joined,encoding='utf8')
    docs=PRIVATE/'docs/khanh';docs.mkdir(parents=True,exist_ok=True)
    report=f'''# Báo cáo E2E — giữ mặc định, chưa chứng minh vượt đối chứng

Thực hiện theo CODEX_E2E; giữ checker, khe 1 mm và margin ≥1,0001; seed 42, 3 CPU, hard 120s.
Mặc định vẫn là PackingSolver `FINAL_20261213/solve.py`: hybrid 0/180+MRR, khe dựng 1,02 mm, micro_jitter.
Mốc lịch sử của mặc định: 18.606 bộ/1.000 BTC; không phải số mới của ứng viên.

## Các hướng đã thử

| Hướng | Bằng chứng chính | Quyết định |
|---|---|---|
| Dành 35s nén n+1 |DEV +2 bộ, BTC +0; chỉ 23/40 ca nén ≥30s|Tắt|
| SIMD + 3 cold song song + khối 24–40 |DEV −9 bộ, BTC −10; khối BTC dày hơn 0,33%|Tắt bundle; chưa kết luận SIMD riêng|
| Dò 23 tham số Sparrow |370/400 cặp đo được/37 ca: −0,50% mm/bộ; VAL +18 bộ nhưng có ca −2|Tắt|
| Ghép cặp hình học |DEV +10 bộ, BTC +1; VAL +5 nhưng CI chạm 0, có ca −2|Tắt|
| LNS cửa sổ/bản lai |BTC +0,353 mm/s, CI [0,184;0,543]; pipeline BTC −3 bộ|Tắt|

Không chép code/patch/hằng số đối thủ; dùng Sparrow MIT6186a79, jagua-rs2.0 MPL2.0 và code tự viết.
Ghép cặp dùng proxy bao lồi bảo thủ; LNS chỉ sửa được cửa sổ có biên cắt trống.
Entry nghiên cứu qua 14 test hợp đồng và 5 fixture tích hợp (39 mảnh, tròn, nhánh thiếu AVX2 và lỗi native).

## Duyệt lớn của bản được giữ lại

| Tập | Mốc | Research | Δbộ | Kết quả |
|---|---:|---:|---:|---|
| Holdout100 |{a['reference_kits']}|{a['candidate_kits']}|{a['kit_delta']:+d}|CI WA còn chứa0|
| Tham chiếu33,minh:3cùng máy |{m['reference_kits']}|{m['candidate_kits']}|{m['kit_delta']:+d}|Chưa vượt đối chứng|
| BTC790,cache đúng790ca |{b['reference_kits']}|{b['candidate_kits']}|{b['kit_delta']:+d}|{'Qua cổng riêng tập790' if btc['passed'] else 'Không qua cổng riêng tập790'}|

Ứng viên hợp lệ/margin: {h['accepted']}/{h['margin_ok']}, {ref['accepted']}/{ref['margin_ok']}, {btc['accepted']}/{btc['margin_ok']}; max wall 790 = {btc['max_wall']:.2f}s.
BTC790 thắng/hòa/thua={b['WTL'][0]}/{b['WTL'][1]}/{b['WTL'][2]}, nhưng có ca giảm {abs(b['worst_kit_delta'])} bộ; không thể gọi là thắng ổn định.
Holdout có 5 DEV + 4 VAL trùng; đã báo cáo riêng 100/95/91 ca. CI WA100 = {ci(a['mean_WA_ci95'])} mm²/ca.
Cache mặc định khác runner; minh33 là so cùng máy. Các tập 100/33/790 chồng nhau, không cộng cỡ mẫu.
790 ca chạy trên 6 acc đã được anh cho phép; không chạy solver trên laptop, không đổi seed/budget/checker.

**Chốt:** giữ mặc định cũ. Không mở 300 locked, không ghép số 1.000/40 mới, không dùng audit để chỉnh tiếp.
Vòng DEV mới nên xử lý việc cold-block thất bại kéo fallback quá muộn; chưa áp dụng vào code đang báo cáo.
Đây là báo cáo nghiên cứu để team review; chưa đưa vào proposal/chưa nộp bài.

[Báo cáo từng bước](../../_research/IT_Hackathon_2026_NEXT_20261213/STEP7.md) · [Tái lập](../../_research/IT_Hackathon_2026_NEXT_20261213/REPRODUCE.md) · [Đề/Drive](https://drive.google.com/drive/u/0/folders/1qbiFZDVQR2JTLp1Ldg--HhynToMFABuj).
'''
    assert len(report.splitlines())<60;(docs/'CODEX_E2E_REPORT.md').write_text(report,encoding='utf8')
    readme=PRIVATE/'README.md';text=readme.read_text(encoding='utf8')
    old='**Nghiên cứu E2E 13/12 đang chạy:**'
    if old in text:start=text.index(old);end=text.index('\n\n',start)
    else:
        start=text.index('**E2E đã duyệt: giữ mặc định cũ.**')
        end=text.index('\n\n**Bộ giải',start)
    top=f'''**E2E đã duyệt: giữ mặc định cũ.** [Báo cáo 1 trang](./docs/khanh/CODEX_E2E_REPORT.md) · [Từng bước](./_research/IT_Hackathon_2026_NEXT_20261213/STEP7.md) · [Code/tái lập](./_research/IT_Hackathon_2026_NEXT_20261213/REPRODUCE.md).

Mặc định hiện có là [FINAL_20261213/solve.py](./_research/IT_Hackathon_2026_FINAL_20261213/solve.py): PackingSolver, góc hybrid, khe dựng 1,02 mm và micro-jitter; mốc lịch sử 18.606 bộ/1.000 BTC. Bản nghiên cứu Sparrow xếp khối → DP ghép bộ → nén thêm n+1 đã được đóng gói và bench, nhưng chưa qua cổng thay mặc định.

Lượt mới: holdout100 {a['reference_kits']}→{a['candidate_kits']} bộ nhưng CI còn chứa0; tham chiếu33 mình{m['candidate_kits']},minh:3{m['reference_kits']} cùng máy; BTC790 {b['reference_kits']}→{b['candidate_kits']} bộ. Checker và120s giữ nguyên, chạy trên6acc Actions được phép.300locked chưa mở;không có số1.000/40mới.Các mục12/12bên dưới là lịch sử.'''
    text=text[:start]+top+text[end:]
    text=text.replace('## Cập nhật 12/12: bản tốt nhất mới là `final_solver.py`','## Lịch sử 12/12: `final_solver.py`')
    readme.write_text(text,encoding='utf8')
    state.update(task_status='completed_nonlocked_audit_failed_quality_gates',step8_status='blocked_by_step7_quality_gates',
        no_more_tuning_on_audit=True,report_written=True,default_changed=False,proposal_written=False)
    (R/'E2E_STATE.json').write_text(json.dumps(state,indent=2),encoding='utf8')
    (N/'CURRENT_STATUS.md').write_text('''# Đã hoàn tất phần được phép của E2E

Xem `STEP7.md` và `docs/khanh/CODEX_E2E_REPORT.md` ở repo private.
Bước7 không qua cổng;Bước8 bị chặn.Không chạy lại các cohort,không mở locked,không đổi mặc định.
Toàn bộ6receipt BTC nằm trong `runs/STEP7_BTC_RUNS.json`;rows và chấm lại đã lưu.
''',encoding='utf8')
    print(json.dumps(dict(task_status=state['task_status'],candidate_BTC790=b['candidate_kits'],
        baseline_BTC790=b['reference_kits'],locked_used=False,default_changed=False,proposal_written=False)))


if __name__=='__main__':main()
