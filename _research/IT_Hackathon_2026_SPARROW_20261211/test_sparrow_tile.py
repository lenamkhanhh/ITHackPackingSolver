"""Local (no sparrow binary) tests for the tiling seed: geometry, doc round-trip, mocked solve."""
import json
from pathlib import Path
import sys

import numpy as np
from shapely.geometry import Point, Polygon

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sparrow_tile as st  # noqa: E402

sw, core = st.sw, st.core


def tiny(L=80.0, W=20.0):
    return dict(L=L, W=W, pieces=[dict(id='sq', vertices=[[0, 0], [9, 0], [9, 9], [0, 9]], quantity=1),
                                  dict(id='tri', vertices=[[0, 0], [8, 0], [0, 6]], quantity=2),
                                  dict(id='c', radius=2.0, quantity=1)])


def tile_result(data, H, shift=(5.0, 3.0)):
    """Hand-made one-kit tile (width 33.5, height 9), shifted to exercise normalisation."""
    sx, sy = shift
    items = [(0, 0.0, (0, 0)), (1, 0.0, (10.5, 0)), (1, 180.0, (28, 6)), (2, 0.0, (31.5, 2))]
    doc = sw.instance_doc(data, 1)
    doc['strip_height'] = H
    doc['solution'] = dict(strip_width=40.0, layout=dict(container_id=0, placed_items=[
        dict(item_id=i, transformation=dict(rotation=a, translation=[x+sx, y+sy])) for i, a, (x, y) in items]))
    return doc


def test_replicated_tiles_pass_checker():
    data = tiny()
    H = (data['W']-st.TILE_GAP)/2
    tile, w, h = st.tile_from_result(data, tile_result(data, H))
    assert abs(w-33.5) < 1e-9 and abs(h-9) < 1e-9
    per_row = st.tiles_per_row(data['L'], w)
    assert per_row == 2
    placed = st.replicate(tile, w, H, per_row, 2)
    out = core.relabel(data, sw.placements_from_doc(data, dict(solution=dict(layout=dict(placed_items=placed)))))
    v = st.judge(data, out)
    assert v['valid'], v['errors']
    assert v['n'] == per_row*2*1 == 4
    shapes = [Point(q['center']).buffer(2.0, 256) if 'center' in q else Polygon(q['vertices']) for q in out['placements']]
    gaps = [a.distance(b) for i, a in enumerate(shapes) for b in shapes[i+1:]]
    assert min(gaps) >= core.SAFE_GAP-1e-3  # circle buffer is a polygon approximation


def test_warm_doc_round_trip():
    data = tiny()
    H = (data['W']-st.TILE_GAP)/2
    tile, w, _ = st.tile_from_result(data, tile_result(data, H))
    placed = st.replicate(tile, w, H, 2, 2)
    doc = json.loads(json.dumps(st.warm_doc(data, placed, 4)))
    assert doc['solution']['strip_width'] <= data['L']
    assert abs(doc['solution']['strip_width']-(2*w+st.TILE_GAP)) < 1e-9
    assert all(item['demand'] == 4*p['quantity'] for item, p in zip(doc['items'], data['pieces']))
    got = sw.placements_from_doc(data, doc)
    assert len(got) == len(placed)
    for q, it in zip(got, placed):
        p = data['pieces'][it['item_id']]
        tr = it['transformation']
        if 'radius' in p:
            assert np.allclose(q['center'], tr['translation'])
        else:
            assert np.allclose(q['vertices'], core.transform(p['vertices'], tr['rotation'], tr['translation']))
    appended = sw.append_kit(data, doc)  # warm loop input is accepted by sparrow_warm's helper
    assert len(appended['solution']['layout']['placed_items']) == len(placed)+4


def test_solve_with_mocked_cli(tmp_path, monkeypatch):
    data = tiny()
    calls = []

    def fake_run_cli(doc, folder, seconds, seed, target, workers, shrink_step):
        calls.append((target, seconds))
        if target == 0.0:
            return tile_result(data, doc['strip_height']), dict(cli_seconds=0.0, returncode=0)
        return None, dict(cli_seconds=0.0, returncode=1)

    monkeypatch.setattr(sw, 'run_cli', fake_run_cli)
    best, meta = st.solve(data, budget=16, seed=1, workdir=tmp_path/'w', workers=1, tile_share=0.5)
    v = st.judge(data, best)
    assert v['valid'] and v['n'] >= max(meta['baseline_n'], meta['chosen']['kits'])
    # k=1,r=2 gives 4 kits; k=1,r=1 gives 2; larger k reuse the one-kit mock so their kit count mismatches
    assert meta['chosen']['k'] == 1 and meta['chosen']['r'] == 2 and meta['chosen']['kits'] == 4
    assert meta['attempts'] and meta['attempts'][0]['mode'] == 'warm' and meta['attempts'][0]['target_n'] == 5
    assert meta['elapsed_seconds'] <= 16
    assert all(t == 0.0 for t, _ in calls[:-1]) and calls[-1][0] == data['L']


if __name__ == '__main__':
    test_replicated_tiles_pass_checker()
    test_warm_doc_round_trip()
    print('ok')
