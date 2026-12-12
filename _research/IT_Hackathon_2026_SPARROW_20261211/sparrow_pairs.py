"""Sparrow add-a-kit controller over pre-merged piece pairs ("super-items").

1. Pairing (time-capped): for polygon pairs (i, i) with quantity >= 2 and (i, j), rotate the
   second piece by 0/90/180/270 deg and slide it toward the first along 8 directions until
   their distance is PAIR_GAP (coarse scan from far, then bisection; the kept end is always
   >= PAIR_GAP), with a few lateral offsets per direction. Gain = max of
   1 - hull(pair) / (hull_i + hull_j) and the same with minimum rotated rectangles;
   keep pairs with gain >= min_gain.
2. Super-item shape = exterior of union(piece_i, piece_j each buffered by BUFFER), lightly
   simplified, and verified to contain both pieces. Pieces inside one super-item are
   PAIR_GAP apart; pieces of different items are >= SEP apart because each item contains them.
3. Greedy per-kit matching by saving: disjoint pairs within one kit's multiset, so every kit
   decomposes exactly; leftovers stay single items.
4. Same cold/warm add-a-kit loop as sparrow_warm, decoded by composing the super-item's
   transform with each piece's stored relative transform; every candidate is cropped,
   relabelled and judged by the unchanged checker before it becomes the incumbent.
"""
import argparse
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sparrow_warm as sw  # noqa: E402

core, judge = sw.core, sw.judge
RESERVE = sw.RESERVE
SEP = sw.SEP
APPEND_GAP = sw.APPEND_GAP
PAIR_GAP = 1.5
BUFFER = 0.8          # 2 * 0.8 * cos(pi/16) > PAIR_GAP: the buffered union stays connected
QUAD_SEGS = 4
SIMPLIFY = 0.25       # < BUFFER * cos(pi/16), so containment normally survives simplification
PAIR_SECONDS = 5.0
ROTATIONS = (0.0, 90.0, 180.0, 270.0)
DIRECTIONS = 8
OFFSETS = (-0.5, -0.25, 0.0, 0.25, 0.5)  # lateral shifts, fraction of (r_a + r_b) / 2
COARSE = 24           # coarse slide steps over r_a + r_b (vectorised)
BISECT = 14


def run_cli(*args, **kwargs):
    return sw.run_cli(*args, **kwargs)


def _poly(vertices):
    return Polygon(np.asarray(vertices, dtype=float))


def _slide(a, b_verts, u, gap, offset=0.0):
    """Slide b along -u (shifted sideways by offset) until distance(a, b) ~ gap; placed b or None."""
    ca = np.array(a.centroid.coords[0])
    cb = np.asarray(b_verts).mean(axis=0)
    ra = float(np.max(np.linalg.norm(np.asarray(a.exterior.coords) - ca, axis=1)))
    rb = float(np.max(np.linalg.norm(np.asarray(b_verts) - cb, axis=1)))
    side = offset * 0.5 * (ra + rb) * np.array([-u[1], u[0]])

    base = np.asarray(b_verts) - cb + ca + side

    def place(d):
        return base + d * u

    hi = ra + rb + gap + 1.0  # feasible by construction
    steps = np.maximum(hi - (ra + rb) / COARSE * np.arange(1, COARSE + 3), 0.0)
    dist = shapely.distance(a, shapely.polygons(base[None] + steps[:, None, None] * u))
    bad = np.flatnonzero(dist < gap)
    if bad.size == 0:
        hi = float(steps[-1])
    else:
        k = int(bad[0])
        lo, hi = float(steps[k]), (hi if k == 0 else float(steps[k - 1]))
        for _ in range(BISECT):
            mid = 0.5 * (lo + hi)
            if a.distance(_poly(place(mid))) >= gap:
                hi = mid
            else:
                lo = mid
    v = place(hi)
    return v if a.distance(_poly(v)) >= gap else None


