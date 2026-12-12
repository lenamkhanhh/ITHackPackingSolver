"""Continuous-density benchmark: minimise the strip length for a fixed N = n_current+1 kits on the W-high strip.

Kit counts tie between most engines; the strip length for the same N measures density directly (lower = denser).
N comes from strip_targets.json ({case_id: n_current+1}, 'current' controller, seed 42).
Engines: ps = PackingSolver release binary, objective open-dimension-x; sp = Sparrow CLI strip minimisation
(target 0, shrink 0.001), continuous rotation; sp90 = the same with rotation step 90.
The layout is checked on a sheet L' = ceil(length)+1 and must hold exactly N kits.
"""
import argparse
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent/'IT_Hackathon_2026_PS_WARM_20261210'))
import sparrow_warm as sw  # noqa: E402
import warm  # noqa: E402
from sparrow_warm import core, judge  # noqa: E402

ENGINES = ('ps', 'ps90', 'ps45', 'ps180', 'sp', 'sp90')
RESERVE = 15.0  # engine gets budget-15 s; decoding and checking must finish before budget-5


def strip_data(data, n):
    """Same instance on a long strip, so no kit is cropped while decoding."""
    return dict(data, L=int(max(2*data['L'], math.ceil(3*n*core.kit_area(data)/data['W']))))


def length_of(data, output):
    """Real x-extent of a layout (circles by their true radius)."""
    radius = {p['id']: p.get('radius') for p in data['pieces']}
    xmax = 0.0
    for q in output['placements']:
        if radius[q['piece_id']] is not None:
            xmax = max(xmax, q['center'][0]+radius[q['piece_id']])
        else:
            xmax = max(xmax, max(v[0] for v in q['vertices']))
    return xmax


def left_align(data, output):
    """Shift a layout so its leftmost point is x = 0 (crop_layout may start its window left of the layout)."""
    radius = {p['id']: p.get('radius') for p in data['pieces']}
    if not output['placements']:
        return output
    x0 = min(q['center'][0]-radius[q['piece_id']] if radius[q['piece_id']] is not None
             else min(v[0] for v in q['vertices']) for q in output['placements'])
    moved = []
    for q in output['placements']:
        if 'center' in q:
            moved.append(dict(q, center=[q['center'][0]-x0, q['center'][1]]))
        else:
            moved.append(dict(q, vertices=[[v[0]-x0, v[1]] for v in q['vertices']]))
    return {'placements': moved}


def measure(data, n, output):
    """Length, density and validity on L' = ceil(length)+1 for a left-aligned layout."""
    length = length_of(data, output)
    if not output['placements'] or length <= 0:
        return dict(N=n, length=None, density=None, valid_on_Lprime=False, Lprime=None, kits=0)
    lprime = int(math.ceil(length))+1
    verdict = judge(dict(data, L=lprime), output)
    return dict(N=n, length=length, density=n*core.kit_area(data)/(length*data['W']), Lprime=lprime,
                valid_on_Lprime=bool(verdict['valid'] and verdict['n'] == n), kits=verdict['n'],
                checker_errors=verdict['errors'][:3])


def run_ps(data, n, seconds, seed, folder):
    payload = warm.invoke(strip_data(data, n), n, seconds, seed, folder/'ps', engine='release')
    return payload['output'], {k: v for k, v in payload.items() if k != 'output'}


def run_cli_slack(doc, folder, seconds, seed, slack=20):
    """Like sparrow_warm.run_cli but asks for -e seconds-slack: one long separation on ~500 items can
    overrun -e by >3 s, and a kill before final_kit.json is written loses the whole result."""
    import json as _json, os as _os, subprocess as _sp, time as _time
    folder.mkdir(parents=True, exist_ok=False)
    (folder/'input.json').write_text(_json.dumps(doc), encoding='utf8')
    env = dict(_os.environ, SPARROW_TARGET_WIDTH='0.0', SPARROW_SHRINK_STEP='0.001')
    cmd = [str(sw.EXE), '-i', 'input.json', '-e', str(max(1, int(seconds-slack))), '-c', '0', '-s', str(seed), '--workers', '3']
    t0 = _time.perf_counter()
    try:
        rc = _sp.run(cmd, cwd=folder, env=env, capture_output=True, text=True, timeout=max(2, seconds+1)).returncode
    except _sp.TimeoutExpired:
        rc = 'timeout'
    out = folder/'output'/'final_kit.json'
    return (_json.loads(out.read_text()) if out.exists() else None), dict(cli_seconds=_time.perf_counter()-t0, returncode=rc, e_seconds=int(seconds-slack))


def run_sp(data, n, seconds, seed, folder):
    result, info = run_cli_slack(sw.instance_doc(data, n), folder/'sp', seconds, seed)
    if result is None:
        return {'placements': []}, info
    if 'instance' in result:  # tolerate a nested {instance, solution} output document
        result = dict(result['instance'], solution=result['solution'])
    info['strip_width'] = result['solution']['strip_width']
    return core.crop_layout(strip_data(data, n), sw.placements_from_doc(data, result)), info


def main():
    start = time.perf_counter()
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--budget', type=float, default=120)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--engine', choices=ENGINES, required=True)
    a = p.parse_args()
    data = json.loads(Path(a.input).read_text(encoding='utf8'))
    n = json.loads((ROOT/'strip_targets.json').read_text())[Path(a.input).stem]
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    folder = out.parent/'work'
    folder.mkdir(parents=True, exist_ok=True)
    seconds = max(1, math.floor(a.budget-RESERVE-(time.perf_counter()-start)))
    metrics = dict(engine=a.engine, N=n, engine_seconds=seconds)
    output = {'placements': []}
    try:
        if a.engine in ('ps90', 'ps45', 'ps180'):
            import ps_rot
            ps_rot.patch(int(a.engine[2:]))
        if a.engine.startswith('ps'):
            output, info = run_ps(data, n, seconds, a.seed, folder)
        else:
            sw.ROT_STEP = 90.0 if a.engine == 'sp90' else None
            output, info = run_sp(data, n, seconds, a.seed, folder)
        output = left_align(data, output)
        metrics['engine_info'] = info
        metrics.update(measure(data, n, output))
    except Exception as exc:  # keep the row: a failed engine is a missing density, not a crash
        metrics.update(N=n, length=None, density=None, valid_on_Lprime=False, error=f'{type(exc).__name__}: {exc}')
    metrics['seconds'] = time.perf_counter()-start
    out.write_text(json.dumps(output, allow_nan=False, separators=(',', ':')), encoding='utf8')
    out.with_suffix('.metrics.json').write_text(json.dumps(metrics, indent=2, allow_nan=False, default=str), encoding='utf8')
    print(json.dumps({k: v for k, v in metrics.items() if k != 'engine_info'}, default=str))


if __name__ == '__main__':
    main()
