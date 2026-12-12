"""Sparrow add-a-kit controller v3 = sparrow_warm (v2) + two switchable improvements.

(a) --compress-seconds S: after N kits fit, run the CLI on the N-kit layout with a tiny
    target width so exploration keeps shrinking leftwards for S seconds; the narrowest
    feasible result frees a contiguous band [w, L] x [0, W].
(b) --gap-insert: kit N+1 is first placed into that band (bottom-left over a coarse grid,
    angles 0/90/180/270, shapely-verified distance >= APPEND_GAP); leftovers are
    shelf-packed right of max(L, extent). If every piece fits inside L the attempt is
    taken as-is (still checked) without a CLI run.
Time accounting is the same as sparrow_warm.solve; compression comes out of the budget.
"""
import argparse
import json
import math
from pathlib import Path
import time

import numpy as np
from shapely.geometry import Polygon
from shapely.strtree import STRtree

import sparrow_warm as sw
from sparrow_warm import APPEND_GAP, RESERVE, core, extents, instance_doc, judge, placements_from_doc, run_cli

ROOT = Path(__file__).resolve().parent
COMPRESS_TARGET = 1.0
COMPRESS_SHRINK = 0.001
MAX_GRID = 4000  # positions per angle per piece; the step grows when the band is large


def placed_polygons(data, doc):
    polys = []
    for it in doc['solution']['layout']['placed_items']:
        p = data['pieces'][it['item_id']]
        tr = it['transformation']
        polys.append(Polygon(core.transform(core.shape_polygon(p), tr['rotation'], tr['translation'])))
    return polys


def _shelf_right(data, idxs, x0):
    """Shelf-pack the given piece indices in columns starting at x0 (same rule as append_kit)."""
    shapes = []
    for idx in idxs:
        p = data['pieces'][idx]
        poly = np.asarray(core.shape_polygon(p), dtype=float)
        best = None
        for angle in ((0.0,) if 'radius' in p else (0.0, 90.0)):
            v = core.transform(poly, angle, (0, 0))
            lo, hi = v.min(axis=0), v.max(axis=0)
            if hi[1]-lo[1] <= data['W']-1e-6 and (best is None or hi[1]-lo[1] < best[2]):
                best = (angle, lo, hi[1]-lo[1], hi[0]-lo[0])
        if best is None:
            raise ValueError('piece does not fit the strip height')
        shapes.append((idx, *best))
    shapes.sort(key=lambda s: -s[3])
    placed, col_x, col_w, y = [], x0, 0.0, 0.0
    for idx, angle, lo, h, w in shapes:
        if y+h > data['W']:
            col_x, col_w, y = col_x+col_w+APPEND_GAP, 0.0, 0.0
        placed.append(dict(item_id=idx, transformation=dict(rotation=angle, translation=[float(col_x-lo[0]), float(y-lo[1])])))
        y += h+APPEND_GAP
        col_w = max(col_w, w)
    return placed


def gap_insert_kit(data, doc, x_from=None):
    """Warm start with one more kit: band [x_from, L] first, the rest right of max(L, extent).

    Returns (new_doc, inserted, total, all_inside)."""
    L, W = float(data['L']), float(data['W'])
    if x_from is None:
        x_from = extents(data, doc)
    x_from = max(0.0, float(x_from))
    geoms = placed_polygons(data, doc)
    idxs = [idx for idx, p in enumerate(data['pieces']) for _ in range(p['quantity'])]
    idxs.sort(key=lambda i: -Polygon(core.shape_polygon(data['pieces'][i])).area)
    inserted, rest = [], []
    for idx in idxs:
        p = data['pieces'][idx]
        poly = np.asarray(core.shape_polygon(p), dtype=float)
        options = []
        for angle in ((0.0,) if 'radius' in p else (0.0, 90.0, 180.0, 270.0)):
            v = core.transform(poly, angle, (0, 0))
            lo, hi = v.min(axis=0), v.max(axis=0)
            options.append((angle, v, lo, hi-lo))
        dims = min(float(min(o[3])) for o in options)
        xs_span, ys_span = L-x_from, W
        step = max(1.0, dims/2)
        while (xs_span/step+1)*(ys_span/step+1) > MAX_GRID:
            step *= 1.5
        tree = STRtree(geoms) if geoms else None
        found = None
        for x in np.arange(x_from, L, step):
            for y in np.arange(0.0, W, step):
                for angle, v, lo, size in options:
                    if x+size[0] > L or y+size[1] > W:
                        continue
                    t = (float(x-lo[0]), float(y-lo[1]))
                    cand = Polygon(v+np.asarray(t))
                    if tree is not None and len(tree.query(cand, predicate='dwithin', distance=APPEND_GAP)):
                        continue
                    found = (angle, t, cand)
                    break
                if found:
                    break
            if found:
                break
        if found is None:
            rest.append(idx)
            continue
        angle, t, cand = found
        geoms.append(cand)
        inserted.append(dict(item_id=idx, transformation=dict(rotation=angle, translation=list(t))))
    new = json.loads(json.dumps(doc))
    for item in new['items']:
        item['demand'] += data['pieces'][item['id']]['quantity']
    lay = new['solution']['layout']
    lay['placed_items'] = lay['placed_items']+inserted
    if rest:
        x0 = max(L, extents(data, new))+APPEND_GAP
        lay['placed_items'] = lay['placed_items']+_shelf_right(data, rest, x0)
        new['solution']['strip_width'] = float(extents(data, new)+APPEND_GAP)
    else:
        new['solution']['strip_width'] = float(max(L, extents(data, new)))
    return new, len(inserted), len(idxs), not rest