def super_shape(a, b):
    """One simple CCW polygon containing both placed pieces, or None."""
    u = unary_union([a.buffer(BUFFER, quad_segs=QUAD_SEGS), b.buffer(BUFFER, quad_segs=QUAD_SEGS)])
    if u.geom_type != 'Polygon':
        return None
    full = Polygon(u.exterior)
    for cand in (full.simplify(SIMPLIFY, preserve_topology=True), full):
        if cand.geom_type == 'Polygon' and cand.is_valid and cand.contains(a) and cand.contains(b):
            return orient(cand, 1.0)
    return None


def best_pair(pi, pj, deadline=math.inf):
    """Best relative placement of pj around pi (pi fixed in its own frame)."""
    a, b0 = _poly(pi['vertices']), _poly(pj['vertices'])
    hull_sum = a.convex_hull.area + b0.convex_hull.area
    rect_sum = a.minimum_rotated_rectangle.area + b0.minimum_rotated_rectangle.area
    best, tries = None, 0
    for angle in ROTATIONS:
        bv = core.transform(pj['vertices'], angle, (0, 0))
        for k in range(DIRECTIONS):
            if time.perf_counter() > deadline:
                return best, tries
            t = 2 * math.pi * k / DIRECTIONS
            for off in OFFSETS:
                placed = _slide(a, bv, np.array([math.cos(t), math.sin(t)]), PAIR_GAP, off)
                tries += 1
                if placed is None:
                    continue
                b = _poly(placed)
                both = unary_union([a, b])
                hull_gain = 1.0 - both.convex_hull.area / hull_sum
                rect_gain = 1.0 - both.minimum_rotated_rectangle.area / rect_sum
                gain = max(hull_gain, rect_gain)
                if best is None or gain > best['gain']:
                    shift = placed[0] - bv[0]
                    best = dict(rotation=angle, translation=[float(shift[0]), float(shift[1])], gain=float(gain),
                                hull_gain=float(hull_gain), rect_gain=float(rect_gain))
    return best, tries


def _fits_strip(vertices, W):
    for angle in (0.0, 90.0):
        v = core.transform(vertices, angle, (0, 0))
        if np.ptp(v[:, 1]) <= W - 1e-6:
            return True
    return False


def find_pairs(data, min_gain=0.08, seconds=PAIR_SECONDS):
    """Candidate pairs sorted by absolute saving; each carries its super-item polygon."""
    deadline = time.perf_counter() + seconds
    pieces = data['pieces']
    idx = [k for k, p in enumerate(pieces) if 'radius' not in p]
    jobs = [(i, j) for a_, i in enumerate(idx) for j in idx[a_:] if i != j or pieces[i]['quantity'] >= 2]
    area = {i: _poly(pieces[i]['vertices']).area for i in idx}
    jobs.sort(key=lambda ij: (ij[0] != ij[1], -(area[ij[0]] + area[ij[1]])))  # same-type pairs first
    found, tries, done = [], 0, 0
    for i, j in jobs:
        if time.perf_counter() > deadline:
            break
        rel, n = best_pair(pieces[i], pieces[j], deadline)
        tries += n
        done += 1
        if rel is None or rel['gain'] < min_gain:
            continue
        a = _poly(pieces[i]['vertices'])
        b = _poly(core.transform(pieces[j]['vertices'], rel['rotation'], rel['translation']))
        shape = super_shape(a, b)
        if shape is None:
            continue
        verts = [list(map(float, c)) for c in shape.exterior.coords[:-1]]
        if not _fits_strip(verts, data['W']):
            continue
        found.append(dict(a=i, b=j, **rel, shape=verts, saving=rel['gain'] * (a.area + b.area)))
    found.sort(key=lambda c: -c['saving'])
    return found, dict(pair_jobs=len(jobs), pair_jobs_done=done, slide_tries=tries,
                       pair_candidates=len(found))


def match(data, candidates):
    """Greedy per-kit matching; returns item metadata (count = copies per kit)."""
    rem = [p['quantity'] for p in data['pieces']]
    meta = []
    for c in candidates:
        i, j = c['a'], c['b']
        k = rem[i] // 2 if i == j else min(rem[i], rem[j])
        if k <= 0:
            continue
        rem[i] -= k
        rem[j] -= k
        meta.append(dict(kind='pair', a=i, b=j, rotation=c['rotation'], translation=c['translation'],
                         shape=c['shape'], gain=c['gain'], hull_gain=c['hull_gain'], rect_gain=c['rect_gain'],
                         count=k))
    for i, r in enumerate(rem):
        if r:
            meta.append(dict(kind='single', a=i, count=r))
    return meta


