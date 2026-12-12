"""Sparrow add-a-kit controller with a rotation schedule and Santa-style kicks.

Same cold N0 + warm N+1 ladder as sparrow_warm, run under sparrow_restart's streaming
watchdog (stuck / target / cap detection).

Rotation schedule: the cold start and early kits use stepped rotation (rot_early degrees).
After the first failed insertion ('rotswitch' strategy) or once switch_frac of the budget
has elapsed, the warm doc's item orientations are rewritten to rot_late (0 = continuous,
otherwise stepped); placements are untouched, so a feasible layout stays feasible.

Kick: from the last feasible N-kit layout, every piece is shifted in x so its bbox centre
moves away from the sheet centre by a factor (1+eps) (shapes are not scaled; the layout
gets wider than L), then each piece may rotate by up to +-KICK_DEG about its centre when
continuous rotation is active and the move keeps every gap. The kicked layout is checked
with shapely (no gap shrinks below min(SEP, its old value)); if it fails, eps is halved
up to twice, else the kick is skipped. Kit N+1 is appended and the CLI reruns with target L.

Failure cycle for kit N+1: retry (first pass = plain append) -> rotswitch -> kick1 (1%)
-> kick2 (2%) -> cold N+1, then around again; 'rotswitch' is skipped once switched.
The incumbent is the best checker-valid layout, starting from pipeline.baseline.
"""
import argparse
import json
import math
from pathlib import Path
import random
import time

import numpy as np
from shapely.geometry import Polygon
from shapely.strtree import STRtree

import sparrow_warm as sw
from sparrow_warm import RESERVE, core, instance_doc, judge, placements_from_doc
from sparrow_restart import run_cli_stream
from sparrow_warm3 import _normalise

ROOT = Path(__file__).resolve().parent
SEP = sw.SEP
STRATEGIES = ('retry', 'rotswitch', 'kick1', 'kick2', 'cold')
KICK_EPS = {'kick1': 0.01, 'kick2': 0.02}
KICK_DEG = 2.0
KICK_HALVINGS = 2
TOL = 1e-9


def rotation_spec(step):
    return {'mode': 'stepped', 'step': float(step)} if step else {'mode': 'continuous'}


def rotation_label(step):
    return f'stepped{float(step):g}' if step else 'continuous'


def set_rotation(data, doc, step):
    """Copy of doc with every polygon item's orientation set to `step` (circles keep angle 0)."""
    new = json.loads(json.dumps(doc))
    for item in new['items']:
        if 'radius' not in data['pieces'][item['id']]:
            item['orientation'] = {'rotation': rotation_spec(step)}
    return new


def _poly(data, it):
    tr = it['transformation']
    return Polygon(core.transform(core.shape_polygon(data['pieces'][it['item_id']]), tr['rotation'], tr['translation']))


def _gaps_kept(old, new, limit=SEP):
    """Every pair closer than `limit` in `new` must be at least as far apart as min(limit, old gap)."""
    tree = STRtree(new)
    for i, p in enumerate(new):
        for j in tree.query(p.buffer(limit)):
            j = int(j)
            if j <= i:
                continue
            d = p.distance(new[j])
            if d < limit-TOL and d < min(limit, old[i].distance(old[j]))-TOL:
                return False
    return True


