"""Gate 0: bigs-only strip packing by spyrrow (no smalls) vs full marker. Usage: g0_bigs.py case ratio(e.g. L1,M2,S1,XL1) time seeds"""
import os, sys, json, time
os.environ.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
import psutil
psutil.Process().cpu_affinity([8, 9, 10, 11])
try:
    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
except Exception:
    pass
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, ROOT)
from dataclasses import replace
from finals_core.schema import load_instance
from finals_core.nesting import spyrrow_engine as E

case, ratio_s, T, seeds = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4])
ratio = {t[:-1] if t[-1].isdigit() and not t[:-1].endswith('X') else t: 0 for t in []}
ratio = {}
for tok in ratio_s.split(','):
    i = 0
    while not tok[i].isdigit():
        i += 1
    ratio[tok[:i]] = int(tok[i:])
inst = load_instance(os.path.join(ROOT, 'finals_data', case + '.json'))
print(E.engine_info()['module'], ratio, flush=True)
areas = {}
for p in inst.pieces:
    areas.setdefault(p.id, 0)
thr = float(sys.argv[5]) if len(sys.argv) > 5 else 100000.0
keep = sys.argv[6].split(',') if len(sys.argv) > 6 else None
big = tuple(p for p in inst.pieces if (p.id in keep if keep else p.area >= thr))
small = tuple(p for p in inst.pieces if p.area < thr)
print('big types', sorted({p.id for p in big}), 'n small types', len({p.id for p in small}))
inst_big = replace(inst, pieces=big)
for label, ins in (('bigs', inst_big),):
    for s in range(seeds):
        req = E.NestRequest(ratio=dict(ratio), mode='one_way', time_s=T, seed=s, workers=2)
        r = E.nest_marker(ins, req)
        # area of bigs in marker
        print(label, 'seed', s, 'len %.1f' % r.length, 'eff %.4f' % r.efficiency, flush=True)

