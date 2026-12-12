"""Sparrow add-a-kit controller with stuck detection and a restart policy.

Same cold N0 + warm N+1 ladder as sparrow_warm, but the CLI runs under a streaming
watchdog that tails output/log.txt and parses the separator's min_l (overlap loss):
  - target: "[EXPL] target width ... reached" or output/final_kit.json appears -> wait
    briefly for the final JSON, then stop the process;
  - stuck: min_l has not improved by >= `improve` (relative) for T seconds,
    T = max(stuck_min, stuck_frac * remaining attempt time) -> kill, attempt failed;
  - cap: attempt time cap reached -> kill, attempt failed.
A killed attempt without final JSON counts as failed (no output).

When the insertion of kit N+1 fails and time remains, strategies are cycled:
  reseed (same append-right warm doc, new seed) -> gap (gap_insert_kit over the whole
  sheet) -> swap (drop one spatially clustered kit, gap-insert two kits) -> cold (N+1
  from scratch), then around again. A success resets the cycle for the next kit.
The incumbent is the best checker-valid layout, starting from pipeline.baseline.
"""
import argparse
import json
import math
import os
from pathlib import Path
import random
import re
import subprocess
import time

import numpy as np

import sparrow_warm as sw
from sparrow_warm import RESERVE, core, instance_doc, judge, placements_from_doc
from sparrow_warm3 import _normalise, gap_insert_kit

ROOT = Path(__file__).resolve().parent
CMD_PREFIX = None  # tests: [python, fake_cli.py]; None = [sparrow_warm.EXE]
POLL = 0.25
FINAL_WAIT = 5.0  # seconds to wait for final_kit.json after the target is logged
STRATEGIES = ('reseed', 'gap', 'swap', 'cold')
MIN_L_RE = re.compile(r'min_l:\s*([0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?|inf)\s*([KMGkmg])?\b')
UNITS = {'k': 1e3, 'm': 1e6, 'g': 1e9}


def parse_min_l(line):
    """min_l value of one log line in absolute units (60.1 K -> 60100.0), or None."""
    m = MIN_L_RE.search(line)
    if not m:
        return None
    value = float(m.group(1))
    return value*UNITS[m.group(2).lower()] if m.group(2) else value


def _is_target(line):
    return '[EXPL]' in line and 'target width' in line and 'reached' in line


def _is_feasible(line):
    return 'feasible solution found' in line


class LogTail:
    """Incremental reader of a file that another process appends to."""

    def __init__(self, path):
        self.path, self.pos, self.buf = path, 0, ''

    def lines(self):
        try:
            with open(self.path, 'r', encoding='utf8', errors='replace') as f:
                f.seek(self.pos)
                chunk = f.read()
                self.pos = f.tell()
        except OSError:
            return []
        self.buf += chunk
        *done, self.buf = self.buf.split('\n')
        return done


def _read_json(path):
    try:
        return json.loads(path.read_text(encoding='utf8'))
    except (OSError, ValueError):
        return None  # missing or still being written


def _kill(proc):
    if proc.poll() is not None:
        return
    try:
        if os.name == 'posix':
            os.killpg(proc.pid, 9)
        else:
            proc.kill()
    except OSError:
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass


def _summary(samples, keep=12):
    if not samples:
        return dict(n=0)
    vals = [v for _, v in samples]
    ib = int(np.argmin(vals))
    pick = sorted({round(i*(len(samples)-1)/(keep-1)) for i in range(keep)}) if len(samples) > keep else range(len(samples))
    return dict(n=len(samples), first=vals[0], best=vals[ib], last=vals[-1],
                t_first=samples[0][0], t_best=samples[ib][0], t_last=samples[-1][0],
                points=[[round(samples[i][0], 2), samples[i][1]] for i in pick])


def run_cli_stream(doc, folder, seconds, seed, target, workers, shrink_step,
                   stuck_min=6.0, stuck_frac=0.15, improve=0.05, final_wait=FINAL_WAIT):
    """Run the CLI with a watchdog; returns (result or None, info) like sparrow_warm.run_cli."""
    folder.mkdir(parents=True, exist_ok=False)
    (folder/'input.json').write_text(json.dumps(doc), encoding='utf8')
    env = dict(os.environ, SPARROW_TARGET_WIDTH=repr(float(target)), SPARROW_SHRINK_STEP=repr(float(shrink_step)))
    prefix = list(CMD_PREFIX) if CMD_PREFIX else [str(sw.EXE)]
    cmd = prefix+['-i', 'input.json', '-e', str(max(1, int(seconds)-2)), '-c', '0', '-s', str(seed),
                  '--workers', str(workers)]
    final = folder/'output'/'final_kit.json'
    tail = LogTail(folder/'output'/'log.txt')
    t0 = time.perf_counter()
    cap = t0+max(1.0, float(seconds))
    samples, events = [], []
    ref_val, ref_t, seen_since_ref = None, t0, False
    target_t, reason, result = None, None, None
    kwargs = dict(start_new_session=True) if os.name == 'posix' else {}
    with open(folder/'stdout.txt', 'wb') as out:
        proc = subprocess.Popen(cmd, cwd=folder, env=env, stdout=out, stderr=subprocess.STDOUT, **kwargs)
        try:
            while True:
                now = time.perf_counter()
                for line in tail.lines():
                    if _is_target(line) and target_t is None:
                        target_t = now
                        events.append(['target', round(now-t0, 2)])
                    elif _is_feasible(line):  # progress: a new feasible width, restart the stuck clock
                        ref_val, ref_t, seen_since_ref = None, now, False
                        events.append(['feasible', round(now-t0, 2)])
                    v = parse_min_l(line)
                    if v is None:
                        continue
                    samples.append((now-t0, v))
                    seen_since_ref = True
                    if ref_val is None or v <= ref_val*(1-improve):
                        ref_val, ref_t = v, now
                if final.exists():
                    result = _read_json(final)
                    if result is not None:
                        if proc.poll() is None:  # give the CLI a moment to exit on its own
                            try:
                                proc.wait(timeout=min(1.0, max(0.0, cap-now)))
                            except subprocess.TimeoutExpired:
                                pass
                        reason = 'target' if target_t is not None or proc.poll() is None else 'exit'
                        break
                if proc.poll() is not None:
                    result = _read_json(final)
                    reason = 'exit'
                    break
                if now >= cap:
                    reason = 'cap'
                    break
                if target_t is not None:
                    if now-target_t >= final_wait:
                        reason = 'target_no_output'
                        break
                elif seen_since_ref and now-ref_t >= max(stuck_min, stuck_frac*(cap-now)):
                    reason = 'stuck'
                    break
                time.sleep(POLL)
        finally:
            _kill(proc)
    if result is None and reason in ('cap', 'stuck', 'target_no_output'):
        result = _read_json(final)  # written in the last poll interval
    info = dict(cli_seconds=time.perf_counter()-t0, returncode=proc.returncode, stop_reason=reason,
                min_l=_summary(samples), log_events=events)
    return result, info


