"""Summarize complete pairs, excluding failed executions from timing comparisons."""
import json
from pathlib import Path
import os
import numpy as np

source=Path(os.environ['MINHV16_OUT'])/'rows'
rows=[json.loads(l) for f in source.rglob('rows.jsonl') for l in f.read_text().splitlines()]
table={(r['case'],r['repeat'],r['method']):r for r in rows}
assert len(table)==len(rows)==198
cases=sorted({r['case'] for r in rows})
assert len(cases)==33
plan=json.loads(Path('bench/plans/E2E/ROUND2/LARGE_REFERENCE_PLAN.json').read_text())
hashes={c['id']:c['input_sha256'] for c in plan['cases']}
assert set(cases)==set(hashes)
for c in cases:
    for i in range(3):
        a,b=table[c,i,'own'],table[c,i,'minh']
        assert (a['run_id'],a['repository'],a['cpus'],a['input_sha256'])==(b['run_id'],b['repository'],b['cpus'],b['input_sha256'])
        assert a['input_sha256']==hashes[c] and len(a['cpus'])==3
        assert a['seed']==42+i and b['seed'] is None
        assert a['own_commit']=='fd8f502f14f351abdef90050aa1d72fdbb13936b'
        assert b['minh_commit']=='11bf166ac719012026cbd162fc4e8cfce48d9886'
good=lambda r:r['valid'] and r['returncode']==0 and not r['timeout']
lines=['# Minh v16 so cặp với fd8f502','',
       '33 ca tham chiếu × 3 lặp, 3 CPU, giới hạn cứng 120 s. Mình seed 42/43/44, minh giữ seed mặc định. Đảo thứ tự theo case_idx % 2. Thắng/hòa/thua theo số bộ là từ phía mình.','',
       '| Lặp | Mình | Minh v16 | Thắng / hòa / thua |',
       '|---|---:|---:|---|']
for rep in range(3):
    pairs=[(table[c,rep,'own'],table[c,rep,'minh']) for c in cases]
    a=sum(x['n'] if good(x) else 0 for x,y in pairs)
    b=sum(y['n'] if good(y) else 0 for x,y in pairs)
    wins=[sum((x['n']>y['n']) if sign==1 else (x['n']==y['n']) if sign==0 else (x['n']<y['n']) for x,y in pairs) for sign in (1,0,-1)]
    lines.append(f'|{rep+1}|{a}|{b}|{wins[0]} / {wins[1]} / {wins[2]}|')
means={m:sum(r['n'] if good(r) else 0 for r in rows if r['method']==m)/3 for m in ('own','minh')}
d=[sum(table[c,i,'own']['n']-table[c,i,'minh']['n'] for i in range(3)) for c in cases]
lines+=['',f"Trung bình tổng bộ mỗi lặp {means['own']:.2f} / {means['minh']:.2f}. Theo TB ba lặp từng ca, mình thắng/hòa/thua {sum(x>0 for x in d)}/{sum(x==0 for x in d)}/{sum(x<0 for x in d)}.",
        'Mốc cũ được giao trong spec là minh eceb083 = 700 và mình khoảng 688. Đây là mốc lịch sử khác thời điểm, không phải đo lại cùng runner.','',
        '| Bản | Wall p50 / p99 / max (s) | Hợp lệ | Crash | Quá giờ |','|---|---|---:|---:|---:|']
for m in ('own','minh'):
    rr=[r for r in rows if r['method']==m]
    vals=np.quantile([r['wall'] for r in rr],[.5,.99,1])
    lines.append(f"|{m}|{' / '.join(f'{x:.3f}' for x in vals)}|{sum(r['valid'] for r in rr)}/99|{sum(r['returncode']!=0 and not r['timeout'] for r in rr)}|{sum(r['timeout'] for r in rr)}|")
tied=[(table[c,i,'own'],table[c,i,'minh']) for c in cases for i in range(3)
      if table[c,i,'own']['n']==table[c,i,'minh']['n'] and good(table[c,i,'own']) and good(table[c,i,'minh'])]
diff=[x['wall']-y['wall'] for x,y in tied]
mean_tied=[c for c in cases if sum(table[c,i,'own']['n']-table[c,i,'minh']['n'] for i in range(3))==0]
mean_diff=[sum(table[c,i,'own']['wall']-table[c,i,'minh']['wall'] for i in range(3))/3 for c in mean_tied]
lines+=['',f"Trong {len(tied)} cặp hòa số bộ và chạy thành công, mình nhanh hơn {sum(d<0 for d in diff)}, minh nhanh hơn {sum(d>0 for d in diff)}. TB wall mình − minh {np.mean(diff):+.3f} s. Số dương nghĩa minh nhanh hơn.",
        f"Theo trung bình ba lặp, {len(mean_tied)} ca hòa số bộ. Mình nhanh hơn {sum(x<0 for x in mean_diff)}, minh nhanh hơn {sum(x>0 for x in mean_diff)}. TB chênh wall mình − minh {np.mean(mean_diff):+.3f} s. Quantile p99 nội suy tuyến tính trên 99 lượt mỗi bản, chưa thể coi là bảo đảm thời gian đuôi.",
        '', 'Clone minh tại runtime, xác nhận hash đầy đủ trong rows, build nguyên script README, không sửa code. Checker gốc tại fd8f502. Thời gian tính khởi động tiến trình, bỏ thời gian build và chấm. [Rows](rows.jsonl), [runs](runs.json). Chỉ lưu số liệu, output và code đối thủ nằm trong runner tạm.',
        '', '| Ca | Mình TB bộ | Minh TB bộ | Mình TB wall | Minh TB wall |','|---|---:|---:|---:|---:|']
for c in cases:
    stats=[np.mean([table[c,i,m][field] for i in range(3)]) for m,field in [('own','n'),('minh','n'),('own','wall'),('minh','wall')]]
    lines.append('|'+c+'|'+'|'.join(f'{v:.3f}' for v in stats)+'|')
out=Path('results/minh_v16')
out.mkdir(exist_ok=True)
(out/'rows.jsonl').write_bytes(b''.join((json.dumps(table[k])+'\n').encode() for k in sorted(table)))
(out/'SUMMARY.md').write_bytes(('\n'.join(lines)+'\n').encode())
print('\n'.join(lines[:22]))
