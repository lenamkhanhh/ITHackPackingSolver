"""Local (no sparrow binary) tests for the lattice seed: lattice gaps, shear gain, mocked budget."""
from pathlib import Path
import sys
import time

from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sparrow_lattice as sl  # noqa: E402

sw, st, core = sl.sw, sl.st, sl.core


def toy(L=60.0, W=30.0):
    return dict(L=L, W=W, pieces=[dict(id='tri', vertices=[[0, 0], [8, 0], [0, 6]], quantity=1),
                                  dict(id='sq', vertices=[[0, 0], [5, 0], [5, 5], [0, 5]], quantity=1)])


def cluster_result(data, H=30.0, shift=(4.0, 2.0)):
    """Hand-made 2-kit cluster: triangle + its 180 deg copy (2.1 mm apart) and two squares; 16.5 x 12."""
    sx, sy = shift
    items = [(0, 0.0, (0, 0)), (0, 180.0, (9.5, 7.5)), (1, 0.0, (11.5, 0)), (1, 0.0, (11.5, 7))]
    doc = sw.instance_doc(data, 2)
    doc['strip_height'] = H
    doc['solution'] = dict(strip_width=20.0, layout=dict(container_id=0, placed_items=[
        dict(item_id=i, transformation=dict(rotation=a, translation=[x+sx, y+sy])) for i, a, (x, y) in items]))
    return doc


def test_lattice_keeps_gap_and_passes_checker():
    data = toy()
    items, w, h = st.tile_from_result(data, cluster_result(data))
    assert abs(w-16.5) < 1e-9 and abs(h-12) < 1e-9
    cl = sl.Cluster(sl.item_polygons(data, items))
    lat, events = sl.lattice_search(cl, data['L'], data['W'])
    assert lat is not None and len(events) == len(sl.SHEARS)
    placed = sl.replicate(items, lat['offsets'])
    out = sl.lattice_output(data, placed)
    v = sl.judge(data, out)
    assert v['valid'], v['errors']
    assert v['n'] == sl.CLUSTER_KITS*len(lat['offsets']) >= 6  # at least 3 x 2 copies on 60 x 30
    copies = [sl.item_polygons(data, placed[k*4:(k+1)*4]) for k in range(len(lat['offsets']))]
    gaps = [a.distance(b) for i, ca in enumerate(copies) for cb in copies[i+1:] for a in ca for b in cb]
    assert min(gaps) >= sl.LATTICE_GAP-1e-9


def test_shear_beats_rectangular_lattice_for_interlocking_shape():
    # body 20 x 6 with a 4 x 4 foot under its left end and a 10 x 5 notch in its top: the foot of the
    # next row only drops into the notch when the row is sheared by b ~ a/2
    shape = [(0, 0), (4, 0), (4, 4), (20, 4), (20, 10), (17, 10), (17, 5), (7, 5), (7, 10), (0, 10)]
    cl = sl.Cluster([Polygon(shape)])
    flat, _ = sl.lattice_search(cl, 200.0, 100.0, shears=(0.0,))
    sheared, _ = sl.lattice_search(cl, 200.0, 100.0)
    assert sheared['density'] > flat['density']*1.3
    assert len(sheared['offsets']) > len(flat['offsets'])
    assert sheared['b'] > 0 and sheared['c'] < flat['c']-3
    polys = [Polygon([(x+dx, y+dy) for x, y in shape]) for dx, dy in sheared['offsets']]
    assert all(0 <= q.bounds[0] and q.bounds[2] <= 200 and 0 <= q.bounds[1] and q.bounds[3] <= 100 for q in polys)
    assert min(a.distance(b) for i, a in enumerate(polys) for b in polys[i+1:]) >= sl.LATTICE_GAP-1e-9


def test_budget_respected_with_slow_cli(tmp_path, monkeypatch):
    data = toy()
    calls = []

    def slow_run_cli(doc, folder, seconds, seed, target, workers, shrink_step):
        calls.append((time.perf_counter(), target, seconds))
        time.sleep(seconds)  # a CLI that always uses its whole time slice
        if target == 0.0:
            return cluster_result(data, doc['strip_height']), dict(cli_seconds=seconds, returncode=0)
        return None, dict(cli_seconds=seconds, returncode='timeout')

    monkeypatch.setattr(sw, 'run_cli', slow_run_cli)
    monkeypatch.setattr(sl, 'RESERVE', 2.0)
    budget = 12.0
    t0 = time.perf_counter()
    best, meta = sl.solve(data, budget=budget, seed=1, workdir=tmp_path/'w', workers=1)
    elapsed = time.perf_counter()-t0
    v = sl.judge(data, best)
    assert v['valid'] and v['n'] >= max(meta['baseline_n'], meta['seed_kits'])
    assert elapsed <= budget-sl.RESERVE+1.0
    assert meta['lattice_seconds'] <= sl.LATTICE_SHARE*budget+0.5
    assert meta['chosen']['kits'] == meta['seed_kits'] and meta['chosen']['copies']*2 == meta['seed_kits']
    assert all(t == 0.0 for _, t, _ in calls[:-1]) and calls[-1][1] == data['L']
    assert meta['attempts'] and meta['attempts'][0]['target_n'] == meta['seed_kits']+1
