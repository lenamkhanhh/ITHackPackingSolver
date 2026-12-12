"""Per-input features for all train inputs -> analysis/features.csv, plus a bound-tightness report."""
import csv
import glob
import math
import sys
from pathlib import Path

import numpy as np

from bounds import kit_bounds, load_input, type_info

HERE = Path(__file__).parent
TRAIN = Path('D:/Code/Code/AIO/Code/ZaloAIC/_research/IT_Hackathon_2026_20261205/sources/ITHackathon/train')


def mrr_dims(g):
    r = g.minimum_rotated_rectangle
    xs, ys = r.exterior.coords.xy
    e1 = math.hypot(xs[1] - xs[0], ys[1] - ys[0])
    e2 = math.hypot(xs[2] - xs[1], ys[2] - ys[1])
    return max(e1, e2), min(e1, e2), r.area


def input_features(data):
    types = type_info(data)
    W, L = data['W'], data['L']
    b = kit_bounds(data, types)
    ka = b['kit_area']
    rows = []
    for t, p in zip(types, data['pieces']):
        g = t['g']
        long_, short, ra = mrr_dims(g)
        rows.append(dict(
            q=t['q'], area=t['area'], tot=t['area'] * t['q'],
            conv=t['area'] / g.convex_hull.area,
            elong=long_ / max(short, 1e-9), rect=t['area'] / ra,
            short=short, nv=len(p['vertices']) if 'vertices' in p else 0))
    tot = np.array([r['tot'] for r in rows])
    share = np.sort(tot / ka)[::-1]
    conv = np.array([r['conv'] for r in rows])
    elong = np.array([r['elong'] for r in rows])
    f = dict(
        types=len(rows), pieces_per_kit=sum(r['q'] for r in rows), kit_area=ka,
        kit_area_frac=ka / (L * W),
        bound_plain=b['plain'], bound_buf=b['buf'], bound_pertype=b['per_type'], bound_tight=b['tight'],
        conv_wmean=float(np.sum(conv * tot) / tot.sum()), conv_min=float(conv.min()),
        elong_max=float(elong.max()), elong_mean=float(elong.mean()),
        rect_wmean=float(np.sum([r['rect'] * r['tot'] for r in rows]) / tot.sum()),
        rect_min=min(r['rect'] for r in rows),
        largest_share=float(share[0]), top3_share=float(share[:3].sum()),
        max_mindim_over_W=max(r['short'] for r in rows) / W,
        nv_mean=float(np.mean([r['nv'] for r in rows])), nv_max=max(r['nv'] for r in rows),
        strip_types=sum(1 for r in rows if r['elong'] >= 8 and r['rect'] >= 0.8),
    )
    return f


def main():
    out = HERE / 'analysis' / 'features.csv'
    files = sorted(glob.glob(str(TRAIN / 'set_*.json')))
    allf = []
    for fp in files:
        f = input_features(load_input(fp))
        allf.append(dict(case_id=Path(fp).stem, **f))
    with open(out, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(allf[0]))
        w.writeheader()
        w.writerows(allf)
    plain = np.array([r['bound_plain'] for r in allf])
    for key, name in (('bound_buf', '(a) buffer'), ('bound_pertype', '(b) per-type'), ('bound_tight', 'min(a,b)')):
        v = np.array([r[key] for r in allf])
        d = plain - v
        print(f'{name}: reduces plain in {int((d > 0).sum())}/{len(d)} inputs; '
              f'mean reduction {d.mean():.3f} kits, mean over reduced {d[d > 0].mean() if (d > 0).any() else 0:.2f}, '
              f'max {d.max()}, rel mean {np.mean(d / plain) * 100:.2f}%')
        print('   reduction histogram', {int(k): int(c) for k, c in zip(*np.unique(d, return_counts=True))})
    print('bound_plain stats: min %d median %d max %d' % (plain.min(), np.median(plain), plain.max()))
    print('wrote', out, len(allf))


if __name__ == '__main__':
    main()
