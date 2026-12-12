"""Double-lattice (cluster) seeding for the sparrow add-a-kit controller.

1. Cluster: strip-pack 2 kits at a small height H in {(W-(r-1)*gap)/r, r=2,3,4} with the
   patched sparrow CLI (target width 0 => plain width minimisation, shrink step 0.001).
   With free rotation sparrow tends to interlock the second kit with the first (the
   "kit + kit rotated 180 deg" pairing). The cluster C is normalised to (0, 0), size w x h.
2. Lattice: copies of C at i*v1 + j*v2, v1 = (a, 0), v2 = (b, c). a = minimal row pitch,
   then for each shear b = t*a (t on a small grid) c = minimal row spacing, both keeping
   every pair of pieces of nearby copies >= LATTICE_GAP apart (STRtree dwithin queries;
   coarse scan + bisection, the returned value is always a verified feasible one).
   Copies fully inside L x W are counted (best row phase); kits = 2*copies; best by
   (kits, density). The replicated layout must pass the unchanged checker.
3. Seed: the lattice layout becomes a sparrow warm-start document (strip width = actual
   extent <= L) and sparrow_warm's add-a-kit loop (append a kit, squeeze to L) continues.
The incumbent starts from pipeline.baseline and only checker-valid layouts replace it.
The lattice phase (cluster CLI calls + geometry) is capped at LATTICE_SHARE of the budget.
"""
import argparse
import json
import math
from pathlib import Path
import time

import numpy as np
import shapely
from shapely.geometry import Polygon

import sparrow_tile as st
import sparrow_warm as sw

core, judge = sw.core, sw.judge
RESERVE = sw.RESERVE
LATTICE_GAP = 1.5  # > checker's 1 mm, margin for f32 sparrow output and float noise
CLUSTER_GAP = 2.0
CLUSTER_KITS = 2
CLUSTER_ROWS = (2, 3, 4)
CLUSTER_SECONDS = 8  # cap per cluster height
CLUSTER_SHRINK = 0.001
SHEARS = tuple(k/8 for k in range(8))  # b = t*a, t in [0, 1): b and b+a give the same lattice
LATTICE_SHARE = 0.35
SCAN = 12  # coarse scan points before bisection
TOL = 0.01


def item_polygons(data, items):
    """Shapely polygons of placed doc items (circles via the circumscribed proxy, conservative)."""
    polys = []
    for it in items:
        tr = it['transformation']
        v = core.transform(core.shape_polygon(data['pieces'][it['item_id']]), tr['rotation'], tr['translation'])
        polys.append(Polygon(v))
    return polys


class Cluster:
    """Rigid set of polygons with fast 'translated copy keeps >= gap' tests."""

    def __init__(self, polys, gap=LATTICE_GAP):
        self.polys = np.asarray(polys, dtype=object)
        self.tree = shapely.STRtree(self.polys)
        self.gap = gap
        lo = np.min([p.bounds[:2] for p in polys], axis=0)
        hi = np.max([p.bounds[2:] for p in polys], axis=0)
        self.w, self.h = float(hi[0]-lo[0]), float(hi[1]-lo[1])
        self.area = float(sum(p.area for p in polys))

    def clear(self, dx, dy):
        """True if C and C+(dx, dy) are >= gap apart."""
        if abs(dx) > self.w+self.gap or abs(dy) > self.h+self.gap:
            return True
        moved = shapely.transform(self.polys, lambda xy: xy+np.array([dx, dy]))
        hits = self.tree.query(moved, predicate='dwithin', distance=self.gap)
        return hits.shape[1] == 0

    def row_clear(self, a):
        return all(self.clear(k*a, 0.0) for k in range(1, int(math.ceil((self.w+self.gap)/a))+1))

    def rows_clear(self, a, b, c, max_rows=64):
        """All copies of rows j >= 1 near the base copy are clear (row 0 is checked by row_clear)."""
        rows = int(math.ceil((self.h+self.gap)/c))
        if rows > max_rows:
            return False
        for j in range(1, rows+1):
            x0 = j*b
            for k in range(int(math.floor((-self.w-self.gap-x0)/a)), int(math.ceil((self.w+self.gap-x0)/a))+1):
                if not self.clear(x0+k*a, j*c):
                    return False
        return True


def minimal(ok, hi, tol=TOL, scan=SCAN):
    """Smallest verified value v in (0, hi] with ok(v): coarse scan, then bisection. hi must be ok."""
    lo, best = 0.0, hi
    for k in range(1, scan+1):
        v = hi*k/scan
        if ok(v):
            best = v
            break
        lo = v
    while best-lo > tol:
        mid = (lo+best)/2
        if ok(mid):
            best = mid
        else:
            lo = mid
    return best