def kick_layout(data, doc, eps, rng, rotate=True, max_deg=KICK_DEG):
    """Kicked copy of a feasible doc: x-dilation of piece centres about L/2 by (1+eps), then
    optional small rotations kept only where feasible. Returns (doc, eps_used, rotated) or
    (None, None, 0) when no eps in eps, eps/2, eps/4 keeps the layout feasible."""
    items = doc['solution']['layout']['placed_items']
    old = [_poly(data, it) for it in items]
    if not items:
        return json.loads(json.dumps(doc)), eps, 0
    cx = float(data['L'])/2
    centres = np.array([(p.bounds[0]+p.bounds[2])/2 for p in old])
    min_x = min(p.bounds[0] for p in old)
    for k in range(KICK_HALVINGS+1):
        e = eps/2**k
        dx = (centres-cx)*e
        x_new_min = min(p.bounds[0]+d for p, d in zip(old, dx))
        dx = dx+(min_x-x_new_min)  # keep the left edge where it was (x >= 0 preserved)
        new_items = json.loads(json.dumps(items))
        for it, d in zip(new_items, dx):
            t = it['transformation']['translation']
            it['transformation']['translation'] = [float(t[0]+d), float(t[1])]
        polys = [_poly(data, it) for it in new_items]
        if _gaps_kept(old, polys):
            break
    else:
        return None, None, 0
    rotated, current = 0, list(polys)
    if rotate and max_deg > 0:
        W = float(data['W'])
        reach = max(math.hypot(p.bounds[2]-p.bounds[0], p.bounds[3]-p.bounds[1]) for p in polys)  # centroid-to-vertex bound
        margin = SEP+2*reach*math.sin(math.radians(max_deg))+1e-6
        tree = STRtree(polys)  # static index on pre-rotation shapes; margin covers neighbour moves
        for i in rng.sample(range(len(new_items)), len(new_items)):
            it = new_items[i]
            if 'radius' in data['pieces'][it['item_id']]:
                continue
            delta = rng.uniform(-max_deg, max_deg)
            c = np.array(current[i].centroid.coords[0])
            tr = it['transformation']
            a = math.radians(delta)
            R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
            t = R @ (np.asarray(tr['translation'], dtype=float)-c)+c
            cand = dict(item_id=it['item_id'], transformation=dict(rotation=float((tr['rotation']+delta) % 360),
                                                                    translation=[float(t[0]), float(t[1])]))
            q = _poly(data, cand)
            b = q.bounds
            if b[0] < -TOL or b[1] < -TOL or b[3] > W+TOL:
                continue
            ok = True
            for j in tree.query(polys[i].buffer(margin)):
                j = int(j)
                if j == i:
                    continue
                d = q.distance(current[j])
                if d < SEP-TOL and d < min(SEP, current[i].distance(current[j]))-TOL:
                    ok = False
                    break
            if ok:
                new_items[i], current[i] = cand, q
                rotated += 1
    new = json.loads(json.dumps(doc))
    new['solution']['layout']['placed_items'] = new_items
    new['solution']['strip_width'] = float(max(p.bounds[2] for p in current)+sw.APPEND_GAP)
    return new, e, rotated


