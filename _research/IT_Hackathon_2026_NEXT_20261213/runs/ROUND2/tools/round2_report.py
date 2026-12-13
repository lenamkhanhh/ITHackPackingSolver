"""Private Round2 report from final verified rows, never from progress logs."""
import hashlib,json,subprocess
import round2_manage as m


def main():
    state=m.read(m.R/'STATE.json');assert state['current']=='complete_failed_gates'
    assert not state['locked_used'] and not state['default_changed']
    for path,digest in state['guards'].items():assert hashlib.sha256((m.c.PRIVATE/path).read_bytes()).hexdigest()==digest
    lines=['# E2E Vòng 2 — giữ mặc định cũ',
        '', 'Theo CODEX_E2E cập nhật14/12: R1→R2→R3→duyệt lớn; checker giữ nguyên,margin≥1,0001mm,3CPU,hard120s,seed42.',
        'Các tính năng không qua cổng đều tắt. Không chạy solver trên laptop; không đọc code đối thủ.',
        '', '| Việc | Kết quả DEV so với control cùng máy | Quyết định |', '|---|---|---|']
    for step in ['R1','R2','R3']:
        summary=m.read(m.R/(step+'_DEV1_SUMMARY.json'));parts=[]
        for method,result in summary['results'].items():
            comp=result['comparison'];btc=result['sources'].get('BTC',{})
            parts.append(f'{method}: {comp["kit_delta"]:+d} bộ,BTC {btc.get("kit_delta",0):+d}; lỗi '+','.join(k for k,v in result['gates'].items() if not v))
        lines.append(f'|{step}|'+ '<br>'.join(parts)+'|'+('Giữ' if state['accepted'][step]['accepted'] else 'Tắt')+'|')
    lines.extend(['',
        'R1 vẫn thua mặc định5bộ ở1ca; một fallback muộn chỉ còn9,8s. Raw flag chỉ bao phủ bỏ cold trước khối đầu tiên; báo cáo đã kiểm lại budget thật,giữ nguyên rows và quyết định loại.',
        'R2 VAL:1239/1245 bộ,BTC+2,ca thua3bộ; CI WA chứa0 nên tắt1.006,không thử lại1.01 trên VAL. R3 tạo dải hợp lệ12/30ca nhưng0ca được chọn ở đầu ra.'])
    lines.extend(['','Duyệt lớn là **lần dùng thứ2** của cùng100/33/790 ca; không phải tập đánh giá mới. Mặc định cũ dùng cache đúng tập con;minh:3 chạy lại cùng máy.',
        '', '| Tập | Mình | Đối chứng | Chênh lệch | Cổng |','|---|---:|---:|---:|---|'])
    for cohort,label in [('holdout','Holdout100'),('reference','Tham chiếu33'),('btc','BTC790')]:
        result=m.read(m.R/('LARGE_'+cohort.upper()+'_SUMMARY.json'))
        comp=result['comparisons']['same_host_minh' if cohort=='reference' else 'cached_default']
        lines.append(f'|{label}|{comp["candidate_kits"]}|{comp["reference_kits"]}|{comp["kit_delta"]:+d}|'+('Qua' if result['passed'] else 'Không qua')+'|')
        if cohort=='holdout':hold=result
    comp=hold['comparisons']['cached_default']
    lines.extend(['',f'Holdout: CI95% của chênh WA trung bình theo ca={comp["mean_WA_ci95"]}mm²; ca thua nhiều nhất={-comp["worst_kit_delta"]} bộ. Bootstrap10000 theo ca; có9 ca trùng DEV/VAL, số loại các ca này cũng được ghi riêng.',
        '**Duyệt lớn không qua.300 ca locked chưa mở; không có số mới cho đủ1000BTC/40thamchiếu.** Không đổi mặc định,không nộp bài hay đưa tuyên bố vào proposal.',
        '', 'Mặc định vẫn là `FINAL_20261213/solve.py` (SHA256 ac920007767b04b9a5fc86fa9b71553d0950001b030dfd376bb451143ede8a0d).',
        'Nguồn: controller tự viết trên Sparrow MIT6186a79,jagua-rs MPL-2.0; không chép code/patch/bảng tham số minhkoytech hoặc ChiThanh-07.',
        '', 'Chi tiết: [R1](../../_research/IT_Hackathon_2026_NEXT_20261213/R1.md),[R2](../../_research/IT_Hackathon_2026_NEXT_20261213/R2.md),[R3](../../_research/IT_Hackathon_2026_NEXT_20261213/R3.md).',
        'Rows/hash/receipts/run URLs/lịch sử quyết định: `_research/IT_Hackathon_2026_NEXT_20261213/runs/ROUND2/`. Runtime tái lập: `NEXT/e2e_engine/`,cấu hình `e2e26/round2/SELECTED.json`.'])
    assert len(lines)<60
    report=m.c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND2_REPORT.md';report.write_text('\n'.join(lines)+'\n',encoding='utf8')
    readme=m.c.PRIVATE/'README.md';text=readme.read_text(encoding='utf8')
    heading='**Vòng2 (14/12) đã duyệt: giữ mặc định cũ.** [Báo cáo R1–R3 và duyệt lớn](./docs/khanh/CODEX_E2E_ROUND2_REPORT.md). Checker và120s giữ nguyên;300locked chưa mở.\n\n'
    if '**Vòng2 (14/12)' not in text:readme.write_text(text.replace('# ITHackPackingSolver\n\n','# ITHackPackingSolver\n\n'+heading,1),encoding='utf8')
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