def count_copies(cl, a, b, c, L, W):
    """Lattice translations (dx, dy) with the copy fully inside [0, L] x [0, W], best row phase."""
    rows = int(math.floor((W-cl.h)/c+1e-9))+1 if W >= cl.h else 0
    best = []
    for x0 in sorted({(-j*b) % a for j in range(rows)}):
        offsets = []
        for j in range(rows):
            dx = (x0+j*b) % a
            while dx+cl.w <= L+1e-9:
                offsets.append((dx, j*c))
                dx += a
        if len(offsets) > len(best):
            best = offsets
    return best


def lattice_search(cl, L, W, shears=SHEARS, deadline=None):
    """Best lattice (most copies, then density) over the shear grid; None if no copy fits."""
    a = minimal(cl.row_clear, cl.w+cl.gap+1e-3)
    best, events = None, []
    for t in shears:
        if deadline is not None and time.perf_counter() > deadline:
            break
        b = t*a
        c = minimal(lambda v: cl.rows_clear(a, b, v), cl.h+cl.gap+1e-3)
        offsets = count_copies(cl, a, b, c, L, W)
        density = cl.area/(a*c)
        events.append(dict(b=b, c=c, copies=len(offsets), density=density))
        key = (len(offsets), density)
        if offsets and (best is None or key > best['key']):
            best = dict(key=key, a=a, b=b, c=c, offsets=offsets, density=density)
    return best, events


def replicate(cluster_items, offsets):
    placed = []
    for dx, dy in offsets:
        for it in cluster_items:
            tx, ty = it['transformation']['translation']
            placed.append(dict(item_id=it['item_id'], transformation=dict(
                rotation=it['transformation']['rotation'], translation=[tx+dx, ty+dy])))
    return placed


def lattice_output(data, placed):
    return core.relabel(data, sw.placements_from_doc(data, dict(solution=dict(layout=dict(placed_items=placed)))))


def complete(data, items, kits):
    counts = {}
    for it in items:
        counts[it['item_id']] = counts.get(it['item_id'], 0)+1
    return all(counts.get(i, 0) == kits*p['quantity'] for i, p in enumerate(data['pieces']))


def lattice_phase(data, lattice_deadline, folder, seed, workers, gap=CLUSTER_GAP, rows=CLUSTER_ROWS):
    L, W = float(data['L']), float(data['W'])
    tallest = max(st.min_height(p) for p in data['pieces'])
    heights = [(r, (W-(r-1)*gap)/r) for r in rows if (W-(r-1)*gap)/r >= tallest]
    events, best = [], None
    for idx, (r, H) in enumerate(heights):
        remaining = lattice_deadline-time.perf_counter()
        if remaining < 3:
            break
        # leave ~1/3 of each slot for the geometry search of this cluster
        seconds = max(1, min(CLUSTER_SECONDS, math.floor(0.67*remaining/(len(heights)-idx))))
        doc = sw.instance_doc(data, CLUSTER_KITS)
        doc['strip_height'] = float(H)
        event = dict(r=r, H=H, seconds=seconds)
        result, info = sw.run_cli(doc, folder/f'cluster_{idx}_r{r}', seconds, seed+idx, 0.0, workers, CLUSTER_SHRINK)
        event.update(info)
        result = st.unnest(result)
        if result is None or not complete(data, result['solution']['layout']['placed_items'], CLUSTER_KITS):
            event['error'] = 'no output' if result is None else 'incomplete cluster'
            events.append(event)
            continue
        items, w, h = st.tile_from_result(data, result)
        event.update(cluster_w=w, cluster_h=h)
        if h > W+core.EPS or w > L+core.EPS:
            event['error'] = 'cluster does not fit the sheet'
            events.append(event)
            continue
        t0 = time.perf_counter()
        lat, shear_events = lattice_search(Cluster(item_polygons(data, items)), L, W, deadline=lattice_deadline)
        event.update(geometry_seconds=time.perf_counter()-t0, shears=shear_events)
        if lat is None:
            event['error'] = 'no lattice copy fits'
            events.append(event)
            continue
        kits = CLUSTER_KITS*len(lat['offsets'])
        event.update(v1=[lat['a'], 0.0], v2=[lat['b'], lat['c']], copies=len(lat['offsets']), kits=kits,
                     density=lat['density'])
        placed = replicate(items, lat['offsets'])
        out = lattice_output(data, placed)
        verdict = judge(data, out)
        event['validation'] = {key: verdict.get(key) for key in ('valid', 'n')}
        events.append(event)
        if not verdict['valid'] or verdict['n'] != kits:
            continue
        key = (kits, lat['density'])
        if best is None or key > best['key']:
            best = dict(key=key, r=r, H=H, cluster_w=w, cluster_h=h, v1=event['v1'], v2=event['v2'],
                        copies=len(lat['offsets']), kits=kits, density=lat['density'], placed=placed, output=out)
    return best, events


