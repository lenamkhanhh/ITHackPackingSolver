"""Controller tests for sparrow_knap.py with a fake binary (no Rust needed, runs on Windows).

The fake (written to tmp_path as a .py file, launched through sys.executable) imitates the
knapsack CLI contract: it reads the env vars, writes output/best_kits.json atomically for growing
kit counts, and then exits, hangs, or writes an invalid layout depending on FAKE_MODE.
"""
import json
from pathlib import Path
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sparrow_knap as sk  # noqa: E402

FAKE = r'''
import json, os, sys, time
from pathlib import Path
args = sys.argv[1:]
inst = json.loads(Path(args[args.index('-i')+1]).read_text())
out = Path('output'); out.mkdir(exist_ok=True)
(out/'env.json').write_text(json.dumps({k: os.environ.get(k) for k in
    ('SPARROW_KNAPSACK', 'SPARROW_TARGET_WIDTH', 'SPARROW_KIT_DEMAND', 'SPARROW_START_KITS')} | {'args': args,
    'demand': [it['demand'] for it in inst['items']]}))
mode = os.environ.get('FAKE_MODE', 'exit')
pitch = 10.5  # 9 mm square column + 1.5 mm gap; triangle above the square

def layout(kits, overlap=False):
    placed = []
    for k in range(kits):
        x = 0.0 if overlap else k*pitch
        placed.append(dict(item_id=0, transformation=dict(rotation=0.0, translation=[x, 0.0])))
        placed.append(dict(item_id=1, transformation=dict(rotation=0.0, translation=[x, 10.5])))
    return placed

def write(kits, overlap=False):
    doc = dict(kits=kits, n_items=2*kits, elapsed_sec=0.0, strip_width=float(os.environ['SPARROW_TARGET_WIDTH']),
               solution=dict(strip_width=float(os.environ['SPARROW_TARGET_WIDTH']), density=0.5, run_time_sec=0,
                             layout=dict(container_id=0, density=0.5, placed_items=layout(kits, overlap))))
    tmp = out/'best_kits.json.tmp'
    tmp.write_text(json.dumps(doc))
    os.replace(tmp, out/'best_kits.json')

for kits in range(1, 4):
    write(kits)
    time.sleep(0.4)
if mode == 'invalid':
    write(5, overlap=True)
    time.sleep(0.4)
elif mode == 'partial':
    (out/'best_kits.json').write_text('{"kits": 9, "solu')
    time.sleep(0.6)
    write(4)
    time.sleep(0.4)
elif mode == 'hang':
    time.sleep(1000)
'''


def tiny():
    return dict(L=60, W=20, pieces=[dict(id='sq', vertices=[[0, 0], [9, 0], [9, 9], [0, 9]], quantity=1),
                                    dict(id='tri', vertices=[[0, 0], [8, 0], [0, 6]], quantity=1)])


@pytest.fixture
def fake(tmp_path, monkeypatch):
    exe = tmp_path/'fake_knap.py'
    exe.write_text(FAKE, encoding='utf8')
    monkeypatch.setattr(sk, 'EXE', exe)
    # An empty baseline lets the fake's layouts become the incumbent.
    monkeypatch.setattr(sk.core, 'baseline', lambda data: ({'placements': []}, {'n': 0, 'area_upper_bound': 11}))
    return exe


def run(tmp_path, monkeypatch, mode, budget=20.0):
    monkeypatch.setenv('FAKE_MODE', mode)
    return sk.solve(tiny(), budget=budget, seed=7, workdir=tmp_path/'w', workers=2)


def test_contract_env_and_args(tmp_path, monkeypatch, fake):
    _, meta = run(tmp_path, monkeypatch, 'exit')
    env = json.loads((tmp_path/'w'/'output'/'env.json').read_text())
    assert env['SPARROW_KNAPSACK'] == '1'
    assert float(env['SPARROW_TARGET_WIDTH']) == 60.0
    assert env['SPARROW_KIT_DEMAND'] == '0:1,1:1'
    assert int(env['SPARROW_START_KITS']) == meta['start_kits'] >= 1
    assert env['demand'] == [11, 11]  # imported demand = area upper bound kits
    a = env['args']
    assert a[a.index('-c')+1] == '0' and a[a.index('-s')+1] == '7' and a[a.index('--workers')+1] == '2'
    assert int(a[a.index('-e')+1]) <= 20-sk.RESERVE


def test_takes_best_valid_layout(tmp_path, monkeypatch, fake):
    best, meta = run(tmp_path, monkeypatch, 'exit')
    v = sk.judge(tiny(), best)
    assert v['valid'] and v['n'] == 3 == meta['n']
    assert meta['returncode'] == 0
    assert [e['kits'] for e in meta['events']][-1] == 3


def test_invalid_layout_never_replaces_incumbent(tmp_path, monkeypatch, fake):
    best, meta = run(tmp_path, monkeypatch, 'invalid')
    assert sk.judge(tiny(), best)['n'] == 3
    bad = [e for e in meta['events'] if e['kits'] == 5]
    assert bad and not bad[0]['validation']['valid'] and bad[0]['incumbent_n'] == 3


def test_partial_file_is_retried(tmp_path, monkeypatch, fake):
    best, meta = run(tmp_path, monkeypatch, 'partial')
    assert sk.judge(tiny(), best)['n'] == 4
    assert all(e['kits'] != 9 for e in meta['events'])


def test_hanging_binary_is_killed_before_deadline(tmp_path, monkeypatch, fake):
    t0 = time.perf_counter()
    best, meta = run(tmp_path, monkeypatch, 'hang', budget=14.0)
    elapsed = time.perf_counter()-t0
    assert meta['returncode'] == 'killed'
    assert 14.0-sk.RESERVE-0.5 <= elapsed < 14.0-sk.RESERVE+3
    assert sk.judge(tiny(), best)['n'] == 3


def test_stale_output_is_ignored(tmp_path, monkeypatch, fake):
    stale = tmp_path/'w'/'output'
    stale.mkdir(parents=True)
    (stale/'best_kits.json').write_text(json.dumps(dict(kits=99, solution={})))
    monkeypatch.setenv('FAKE_MODE', 'exit')
    best, meta = sk.solve(tiny(), budget=20.0, seed=1, workdir=tmp_path/'w', workers=1)
    assert all(e['kits'] != 99 for e in meta['events']) and meta['n'] == 3


def test_missing_binary_falls_back_to_baseline(tmp_path, monkeypatch):
    monkeypatch.setattr(sk, 'EXE', tmp_path/'nope.py')
    best, meta = sk.solve(tiny(), budget=15.0, seed=1, workdir=tmp_path/'w', workers=1)
    v = sk.judge(tiny(), best)
    assert v['valid'] and meta['n'] == meta['baseline_n'] and meta['events'] == []
