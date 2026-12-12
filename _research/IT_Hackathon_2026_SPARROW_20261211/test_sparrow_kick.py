"""Binary-free tests for sparrow_kick: mocked CLI, simulated clock, shapely feasibility checks."""
import itertools
import json
from pathlib import Path
import random
import sys
import time as real_time

import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sparrow_kick as sk  # noqa: E402
import sparrow_warm as sw  # noqa: E402
import sparrow_warm3 as sw3  # noqa: E402


def tiny(L=300.0, W=20.0):
    return dict(L=L, W=W, pieces=[dict(id='sq', vertices=[[0, 0], [9, 0], [9, 9], [0, 9]], quantity=1),
                                  dict(id='tri', vertices=[[0, 0], [8, 0], [0, 6]], quantity=2)])


def shelf_doc(data, n):
    doc = sw.instance_doc(data, 0)
    doc['solution'] = dict(strip_width=0.0, layout=dict(placed_items=[]))
    for _ in range(n):
        doc = sw.append_kit(data, doc)
    return doc


def tight_doc(data):
    """Hand-made layout whose neighbours sit exactly SEP (+tiny) apart, incl. a vertical stack."""
    doc = sw.instance_doc(data, 2)
    s = sk.SEP+1e-6
    placed = [dict(item_id=0, transformation=dict(rotation=0.0, translation=[0.0, 0.0])),
              dict(item_id=0, transformation=dict(rotation=0.0, translation=[9.0+s, 0.0])),
              dict(item_id=1, transformation=dict(rotation=0.0, translation=[0.0, 9.0+s])),
              dict(item_id=1, transformation=dict(rotation=90.0, translation=[2*(9.0+s)+6.0, 0.0])),
              dict(item_id=1, transformation=dict(rotation=0.0, translation=[9.0+s, 9.0+s])),
              dict(item_id=1, transformation=dict(rotation=180.0, translation=[2*(9.0+s)+8.0, 20.0-s]))]
    doc['solution'] = dict(strip_width=40.0, layout=dict(placed_items=placed))
    return doc


def assert_feasible(data, doc):
    polys = sw3.placed_polygons(data, doc)
    for a, b in itertools.combinations(polys, 2):
        assert a.distance(b) >= sk.SEP-1e-9
    for p in polys:
        assert p.bounds[0] >= -1e-9 and p.bounds[1] >= -1e-9 and p.bounds[3] <= data['W']+1e-9


@pytest.mark.parametrize('eps', [0.01, 0.02])
@pytest.mark.parametrize('rotate', [False, True])
def test_kicked_layout_is_feasible(eps, rotate):
    data = tiny(L=60.0)
    doc = tight_doc(data)
    assert_feasible(data, doc)
    kicked, used, rotated = sk.kick_layout(data, doc, eps, random.Random(3), rotate=rotate)
    assert kicked is not None and used == eps
    assert_feasible(data, kicked)
    old = sw3.placed_polygons(data, doc)
    new = sw3.placed_polygons(data, kicked)
    for a, b in zip(old, new):  # shapes keep their area; y-extent unchanged without rotation
        assert b.area == pytest.approx(a.area)
        if not rotate:
            assert b.bounds[1] == pytest.approx(a.bounds[1]) and b.bounds[3] == pytest.approx(a.bounds[3])
    assert max(p.bounds[2] for p in new) > max(p.bounds[2] for p in old)  # wider than before
    if not rotate:
        assert rotated == 0
    assert kicked['solution']['strip_width'] >= max(p.bounds[2] for p in new)
    # appending kit N+1 to the kicked layout is still feasible
    warm = sw.append_kit(data, kicked)
    assert_feasible(data, warm)
    assert all(it['demand'] == 3*p['quantity'] for it, p in zip(warm['items'], data['pieces']))


def test_kick_on_shelf_layout_rotates_some_pieces():
    data = tiny()
    doc = shelf_doc(data, 6)
    kicked, used, rotated = sk.kick_layout(data, doc, 0.02, random.Random(0), rotate=True)
    assert kicked is not None and rotated > 0
    assert_feasible(data, kicked)


