"""Binary-free tests for sparrow_warm3 (gap insertion geometry + mocked-CLI time accounting)."""
import itertools
import json
from pathlib import Path
import sys
import time as real_time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sparrow_warm as sw  # noqa: E402
import sparrow_warm3 as sw3  # noqa: E402


def tiny(L=60.0, W=20.0):
    return dict(L=L, W=W, pieces=[dict(id='sq', vertices=[[0, 0], [9, 0], [9, 9], [0, 9]], quantity=1),
                                  dict(id='tri', vertices=[[0, 0], [8, 0], [0, 6]], quantity=2)])


def shelf_doc(data, n):
    """Feasible hand-made sparrow doc with n kits (append_kit applied to an empty layout)."""
    doc = sw.instance_doc(data, 0)
    doc['solution'] = dict(strip_width=0.0, layout=dict(placed_items=[]))
    for _ in range(n):
        doc = sw.append_kit(data, doc)
    return doc


def check_geometry(data, doc):
    polys = sw3.placed_polygons(data, doc)
    for a, b in itertools.combinations(polys, 2):
        assert a.distance(b) >= sw3.APPEND_GAP-1e-9
    for p in polys:
        x0, y0, x1, y1 = p.bounds
        assert y0 >= -1e-9 and y1 <= data['W']+1e-9 and x0 >= -1e-9
        assert x1 <= doc['solution']['strip_width']+1e-9


def test_gap_insert_fills_band_inside_sheet():
    data = tiny()
    doc = shelf_doc(data, 1)
    new, k, total, inside = sw3.gap_insert_kit(data, doc)
    assert (k, total, inside) == (3, 3, True)
    assert len(new['solution']['layout']['placed_items']) == 6
    assert all(it['demand'] == 2*p['quantity'] for it, p in zip(new['items'], data['pieces']))
    assert new['solution']['strip_width'] <= data['L']
    check_geometry(data, new)
    out = sw.core.crop_layout(data, sw.placements_from_doc(data, new))
    v = sw.judge(data, out)
    assert v['valid'] and v['n'] == 2


def test_gap_insert_falls_back_right_when_no_space():
    data = tiny(L=30.0)
    doc = shelf_doc(data, 1)
    xmax = sw.extents(data, doc)
    new, k, total, inside = sw3.gap_insert_kit(data, doc, x_from=data['L'])  # empty band
    assert k == 0 and total == 3 and not inside
    added = new['solution']['layout']['placed_items'][3:]
    polys = sw3.placed_polygons(data, dict(solution=dict(layout=dict(placed_items=added))))
    assert all(p.bounds[0] >= max(data['L'], xmax) for p in polys)
    assert new['solution']['strip_width'] > data['L']
    check_geometry(data, new)
    wide = dict(data, L=int(new['solution']['strip_width'])+2)
    v = sw.judge(wide, sw.core.relabel(data, sw.placements_from_doc(data, new)))
    assert v['valid'] and v['n'] == 2


def test_gap_insert_partial_band():
    data = tiny(L=45.0)
    doc = shelf_doc(data, 2)
    new, k, total, inside = sw3.gap_insert_kit(data, doc)
    assert total == 3 and 0 <= k <= 3
    check_geometry(data, new)


class FakeTime:
    def __init__(self):
        self.offset = 0.0

    def perf_counter(self):
        return real_time.perf_counter()+self.offset

    def time_ns(self):
        return real_time.time_ns()


def test_solve_mocked_cli_respects_budget(tmp_path, monkeypatch):
    data = tiny()
    clock = FakeTime()
    calls = []

    def fake_run_cli(doc, folder, seconds, seed, target, workers, shrink_step):
        folder.mkdir(parents=True, exist_ok=False)
        secs = max(1, int(seconds))
        n = doc['items'][0]['demand']//data['pieces'][0]['quantity']
        calls.append(dict(seconds=secs, target=target, n=n))
        if target < data['L']:  # compression: pretend it ran the full time and changed nothing
            clock.offset += secs
            return json.loads(json.dumps(doc)), dict(cli_seconds=float(secs), returncode=0)
        clock.offset += 1.0
        res = shelf_doc(data, n)
        return res, dict(cli_seconds=1.0, returncode=0)

    monkeypatch.setattr(sw3, 'run_cli', fake_run_cli)
    monkeypatch.setattr(sw3, 'time', clock)
    # weak baseline so the mocked shelf layouts (wider than the real baseline) can fit L
    monkeypatch.setattr(sw3.core, 'baseline', lambda d: ({'placements': []}, {'n': 0, 'area_upper_bound': 9}))
    budget = 30
    best, meta = sw3.solve(data, budget=budget, seed=1, workdir=tmp_path/'w', density=0.2,
                           compress_seconds=4, gap_insert=True)
    v = sw.judge(data, best)
    assert v['valid'] and v['n'] >= meta['baseline_n']
    assert meta['elapsed_seconds'] <= budget
    assert clock.offset <= budget-sw3.RESERVE  # simulated CLI time stays inside the deadline
    assert any(c['target'] == sw3.COMPRESS_TARGET for c in calls)
    assert meta['attempts'][0]['mode'] == 'cold'
    assert any('compress_width' in e for e in meta['attempts'])
    assert any(e.get('mode') == 'warm_gap' and 'gap_inserted' in e for e in meta['attempts'])
    json.dumps(meta, allow_nan=False)


def test_solve_mocked_cli_flags_off_matches_v2_modes(tmp_path, monkeypatch):
    data = tiny()

    def fake_run_cli(doc, folder, seconds, seed, target, workers, shrink_step):
        assert target == data['L']
        n = doc['items'][0]['demand']//data['pieces'][0]['quantity']
        return shelf_doc(data, n), dict(cli_seconds=0.0, returncode=0)

    monkeypatch.setattr(sw3, 'run_cli', fake_run_cli)
    best, meta = sw3.solve(data, budget=20, seed=1, workdir=tmp_path/'w')
    assert sw.judge(data, best)['valid']
    assert {e['mode'] for e in meta['attempts']} <= {'cold', 'warm'}
    assert not any('compress_width' in e or 'gap_inserted' in e for e in meta['attempts'])
