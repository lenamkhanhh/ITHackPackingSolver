"""Binary-free tests for sparrow_restart: a fake CLI script writes a scripted log.txt over time."""
import itertools
import json
from pathlib import Path
import random
import sys
import time as real_time

import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sparrow_restart as sr  # noqa: E402
import sparrow_warm as sw  # noqa: E402
import sparrow_warm3 as sw3  # noqa: E402

FAKE_CLI = r'''
import json, os, sys, time
t0 = time.perf_counter()
args = sys.argv[1:]
spec = json.load(open(os.environ['FAKE_SCENARIO']))
os.makedirs('output', exist_ok=True)
log = open(os.path.join('output', 'log.txt'), 'w', encoding='utf8')
events = [(t, 'line', s) for t, s in spec.get('lines', [])]
if spec.get('final_at') is not None:
    events.append((spec['final_at'], 'final', None))
events.sort(key=lambda e: e[0])
for t, kind, s in events:
    time.sleep(max(0.0, t-(time.perf_counter()-t0)))
    if kind == 'line':
        log.write(s+'\n'); log.flush()
    else:
        doc = json.load(open(args[args.index('-i')+1]))
        doc['solution'] = dict(strip_width=float(os.environ['SPARROW_TARGET_WIDTH']), layout=dict(placed_items=[]))
        tmp = os.path.join('output', 'tmp.json')
        json.dump(doc, open(tmp, 'w')); os.replace(tmp, os.path.join('output', 'final_kit.json'))
end = spec.get('exit_at', 60.0)
time.sleep(max(0.0, end-(time.perf_counter()-t0)))
'''


@pytest.fixture
def fake_cli(tmp_path, monkeypatch):
    script = tmp_path/'fake_cli.py'
    script.write_text(FAKE_CLI, encoding='utf8')
    monkeypatch.setattr(sr, 'CMD_PREFIX', [sys.executable, str(script)])
    monkeypatch.setattr(sr, 'POLL', 0.1)

    def scenario(spec):
        path = tmp_path/f'scenario_{real_time.time_ns()}.json'
        path.write_text(json.dumps(spec), encoding='utf8')
        monkeypatch.setenv('FAKE_SCENARIO', str(path))
        return tmp_path/f'run_{real_time.time_ns()}'
    return scenario


def sep(t, value):
    return [t, f'[INFO] [00:00:{int(t):02d}] <main> [SEP] [s:0,i:{int(t*100)}] (*) min_l: {value}']


def plateau_lines(until=30.0):
    """Improving 100K -> 45K in 1.5 s, then sub-1% gains every 0.25 s (Kaggle kit-36 pattern)."""
    lines = [sep(0.0, '100.0 K'), sep(0.5, '80.0 K'), sep(1.0, '60.0 K'), sep(1.5, '45.0 K')]
    t, v = 1.75, 44.9
    while t < until:
        lines.append(sep(t, f'{v:.1f} K'))
        t, v = t+0.25, v-0.05
    return lines


def test_parse_min_l_units():
    assert sr.parse_min_l('[SEP] [s:0,i:1504] (*) min_l: 60.1 K') == pytest.approx(60100.0)
    assert sr.parse_min_l('(*) min_l: 1.5 M') == pytest.approx(1.5e6)
    assert sr.parse_min_l('(*) min_l: 2.5K') == pytest.approx(2500.0)
    assert sr.parse_min_l('(*) min_l: 312.75') == pytest.approx(312.75)
    assert sr.parse_min_l('(*) min_l: 1e-3') == pytest.approx(1e-3)
    assert sr.parse_min_l('(*) min_l: 0.000') == 0.0
    assert sr.parse_min_l('[EXPL] feasible solution found! (width: 99.0)') is None


def test_stuck_detection_kills_on_plateau(fake_cli):
    folder = fake_cli(dict(lines=plateau_lines(), exit_at=60.0))
    t0 = real_time.perf_counter()
    result, info = sr.run_cli_stream({'x': 1}, folder, 30, 1, 100.0, 1, 1.0,
                                     stuck_min=1.5, stuck_frac=0.0, improve=0.05)
    took = real_time.perf_counter()-t0
    assert result is None and info['stop_reason'] == 'stuck'
    assert 2.5 <= info['cli_seconds'] <= 5.0  # last 5% gain at 1.5 s + T=1.5 s (+ startup)
    assert took < 8.0
    assert info['min_l']['first'] == pytest.approx(100000.0)
    assert 43000 < info['min_l']['best'] < 45000
    assert info['min_l']['n'] >= 6 and len(info['min_l']['points']) <= 12