def test_rotation_switch_rewrites_orientations_only():
    data = tiny()
    data['pieces'].append(dict(id='disc', radius=2.0, quantity=1))
    doc = sw.instance_doc(data, 2)
    doc = sk.set_rotation(data, doc, 90.0)
    doc['solution'] = dict(strip_width=50.0, layout=dict(placed_items=[
        dict(item_id=0, transformation=dict(rotation=90.0, translation=[9.0, 0.0]))]))
    for late, spec in ((0.0, {'mode': 'continuous'}), (45.0, {'mode': 'stepped', 'step': 45.0})):
        new = sk.set_rotation(data, doc, late)
        for a, b in zip(doc['items'], new['items']):
            if 'radius' in data['pieces'][a['id']]:
                assert b['orientation'] == a['orientation']  # circles stay discrete [0]
            else:
                assert a['orientation']['rotation'] == {'mode': 'stepped', 'step': 90.0}
                assert b['orientation']['rotation'] == spec
            assert {k: v for k, v in a.items() if k != 'orientation'} == {k: v for k, v in b.items() if k != 'orientation'}
        assert {k: v for k, v in doc.items() if k != 'items'} == {k: v for k, v in new.items() if k != 'items'}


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
    monkeypatch.setattr(sw, 'ROT_STEP', sw.ROT_STEP)  # restored after the test

    def fake_stream(doc, folder, seconds, seed, target, workers, shrink_step, *a):
        folder.mkdir(parents=True, exist_ok=False)
        n = doc['items'][0]['demand']//data['pieces'][0]['quantity']
        ok = outcomes.pop(0) if outcomes else False
        spent = min(float(seconds), cost)
        calls.append(dict(seconds=seconds, n=n, seed=seed, ok=ok, at=clock.offset,
                          rotation=doc['items'][0]['orientation']['rotation'], doc=doc))
        clock.offset += spent
        info = dict(cli_seconds=spent, returncode=0, stop_reason='target' if ok else 'stuck', min_l=dict(n=0))
        out = None
        if ok:
            out = shelf_doc(data, n)
            for a, b in zip(out['items'], doc['items']):
                a['orientation'] = b['orientation']
        return out, info

    monkeypatch.setattr(sk, 'run_cli_stream', fake_stream)
    monkeypatch.setattr(sk, 'time', clock)
    monkeypatch.setattr(sk.core, 'baseline', lambda d: ({'placements': []}, {'n': 0, 'area_upper_bound': 20}))
    return clock, calls


def test_strategy_cycle_order(tmp_path, monkeypatch):
    data = tiny()
    clock, calls = mock_policy(monkeypatch, data, [True])  # cold N0 fits, every insertion after fails
    best, meta = sk.solve(data, budget=200, seed=1, workdir=tmp_path/'w', density=0.2, switch_frac=0.99)
    names = [e['strategy'] for e in meta['attempts']]
    assert names[:9] == ['cold_n0', 'append', 'rotswitch', 'kick1', 'kick2', 'cold', 'retry', 'kick1', 'kick2']
    rot = [e['rotation'] for e in meta['attempts']]
    assert rot[:3] == ['stepped90', 'stepped90', 'continuous'] and set(rot[2:]) == {'continuous'}
    assert calls[0]['rotation'] == {'mode': 'stepped', 'step': 90.0}
    assert calls[2]['rotation'] == {'mode': 'continuous'}
    eps = {e['strategy']: e['eps'] for e in meta['attempts'][:5]}
    assert eps['kick1'] == 0.01 and eps['kick2'] == 0.02 and eps['append'] is None
    assert meta['rotation_switch'] == dict(index=2, reason='failed_insertion')
    n0 = meta['attempts'][0]['target_n']
    assert all(e['target_n'] == n0+1 for e in meta['attempts'][1:])
    assert len({c['seed'] for c in calls}) == len(calls)
    for c in calls[1:]:
        if 'solution' in c['doc']:
            assert_feasible(dict(data, L=1e9), c['doc'])  # every warm start handed to the CLI is feasible
    assert all(e['stop_reason'] == 'stuck' and not e['fitted'] for e in meta['attempts'][1:])
    assert meta['n'] == n0 and sw.judge(data, best)['valid']
    json.dumps(meta, allow_nan=False)


def test_late_45_and_time_switch(tmp_path, monkeypatch):
    data = tiny()
    clock, calls = mock_policy(monkeypatch, data, [True, True, True, False], cost=10.0)
    best, meta = sk.solve(data, budget=100, seed=1, workdir=tmp_path/'w', density=0.2,
                          rot_late=45.0, switch_frac=0.25)
    att = meta['attempts']
    # t=0,10,20 run stepped 90; switch by time at t=30 (>= 0.25*100) before the 4th attempt
    assert [e['rotation'] for e in att[:4]] == ['stepped90']*3+['stepped45']
    assert meta['rotation_switch'] == dict(index=3, reason='time')
    names = [e['strategy'] for e in att]
    assert names[:6] == ['cold_n0', 'append', 'append', 'append', 'kick1', 'kick2']  # rotswitch skipped once switched
    kick = att[4]
    assert kick['kick_rotated'] == 0  # stepped 45 late mode: no free rotations


def test_budget_respected(tmp_path, monkeypatch):
    data = tiny()
    budget = 120
    clock, calls = mock_policy(monkeypatch, data, [True], cost=7.0)
    best, meta = sk.solve(data, budget=budget, seed=1, workdir=tmp_path/'w', density=0.2)
    assert clock.offset <= budget-sk.RESERVE
    assert meta['elapsed_seconds'] <= budget
    for c in calls:  # each attempt's cap fits in what was left before the deadline
        assert c['at']+c['seconds'] <= budget-sk.RESERVE+1e-6
    assert sw.judge(data, best)['valid']