def solve(data, budget=120, seed=42, workdir=None, density=0.74, workers=3, shrink_step=1.0,
          stuck_min=6.0, stuck_frac=0.15, improve=0.05, rot_early=90.0, rot_late=0.0, switch_frac=0.6,
          strategies=STRATEGIES):
    start = time.perf_counter()
    deadline = start+budget-RESERVE
    folder = Path(workdir) if workdir else ROOT/'artifacts'/f'run_{time.time_ns()}'
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    best, base = core.baseline(data)
    verdict = judge(data, best)
    initial_n, ub = verdict['n'], base['area_upper_bound']
    L = float(data['L'])
    n = max(verdict['n']+1, min(ub, math.floor(density*L*data['W']/core.kit_area(data))))
    switched = (rot_early or 0) == (rot_late or 0)
    switch_at = None
    doc, attempts, fails = None, [], 0  # fails = failed insertions of the current kit n
    for index in range(256):
        remaining = deadline-time.perf_counter()
        if remaining < 2 or n > ub:
            break
        if not switched and time.perf_counter()-start >= switch_frac*budget:
            switched, switch_at = True, dict(index=index, reason='time')
            if doc is not None:
                doc = set_rotation(data, doc, rot_late)
        step = rot_late if switched else rot_early
        sw.ROT_STEP = step or None  # append_kit only uses 0/90 when 90 is a multiple of the step
        event = dict(index=index, target_n=n, eps=None)
        if doc is None:
            start_doc, strategy = set_rotation(data, instance_doc(data, n), step), 'cold_n0'
        else:
            strategy = strategies[fails % len(strategies)]
            while strategy == 'rotswitch' and switched:
                fails += 1
                strategy = strategies[fails % len(strategies)]
            if strategy == 'retry':
                strategy = 'append' if fails == 0 else 'retry'
                start_doc = sw.append_kit(data, doc)
            elif strategy == 'rotswitch':
                switched, switch_at = True, dict(index=index, reason='failed_insertion')
                step = rot_late
                sw.ROT_STEP = step or None
                doc = set_rotation(data, doc, step)
                start_doc = sw.append_kit(data, doc)
            elif strategy in KICK_EPS:
                kicked, eps_used, rotated = kick_layout(data, doc, KICK_EPS[strategy], rng, rotate=not step)
                event.update(eps=eps_used, eps_requested=KICK_EPS[strategy], kick_rotated=rotated)
                if kicked is None:
                    event.update(strategy=strategy, rotation=rotation_label(step), seconds=0,
                                 stop_reason='kick_infeasible', fitted=False, incumbent_n=verdict['n'],
                                 elapsed=time.perf_counter()-start)
                    attempts.append(event)
                    fails += 1
                    continue
                start_doc = sw.append_kit(data, kicked)
            elif strategy == 'cold':
                start_doc = set_rotation(data, instance_doc(data, n), step)
            else:
                raise ValueError(f'unknown strategy {strategy}')
            remaining = deadline-time.perf_counter()  # kicks cost time too
            if remaining < 2:
                break
        event.update(strategy=strategy, rotation=rotation_label(step), seconds=math.floor(remaining))
        result, info = run_cli_stream(start_doc, folder/f'attempt_{index}', math.floor(remaining), seed+index, L,
                                      workers, shrink_step, stuck_min, stuck_frac, improve)
        event.update(info)
        fitted = False
        result = _normalise(result)
        if result is None:
            event['error'] = 'no output'
        else:
            width = result['solution']['strip_width']
            event['strip_width'] = width
            output = core.crop_layout(data, placements_from_doc(data, result))
            candidate = judge(data, output)
            event['validation'] = {k: candidate.get(k) for k in ('valid', 'n', 'WA')}
            fitted = width <= L+1e-6 and candidate['valid'] and candidate['n'] >= n
            if candidate['valid'] and candidate['n'] > verdict['n']:
                best, verdict = output, candidate
        event['fitted'] = fitted
        event['incumbent_n'] = verdict['n']
        event['elapsed'] = time.perf_counter()-start
        attempts.append(event)
        if fitted:
            doc, n, fails = set_rotation(data, result, step), n+1, 0
        elif doc is None:
            n = max(verdict['n']+1, n-1)  # cold start too ambitious: retry lower from scratch
        else:
            fails += 1  # keep the N-kit doc, try the next strategy for kit n
    best = json.loads(json.dumps(best, allow_nan=False))
    verdict = judge(data, best)
    if not verdict['valid']:
        raise RuntimeError('Final incumbent failed unchanged checker')
    return best, dict(verdict, method='sparrow_kick', seed=seed, density=density, shrink_step=shrink_step,
                      stuck_min=stuck_min, stuck_frac=stuck_frac, improve=improve, strategies=list(strategies),
                      rot_early=rot_early, rot_late=rot_late, switch_frac=switch_frac, rotation_switch=switch_at,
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
    p.add_argument('--stuck-min', type=float, default=6.0)
    p.add_argument('--stuck-frac', type=float, default=0.15)
    p.add_argument('--improve', type=float, default=0.05)
    p.add_argument('--rot-early', type=float, default=90.0, help='stepped angle for cold/early kits (0 = continuous)')
    p.add_argument('--rot-late', type=float, default=0.0, choices=(0.0, 45.0, 90.0),
                   help='rotation after the switch (0 = continuous)')
    p.add_argument('--switch-frac', type=float, default=0.6)
    a = p.parse_args()
    data = json.loads(Path(a.input).read_text(encoding='utf8'))
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    result, metrics = solve(data, a.budget, a.seed, out.parent/'work', a.density, a.workers, a.shrink_step,
                            a.stuck_min, a.stuck_frac, a.improve, a.rot_early, a.rot_late, a.switch_frac)
    out.write_text(json.dumps(result, allow_nan=False, separators=(',', ':')), encoding='utf8')
    out.with_suffix('.metrics.json').write_text(json.dumps(metrics, indent=2, allow_nan=False), encoding='utf8')
    print(json.dumps({k: v for k, v in metrics.items() if k != 'attempts'}))


if __name__ == '__main__':
    main()
