"""PackingSolver-then-Sparrow hybrid.

1. PS phase: `warm.py --mode current` (strong PackingSolver controller) runs as a subprocess
   for ps_share*budget seconds; its output is judged and becomes the incumbent.
2. Conversion: the PS layout (N kits) becomes a sparrow warm-start doc. Rigid transforms are
   recovered from output vertices with warm.encode's longest-edge method (circles: center, 0 deg).
3. Probe: PS keeps exactly 1.0 mm spacing, sparrow wants SEP=1.001, so the doc may hold tiny
   violations. The doc is passed as is (sparrow's separator fixes them) with a <=10 s probe at
   target L. If the probe gives no output, an error, or no checked N-kit layout within L, the
   base doc is rebuilt from sparrow's own cold solve at the same N (path recorded).
4. Add-a-kit: sparrow_warm's append_kit + run_cli(target L) loop for the rest of the budget.
Only checker-valid candidates replace the incumbent; nothing runs past budget-RESERVE.
"""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sparrow_warm as sw  # noqa: E402  (also puts pipeline + checker on sys.path)

core = sw.core
judge = sw.judge
WARM = ROOT.parent/'IT_Hackathon_2026_PS_WARM_20261210'/'warm.py'
RESERVE = 10.0
PROBE_SECONDS = 10
ATOL = 1e-6


def rigid_transform(piece, q):
    """(rotation degrees, translation) with core.transform(piece, rot, t) == q's vertices."""
    if 'radius' in piece:
        return 0.0, [float(c) for c in q['center']], 0.0
    a = np.asarray(piece['vertices'], dtype=float)
    b = np.asarray(q['vertices'], dtype=float)
    if a.shape != b.shape:
        raise ValueError('vertex count mismatch')
    edges = np.roll(a, -1, axis=0)-a
    k = int(np.argmax((edges*edges).sum(axis=1)))
    u, v = edges[k], b[(k+1) % len(b)]-b[k]
    angle = math.degrees(math.atan2(v[1], v[0])-math.atan2(u[1], u[0])) % 360
    snapped = round(angle/90)*90 % 360  # exact quarter turns use core.transform's exact matrices
    if abs(angle-snapped) < 1e-9 or abs(angle-360) < 1e-9:
        angle = float(snapped)
    translation = b[0]-core.transform(a[:1], angle, [0, 0])[0]
    residual = float(np.max(np.abs(core.transform(a, angle, translation)-b)))
    if residual > ATOL:
        raise ValueError(f'invalid rigid transform (residual {residual:.3g})')
    return float(angle), translation.tolist(), residual


def ps_to_doc(data, output, n):
    """Sparrow warm-start doc holding the first n complete kits of a judged PS layout."""
    by_id = {p['id']: (i, p) for i, p in enumerate(data['pieces'])}
    grouped = defaultdict(list)
    for q in output['placements']:
        grouped[q['piece_id']].append(q)
    doc = sw.instance_doc(data, n)
    placed, residual, xmax = [], 0.0, 0.0
    for p in data['pieces']:
        qs = grouped[p['id']]
        if len(qs) < n*p['quantity']:
            raise ValueError(f'piece {p["id"]}: {len(qs)} placements < {n} kits')
        idx = by_id[p['id']][0]
        for q in qs[:n*p['quantity']]:
            rot, tr, res = rigid_transform(p, q)
            residual = max(residual, res)
            xmax = max(xmax, float(np.max(core.transform(core.shape_polygon(p), rot, tr)[:, 0])))
            placed.append(dict(item_id=idx, transformation=dict(rotation=rot, translation=tr)))
    width = xmax+1e-3
    clamped = width > float(data['L'])
    if clamped:  # circle proxies (circumscribed 64-gons) may poke past L; sparrow must pull them in
        width = float(data['L'])
    doc['solution'] = dict(strip_width=float(width), layout=dict(container_id=0, placed_items=placed))
    return doc, dict(residual=residual, strip_width=float(width), xmax=xmax, strip_clamped=clamped,
                     placed=len(placed))


def run_ps(data, folder, ps_budget, seed, timeout):
    """warm.py --mode current subprocess; PS_NATIVE_EXE etc. are inherited from os.environ."""
    folder.mkdir(parents=True, exist_ok=True)
    src, out = folder/'input.json', folder/'ps_output.json'
    src.write_text(json.dumps(data), encoding='utf8')
    cmd = [sys.executable, str(WARM), '--input', str(src), '--output', str(out), '--mode', 'current',
           '--budget', repr(float(ps_budget)), '--seed', str(seed)]
    t0 = time.perf_counter()
    info = dict(ps_budget=float(ps_budget), timeout=float(timeout))
    try:
        proc = subprocess.run(cmd, cwd=folder, capture_output=True, text=True, timeout=timeout)
        info['returncode'] = proc.returncode
        if proc.returncode:
            info['stderr_tail'] = (proc.stderr or '')[-400:]
    except subprocess.TimeoutExpired:
        info['returncode'] = 'timeout'
    except OSError as exc:
        info['returncode'] = f'oserror: {exc}'
    info['seconds'] = time.perf_counter()-t0
    try:
        result = json.loads(out.read_text(encoding='utf8')) if out.exists() else None
    except ValueError:
        result = None
    return result, info


def _normalize(result):
    if result is not None and 'instance' in result:  # nested {instance, solution} output document
        result = dict(result['instance'], solution=result['solution'])
    return result


