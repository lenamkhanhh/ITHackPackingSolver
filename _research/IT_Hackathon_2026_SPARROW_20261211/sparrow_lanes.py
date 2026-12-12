"""Lane decomposition for elongated pieces + sparrow add-a-kit nest for the rest.

1. Strip types: min-rotated-rectangle aspect >= T and area/mrr-area >= RECT_MIN.
   Each is rotated by its mrr angle so the long side lies along x (exact rigid transform).
2. Lanes (1D cutting): all strip copies for N kits go into horizontal bands at the top of
   the sheet. First-fit-decreasing by (thickness, length); a lane of height h may hold
   several stacked sub-rows when their thicknesses plus gaps fit in h. Bounding rectangles
   are >= LANE_GAP apart, so the polygons inside them are too.
3. Nest: non-strip types for N kits go to the region [0, W - band(N) - LANE_GAP] with the
   sparrow add-a-kit warm loop; before each added kit the lanes are asked whether N+1 strip
   sets still fit. If the band grows and the current layout no longer fits under it, the
   nest restarts cold at the smaller height.
4. The pure sparrow_warm run (no lanes) is also tried; the best checker-valid result wins.
"""
import argparse
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sparrow_warm as sw  # noqa: E402

core, judge = sw.core, sw.judge
RESERVE = 10.0
LANE_GAP = 1.5
RECT_MIN = 0.8


def classify(data, aspect=8.0, rect_min=RECT_MIN):
    """Return {piece index: strip info} for elongated, rectangle-like polygon types."""
    strips = {}
    for idx, p in enumerate(data['pieces']):
        if 'radius' in p:
            continue
        poly = Polygon(p['vertices'])
        mrr = poly.minimum_rotated_rectangle
        c = np.asarray(mrr.exterior.coords)[:4]
        e1, e2 = c[1]-c[0], c[2]-c[1]
        long_edge = e1 if np.hypot(*e1) >= np.hypot(*e2) else e2
        length, thick = max(np.hypot(*e1), np.hypot(*e2)), min(np.hypot(*e1), np.hypot(*e2))
        if thick <= 0:
            continue
        ratio, rect = length/thick, poly.area/max(mrr.area, 1e-12)
        if ratio < aspect or rect < rect_min:
            continue
        best = None
        base = -math.degrees(math.atan2(long_edge[1], long_edge[0]))
        for angle in (base, base+180.0):  # both orientations keep the long side on x
            v = core.transform(p['vertices'], angle, (0, 0))
            lo, hi = v.min(axis=0), v.max(axis=0)
            size = hi-lo
            if best is None or size[1] < best['thickness']-1e-9:
                best = dict(angle=float(angle), lo=lo.tolist(), length=float(size[0]), thickness=float(size[1]))
        if best['length'] > data['L'] or best['thickness'] > data['W']:
            continue
        strips[idx] = dict(best, id=p['id'], aspect=float(ratio), rectangularity=float(rect))
    return strips


def plan_lanes(data, strips, n, gap=LANE_GAP):
    """FFD lanes for n kits of strip pieces. Returns (band height, lanes) or None.

    A lane is opened at the thickness of its first (thickest remaining) piece. Each lane holds
    rows (y, height, next free x); when a thin piece (2t + gap <= row height) enters a row
    tail, the tail splits into two stacked rows starting at that x, so thin pieces can share
    a thick lane. Rows never overlap: every rectangle is >= gap from its neighbours.
    """
    L = float(data['L'])
    items = []
    for idx, s in strips.items():
        items.extend([idx]*(n*data['pieces'][idx]['quantity']))
    items.sort(key=lambda i: (-strips[i]['thickness'], -strips[i]['length']))
    lanes = []  # dict(height, rows=[dict(y, height, next, items=[(idx, x)])])
    for idx in items:
        t, ln = strips[idx]['thickness'], strips[idx]['length']
        done = False
        for lane in lanes:
            for k, row in enumerate(lane['rows']):
                x = row['next']
                if t > row['height']+1e-9 or x+ln > L+1e-9:
                    continue
                row['items'].append((idx, x))
                if 2*t+gap <= row['height']+1e-9:  # split the tail: thin row + stacked row above
                    upper = dict(y=row['y']+t+gap, height=row['height']-t-gap, next=x, items=[])
                    row['height'] = t
                    lane['rows'].insert(k+1, upper)
                row['next'] = x+ln+gap
                done = True
                break
            if done:
                break
        if not done:
            lanes.append(dict(height=t, rows=[dict(y=0.0, height=t, next=ln+gap, items=[(idx, 0.0)])]))
    band = sum(lane['height'] for lane in lanes)+gap*max(0, len(lanes)-1)
    if band > data['W']+1e-9:
        return None
    return band, lanes


