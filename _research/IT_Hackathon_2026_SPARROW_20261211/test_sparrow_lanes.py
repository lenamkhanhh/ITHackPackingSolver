"""Light local tests for the lane decomposition (no Linux binary: run_cli is mocked)."""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sparrow_lanes as sl  # noqa: E402

TRAIN = Path('D:/Code/Code/AIO/Code/ZaloAIC/_research/IT_Hackathon_2026_20261205/sources/ITHackathon/train')


def strap(length, thick, tilt=0.0):
    v = np.array([[0, 0], [length, 0], [length, thick], [0, thick]], dtype=float)
    return sl.core.transform(v, tilt, (0, 0)).tolist()


def toy():
    return dict(L=600, W=150, pieces=[
        dict(id='band', vertices=strap(250, 12, 17.0), quantity=2),
        dict(id='thin', vertices=strap(120, 5, -33.0), quantity=1),
        dict(id='sq', vertices=[[0, 0], [30, 0], [30, 30], [0, 30]], quantity=1),
        dict(id='tri', vertices=[[0, 0], [25, 0], [0, 20]], quantity=1)])


def shelf_cli(doc, folder, seconds, seed, target, workers, shrink_step):
    """Mock sparrow: shelf-pack all demanded items at angle 0/90 inside strip_height."""
    H, placed, x, y, col = doc['strip_height'], [], 0.0, 0.0, 0.0
    for item in doc['items']:
        a = np.asarray(item['shape']['data'], dtype=float)
        for _ in range(item['demand']):
            for ang in (0.0, 90.0):
                v = sl.core.transform(a, ang, (0, 0))
                lo, hi = v.min(axis=0), v.max(axis=0)
                if hi[1]-lo[1] <= H:
                    break
            h, w = hi[1]-lo[1], hi[0]-lo[0]
            if y+h > H:
                x, y, col = x+col+2.0, 0.0, 0.0
            placed.append(dict(item_id=item['id'], transformation=dict(rotation=ang, translation=[x-lo[0], y-lo[1]])))
            y, col = y+h+2.0, max(col, w)
    doc = json.loads(json.dumps(doc))
    doc['solution'] = dict(strip_width=x+col, layout=dict(placed_items=placed))
    return doc, dict(cli_seconds=0.0, returncode=0)


def test_classification_finds_tilted_straps():
    s = sl.classify(toy(), aspect=8)
    assert sorted(v['id'] for v in s.values()) == ['band', 'thin']
    for v in s.values():
        assert abs(v['thickness']-{'band': 12, 'thin': 5}[v['id']]) < 1e-6


def test_lanes_for_several_n_pass_checker_and_respect_height():
    data = toy()
    s = sl.classify(data, 8)
    lane_data = dict(data, pieces=[p for i, p in enumerate(data['pieces']) if i in s])
    ls = sl.classify(lane_data, 8)
    for n in (1, 3, 6):
        band, lanes = sl.plan_lanes(lane_data, ls, n)
        out = sl.core.relabel(lane_data, sl.lane_placements(lane_data, ls, lanes))
        v = sl.judge(lane_data, out)
        assert v['valid'] and v['n'] == n, v['errors'][:2]
        ys = [min(pt[1] for pt in q['vertices']) for q in out['placements']]
        assert min(ys) >= data['W']-band-1e-6
    assert sl.plan_lanes(lane_data, ls, 200) is None


def test_thin_pieces_stack_in_one_lane():
    data = dict(L=400, W=100, pieces=[dict(id='a', vertices=strap(200, 20), quantity=1),
                                      dict(id='b', vertices=strap(150, 8), quantity=2)])
    s = sl.classify(data, 8)
    band, lanes = sl.plan_lanes(data, s, 1)
    assert len(lanes) == 1 and abs(band-20) < 1e-6 and len(lanes[0]['rows']) == 2
    assert sl.judge(data, sl.core.relabel(data, sl.lane_placements(data, s, lanes)))['valid']


def test_combined_lanes_plus_mocked_nest(tmp_path, monkeypatch):
    data = toy()
    s = sl.classify(data, 8)
    band, _ = sl.plan_lanes(data, s, 4)
    sub = sl.sub_instance(data, s, data['W']-band-sl.LANE_GAP)
    nest = sl.core.shelf_pack(sub, 4, 0)
    out = sl.combine(data, s, nest['placements'], 4)
    v = sl.judge(data, out)
    assert v['valid'] and v['n'] == 4
    monkeypatch.setattr(sl.sw, 'run_cli', shelf_cli)
    best, meta = sl.solve(data, budget=30, seed=1, workdir=tmp_path/'w', aspect=8)
    assert sl.judge(data, best)['valid'] and meta['n'] >= meta['baseline_n']
    assert any(a['mode'].startswith('lanes') for a in meta['attempts'])
    assert meta['elapsed_seconds'] <= 30


def test_solve_survives_failed_cli(tmp_path, monkeypatch):
    monkeypatch.setattr(sl.sw, 'run_cli', lambda *a, **k: (None, dict(cli_seconds=0.0, returncode=1)))
    best, meta = sl.solve(toy(), budget=30, workdir=tmp_path/'w')
    assert sl.judge(toy(), best)['valid'] and meta['n'] >= meta['baseline_n']


def test_classification_on_real_train_files():
    for name in ('set_000000.json', 'set_000001.json', 'set_000002.json'):
        data = json.loads((TRAIN/name).read_text())
        s = sl.classify(data, 8)
        print(name, len(data['pieces']), {v['id']: (round(v['length']), round(v['thickness'], 1), round(v['aspect'], 1))
                                          for v in s.values()})
        for v in s.values():
            assert v['aspect'] >= 8 and v['length'] <= data['L']
        if s:
            band, lanes = sl.plan_lanes(data, s, 1)
            ld = dict(data, pieces=[p for i, p in enumerate(data['pieces']) if i in s])
            ls = sl.classify(ld, 8)
            out = sl.core.relabel(ld, sl.lane_placements(ld, ls, sl.plan_lanes(ld, ls, 1)[1]))
            assert sl.judge(ld, out)['valid']