def item_shape(data, m):
    return m['shape'] if m['kind'] == 'pair' else core.shape_polygon(data['pieces'][m['a']])


def instance_doc(data, meta, n):
    items = []
    for idx, m in enumerate(meta):
        p = data['pieces'][m['a']]
        rot = {'mode': 'discrete', 'angles': [0.0]} if 'radius' in p else {'mode': 'continuous'}
        items.append(dict(id=idx, orientation={'rotation': rot},
                          shape={'type': 'simple_polygon', 'data': [list(map(float, v)) for v in item_shape(data, m)]},
                          min_quality=None, demand=n * m['count']))
    return dict(name='kit', min_item_separation=SEP, items=items, strip_height=float(data['W']))


def placements_from_doc(data, meta, doc):
    placed = []
    for it in doc['solution']['layout']['placed_items']:
        m = meta[it['item_id']]
        tr = it['transformation']
        p = data['pieces'][m['a']]
        if 'radius' in p:
            placed.append({'piece_id': p['id'], 'center': list(tr['translation'])})
            continue
        placed.append({'piece_id': p['id'],
                       'vertices': core.transform(p['vertices'], tr['rotation'], tr['translation']).tolist()})
        if m['kind'] == 'pair':
            q = data['pieces'][m['b']]
            local = core.transform(q['vertices'], m['rotation'], m['translation'])
            placed.append({'piece_id': q['id'],
                           'vertices': core.transform(local, tr['rotation'], tr['translation']).tolist()})
    return placed


def extents(data, meta, doc):
    xmax = 0.0
    for it in doc['solution']['layout']['placed_items']:
        tr = it['transformation']
        v = core.transform(item_shape(data, meta[it['item_id']]), tr['rotation'], tr['translation'])
        xmax = max(xmax, float(np.max(v[:, 0])))
    return xmax


def append_kits(data, meta, doc, kits=1):
    """New warm-start document with `kits` more kits shelf-packed right of the layout."""
    x0 = extents(data, meta, doc) + APPEND_GAP
    shapes = []
    for idx, m in enumerate(meta):
        poly = np.asarray(item_shape(data, m), dtype=float)
        best = None
        for angle in ((0.0,) if 'radius' in data['pieces'][m['a']] else (0.0, 90.0)):
            v = core.transform(poly, angle, (0, 0))
            lo, hi = v.min(axis=0), v.max(axis=0)
            if hi[1] - lo[1] <= data['W'] - 1e-6 and (best is None or hi[1] - lo[1] < best[2]):
                best = (angle, lo, hi[1] - lo[1], hi[0] - lo[0])
        if best is None:
            raise ValueError('item does not fit the strip height')
        shapes.extend([(idx, *best)] * (m['count'] * kits))
    shapes.sort(key=lambda s: -s[3])
    placed, col_x, col_w, y = [], x0, 0.0, 0.0
    for idx, angle, lo, h, w in shapes:
        if y + h > data['W']:
            col_x, col_w, y = col_x + col_w + APPEND_GAP, 0.0, 0.0
        tx, ty = col_x - lo[0], y - lo[1]
        placed.append(dict(item_id=idx, transformation=dict(rotation=angle, translation=[float(tx), float(ty)])))
        y += h + APPEND_GAP
        col_w = max(col_w, w)
    new = json.loads(json.dumps(doc))
    for item in new['items']:
        item['demand'] += meta[item['id']]['count'] * kits
    sol = new.setdefault('solution', {})
    lay = sol.setdefault('layout', {})
    lay['placed_items'] = lay.get('placed_items', []) + placed
    sol['strip_width'] = float(col_x + col_w + APPEND_GAP)
    return new


