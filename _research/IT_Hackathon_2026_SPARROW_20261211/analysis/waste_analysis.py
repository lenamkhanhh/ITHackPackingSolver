import json, sys, math, glob, os, re
import numpy as np
import shapely
from shapely.geometry import Polygon, Point
from scipy import ndimage as ndi
ROOT = 'D:/Code/Code/AIO/Code/ZaloAIC/_publish/packingsolver/_research'
WARM = ROOT + '/IT_Hackathon_2026_PS_WARM_20261210'
ST = ROOT + '/IT_Hackathon_2026_SPARROW_20261211'
sys.path.insert(0, ST)
import bounds
H = 5.0
L, W = 6000, 1500
NX, NY = int(L / H), int(W / H)
xs = (np.arange(NX) + .5) * H
ys = (np.arange(NY) + .5) * H

def geom(pl, pieces):
    if 'vertices' in pl:
        g = Polygon(pl['vertices'])
        return g if g.is_valid else g.buffer(0)
    r = pieces[pl['piece_id']].get('radius')
    return Point(*pl['center']).buffer(r, quad_segs=32)

def raster(geoms):
    occ = np.zeros((NY, NX), bool)
    for g in geoms:
        x0, y0, x1, y1 = g.bounds
        i0, i1 = max(0, int(x0 // H)), min(NX, int(x1 // H) + 1)
        j0, j1 = max(0, int(y0 // H)), min(NY, int(y1 // H) + 1)
        gx, gy = np.meshgrid(xs[i0:i1], ys[j0:j1])
        occ[j0:j1, i0:i1] |= shapely.contains_xy(g, gx, gy)
    return occ

def max_rect(free):
    best = (0, 0, 0, 0)
    h = np.zeros(free.shape[1], int)
    for j in range(free.shape[0]):
        h = np.where(free[j], h + 1, 0)
        st = []
        for i in range(len(h) + 1):
            cur = h[i] if i < len(h) else 0
            s = i
            while st and st[-1][1] >= cur:
                s, hh = st.pop()
                a = hh * (i - s)
                if a > best[0]:
                    best = (a, hh, i - s, (j, s))
                s = s
            st.append((s, cur))
    a, hh, ww, (j, s) = best
    return a * H * H, ww * H, hh * H, (s * H, (j - hh + 1) * H)

def inradius(g):
    return shapely.maximum_inscribed_circle(g, tolerance=0.5).length

feat = {}
import csv
for r in csv.DictReader(open(ST + '/analysis/features.csv')):
    feat[r['case_id']] = r
rows = []
detail = {}
inputs = {}
files = sorted(glob.glob(WARM + '/artifacts/*/shard_*/*/seed_*/current/output.json'))
for f in files:
    parts = f.replace('\\', '/').split('/')
    case, seed = parts[-4], parts[-3].split('_')[1]
    if case not in inputs:
        d = json.load(open(f'{WARM}/inputs/{case}.json'))
        pcs = {p['id']: p for p in d['pieces']}
        gs = {k: (Point(0, 0).buffer(p['radius'], quad_segs=32) if 'radius' in p else Polygon(p['vertices']).buffer(0)) for k, p in pcs.items()}
        kb = bounds.kit_bounds(d)
        kit_area = sum(gs[k].area * pcs[k]['quantity'] for k in pcs)
        ir = {k: inradius(g) for k, g in gs.items()}
        inputs[case] = dict(d=d, pcs=pcs, gs=gs, tight=kb['tight'], kit_area=kit_area, ir=ir)
    I = inputs[case]
    out = json.load(open(f))['placements']
    cnt = {}
    for p in out:
        cnt.setdefault(p['set_id'], {}).setdefault(p['piece_id'], 0)
        cnt[p['set_id']][p['piece_id']] += 1
    full = {s for s, c in cnt.items() if all(c.get(k, 0) == I['pcs'][k]['quantity'] for k in I['pcs'])}
    n = len(full)
    gl = [geom(p, I['pcs']) for p in out]
    occ = raster(gl)
    free = ~occ
    cell = H * H
    tot_free = free.sum() * cell
    xmax = max(g.bounds[2] for g in gl); xmin = min(g.bounds[0] for g in gl)
    X = np.broadcast_to(xs[None, :], free.shape); Y = np.broadcast_to(ys[:, None], free.shape)
    left = X < 300; right = X > L - 300
    band = ((Y < 100) | (Y > W - 100)) & ~left & ~right
    inter = ~left & ~right & ~band
    reg = {k: free[m].sum() * cell for k, m in dict(left=left, right=right, band=band, interior=inter).items()}
    amin = min(g.area for g in I['gs'].values())
    rmin = min(I['ir'].values())
    lab, nc = ndi.label(free)
    areas = ndi.sum(free, lab, range(1, nc + 1)) * cell if nc else np.array([])
    usable_area = float(areas[areas > amin].sum()) if nc else 0.
    edt = ndi.distance_transform_edt(free) * H
    # strict usable: cells within an inscribed disc of radius>=rmin (opening)
    core = edt >= rmin
    strict = ndi.binary_dilation(core, structure=ndi.generate_binary_structure(2, 1), iterations=int(math.ceil(rmin / H))) & free if core.any() else core
    strict_area = strict.sum() * cell
    mr = max_rect(free)
    # tail: free area right of xmax; empty in last 300 inside
    tail_empty = free[:, xs > xmax].sum() * cell
    # pieces of one extra kit passing disc test greedily on holes
    e2 = edt.copy(); fit = 0; need = []
    for k, p in I['pcs'].items(): need += [I['ir'][k]] * p['quantity']
    tot = len(need); fit_types = set()
    for r in sorted(need, reverse=True):
        j, i = np.unravel_index(np.argmax(e2), e2.shape)
        if e2[j, i] >= r + 0.5:
            fit += 1
            yy, xx = np.ogrid[:NY, :NX]
            blk = ((xs[None, :][:, :] [0][xx] - xs[i]) ** 2 + (ys[yy] - ys[j]) ** 2) if False else None
            m = (((xx - i) * H) ** 2 + ((yy - j) * H) ** 2) <= (2 * r + 1) ** 2
            e2 = np.where(m, 0, e2)
    typefit = {k: bool(edt.max() >= v) for k, v in I['ir'].items()}
    row = dict(case=case, seed=seed, n=n, tight=I['tight'], gap=I['tight'] - n, kit_area=I['kit_area'],
               util=n * I['kit_area'] / (L * W), xmax=xmax, xmin=xmin, free=tot_free,
               free_over_kit=(tot_free) / I['kit_area'], usable=usable_area, strict=strict_area,
               left=reg['left'], right=reg['right'], band=reg['band'], interior=reg['interior'],
               maxrect=mr[0], maxrect_w=mr[1], maxrect_h=mr[2], tail_empty=tail_empty,
               n_comp=nc, n_big=int((areas > amin).sum()) if nc else 0, amin=amin, rmin=rmin,
               extra_fit=fit, extra_tot=tot, nfull_extra=len([s for s in cnt if s not in full]),
               maxedt=edt.max(), types=int(feat[case]['types']), ppk=int(feat[case]['pieces_per_kit']))
    rows.append(row)
    detail[(case, seed)] = (free, strict, mr, gl, full, out)
    print(case, seed, n, I['tight'], round(row['util'], 3), round(xmax), round(tot_free / I['kit_area'], 2), flush=True)

import pickle
pickle.dump(rows, open(ST + '/analysis/waste_fig/rows.pkl', 'wb'))
pickle.dump({k: (v[0], v[1], v[2]) for k, v in detail.items()}, open(ST + '/analysis/waste_fig/masks.pkl', 'wb'))
# rendering
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP, Rectangle
rs = sorted(rows, key=lambda r: r['util'])
pick = [rs[-1], rs[-len(rs) // 2 // 2 * 0 - 1 - 20] if False else rs[-2], rs[0], rs[1]]
pick = [rs[-1], rs[-3], rs[0], rs[2]]
fig, axs = plt.subplots(4, 1, figsize=(16, 14))
for ax, r in zip(axs, pick):
    free, strict, mr, gl, full, out = detail[(r['case'], r['seed'])]
    ax.imshow(np.where(free, 1, np.nan), extent=[0, L, W, 0], cmap='Reds', vmin=0, vmax=1.6, alpha=.55, aspect='equal')
    ax.imshow(np.where(strict, 1, np.nan), extent=[0, L, W, 0], cmap='autumn_r', vmin=0, vmax=1.2, alpha=.8, aspect='equal')
    for g, p in zip(gl, out):
        xy = np.array(g.exterior.coords)
        ax.add_patch(MP(xy, closed=True, fc='#9fb7d4' if p['set_id'] in full else '#d4c39f', ec='#1f3a5f', lw=.3))
    ax.add_patch(Rectangle(mr[3], mr[1], mr[2], fill=False, ec='green', lw=1.5))
    ax.set_xlim(0, L); ax.set_ylim(0, W)
    ax.set_title(f"{r['case']} seed {r['seed']}: n={r['n']}/tight {r['tight']}, util {r['util']:.3f}, empty/kit {r['free_over_kit']:.2f}, xmax {r['xmax']:.0f}; red=empty, orange=usable hole, green=largest empty rect", fontsize=9)
plt.tight_layout(); plt.savefig(ST + '/analysis/waste_fig/layouts.png', dpi=80)
# summary hist
fig, axs = plt.subplots(1, 3, figsize=(15, 4))
axs[0].hist([r['free_over_kit'] for r in rows], 30); axs[0].set_title('empty area / kit area')
axs[1].hist([r['util'] for r in rows], 30); axs[1].set_title('utilisation')
axs[2].hist([r['gap'] for r in rows], range(-1, 14)); axs[2].set_title('gap to tight (kits)')
plt.tight_layout(); plt.savefig(ST + '/analysis/waste_fig/summary_hist.png', dpi=80)