def swap_kit(data, doc, rng):
    """Remove one kit (q nearest items of each piece type around a random placed item), then
    gap-insert two kits over the whole sheet: a doc with one more kit than `doc`."""
    items = doc['solution']['layout']['placed_items']
    cent = []
    for it in items:
        p = data['pieces'][it['item_id']]
        tr = it['transformation']
        cent.append(core.transform(core.shape_polygon(p), tr['rotation'], tr['translation']).mean(axis=0))
    cent = np.asarray(cent)
    anchor = cent[rng.randrange(len(items))]
    dist = np.hypot(*(cent-anchor).T)
    drop = set()
    for pid, p in enumerate(data['pieces']):
        own = [i for i in range(len(items)) if items[i]['item_id'] == pid]
        own.sort(key=lambda i: dist[i])
        drop.update(own[:p['quantity']])
    new = json.loads(json.dumps(doc))
    new['solution']['layout']['placed_items'] = [it for i, it in enumerate(items) if i not in drop]
    for item in new['items']:
        item['demand'] -= data['pieces'][item['id']]['quantity']
    new, k1, t1, in1 = gap_insert_kit(data, new, x_from=0.0)
    new, k2, t2, in2 = gap_insert_kit(data, new, x_from=0.0)
    return new, k1+k2, t1+t2, in1 and in2


def solve(data, budget=120, seed=42, workdir=None, density=0.74, workers=3, shrink_step=1.0,
          stuck_min=6.0, stuck_frac=0.15, improve=0.05, strategies=STRATEGIES):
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
    doc, attempts, fails = None, [], 0  # fails = failed insertions of the current kit n
    for index in range(256):
        remaining = deadline-time.perf_counter()
        if remaining < 2 or n > ub:
            break
        event = dict(index=index, target_n=n)
        inside = False
        if doc is None:
            start_doc, strategy = instance_doc(data, n), 'cold_n0'
        else:
            strategy = 'append' if fails == 0 else strategies[(fails-1) % len(strategies)]
            if strategy in ('append', 'reseed'):
                start_doc = sw.append_kit(data, doc)
            elif strategy == 'gap':
                start_doc, k, total, inside = gap_insert_kit(data, doc, x_from=0.0)
                event.update(gap_inserted=k, gap_total=total)
            elif strategy == 'swap':
                start_doc, k, total, inside = swap_kit(data, doc, rng)
                event.update(gap_inserted=k, gap_total=total)
            elif strategy == 'cold':
                start_doc = instance_doc(data, n)
            else:
                raise ValueError(f'unknown strategy {strategy}')
            remaining = deadline-time.perf_counter()  # gap insertion costs time too
            if remaining < 2:
                break
        event.update(strategy=strategy, seconds=math.floor(remaining))
        if inside:
            result, info = start_doc, dict(cli_seconds=0.0, returncode='skipped_all_inside', stop_reason='all_inside')
        else:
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
            doc, n, fails = result, n+1, 0
        elif doc is None:
            n = max(verdict['n']+1, n-1)  # cold start too ambitious: retry lower from scratch
        else:
            fails += 1  # keep the N-kit doc, try the next strategy for kit n
    best = json.loads(json.dumps(best, allow_nan=False))
    verdict = judge(data, best)
    if not verdict['valid']:
        raise RuntimeError('Final incumbent failed unchanged checker')
    return best, dict(verdict, method='sparrow_restart', seed=seed, density=density, shrink_step=shrink_step,
                      stuck_min=stuck_min, stuck_frac=stuck_frac, improve=improve, strategies=list(strategies),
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
    p.add_argument('--rot-step', type=float, default=None)
    p.add_argument('--stuck-min', type=float, default=6.0)
    p.add_argument('--stuck-frac', type=float, default=0.15)
    p.add_argument('--improve', type=float, default=0.05)
    a = p.parse_args()
    sw.ROT_STEP = a.rot_step
    data = json.loads(Path(a.input).read_text(encoding='utf8'))
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    result, metrics = solve(data, a.budget, a.seed, out.parent/'work', a.density, a.workers, a.shrink_step,
                            a.stuck_min, a.stuck_frac, a.improve)
    out.write_text(json.dumps(result, allow_nan=False, separators=(',', ':')), encoding='utf8')
    out.with_suffix('.metrics.json').write_text(json.dumps(metrics, indent=2, allow_nan=False), encoding='utf8')
    print(json.dumps({k: v for k, v in metrics.items() if k != 'attempts'}))


if __name__ == '__main__':
    main()