def solve(data, budget=120, seed=42, workdir=None, workers=3, ps_share=0.55, shrink_step=1.0):
    start = time.perf_counter()
    deadline = start+budget-RESERVE
    folder = Path(workdir) if workdir else ROOT/'artifacts'/f'hybrid_{time.time_ns()}'
    folder.mkdir(parents=True, exist_ok=True)
    L = float(data['L'])
    ub = math.floor(L*data['W']/core.kit_area(data))
    best, verdict, attempts = {'placements': []}, judge(data, {'placements': []}), []

    def consider(output, source):
        nonlocal best, verdict
        cand = judge(data, output)
        if cand['valid'] and cand['n'] > verdict['n']:
            best, verdict = output, cand
            meta['incumbent_source'] = source
        return cand

    meta = dict(incumbent_source=None)
    # 1. PackingSolver phase
    ps_budget = ps_share*budget
    timeout = max(1.0, min(ps_budget+5.0, deadline-time.perf_counter()))
    ps_out, ps_info = run_ps(data, folder/'ps', ps_budget, seed, timeout)
    ps_verdict = None
    if ps_out is not None:
        try:
            ps_verdict = consider(json.loads(json.dumps(ps_out, allow_nan=False)), 'ps')
        except (ValueError, TypeError, KeyError) as exc:
            ps_info['error'] = str(exc)
    ps_info['validation'] = {k: ps_verdict.get(k) for k in ('valid', 'n', 'WA')} if ps_verdict else None
    if not (ps_verdict and ps_verdict['valid']):
        base, _ = core.baseline(data)
        consider(base, 'baseline')
    N = verdict['n']

    def fits(result, need):
        width = result['solution']['strip_width']
        output = core.crop_layout(data, sw.placements_from_doc(data, result))
        cand = consider(output, 'sparrow')
        return width <= L+1e-6 and cand['valid'] and cand['n'] >= need, width, cand

    # 2-3. Conversion + probe (b), fallback to sparrow cold at the same N
    conversion, path, doc = None, None, None
    if N > 0 and verdict['valid']:
        try:
            start_doc, conversion = ps_to_doc(data, best, N)
        except (ValueError, KeyError) as exc:
            start_doc, conversion = None, dict(error=str(exc))
        for mode in ('ps_warm', 'sparrow_cold'):
            remaining = deadline-time.perf_counter()
            if remaining < 2:
                break
            if mode == 'ps_warm':
                if start_doc is None:
                    continue
                seconds = min(PROBE_SECONDS, math.floor(remaining))
            else:
                start_doc, seconds = sw.instance_doc(data, N), math.floor(remaining)
            event = dict(index=len(attempts), mode=mode, target_n=N, seconds=seconds)
            result, info = sw.run_cli(start_doc, folder/f'attempt_{len(attempts)}_{mode}', seconds,
                                      seed+len(attempts), L, workers, shrink_step)
            event.update(info)
            result = _normalize(result)
            ok = False
            if result is None:
                event['error'] = 'no output'
            else:
                ok, event['strip_width'], cand = fits(result, N)
                event['validation'] = {k: cand.get(k) for k in ('valid', 'n', 'WA')}
                if not ok:
                    event['error'] = 'not fitted'
            event['incumbent_n'], event['elapsed'] = verdict['n'], time.perf_counter()-start
            attempts.append(event)
            if ok:
                path, doc = mode, result
                break

    # 4. add-a-kit loop
    n = N+1
    while doc is not None and n <= ub:
        remaining = deadline-time.perf_counter()
        if remaining < 2:
            break
        seconds = math.floor(remaining)
        event = dict(index=len(attempts), mode='warm', target_n=n, seconds=seconds)
        result, info = sw.run_cli(sw.append_kit(data, doc), folder/f'attempt_{len(attempts)}_warm', seconds,
                                  seed+len(attempts), L, workers, shrink_step)
        event.update(info)
        result = _normalize(result)
        if result is None:
            event['error'] = 'no output'
            ok = False
        else:
            ok, event['strip_width'], cand = fits(result, n)
            event['validation'] = {k: cand.get(k) for k in ('valid', 'n', 'WA')}
        event['incumbent_n'], event['elapsed'] = verdict['n'], time.perf_counter()-start
        attempts.append(event)
        if not ok:
            break
        doc, n = result, n+1

    best = json.loads(json.dumps(best, allow_nan=False))
    verdict = judge(data, best)
    if not verdict['valid']:
        raise RuntimeError('Final incumbent failed unchanged checker')
    return best, dict(verdict, method='hybrid_ps_sparrow', seed=seed, ps_share=ps_share, workers=workers,
                      budget_seconds=budget, area_upper_bound=ub, ps=ps_info, ps_n=N if ps_verdict and
                      ps_verdict['valid'] else None, conversion=conversion, sparrow_path=path,
                      incumbent_source=meta['incumbent_source'], attempts=attempts,
                      elapsed_seconds=time.perf_counter()-start)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--budget', type=float, default=120)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--ps-share', type=float, default=0.55)
    a = p.parse_args()
    data = json.loads(Path(a.input).read_text(encoding='utf8'))
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    result, metrics = solve(data, a.budget, a.seed, out.parent/'work_hybrid', a.workers, a.ps_share)
    out.write_text(json.dumps(result, allow_nan=False, separators=(',', ':')), encoding='utf8')
    out.with_suffix('.metrics.json').write_text(json.dumps(metrics, indent=2, allow_nan=False), encoding='utf8')
    print(json.dumps({k: v for k, v in metrics.items() if k != 'attempts'}))


if __name__ == '__main__':
    main()
