"""Private Round2 report from final verified rows, never from progress logs."""
import hashlib,json,subprocess
import round2_manage as m


def main():
    state=m.read(m.R/'STATE.json');assert state['current']=='complete_failed_gates'
    assert not state['locked_used'] and not state['default_changed']
    for path,digest in state['guards'].items():assert hashlib.sha256((m.c.PRIVATE/path).read_bytes()).hexdigest()==digest
    lines=['# E2E Vòng 2 — giữ mặc định cũ',
        '', 'Theo CODEX_E2E cập nhật 14/12: R1 → R2 → R3 → duyệt lớn. Giữ checker, margin ≥ 1,0001 mm, 3 CPU, hard 120s, seed 42.',
        'Chạy trên Actions, không chạy solver trên laptop. Các hướng chưa qua cổng đều tắt; baseline đối thủ chỉ chạy dạng hộp đen.',
        '', '| Việc | Kết quả DEV so với control cùng máy | Quyết định |', '|---|---|---|']
    for step in ['R1','R2','R3']:
        summary=m.read(m.R/(step+'_DEV1_SUMMARY.json'));parts=[]
        for method,result in summary['results'].items():
            comp=result['comparison'];btc=result['sources'].get('BTC',{})
            labels=dict(fallback35='fallback dưới 35s',default_loss_le1='thua mặc định quá 1 bộ',BTC_improves='BTC chưa tăng',total_nondecreasing='tổng bộ giảm')
            failed=[labels.get(k,k) for k,v in result['gates'].items() if not v]
            parts.append(f'{method}: {comp["kit_delta"]:+d} bộ, BTC {btc.get("kit_delta",0):+d}; '+('; '.join(failed) if failed else 'qua DEV'))
        lines.append(f'|{step}|'+ '<br>'.join(parts)+'|'+('Giữ' if state['accepted'][step]['accepted'] else 'Tắt')+'|')
    lines.extend(['',
        'R1 thua mặc định 5 bộ ở một ca; một fallback muộn chỉ còn 9,8s. Cờ log cũ chỉ bao phủ bỏ cold trước khối đầu tiên; đã kiểm lại budget thật, giữ nguyên rows và quyết định loại.',
        'R2 VAL: **1239/1245 bộ**, BTC +2, ca thua nhiều nhất 3 bộ; CI WA chứa 0 nên tắt 1.006, không thử lại 1.01 trên VAL. Hai cấu hình R3 tạo dải hợp lệ ở 12/40 và 30/40 ca, nhưng không được chọn ở đầu ra ca nào.'])
    lines.extend(['','Duyệt lớn là **lần dùng thứ hai** của cùng 100/33/790 ca. Mặc định cũ dùng cache đúng tập con trên máy khác; minh:3 chạy lại cùng máy.',
        'Bản duyệt lớn vẫn là control90 có fallback, cả R1–R3 tắt. Biến động tổng so với vòng 1 không được tính là cải tiến thuật toán.',
        '', '| Tập | Mình | Đối chứng | Chênh lệch | Cổng |','|---|---:|---:|---:|---|'])
    for cohort,label in [('holdout','Holdout 100'),('reference','Tham chiếu 33'),('btc','BTC 790')]:
        result=m.read(m.R/('LARGE_'+cohort.upper()+'_SUMMARY.json'))
        comp=result['comparisons']['same_host_minh' if cohort=='reference' else 'cached_default']
        lines.append(f'|{label}|{comp["candidate_kits"]}|{comp["reference_kits"]}|{comp["kit_delta"]:+d}|'+('Qua' if result['passed'] else 'Không qua')+'|')
        if cohort=='holdout':hold=result
    comp=hold['comparisons']['cached_default']
    lines.extend(['',f'Holdout: CI 95% của chênh WA trung bình là **[{comp["mean_WA_ci95"][0]:.0f}; {comp["mean_WA_ci95"][1]:.0f}] mm²**; ca thua nhiều nhất 1 bộ. Bootstrap 10.000 lần theo ca. Có 9 ca trùng DEV/VAL; phân tích loại 9 ca chỉ là số bổ sung, không thay cổng đủ 100 ca.',
        '**Duyệt lớn không qua. 300 ca locked chưa mở; không có số mới cho đủ 1.000 BTC/40 tham chiếu.** Không đổi mặc định, không nộp bài hoặc đưa tuyên bố vào proposal.',
        'Kiểm tra: 18 test đơn vị qua; 1.461/1.461 đầu ra của mình hợp lệ và đạt margin trên tất cả lượt thử. Cả 39 workflow đã kết thúc. Một lỗi máy trước bước mở input được phục hồi riêng, giữ nguyên các kết quả đã xong.',
        '', 'Mặc định vẫn là `FINAL_20261213/solve.py` (SHA256 ac920007767b04b9a5fc86fa9b71553d0950001b030dfd376bb451143ede8a0d).',
        'Nguồn: controller tự viết trên Sparrow MIT 6186a79, jagua-rs MPL-2.0; không chép code/patch/bảng tham số minhkoytech hoặc ChiThanh-07.',
        '', 'Chi tiết: [R1](../../_research/IT_Hackathon_2026_NEXT_20261213/R1.md),[R2](../../_research/IT_Hackathon_2026_NEXT_20261213/R2.md),[R3](../../_research/IT_Hackathon_2026_NEXT_20261213/R3.md).',
        'Rows/hash/receipts/run URLs/lịch sử quyết định: `_research/IT_Hackathon_2026_NEXT_20261213/runs/ROUND2/`. Runtime tái lập: `NEXT/e2e_engine/`,cấu hình `e2e26/round2/SELECTED.json`.'])
    assert len(lines)<60
    report=m.c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND2_REPORT.md';report.write_text('\n'.join(lines)+'\n',encoding='utf8')
    readme=m.c.PRIVATE/'README.md';text=readme.read_text(encoding='utf8')
    text=text.replace('**E2E đã duyệt: giữ mặc định cũ.** [Báo cáo 1 trang]','**Vòng1 (13/12): giữ mặc định cũ.** [Báo cáo Vòng1]',1)
    text=text.replace('Lượt mới: holdout100 1850→1860','Vòng1: holdout100 1850→1860',1)
    heading='**Vòng2 (14/12) đã duyệt: giữ mặc định cũ.** [Báo cáo R1–R3 và duyệt lớn](./docs/khanh/CODEX_E2E_ROUND2_REPORT.md). Checker và120s giữ nguyên;300locked chưa mở.\n\n'
    if '**Vòng2 (14/12)' not in text:text=text.replace('# ITHackPackingSolver\n\n','# ITHackPackingSolver\n\n'+heading,1)
    readme.write_text(text,encoding='utf8')
    cohort_lines=['# Round2 duyệt lớn','',
        'Second use of100/33/790; no retuning. Original checker/120s/3CPU/seed42. All R1–R3 features are OFF; this revalidates the unchanged control90 pipeline.',
        'Olddefault comparisons use historical cache on different hosts as required; minh:3 is paired on the same host.',
        'Rows label each cohort;100/33 overlapBTC790,so956 rows are not956 independent cases.','',
        '| Cohort | Candidate/reference kits | Maxwall | Failed gates |','|---|---|---:|---|']
    combined=[]
    for cohort in ['holdout','reference','btc']:
        summary=m.read(m.R/('LARGE_'+cohort.upper()+'_SUMMARY.json'))
        comp=summary['comparisons']['same_host_minh' if cohort=='reference' else 'cached_default']
        cohort_lines.append(f'|{cohort}|{comp["candidate_kits"]}/{comp["reference_kits"]}|{summary["maxwall"]:.2f}s|'+','.join(k for k,v in summary['gates'].items() if not v)+'|')
        for row in map(json.loads,(m.R/('LARGE_'+cohort.upper()+'_ROWS.jsonl')).read_text().splitlines()):
            combined.append(dict(row,cohort=cohort,epoch='LARGE_'+cohort.upper()))
    cohort_lines.extend(['',f'Holdout WA meanCI95={hold["comparisons"]["cached_default"]["mean_WA_ci95"]}; overlap with DEV/VAL9cases, exclusion sensitivity included in summary.',
        'Failed acceptance gates: production default retained; no locked run. Original per-cohort rows and independent receipts are in runs/ROUND2/.',
        'All final outputs and process logs remain as encrypted Actions artifacts for30days; source,rows,hashes and receipts are committed privately.'])
    assert len(cohort_lines)<60
    (m.N/'ROUND2_LARGE.md').write_text('\n'.join(cohort_lines)+'\n',encoding='utf8')
    (m.N/'ROUND2_LARGE_ROWS.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in combined),encoding='utf8')
    changed=subprocess.check_output(['git','diff','--name-status','ceffd4c','--','_research/IT_Hackathon_2026_NEXT_20261213','docs/khanh/CODEX_E2E_ROUND2_REPORT.md','README.md'],cwd=m.c.PRIVATE,text=True)
    m.write(m.R/'TOUCHED_FILES.json',dict(base='ceffd4c24d6196a5c7f5050ddd416971061f333f',tracked_diff=changed.splitlines(),
        untracked_owned=['docs/khanh/CODEX_E2E_ROUND2_REPORT.md','NEXT/ROUND2_LARGE*'],
        other_existing_dirty_files_not_staged=True))
    print(str(report))


if __name__=='__main__':main()