def lane_placements(data, strips, lanes):
    """Exact polygon placements; lanes are stacked downward from the top edge y=W."""
    placed, top = [], float(data['W'])
    for lane in lanes:
        y0 = top-lane['height']
        for row in lane['rows']:
            for idx, x in row['items']:
                s, p = strips[idx], data['pieces'][idx]
                tr = (x-s['lo'][0], y0+row['y']-s['lo'][1])
                placed.append(dict(piece_id=p['id'], vertices=core.transform(p['vertices'], s['angle'], tr).tolist()))
        top = y0-LANE_GAP
    return placed


def lane_summary(lanes):
    return [dict(height=lane['height'], rows=[dict(y=r['y'], height=r['height'], count=len(r['items']))
                                             for r in lane['rows']]) for lane in lanes]


def sub_instance(data, strips, height):
    return dict(L=data['L'], W=int(math.floor(height+1e-9)), pieces=[p for i, p in enumerate(data['pieces']) if i not in strips])


def min_width(p):
    if 'radius' in p:
        return 2*p['radius']
    c = np.asarray(Polygon(p['vertices']).minimum_rotated_rectangle.exterior.coords)[:4]
    return float(min(np.hypot(*(c[1]-c[0])), np.hypot(*(c[2]-c[1]))))


def max_lane_n(data, strips, ub):
    """Largest n whose lane band leaves a nest region where every non-strip type fits."""
    rest = [p for i, p in enumerate(data['pieces']) if i not in strips]
    need = max((min_width(p) for p in rest), default=0.0)
    best = 0
    for n in range(1, ub+1):
        plan = plan_lanes(data, strips, n)
        if plan is None or (rest and data['W']-plan[0]-LANE_GAP < need+1e-6):
            break
        best = n
    return best


def combine(data, strips, nest_placed, n):
    """Merge nest placements (y in [0, region]) with lanes for n kits; relabel to complete kits."""
    plan = plan_lanes(data, strips, n)
    if plan is None:
        return None
    return core.relabel(data, list(nest_placed)+lane_placements(data, strips, plan[1]))


def layout_ymax(sub, doc):
    ymax = 0.0
    for it in doc['solution']['layout']['placed_items']:
        p = sub['pieces'][it['item_id']]
        tr = it['transformation']
        v = core.transform(core.shape_polygon(p), tr['rotation'], tr['translation'])
        ymax = max(ymax, float(np.max(v[:, 1])))
    return ymax


def lanes_only(data, strips, n_cap):
    """All types are strips: the best n is the largest whose lanes fit."""
    best, best_n = None, 0
    for n in range(1, n_cap+1):
        out = combine(data, strips, [], n)
        if out is None:
            break
        v = judge(data, out)
        if not v['valid']:
            break
        best, best_n = out, v['n']
    return best, best_n


def solve_lanes(data, strips, deadline, seed, folder, density, workers, shrink_step, floor_n, attempts):
    """Joint ladder over N: lanes are recomputed per N, nest uses the add-a-kit warm loop."""
    L = float(data['L'])
    ub = math.floor(L*data['W']/core.kit_area(data))
    cap = max_lane_n(data, strips, ub)
    best, best_n = None, 0
    if cap <= floor_n:
        return best, best_n, cap
    if len(strips) == len(data['pieces']):
        best, best_n = lanes_only(data, strips, cap)
        attempts.append(dict(mode='lanes_only', n=best_n))
        return best, best_n, cap

    def region(n):
        return data['W']-plan_lanes(data, strips, n)[0]-LANE_GAP

    def n_start():
        ka = core.kit_area(sub_instance(data, strips, 1))
        for n in range(cap, floor_n, -1):
            if n <= density*L*region(n)/ka:
                return n
        return floor_n+1

    n, doc, sub = n_start(), None, None
    for index in range(256):
        remaining = deadline-time.perf_counter()
        if remaining < 2 or n > cap:
            break
        height = region(n)
        if doc is not None and height < sub['W']-1e-9:
            if layout_ymax(sub, doc) <= height-1e-6:
                doc = dict(doc, strip_height=float(height))
            else:
                doc = None  # band grew over the nest: restart cold at the smaller height
        sub = sub_instance(data, strips, height)
        if doc is None:
            start_doc, mode = sw.instance_doc(sub, n), 'cold'
        else:
            start_doc, mode = sw.append_kit(sub, doc), 'warm'
            start_doc['strip_height'] = float(height)
        event = dict(index=index, mode=f'lanes_{mode}', target_n=n, region_height=height, seconds=math.floor(remaining))
        result, info = sw.run_cli(start_doc, folder/f'lanes_{index}', math.floor(remaining), seed+index, L, workers, shrink_step)
        event.update(info)
        if result is None:
            event['error'] = 'no output'
            attempts.append(event)
            if doc is None and n > floor_n+1:
                n -= 1
                continue
            break
        if 'instance' in result:
            result = dict(result['instance'], solution=result['solution'])
        width = result['solution']['strip_width']
        event['strip_width'] = width
        nest = core.crop_layout(sub, sw.placements_from_doc(sub, result))
        k = judge(sub, nest)['n'] if nest['placements'] else 0
        out = combine(data, strips, [{key: v for key, v in q.items() if key != 'set_id'} for q in nest['placements']], k) if k else None
        candidate = judge(data, out) if out else dict(valid=False, n=0)
        event['validation'] = {key: candidate.get(key) for key in ('valid', 'n', 'WA')}
        if candidate['valid'] and candidate['n'] > best_n:
            best, best_n = out, candidate['n']
        event['lanes_best_n'] = best_n
        attempts.append(event)
        if width <= L+1e-6 and candidate['valid'] and candidate['n'] >= n:
            doc, n = result, n+1
        elif doc is None:
            if n <= max(floor_n, best_n)+1:
                break
            n = max(floor_n, best_n)+1 if n-1 <= best_n else n-1
        else:
            break
    return best, best_n, cap


