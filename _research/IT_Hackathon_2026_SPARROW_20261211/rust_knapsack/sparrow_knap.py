"""Native add-a-kit controller: one sparrow_knap process for the whole budget.

The binary (patch_knapsack.py, SPARROW_KNAPSACK=1) imports the instance with demand for
`area_upper_bound` kits, places SPARROW_START_KITS kits, separates at the fixed width L, and every
time a new kit count is feasible it rewrites output/best_kits.json and inserts one more kit into the
current layout. This controller polls that file, converts each new layout with
sparrow_warm.placements_from_doc + pipeline.crop_layout, checks it with the unchanged checker and
keeps the best valid incumbent (starting from pipeline.baseline). The process is killed before the
deadline (budget - RESERVE).
"""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
STAGE = ROOT.parent
sys.path.insert(0, str(STAGE))
import sparrow_warm as sw  # noqa: E402  (also puts pipeline and checker on sys.path)

core, judge = sw.core, sw.judge
EXE = Path(os.environ.get('SPARROW_KNAP_EXE', str(STAGE/'bin/sparrow_knap')))
RESERVE = 10.0
POLL_SECONDS = 0.25
BEST_FILE = 'best_kits.json'


def kit_demand(data):
    """SPARROW_KIT_DEMAND: external item id (= piece index in instance_doc) : quantity per kit."""
    return ','.join(f"{i}:{int(p['quantity'])}" for i, p in enumerate(data['pieces']) if p['quantity'] > 0)


def command(exe, seconds, seed, workers):
    head = [sys.executable, str(exe)] if str(exe).endswith('.py') else [str(exe)]
    return head+['-i', 'input.json', '-e', str(int(seconds)), '-c', '0', '-s', str(seed), '--workers', str(workers)]


def read_best(path):
    """Return the parsed best_kits.json, or None if it is missing or not yet complete."""
    try:
        doc = json.loads(path.read_text(encoding='utf8'))
    except (OSError, ValueError):
        return None
    if not isinstance(doc, dict) or 'kits' not in doc or 'solution' not in doc:
        return None
    return doc


def evaluate(data, doc):
    output = core.crop_layout(data, sw.placements_from_doc(data, doc))
    return output, judge(data, output)


def solve(data, budget=120, seed=42, workdir=None, workers=3, start_density=0.55):
    start = time.perf_counter()
    deadline = start+budget-RESERVE
    folder = Path(workdir) if workdir else STAGE/'artifacts'/f'knap_{time.time_ns()}'
    folder.mkdir(parents=True, exist_ok=True)
    best, base = core.baseline(data)
    verdict = judge(data, best)
    initial_n, ub = verdict['n'], base['area_upper_bound']
    L, W = float(data['L']), float(data['W'])
    n_max = max(1, ub)
    n0 = max(1, min(n_max, math.floor(start_density*L*W/core.kit_area(data))))
    (folder/'input.json').write_text(json.dumps(sw.instance_doc(data, n_max)), encoding='utf8')
    best_path = folder/'output'/BEST_FILE
    best_path.unlink(missing_ok=True)  # never read a layout left by an earlier run in this folder
    env = dict(os.environ, SPARROW_KNAPSACK='1', SPARROW_TARGET_WIDTH=repr(L),
               SPARROW_KIT_DEMAND=kit_demand(data), SPARROW_START_KITS=str(n0))
    seconds = max(1, math.floor(deadline-time.perf_counter()-1))
    events, state = [], dict(key=None, best=best, verdict=verdict)

    def poll():
        try:
            st = best_path.stat()
        except OSError:
            return
        key = (st.st_mtime_ns, st.st_size)
        if key == state['key']:
            return
        doc = read_best(best_path)
        if doc is None:
            return  # half-written or unreadable: retry on the next poll
        state['key'] = key
        event = dict(kits=doc['kits'], elapsed=time.perf_counter()-start, binary_elapsed=doc.get('elapsed_sec'))
        if doc['kits'] <= state['verdict']['n']:
            event['skipped'] = 'not above incumbent'
        elif time.perf_counter() > start+budget-2:
            event['skipped'] = 'no time to check'
        else:
            try:
                output, candidate = evaluate(data, doc)
            except Exception as exc:  # malformed layout must never cost the incumbent
                event['error'] = repr(exc)
            else:
                event['validation'] = {k: candidate.get(k) for k in ('valid', 'n', 'WA')}
                if candidate['valid'] and candidate['n'] > state['verdict']['n']:
                    state['best'], state['verdict'] = output, candidate
        event['incumbent_n'] = state['verdict']['n']
        events.append(event)

    returncode = None
    with open(folder/'knap.log', 'wb') as log:
        proc = subprocess.Popen(command(EXE, seconds, seed, workers), cwd=folder, env=env,
                                stdout=log, stderr=subprocess.STDOUT)
        try:
            while True:
                poll()
                if proc.poll() is not None:
                    returncode = proc.returncode
                    break
                if time.perf_counter() >= deadline:
                    returncode = 'killed'
                    break
                time.sleep(POLL_SECONDS)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    poll()  # the binary may have written a last layout just before exiting
    best = json.loads(json.dumps(state['best'], allow_nan=False))
    verdict = judge(data, best)
    if not verdict['valid']:
        raise RuntimeError('Final incumbent failed unchanged checker')
    return best, dict(verdict, method='sparrow_knap', seed=seed, start_kits=n0, max_kits=n_max,
                      baseline_n=initial_n, area_upper_bound=ub, budget_seconds=budget,
                      binary_seconds=seconds, returncode=returncode, events=events,
                      elapsed_seconds=time.perf_counter()-start)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--budget', type=float, default=120)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--start-density', type=float, default=0.55)
    a = p.parse_args()
    data = json.loads(Path(a.input).read_text(encoding='utf8'))
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    result, metrics = solve(data, a.budget, a.seed, out.parent/'work_knap', a.workers, a.start_density)
    out.write_text(json.dumps(result, allow_nan=False, separators=(',', ':')), encoding='utf8')
    out.with_suffix('.metrics.json').write_text(json.dumps(metrics, indent=2, allow_nan=False), encoding='utf8')
    print(json.dumps({k: v for k, v in metrics.items() if k != 'events'}))


if __name__ == '__main__':
    main()