def solve(data, budget=120, seed=42, workdir=None, workers=3, lattice_share=LATTICE_SHARE):
    start = time.perf_counter()
    deadline = start+budget-RESERVE
    folder = Path(workdir) if workdir else sw.ROOT/'artifacts'/f'lattice_{time.time_ns()}'
    folder.mkdir(parents=True, exist_ok=True)
    best, base = core.baseline(data)
    verdict = judge(data, best)
    initial_n, ub = verdict['n'], base['area_upper_bound']
    L = float(data['L'])
    lattice_deadline = min(deadline, start+lattice_share*budget)
    lat, lattice_events = lattice_phase(data, lattice_deadline, folder, seed, workers)
    lattice_seconds = time.perf_counter()-start
    chosen = None
    if lat is not None:
        chosen = {key: lat[key] for key in ('r', 'H', 'cluster_w', 'cluster_h', 'v1', 'v2', 'copies', 'kits', 'density')}
        candidate = judge(data, lat['output'])
        if candidate['valid'] and candidate['n'] > verdict['n']:
            best, verdict = lat['output'], candidate
    attempts = []
    doc = st.warm_doc(data, lat['placed'], lat['kits']) if lat is not None else None
    n = lat['kits']+1 if lat is not None else None
    for index in range(256):
        remaining = deadline-time.perf_counter()
        if doc is None or remaining < 2 or n > ub:
            break
        event = dict(index=index, mode='warm', target_n=n, seconds=math.floor(remaining))
        result, info = sw.run_cli(sw.append_kit(data, doc), folder/f'attempt_{index}', math.floor(remaining),
                                  seed+100+index, L, workers, 1.0)
        event.update(info)
        result = st.unnest(result)
        if result is None:
            event['error'] = 'no output'
            attempts.append(event)
            break
        width = result['solution']['strip_width']
        event['strip_width'] = width
        output = core.crop_layout(data, sw.placements_from_doc(data, result))
        candidate = judge(data, output)
        event['validation'] = {key: candidate.get(key) for key in ('valid', 'n', 'WA')}
        fitted = width <= L+1e-6 and candidate['valid'] and candidate['n'] >= n
        if candidate['valid'] and candidate['n'] > verdict['n']:
            best, verdict = output, candidate
        event['incumbent_n'] = verdict['n']
        event['elapsed'] = time.perf_counter()-start
        attempts.append(event)
        if not fitted:
            break  # warm insertion failed within the remaining time
        doc, n = result, n+1
    remaining = deadline-time.perf_counter()
    if lat is None and remaining >= 4:  # no usable lattice: fall back to sparrow_warm's cold start
        cold, meta = sw.solve(data, remaining+RESERVE, seed, folder/'cold', workers=workers)
        attempts = [dict(e, mode='fallback_'+e['mode']) for e in meta['attempts']]
        candidate = judge(data, cold)
        if candidate['valid'] and candidate['n'] > verdict['n']:
            best, verdict = cold, candidate
    best = json.loads(json.dumps(best, allow_nan=False))
    verdict = judge(data, best)
    if not verdict['valid']:
        raise RuntimeError('Final incumbent failed unchanged checker')
    return best, dict(verdict, method='sparrow_lattice', seed=seed, lattice_share=lattice_share,
                      lattice_gap=LATTICE_GAP, chosen=chosen, seed_kits=lat['kits'] if lat else None,
                      lattice_seconds=lattice_seconds, baseline_n=initial_n, area_upper_bound=ub,
                      budget_seconds=budget, lattice_events=lattice_events, attempts=attempts,
                      elapsed_seconds=time.perf_counter()-start)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--budget', type=float, default=120)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--lattice-share', type=float, default=LATTICE_SHARE)
    a = p.parse_args()
    data = json.loads(Path(a.input).read_text(encoding='utf8'))
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    result, metrics = solve(data, a.budget, a.seed, out.parent/'work', a.workers, a.lattice_share)
    out.write_text(json.dumps(result, allow_nan=False, separators=(',', ':')), encoding='utf8')
    out.with_suffix('.metrics.json').write_text(json.dumps(metrics, indent=2, allow_nan=False), encoding='utf8')
    print(json.dumps({k: v for k, v in metrics.items() if k not in ('attempts', 'lattice_events')}))


if __name__ == '__main__':
    main()