def solve(data, budget=120, seed=42, workdir=None, aspect=8.0, workers=3, density=0.74, shrink_step=1.0, lane_share=0.5):
    start = time.perf_counter()
    deadline = start+budget-RESERVE
    folder = Path(workdir) if workdir else ROOT/'artifacts'/f'lanes_{time.time_ns()}'
    folder.mkdir(parents=True, exist_ok=True)
    best, _ = core.baseline(data)
    verdict = judge(data, best)
    baseline_n, method = verdict['n'], 'baseline'
    strips = classify(data, aspect)
    attempts, cap, band = [], 0, None
    if strips:
        lane_deadline = start+(deadline-start)*lane_share
        out, n, cap = solve_lanes(data, strips, lane_deadline, seed, folder, density, workers, shrink_step,
                                  verdict['n'], attempts)
        if out is not None and n > verdict['n']:
            v = judge(data, out)
            if v['valid']:
                best, verdict, method = out, v, 'lanes'
                band = plan_lanes(data, strips, v['n'])
    remaining = deadline-time.perf_counter()
    if remaining >= 3:
        try:
            out, meta = sw.solve(data, budget=remaining+sw.RESERVE, seed=seed+1000, workdir=folder/'plain',
                                 density=density, workers=workers, shrink_step=shrink_step)
            attempts.append(dict(mode='plain_sparrow_warm', n=meta['n'], attempts=len(meta['attempts'])))
            v = judge(data, out)
            if v['valid'] and v['n'] > verdict['n']:
                best, verdict, method = out, v, 'plain_sparrow_warm'
        except Exception as exc:  # keep the incumbent if the plain run cannot finish
            attempts.append(dict(mode='plain_sparrow_warm', error=repr(exc)))
    best = json.loads(json.dumps(best, allow_nan=False))
    verdict = judge(data, best)
    if not verdict['valid']:
        raise RuntimeError('Final incumbent failed unchanged checker')
    strip_meta = {s['id']: {k: s[k] for k in ('length', 'thickness', 'aspect', 'rectangularity', 'angle')}
                  for s in strips.values()}
    return best, dict(verdict, method=method, seed=seed, aspect=aspect, baseline_n=baseline_n, strip_types=strip_meta,
                      lane_cap_n=cap, band_height=band[0] if band else None,
                      lane_layout=lane_summary(band[1]) if band else None, budget_seconds=budget,
                      attempts=attempts, elapsed_seconds=time.perf_counter()-start)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--budget', type=float, default=120)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--aspect', type=float, default=8.0)
    p.add_argument('--density', type=float, default=0.74)
    p.add_argument('--shrink-step', type=float, default=1.0)
    p.add_argument('--lane-share', type=float, default=0.5)
    a = p.parse_args()
    data = json.loads(Path(a.input).read_text(encoding='utf8'))
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    result, metrics = solve(data, a.budget, a.seed, out.parent/'work', a.aspect, a.workers, a.density,
                            a.shrink_step, a.lane_share)
    out.write_text(json.dumps(result, allow_nan=False, separators=(',', ':')), encoding='utf8')
    out.with_suffix('.metrics.json').write_text(json.dumps(metrics, indent=2, allow_nan=False, default=float), encoding='utf8')
    print(json.dumps({k: v for k, v in metrics.items() if k not in ('attempts', 'errors', 'lane_layout')}, default=float))


if __name__ == '__main__':
    main()
