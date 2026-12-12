"""Kaggle-side qualification for the Sparrow ladder (not run on the laptop)."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sparrow_ladder as sl  # noqa: E402
import bench  # noqa: E402


def tiny(L=60.0, W=20.0):
    sq = [[0, 0], [9, 0], [9, 9], [0, 9]]
    tri = [[0, 0], [8, 0], [0, 6]]
    return dict(L=L, W=W, pieces=[dict(id='sq', vertices=sq, quantity=1), dict(id='tri', vertices=tri, quantity=2)])


def test_worker_fits_and_stops_early(tmp_path):
    data = tiny()
    out = tmp_path/'w.json'
    proc = subprocess.run([sys.executable, str(ROOT/'sparrow_ladder.py'), 'worker', '--input', str(_dump(tmp_path, data)),
                           '--output', str(out), '--target', '2', '--seconds', '20', '--seed', '1', '--workers', '2'],
                          capture_output=True, text=True, timeout=40)
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(out.read_text())
    assert payload['success'] and payload['strip_width'] <= data['L']
    assert payload['worker_seconds'] < 15  # early stop, not the full time cap
    verdict = sl.judge(data, payload['output'])
    assert verdict['valid'] and verdict['n'] == 2


def test_solve_never_worse_than_baseline_and_valid(tmp_path):
    data = tiny()
    best, meta = sl.solve(data, budget=25, seed=3, workdir=tmp_path/'w')
    verdict = sl.judge(data, best)
    assert verdict['valid'] and verdict['n'] >= meta['baseline_n']
    assert meta['elapsed_seconds'] <= 25
    assert verdict['n'] <= meta['area_upper_bound']


def test_crop_when_strip_too_long(tmp_path):
    data = tiny(L=30.0)  # forces worker deadline + crop fallback for a large target
    out = tmp_path/'w.json'
    subprocess.run([sys.executable, str(ROOT/'sparrow_ladder.py'), 'worker', '--input', str(_dump(tmp_path, data)),
                    '--output', str(out), '--target', '6', '--seconds', '6', '--seed', '1', '--workers', '2'],
                   capture_output=True, text=True, timeout=30, check=True)
    payload = json.loads(out.read_text())
    assert not payload['success']
    if payload['output'] is not None:
        assert sl.judge(data, payload['output'])['valid']


def test_bench_inputs_match_frozen_plan():
    assert len(bench.cases('main')) == 36 and len(bench.cases('dev')) == 4


def test_real_input_short_run(tmp_path):
    case = bench.cases('dev')[0]
    data = json.loads(Path(case['path']).read_text())
    best, meta = sl.solve(data, budget=40, seed=42, workdir=tmp_path/'w')
    verdict = sl.judge(data, best)
    assert verdict['valid'] and verdict['n'] >= meta['baseline_n']
    (ROOT/'qualification').mkdir(exist_ok=True)
    (ROOT/'qualification'/'real_short_run.json').write_text(json.dumps(
        {k: v for k, v in meta.items()}, indent=2, default=str))


def _dump(tmp_path, data):
    p = tmp_path/'in.json'
    p.write_text(json.dumps(data))
    return p
