"""Read archived measurements, validate all pairs, and bootstrap over cases."""
import json,os,re,hashlib
from pathlib import Path
import numpy as np
root=Path(os.environ['SPARROW_AB_OUT'])
rows=[json.loads(l) for f in (root/'rows').rglob('rows.jsonl') for l in f.read_text().splitlines()]
solver=[r for r in rows if r['kind']=='solver']
micro=[r for r in rows if r['kind']=='micro']
compat=[r for r in rows if r['kind']=='compat']
assert (len(solver),len(micro),len(compat))==(800,40,4)
table={(r['case'],r['variant']):r for r in solver}
assert len(table)==800
cases=sorted({r['case'] for r in solver})
assert len(cases)==200
reference=[json.loads(l) for l in Path('results/i1_btc/BTC790_FIX_ROWS.jsonl').read_text().splitlines()]
reference=sorted((r for r in reference if r['method']=='parity_i1'),key=lambda r:r['case_index'])
expected=[r['case_id'] for r in reference[300:500]]
assert set(expected)==set(cases) and all(r['split']!='test_locked' for r in reference[300:500])
proof=json.loads(Path('results/sparrow_build_ab/binaries.json').read_text())
labels=['G','M','P','MM']
for c in cases:
    base=table[c,'G']
    for k in labels:
        r=table[c,k]
        assert r['sha256']==proof[k]['sha256']
        assert r['input_sha256']==hashlib.sha256(Path('bench/data/btc/'+c+'.json').read_bytes()).hexdigest()
        assert (r['input_sha256'],r['repo'],r['run'],r['cpus'])==(base['input_sha256'],base['repo'],base['run'],base['cpus'])
        assert len(r['cpus'])==3
valid=lambda r:r['valid'] and r['margin_ok'] and not r['timeout'] and r['returncode']==0
lines=['# Sparrow build A/B','',
'**Khuyến nghị P cho lần đổi binary tiếp theo, chờ duyệt.** P giữ tốc độ thuần gần G, đủ 3642 bộ như G trên mẫu này và chạy thật được trên Ubuntu 20.04. Main chưa thay đổi.',
'',
'M chậm hơn G khoảng 4,8% theo trung vị tỉ lệ tốc độ ghép cặp, nhưng chỉ giảm 1 bộ trên 200 ca, CI chứa 0. MM nhanh hơn M trên mẫu tốc độ, song mức +1 bộ so G cũng có CI chứa 0. Chưa có bằng chứng thắng chất lượng ổn định hoặc bằng chứng musl giải thích toàn bộ mức giảm −16 BTC790 và −13 Thanh100 của lượt đêm qua. Đợt này chỉ kiểm 200 BTC, một seed; không đo lại Thanh100.',
'',
'Main be1ceda, chỉ thay binary Sparrow. BTC790 vị trí 301–500 (case_index 300–499), 200 ca ghép cùng runner, seed 42, 3 CPU, 120 s. Thứ tự G/M/P/MM xoay theo chỉ số ca.','',
'| Bản | Tổng bộ | Δ so G [CI 95%] | W/T/L | Hợp lệ + margin | Wall TB / max |',
'|---|---:|---|---|---:|---|']
for k in labels:
    a=[table[c,k] for c in cases]
    delta=np.array([(table[c,k]['n'] if valid(table[c,k]) else 0)-(table[c,'G']['n'] if valid(table[c,'G']) else 0) for c in cases])
    rng=np.random.default_rng(0)
    samples=rng.choice(delta,(10000,len(cases))).sum(axis=1)
    lo,hi=np.quantile(samples,[.025,.975])
    total=sum(r['n'] if valid(r) else 0 for r in a)
    lines.append(f"|{k}|{total}|{delta.sum():+d} [{lo:+.1f}; {hi:+.1f}]|{sum(delta>0)}/{sum(delta==0)}/{sum(delta<0)}|{sum(valid(r) for r in a)}/200|{np.mean([r['wall'] for r in a]):.3f} / {max(r['wall'] for r in a):.3f}|")