def test_stuck_window_adapts_to_remaining_time(fake_cli):
    folder = fake_cli(dict(lines=plateau_lines(), exit_at=60.0))
    result, info = sr.run_cli_stream({'x': 1}, folder, 10, 1, 100.0, 1, 1.0,
                                     stuck_min=1.0, stuck_frac=0.5, improve=0.05)
    # plateau from ~1.5 s: stuck once t-1.5 >= 0.5*(10-t), i.e. t ~ 4.3 s (vs 2.5 s with T = stuck_min)
    assert result is None and info['stop_reason'] == 'stuck'
    assert 3.8 <= info['cli_seconds'] <= 6.5


def test_feasible_event_resets_stuck_clock(fake_cli):
    lines = plateau_lines(until=2.6)+[[2.7, '[INFO] [EXPL] feasible solution found! (width: 120.0)']]
    lines += [sep(3.0+0.25*i, '30.0 K') for i in range(40)]
    folder = fake_cli(dict(lines=lines, exit_at=60.0))
    result, info = sr.run_cli_stream({'x': 1}, folder, 30, 1, 100.0, 1, 1.0,
                                     stuck_min=1.5, stuck_frac=0.0, improve=0.05)
    assert info['stop_reason'] == 'stuck' and info['cli_seconds'] >= 4.2  # 3.0 + 1.5, not 1.5 + 1.5
    assert info['log_events'][0][0] == 'feasible'


def test_target_detection_returns_output(fake_cli):
    lines = [sep(0.2, '10.0 K'), sep(0.4, '0.000'), [0.6, '[INFO] [EXPL] feasible solution found! (width: 101.0)'],
             [0.8, '[INFO] [EXPL] target width 100.000 reached (width: 100.000)']]
    folder = fake_cli(dict(lines=lines, final_at=1.2, exit_at=60.0))
    result, info = sr.run_cli_stream({'items': []}, folder, 30, 1, 100.0, 1, 1.0,
                                     stuck_min=0.5, stuck_frac=0.0)
    assert info['stop_reason'] == 'target'
    assert result is not None and result['solution']['strip_width'] == 100.0
    assert info['cli_seconds'] < 5.0
    assert [e[0] for e in info['log_events']] == ['feasible', 'target']


def test_time_cap_kills_without_output(fake_cli):
    folder = fake_cli(dict(lines=plateau_lines(), exit_at=60.0))  # overruns -e like the Kaggle run
    result, info = sr.run_cli_stream({'x': 1}, folder, 2, 1, 100.0, 1, 1.0, stuck_min=100.0)
    assert result is None and info['stop_reason'] == 'cap'
    assert info['cli_seconds'] < 4.0


def test_clean_exit_with_final(fake_cli):
    folder = fake_cli(dict(lines=[sep(0.1, '1.0')], final_at=0.3, exit_at=0.4))
    result, info = sr.run_cli_stream({'items': []}, folder, 30, 1, 100.0, 1, 1.0)
    assert result is not None and info['stop_reason'] in ('exit', 'target')


# ---- restart policy (mocked CLI, simulated clock) ----

def tiny(L=300.0, W=20.0):
    return dict(L=L, W=W, pieces=[dict(id='sq', vertices=[[0, 0], [9, 0], [9, 9], [0, 9]], quantity=1),
                                  dict(id='tri', vertices=[[0, 0], [8, 0], [0, 6]], quantity=2)])


def shelf_doc(data, n):
    doc = sw.instance_doc(data, 0)
    doc['solution'] = dict(strip_width=0.0, layout=dict(placed_items=[]))
    for _ in range(n):
        doc = sw.append_kit(data, doc)
    return doc


class FakeTime:
    def __init__(self):
        self.offset = 0.0

    def perf_counter(self):
        return real_time.perf_counter()+self.offset

    def time_ns(self):
        return real_time.time_ns()


