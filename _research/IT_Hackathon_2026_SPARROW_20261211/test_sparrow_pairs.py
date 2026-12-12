"""Local (Windows-safe) tests for sparrow_pairs; the sparrow CLI is mocked."""
import json
from pathlib import Path
import sys

from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sparrow_pairs as sp  # noqa: E402

L_SHAPE = [[0, 0], [10, 0], [10, 2], [2, 2], [2, 5], [0, 5]]


def l_data(L=60.0, W=20.0):
    return dict(L=L, W=W, pieces=[dict(id='L', vertices=L_SHAPE, quantity=2),
                                  dict(id='sq', vertices=[[0, 0], [4, 0], [4, 4], [0, 4]], quantity=1)])


def pair_meta(data):
    candidates, _ = sp.find_pairs(data, 0.08, 5.0)
    return sp.match(data, candidates)


def placed_pair_pieces(data, m, rotation, translation):
    doc = {'solution': {'layout': {'placed_items': [
        dict(item_id=0, transformation=dict(rotation=rotation, translation=translation))]}}}
    return sp.placements_from_doc(data, [m], doc)


def test_interlocking_l_pair_found_and_contained():
    data = l_data()
    meta = pair_meta(data)
    pairs = [m for m in meta if m['kind'] == 'pair']
    assert pairs and pairs[0]['a'] == pairs[0]['b'] == 0 and pairs[0]['count'] == 1
    m = pairs[0]
    assert m['gain'] >= 0.08 and m['rotation'] == 180.0
    a = Polygon(L_SHAPE)
    b = Polygon(sp.core.transform(L_SHAPE, m['rotation'], m['translation']))
    shape = Polygon(m['shape'])
    assert shape.is_valid and shape.exterior.is_ccw
    assert shape.contains(a) and shape.contains(b)
    assert a.distance(b) >= 1.0
    assert any(x['kind'] == 'single' and x['a'] == 1 and x['count'] == 1 for x in meta)


def test_decode_round_trip_passes_checker():
    data = l_data()
    m = [x for x in pair_meta(data) if x['kind'] == 'pair'][0]
    # Rotate the super-item by 37 deg and move it so it sits inside a small sheet.
    v = sp.core.transform(m['shape'], 37.0, (0, 0))
    t = [5.0 - float(v[:, 0].min()), 5.0 - float(v[:, 1].min())]
    placed = placed_pair_pieces(data, m, 37.0, t)
    placed.append({'piece_id': 'sq', 'vertices': [[1, 1], [5, 1], [5, 5], [1, 5]]})
    # Put the square well away from the pair: shift pair right of x=8.
    placed[0]['vertices'] = [[x + 8, y] for x, y in placed[0]['vertices']]
    placed[1]['vertices'] = [[x + 8, y] for x, y in placed[1]['vertices']]
    out = sp.core.relabel(data, placed)
    verdict = sp.judge(dict(data, L=40.0, W=30.0), out)
    assert verdict['valid'] and verdict['n'] == 1, verdict['errors']


def test_two_super_items_at_sep_keep_pieces_apart():
    data = l_data()
    m = [x for x in pair_meta(data) if x['kind'] == 'pair'][0]
    s1 = Polygon(m['shape'])
    xmin, _, xmax, _ = s1.bounds
    t2 = [xmax - xmin + sp.SEP, 0.0]  # second item 1.001 right of the first along x
    assert Polygon(sp.core.transform(m['shape'], 0.0, t2)).distance(s1) >= sp.SEP - 1e-9
    p1 = placed_pair_pieces(data, m, 0.0, [0.0, 0.0])
    p2 = placed_pair_pieces(data, m, 0.0, t2)
    for a in p1:
        for b in p2:
            assert Polygon(a['vertices']).distance(Polygon(b['vertices'])) >= 1.0


def _mock_cli(data, meta, calls):
    def fake(doc, folder, seconds, seed, target, workers, shrink_step):
        calls.append(dict(mode='warm' if 'solution' in doc else 'cold', seconds=seconds))
        if 'solution' not in doc:
            empty = json.loads(json.dumps(doc))
            for it in empty['items']:
                it['demand'] = 0
            kits = doc['items'][0]['demand'] // meta[0]['count']
            doc = sp.append_kits(data, meta, dict(empty, solution={'layout': {'placed_items': []}}), kits)
        else:
            doc = json.loads(json.dumps(doc))
        return doc, dict(cli_seconds=0.0, returncode=0)
    return fake


def test_solve_with_mocked_cli(tmp_path, monkeypatch):
    data = l_data(L=200.0, W=20.0)
    meta = pair_meta(data)
    calls = []
    monkeypatch.setattr(sp, 'run_cli', _mock_cli(data, meta, calls))
    best, metrics = sp.solve(data, budget=30, seed=1, workdir=tmp_path / 'w')
    verdict = sp.judge(data, best)
    assert verdict['valid'] and verdict['n'] >= metrics['baseline_n']
    assert metrics['pairs'] and metrics['pairs'][0]['a'] == 'L'
    assert calls and calls[0]['mode'] == 'cold'
    assert any(e.get('validation', {}).get('valid') for e in metrics['attempts'])
    assert metrics['elapsed_seconds'] <= 30


def test_solve_survives_missing_output(tmp_path, monkeypatch):
    data = l_data()
    monkeypatch.setattr(sp, 'run_cli', lambda *a, **k: (None, dict(cli_seconds=0.0, returncode=1)))
    best, metrics = sp.solve(data, budget=14, seed=1, workdir=tmp_path / 'w')
    assert sp.judge(data, best)['valid'] and metrics['n'] == metrics['baseline_n']