def _normalise(result):
    if result is not None and 'instance' in result:
        result = dict(result['instance'], solution=result['solution'])
    return result


def solve(data, budget=120, seed=42, workdir=None, density=0.74, workers=3, shrink_step=1.0,
          compress_seconds=0.0, gap_insert=False):
    start = time.perf_counter()
    deadline = start+budget-RESERVE
    folder = Path(workdir) if workdir else ROOT/'artifacts'/f'run_{time.time_ns()}'
    folder.mkdir(parents=True, exist_ok=True)
    best, base = core.baseline(data)
    verdict = judge(data, best)
    initial_n, ub = verdict['n'], base['area_upper_bound']
    L = float(data['L'])
    n = max(verdict['n']+1, min(ub, math.floor(density*L*data['W']/core.kit_area(data))))
    doc, attempts = None, []
    for index in range(256):
        remaining = deadline-time.perf_counter()
        if remaining < 2 or n > ub:
            break
        event = dict(index=index, target_n=n)
        if doc is not None and compress_seconds > 0:
            secs = min(int(compress_seconds), math.floor(remaining)-3)
            if secs >= 1:  # keep >= 2 s for the insertion attempt itself
                res, cinfo = run_cli(doc, folder/f'compress_{index}', secs, seed+1000+index,
                                     COMPRESS_TARGET, workers, COMPRESS_SHRINK)
                res = _normalise(res)
                event.update(compress_seconds=secs, compress_cli_seconds=cinfo['cli_seconds'],
                             compress_returncode=cinfo['returncode'])
                if res is not None:
                    out = core.crop_layout(data, placements_from_doc(data, res))
                    chk = judge(data, out)
                    cw = extents(data, res)
                    if chk['valid'] and chk['n'] >= n-1 and cw < extents(data, doc):
                        doc = res
                event['compress_width'] = extents(data, doc)
                remaining = deadline-time.perf_counter()
                if remaining < 2:
                    attempts.append(event)
                    break
        inside = False
        if doc is None:
            start_doc, mode = instance_doc(data, n), 'cold'
        elif gap_insert:
            start_doc, k, total, inside = gap_insert_kit(data, doc)
            mode = 'warm_gap'
            event.update(gap_inserted=k, gap_total=total, gap_all_inside=inside)
        else:
            start_doc, mode = sw.append_kit(data, doc), 'warm'
        event.update(mode=mode, seconds=math.floor(remaining))
        if inside:
            result, info = start_doc, dict(cli_seconds=0.0, returncode='skipped_all_inside')
        else:
            result, info = run_cli(start_doc, folder/f'attempt_{index}', math.floor(remaining), seed+index, L, workers, shrink_step)
        event.update(info)
        if result is None:
            event['error'] = 'no output'
            attempts.append(event)
            if doc is None:
                n = max(verdict['n']+1, n-1)
                continue
            break
        result = _normalise(result)
        width = result['solution']['strip_width']
        event['strip_width'] = width
        output = core.crop_layout(data, placements_from_doc(data, result))
        candidate = judge(data, output)
        event['validation'] = {k: candidate.get(k) for k in ('valid', 'n', 'WA')}
        fitted = width <= L+1e-6 and candidate['valid'] and candidate['n'] >= n
        if candidate['valid'] and candidate['n'] > verdict['n']:
            best, verdict = output, candidate
        event['incumbent_n'] = verdict['n']
        event['elapsed'] = time.perf_counter()-start
        attempts.append(event)
        if fitted:
            doc, n = result, n+1
        elif doc is None:
            n = max(verdict['n']+1, n-1)
        else:
            break
    best = json.loads(json.dumps(best, allow_nan=False))
    verdict = judge(data, best)
    if not verdict['valid']:
        raise RuntimeError('Final incumbent failed unchanged checker')
    return best, dict(verdict, method='sparrow_warm3', seed=seed, density=density, shrink_step=shrink_step,
                      compress_seconds=compress_seconds, gap_insert=gap_insert,
                      baseline_n=initial_n, area_upper_bound=ub, budget_seconds=budget, attempts=attempts,
                      elapsed_seconds=time.perf_counter()-start)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--budget', type=float, default=120)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--density', type=float, default=0.74)
    p.add_argument('--shrink-step', type=float, default=1.0)
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--compress-seconds', type=float, default=0.0)
    p.add_argument('--gap-insert', action='store_true')
    a = p.parse_args()
    data = json.loads(Path(a.input).read_text(encoding='utf8'))
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    result, metrics = solve(data, a.budget, a.seed, out.parent/'work', a.density, a.workers, a.shrink_step,
                            a.compress_seconds, a.gap_insert)
    out.write_text(json.dumps(result, allow_nan=False, separators=(',', ':')), encoding='utf8')
    out.with_suffix('.metrics.json').write_text(json.dumps(metrics, indent=2, allow_nan=False), encoding='utf8')
    print(json.dumps({k: v for k, v in metrics.items() if k != 'attempts'}))


if __name__ == '__main__':
    main()