def mock_policy(monkeypatch, data, outcomes, cost=3.0):
    """outcomes: list of bools per CLI call (True = feasible layout returned); exhausted -> fail."""
    clock, calls = FakeTime(), []

    def fake_stream(doc, folder, seconds, seed, target, workers, shrink_step, *a):
        folder.mkdir(parents=True, exist_ok=False)
        n = doc['items'][0]['demand']//data['pieces'][0]['quantity']
        ok = outcomes.pop(0) if outcomes else False
        spent = min(float(seconds), cost)
        calls.append(dict(seconds=seconds, n=n, seed=seed, ok=ok, at=clock.offset))
        clock.offset += spent
        info = dict(cli_seconds=spent, returncode=0, stop_reason='target' if ok else 'stuck', min_l=dict(n=0))
        return (shelf_doc(data, n) if ok else None), info

    def fake_gap(d, doc, x_from=None):
        return sw.append_kit(d, doc), 0, 3, False

    monkeypatch.setattr(sr, 'run_cli_stream', fake_stream)
    monkeypatch.setattr(sr, 'gap_insert_kit', fake_gap)
    monkeypatch.setattr(sr, 'swap_kit', lambda d, doc, rng: fake_gap(d, doc))
    monkeypatch.setattr(sr, 'time', clock)
    monkeypatch.setattr(sr.core, 'baseline', lambda d: ({'placements': []}, {'n': 0, 'area_upper_bound': 20}))
    return clock, calls


def test_restart_policy_cycles_strategies(tmp_path, monkeypatch):
    data = tiny()
    clock, calls = mock_policy(monkeypatch, data, [True])  # cold N0 fits, every insertion after fails
    best, meta = sr.solve(data, budget=50, seed=1, workdir=tmp_path/'w', density=0.2)
    names = [e['strategy'] for e in meta['attempts']]
    assert names[:7] == ['cold_n0', 'append', 'reseed', 'gap', 'swap', 'cold', 'reseed']
    n0 = meta['attempts'][0]['target_n']
    assert all(e['target_n'] == n0+1 for e in meta['attempts'][1:])
    assert len({c['seed'] for c in calls}) == len(calls)  # every restart uses a fresh seed
    assert meta['n'] == n0 and sw.judge(data, best)['valid']
    assert all(e['stop_reason'] == 'stuck' and not e['fitted'] for e in meta['attempts'][1:])
    json.dumps(meta, allow_nan=False)


def test_restart_success_resets_cycle(tmp_path, monkeypatch):
    data = tiny()
    clock, calls = mock_policy(monkeypatch, data, [True, False, False, True, False])
    best, meta = sr.solve(data, budget=40, seed=1, workdir=tmp_path/'w', density=0.2)
    names = [e['strategy'] for e in meta['attempts']]
    assert names[:6] == ['cold_n0', 'append', 'reseed', 'gap', 'append', 'reseed']
    n0 = meta['attempts'][0]['target_n']
    assert meta['n'] == n0+1 and meta['attempts'][3]['fitted']
    assert meta['attempts'][4]['target_n'] == n0+2


def test_budget_respected(tmp_path, monkeypatch):
    data = tiny()
    budget = 35
    clock, calls = mock_policy(monkeypatch, data, [True], cost=7.0)
    best, meta = sr.solve(data, budget=budget, seed=1, workdir=tmp_path/'w', density=0.2)
    assert clock.offset <= budget-sr.RESERVE
    assert meta['elapsed_seconds'] <= budget
    for c in calls:  # each attempt's cap fits in what was left before the deadline
        assert c['at']+c['seconds'] <= budget-sr.RESERVE+1e-6
    assert sw.judge(data, best)['valid']


def test_swap_kit_keeps_geometry_and_adds_one_kit():
    data = tiny(L=120.0)
    doc = shelf_doc(data, 3)
    new, k, total, inside = sr.swap_kit(data, doc, random.Random(0))
    assert total == 6
    assert all(it['demand'] == 4*p['quantity'] for it, p in zip(new['items'], data['pieces']))
    items = new['solution']['layout']['placed_items']
    assert len(items) == 12
    polys = sw3.placed_polygons(data, new)
    for a, b in itertools.combinations(polys, 2):
        assert a.distance(b) >= sw3.APPEND_GAP-1e-9
    for p in polys:
        assert p.bounds[1] >= -1e-9 and p.bounds[3] <= data['W']+1e-9
        assert p.bounds[2] <= new['solution']['strip_width']+1e-9