def solve(data, budget=120, seed=42, workdir=None, density=0.74, workers=3, shrink_step=1.0,
          min_gain=0.08):
    start = time.perf_counter()
    deadline = start + budget - RESERVE
    folder = Path(workdir) if workdir else ROOT / 'artifacts' / f'pairs_{time.time_ns()}'
    folder.mkdir(parents=True, exist_ok=True)
    best, base = core.baseline(data)
    verdict = judge(data, best)
    initial_n, ub = verdict['n'], base['area_upper_bound']
    pair_seconds = max(0.0, min(PAIR_SECONDS, deadline - time.perf_counter() - 2))
    candidates, pair_stats = find_pairs(data, min_gain, pair_seconds)
    meta = match(data, candidates)
    pair_stats['pairing_seconds'] = time.perf_counter() - start
    chosen = [dict(a=data['pieces'][m['a']]['id'], b=data['pieces'][m['b']]['id'], per_kit=m['count'],
                   gain=m['gain'], hull_gain=m['hull_gain'], rect_gain=m['rect_gain'], rotation=m['rotation'],
                   vertices=len(m['shape']))
              for m in meta if m['kind'] == 'pair']
    L = float(data['L'])
    n = max(verdict['n'] + 1, min(ub, math.floor(density * L * data['W'] / core.kit_area(data))))
    doc, attempts = None, []
    for index in range(256):
        remaining = deadline - time.perf_counter()
        if remaining < 2 or n > ub:
            break
        if doc is None:
            start_doc, mode = instance_doc(data, meta, n), 'cold'
        else:
            start_doc, mode = append_kits(data, meta, doc), 'warm'
        event = dict(index=index, mode=mode, target_n=n, seconds=math.floor(remaining))
        result, info = run_cli(start_doc, folder / f'attempt_{index}', math.floor(remaining), seed + index, L,
                               workers, shrink_step)
        event.update(info)
        if result is None:
            event['error'] = 'no output'
            attempts.append(event)
            if doc is None:
                n = max(verdict['n'] + 1, n - 1)
                continue
            break
        if 'instance' in result:
            result = dict(result['instance'], solution=result['solution'])
        width = result['solution']['strip_width']
        event['strip_width'] = width
        try:
            output = core.crop_layout(data, placements_from_doc(data, meta, result))
            candidate = judge(data, output)
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            event['error'] = f'decode: {exc}'
            attempts.append(event)
            break
        event['validation'] = {k: candidate.get(k) for k in ('valid', 'n', 'WA')}
        fitted = width <= L + 1e-6 and candidate['valid'] and candidate['n'] >= n
        if candidate['valid'] and candidate['n'] > verdict['n']:
            best, verdict = output, candidate
        event['incumbent_n'] = verdict['n']
        event['elapsed'] = time.perf_counter() - start
        attempts.append(event)
        if fitted:
            doc, n = result, n + 1
        elif doc is None:
            n = max(verdict['n'] + 1, n - 1)
        else:
            break
    best = json.loads(json.dumps(best, allow_nan=False))
    verdict = judge(data, best)
    if not verdict['valid']:
        raise RuntimeError('Final incumbent failed unchanged checker')
    return best, dict(verdict, method='sparrow_pairs', seed=seed, density=density, shrink_step=shrink_step,
                      min_gain=min_gain, baseline_n=initial_n, area_upper_bound=ub, pairs=chosen,
                      sparrow_items=len(meta), **pair_stats, budget_seconds=budget, attempts=attempts,
                      elapsed_seconds=time.perf_counter() - start)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--budget', type=float, default=120)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--min-gain', type=float, default=0.08)
    p.add_argument('--density', type=float, default=0.74)
    p.add_argument('--shrink-step', type=float, default=1.0)
    a = p.parse_args()
    data = json.loads(Path(a.input).read_text(encoding='utf8'))
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    result, metrics = solve(data, a.budget, a.seed, out.parent / 'work_pairs', a.density, a.workers,
                            a.shrink_step, a.min_gain)
    out.write_text(json.dumps(result, allow_nan=False, separators=(',', ':')), encoding='utf8')
    out.with_suffix('.metrics.json').write_text(json.dumps(metrics, indent=2, allow_nan=False), encoding='utf8')
    print(json.dumps({k: v for k, v in metrics.items() if k != 'attempts'}))


if __name__ == '__main__':
    main()