lines+=['','Bootstrap ghép cặp 10.000 lần, seed 0, lấy mẫu theo ca và báo CI cho tổng Δ 200 ca. W/T/L từ phía bản tương ứng so G. Lượt sai/timeout được tính 0 bộ.','',
'| Bản | Evals/s TB trên 10 khối | Tỉ lệ ghép cặp với G (trung vị) | Chiều dài cuối TB | Timeout / lỗi |',
'|---|---:|---:|---:|---|']
def numeric(s):
    s=s.replace(',','').replace(' ','').strip()
    match=re.fullmatch(r'([0-9.eE+-]+)([kKmMgGtT]?)',s)
    assert match,repr(s)
    return float(match[1])*{'':1,'k':1e3,'m':1e6,'g':1e9,'t':1e12}[match[2].lower()]
mt={(r['case'],r['variant']):r for r in micro}
mc=sorted({r['case'] for r in micro})
assert len(mc)==10
for k in labels:
    a=[mt[c,k] for c in mc]
    for r in a:
        raw=r['evals_per_second_log']
        r['evals_per_second']=numeric(raw[0]) if len(raw)==1 else None
    rates=[r['evals_per_second'] for r in a]
    ratio=[mt[c,k]['evals_per_second']/mt[c,'G']['evals_per_second'] for c in mc if mt[c,k].get('evals_per_second') and mt[c,'G'].get('evals_per_second')]
    lines.append(f"|{k}|{np.mean([x for x in rates if x is not None]):.1f}|{np.median(ratio):.3f}|{np.mean([r['end_width'] for r in a if r['end_width'] is not None]):.3f}|{sum(r['timeout'] for r in a)} / {sum(r['returncode']!=0 for r in a)}|")
lines+=['','Micro dùng đúng cùng input k=2, pad_warm, STEP3 tune, seed 42, 3 worker, -e 16 -c 3, cap 20 s. evals/s do Sparrow ghi ở cuối EXPL. Đây là tốc độ trong pha exploration, không chia bằng wall cả compression/I/O. Chỉ 10 instance, không coi là tốc độ phổ quát.','',
'| Ubuntu 20.04 | Ca | n | Hợp lệ + margin | --help rc / solver rc | Nhánh | Wall |',
'|---|---|---:|---|---|---|---:|']
for r in compat:
    lines.append(f"|{r['variant']}|{r['case']}|{r['n']}|{r['valid'] and r['margin_ok']}|{r['probe_returncode']} / {r['returncode']}|{r['source']}|{r['wall']:.3f}|")
lines+=['','[Rows](rows.jsonl) và [run IDs](runs.json). [Mã điều phối](../../experiments/sparrow_build_ab/README.md). Binary chỉ ở artifact mã hóa; không đổi main.']
lines+=['',
'800/800 lượt solver hợp lệ và margin ≥1,0001; không crash hoặc timeout. 40/40 micro và 4/4 kiểm Ubuntu 20.04 hoàn tất không lỗi. Wall trong bảng solver tính cả khởi động tiến trình và I/O, bỏ thời gian build và chấm.',
'',
'[Build và artifact mã hóa P/MM](https://github.com/lenamkhanhh/geo-sweeps/actions/runs/49695037542), giữ 30 ngày. [Fingerprint G/M/P/MM](binaries.json), [toolchain](build_provenance.json), [ABI P](P.abi.txt), [ABI MM](MM.abi.txt), [lock diff P](P.lock_diff.json), [lock diff MM](MM.lock_diff.json). P dùng Zig 0.13.0, cargo-zigbuild 0.25.0, Rust 1.100.1, symbol glibc cao nhất 2.17. MM liên kết tĩnh, thêm mimalloc 0.1.48 và libmimalloc-sys 0.1.49, không đổi dependency cũ.',
'',
'Lỗi mạng khi đọc API đã được khôi phục bằng cách thu artifact cũ. Không chạy lại solver để chọn kết quả. Chỉ thêm hai thư mục được giao, không đọc test_locked, không đổi main. Có khác biệt toolchain/đích liên kết giữa binary lịch sử và bản build mới, nên kết luận về allocator riêng cần thận trọng.']
out=Path('results/sparrow_build_ab')
(out/'rows.jsonl').write_bytes(b''.join((json.dumps(r)+'\n').encode() for r in sorted(rows,key=lambda r:(r['kind'],r['case'],r['variant']))))
(out/'SUMMARY.md').write_bytes(('\n'.join(lines)+'\n').encode())
print('\n'.join(lines[:21]))
