"""Sparrow (spyrrow) long-run ladder: one continuous strip-packing run per target N.

The worker streams Sparrow's feasible reports and stops as soon as the strip
fits the sheet length (N kits proven to fit); the controller then asks for N+1.
If the deadline arrives first, the narrowest feasible strip is cropped to the
best L-window by complete-kit count. Final acceptance uses the unchanged checker.
"""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent/'IT_Hackathon_2026_FIT_FIX_20261210'))
sys.path.insert(0, str(ROOT.parent/'IT_Hackathon_2026_CHECKER_20261210'))
import pipeline as core  # noqa: E402
from checker import check as judge  # noqa: E402

RESERVE = 10.0  # seconds kept for final judge/serialisation before the 120s hard stop


def to_placed(data, solution):
    pieces = {p['id']: p for p in data['pieces']}
    placed = []
    for pi in solution.placed_items:
        if getattr(pi, 'reflected', False):
            raise ValueError('reflected placement prohibited')
        p = pieces[pi.id]
        q = {'piece_id': pi.id}
        if 'radius' in p:
            q['center'] = list(pi.translation)
        else:
            q['vertices'] = core.transform(p['vertices'], pi.rotation, pi.translation).tolist()
        placed.append(q)
    return placed


def worker(data, n, seconds, seed, workers, output):
    import spyrrow
    has_circle = any('radius' in p for p in data['pieces'])
    items = [spyrrow.Item(p['id'], [tuple(v) for v in core.shape_polygon(p)], n*p['quantity'],
                          [0.0] if 'radius' in p else None) for p in data['pieces']]
    instance = spyrrow.StripPackingInstance('it-hackathon', data['W'], items)
    config = spyrrow.StripPackingConfig(total_computation_time=max(1, int(seconds)), seed=seed,
        num_workers=workers, min_items_separation=core.SAFE_GAP, early_termination=False,
        poly_simpl_tolerance=None if has_circle else 0.001)
    queue = spyrrow.ProgressQueue()
    holder = {}

    def run():
        try:
            holder['solution'] = instance.solve(config, progress=queue)
        except Exception as exc:  # reported, never hidden
            holder['error'] = f'{type(exc).__name__}: {exc}'

    start = time.perf_counter()
    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    feasible_types = (spyrrow.ReportType.ExplFeas, spyrrow.ReportType.CmprFeas, spyrrow.ReportType.Final)
    feasible = lambda report: any(report == t for t in feasible_types)  # ReportType is unhashable
    best_width, best_solution, timeline = math.inf, None, []

    def finish(success, solution, width, reason):
        payload = dict(target_n=n, success=success, reason=reason, strip_width=width,
                       worker_seconds=time.perf_counter()-start, timeline=timeline,
                       spyrrow_version=spyrrow.__version__, error=holder.get('error'))
        payload['output'] = core.crop_layout(data, to_placed(data, solution)) if solution is not None else None
        tmp = Path(str(output)+'.tmp')
        tmp.write_text(json.dumps(payload, allow_nan=False), encoding='utf8')
        tmp.replace(output)
        sys.stdout.flush()
        os._exit(0)  # the solver thread cannot be cancelled; exit the process instead

    while True:
        alive = thread.is_alive()
        for report, solution in queue.drain():
            if feasible(report) and solution.width < best_width:
                best_width, best_solution = solution.width, solution
                timeline.append([round(time.perf_counter()-start, 3), round(solution.width, 3)])
                if solution.width <= data['L'] - 1e-6:
                    finish(True, solution, solution.width, 'fits_sheet')
        if not alive:
            break
        if time.perf_counter()-start > seconds+0.5:
            finish(False, best_solution, best_width if best_solution else None, 'worker_deadline')
        time.sleep(0.05)
    final = holder.get('solution')
    if final is not None and final.width < best_width:
        best_width, best_solution = final.width, final
    finish(best_solution is not None and best_width <= data['L']-1e-6, best_solution,
           best_width if best_solution else None, 'solver_returned')


