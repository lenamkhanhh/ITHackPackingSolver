"""Summarize the ten complete microbenchmarks without solver selection."""
import json,os,re
from pathlib import Path
import numpy as np
root=Path(os.environ['SPARROW_AB_OUT'])/'micro'
rows=[json.loads(l) for f in root.glob('*/rows.jsonl') for l in f.read_text().splitlines()]
rows=[r for r in rows if r['kind']=='micro']
assert len(rows)==40
def number(s):
    match=re.fullmatch(r'([0-9.eE+-]+)([kKmMgGtT]?)',re.sub(r'\s','',s))
    assert match
    return float(match[1])*{'':1,'k':1e3,'m':1e6,'g':1e9,'t':1e12}[match[2].lower()]
for r in rows:
    assert not r['timeout'] and r['returncode']==0 and len(r['evals_per_second_log'])==1
    r['evals_per_second']=number(r['evals_per_second_log'][0])
table={(r['case'],r['variant']):r for r in rows}
assert len(table)==40
cases=sorted({r['case'] for r in rows})
lines=['# Tốc độ thuần trên 10 khối k = 2','',
'CLI -e 16 -c 3, hard cap 20 s, seed 42, 3 worker, pad_warm và STEP3 tune giống nhau. evals/s lấy từ log cuối pha EXPL. Không bao gồm compression và I/O trong mẫu số evals/s.','',
'| Bản | Evals/s TB | Tỉ lệ tốc độ so G, trung vị ghép cặp | Chiều dài cuối TB (mm) |',
'|---|---:|---:|---:|']
stats={}
for k in ('G','M','P','MM'):
    rr=[table[c,k] for c in cases]
    rates=[r['evals_per_second'] for r in rr]
    ratio=[table[c,k]['evals_per_second']/table[c,'G']['evals_per_second'] for c in cases]
    stats[k]=dict(mean_evals_per_second=float(np.mean(rates)),paired_median_ratio_G=float(np.median(ratio)),mean_end_width=float(np.mean([r['end_width'] for r in rr])))
    s=stats[k]
    lines.append(f"|{k}|{s['mean_evals_per_second']:.0f}|{s['paired_median_ratio_G']:.4f}|{s['mean_end_width']:.3f}|")
lines+=['','40/40 binary chạy xong không lỗi/timeout. P gần G, M chậm hơn trên mẫu này. MM cải thiện so M nhưng chưa bằng P. Số đánh giá/giây có thể thay đổi theo đường tìm kiếm. Đây là mười instance và một seed, chưa phải kết luận số bộ solver trên 200 ca.',
        '', '[Rows](micro_rows.jsonl). Chỉ số vòng separator cấp debug không có trong release nên để null. Tốc độ dùng đúng số đánh giá/giây mà Sparrow tự ghi.']
dest=Path('results/sparrow_build_ab')
(dest/'MICRO.md').write_bytes(('\n'.join(lines)+'\n').encode())
(dest/'micro_stats.json').write_bytes((json.dumps(stats,indent=2)+'\n').encode())
(dest/'micro_rows.jsonl').write_bytes(b''.join((json.dumps(table[k])+'\n').encode() for k in sorted(table)))
print('\n'.join(lines))
