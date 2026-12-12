"""Local (no sparrow binary) tests for slab decomposition: geometry, composition, time accounting."""
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sparrow_slab as ss  # noqa: E402

sw, core, st = ss.sw, ss.core, ss.st


def tiny(L=80, W=20.0):
    return dict(L=L, W=W, pieces=[dict(id='sq', vertices=[[0, 0], [9, 0], [9, 9], [0, 9]], quantity=1),
                                  dict(id='tri', vertices=[[0, 0], [8, 0], [0, 6]], quantity=2),
                                  dict(id='c', radius=2.0, quantity=1)])


KIT = [(0, 0.0, (0, 0)), (1, 0.0, (10.5, 0)), (1, 180.0, (28, 6)), (2, 0.0, (31.5, 2))]  # 33.5 x 9


def two_kit_result(data, shift=(4.0, 0.0)):
    """Two kits stacked in a 33.5 x 20 slab (rows 2 mm apart), shifted in x like a sparrow output."""
    sx, sy = shift
    items = [dict(item_id=i, transformation=dict(rotation=a, translation=[x+sx, y+sy+dy]))
             for dy in (0.0, 11.0) for i, a, (x, y) in KIT]
    doc = sw.instance_doc(data, 2)
    doc['solution'] = dict(strip_width=33.5+sx, layout=dict(container_id=0, placed_items=items))
    return doc


def slab_tile(data, m):
    sub = dict(data, L=int(ss.slab_length(data['L'], m)))
    kept, kits = ss.crop_items(sub, two_kit_result(sub)['solution']['layout']['placed_items'])
    items, w, h = st.tile_from_result(sub, ss.items_doc(kept))
    return dict(m=m, kits=kits, w=w, h=h, items=items)


def test_replicated_slabs_pass_checker():
    data = tiny()
    tile = slab_tile(data, 2)
    assert tile['kits'] == 2 and abs(tile['w']-33.5) < 1e-9 and abs(tile['h']-20) < 1e-9
    assert tile['w'] <= ss.slab_length(data['L'], 2)
    built = ss.build(data, [tile])
    assert built['kits'] == 4 and [p['kits'] for p in built['picked']] == [2, 2]
    v = built['verdict']
    assert v['valid'], v['errors']
    assert v['n'] == 4
    doc = st.warm_doc(data, built['placed'], built['kits'])
    assert doc['solution']['strip_width'] <= data['L']
    assert abs(doc['solution']['strip_width']-(2*33.5+ss.SLAB_GAP)) < 1e-9


def test_compose_uses_leftover_length():
    tiles = [dict(kits=3, w=45.0), dict(kits=1, w=20.0), dict(kits=2, w=50.0)]
    picked = ss.compose(120.0, tiles)
    assert sorted(picked) == [0, 0, 1]  # 45+2+45+2+20 = 114 <= 120 -> 7 kits
    assert sum(tiles[i]['w']+ss.SLAB_GAP for i in picked)-ss.SLAB_GAP <= 120.0
    assert ss.compose(40.0, [dict(kits=1, w=39.0)]) == [0]
    assert ss.compose(40.0, [dict(kits=1, w=40.5)]) == []


def test_time_accounting_with_slow_cli(tmp_path, monkeypatch):
    data = tiny()
    budget = 9.0
    monkeypatch.setattr(ss, 'RESERVE', 1.5)
    calls = []

    def slow_cli(doc, folder, seconds, seed, target, workers, shrink_step):
        t0 = time.perf_counter()
        calls.append((t0, seconds, target, 'solution' in doc))
        if 'solution' not in doc and target >= 34:  # cold slab long enough for the two-kit tile
            time.sleep(0.3)
            return two_kit_result(dict(data, L=int(target))), dict(cli_seconds=0.3, returncode=0)
        time.sleep(seconds)  # a CLI that never reaches its target runs its full time limit
        return None, dict(cli_seconds=seconds, returncode=1)

    monkeypatch.setattr(sw, 'run_cli', slow_cli)
    start = time.perf_counter()
    best, meta = ss.solve(data, budget=budget, seed=1, workdir=tmp_path/'w', workers=1,
                          screen_seconds=2.0, slab_counts=(2, 3))
    elapsed = time.perf_counter()-start
    assert elapsed <= budget and meta['elapsed_seconds'] <= budget
    assert all(t0+s <= start+budget-ss.RESERVE+1.0 for t0, s, _, _ in calls)
    v = ss.judge(data, best)
    assert v['valid'] and v['n'] >= max(meta['baseline_n'], 4)
    assert meta['composition']['kits'] == 4 and meta['replicated_kits'] == 4
    assert meta['slab_kits']['2'] == 2 and meta['chosen_m'][0] == 2
    assert {e['m'] for e in meta['screening']} == {2, 3}
    assert all(e['mode'] == 'warm' and e['target_n'] == 5 for e in meta['polish_attempts'])
    json.dumps(meta, allow_nan=False)  # metrics file must serialise