def solve(data, budget=120, seed=42, workdir=None, density=0.78, workers=3):
    start = time.perf_counter()
    deadline = start+budget-RESERVE
    folder = Path(workdir) if workdir else ROOT/'artifacts'/f'run_{time.time_ns()}'
    folder.mkdir(parents=True, exist_ok=True)
    best, base = core.baseline(data)
    verdict = judge(data, best)
    initial_n, ub = verdict['n'], base['area_upper_bound']
    target = max(verdict['n']+1, min(ub, math.floor(density*data['L']*data['W']/core.kit_area(data))))
    attempts = []
    for index in range(64):
        remaining = deadline-time.perf_counter()
        if remaining < 3 or verdict['n'] >= ub:
            break
        target = min(ub, max(verdict['n']+1, target))
        seconds = math.floor(remaining)
        out = folder/f'attempt_{index}.json'
        command = [sys.executable, str(Path(__file__).resolve()), 'worker', '--input', str(folder/'input.json'),
                   '--output', str(out), '--target', str(target), '--seconds', str(seconds),
                   '--seed', str(seed+index), '--workers', str(workers)]
        if index == 0:
            (folder/'input.json').write_text(json.dumps(data), encoding='utf8')
        event = dict(index=index, target_n=target, seconds=seconds, seed=seed+index)
        try:
            proc = subprocess.run(command, capture_output=True, text=True, timeout=seconds+3)
            (folder/f'attempt_{index}.log').write_text(proc.stdout+proc.stderr, encoding='utf8')
            if not out.exists():
                raise RuntimeError(f'worker exit {proc.returncode} without output')
            payload = json.loads(out.read_text(encoding='utf8'))
            event.update({k: v for k, v in payload.items() if k != 'output'})
            if payload['output'] is not None:
                candidate = judge(data, payload['output'])
                event['validation'] = {k: candidate[k] for k in ('valid', 'n', 'WA') if k in candidate}
                if candidate['valid'] and candidate['n'] > verdict['n']:
                    best, verdict = payload['output'], candidate
                ok = candidate['valid'] and candidate['n'] >= target
            else:
                ok = False
            target = target+1 if ok else max(verdict['n']+1, target-1)
        except subprocess.TimeoutExpired:
            event['error'] = 'worker timeout; incumbent retained'
            target = max(verdict['n']+1, target-1)
        except (RuntimeError, OSError, ValueError, KeyError) as exc:
            event['error'] = str(exc)
            target = max(verdict['n']+1, target-1)
        event['incumbent_n'] = verdict['n']
        event['elapsed'] = time.perf_counter()-start
        attempts.append(event)
    best = json.loads(json.dumps(best, allow_nan=False))
    verdict = judge(data, best)
    if not verdict['valid']:
        raise RuntimeError('Final incumbent failed unchanged checker')
    return best, dict(verdict, method='sparrow_ladder', seed=seed, density=density, baseline_n=initial_n,
                      area_upper_bound=ub, budget_seconds=budget, attempts=attempts,
                      elapsed_seconds=time.perf_counter()-start)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode', nargs='?', default='solve', choices=['solve', 'worker'])
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--budget', type=float, default=120)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--density', type=float, default=0.78)
    p.add_argument('--target', type=int)
    p.add_argument('--seconds', type=float)
    p.add_argument('--workers', type=int, default=3)
    a = p.parse_args()
    data = json.loads(Path(a.input).read_text(encoding='utf8'))
    if a.mode == 'worker':
        worker(data, a.target, a.seconds, a.seed, a.workers, a.output)
        return
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    result, metrics = solve(data, a.budget, a.seed, out.parent/'work', a.density, a.workers)
    out.write_text(json.dumps(result, allow_nan=False, separators=(',', ':')), encoding='utf8')
    out.with_suffix('.metrics.json').write_text(json.dumps(metrics, indent=2, allow_nan=False), encoding='utf8')
    print(json.dumps({k: v for k, v in metrics.items() if k != 'attempts'}))


if __name__ == '__main__':
    main()
