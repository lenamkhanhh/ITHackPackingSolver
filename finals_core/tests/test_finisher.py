"""finisher.finish_marker and nfp_lp: exact NFPs, valid results, the angle rule of each mode, unusable input."""
from __future__ import annotations

from collections import Counter

import numpy as np
import pytest
import shapely
from shapely.geometry import Polygon

from finals_core.nesting import nfp_lp
from finals_core.nesting.fallback import check_one_marker, shelf_nest
from finals_core.nesting.finisher import finish_marker
from finals_core.nesting.spyrrow_engine import NestRequest
from finals_core.schema import Marker, dataset_files, load_instance, make_placement


@pytest.fixture(scope="module")
def data():
    return {p.stem: load_instance(p) for p in dataset_files()}


def shelf_marker(inst, sets, mode, custom=None):
    ratio = {s: sets for s in inst.sizes()[:2]}
    res = shelf_nest(inst, NestRequest(ratio, mode, 2.0, custom_piece_angles=custom))
    for p in res.placements:
        p.marker_id = 1
    return Marker(1, ratio, [3], res.placements)


def valid(inst, m, mode, custom=None):
    return check_one_marker(inst, m.ratio, m.placements, mode, custom, marker_id=1, spreads=m.spreads).ok


@pytest.mark.parametrize("name", ["228", "9968"])
def test_nfp_agrees_with_overlap(data, name):
    """A relative position is inside the NFP exactly when the two outlines overlap (random positions)."""
    rng = np.random.default_rng(1)
    pcs = data[name].pieces_of(data[name].sizes()[0])
    for _ in range(12):
        a, b = (np.asarray(pcs[i].placed(int(rng.choice([0, 180])), 0, 0)) for i in rng.integers(len(pcs), size=2))
        seg = nfp_lp.nfp_segments(a, b)
        lo, hi = seg[:, :2].min(0) - 20, seg[:, :2].max(0) + 20
        for d in rng.uniform(lo, hi, (60, 2)):
            depth = shapely.intersection(Polygon(a), Polygon(b + d)).area
            y0, y1 = seg[:, 1] - d[1], seg[:, 3] - d[1]
            cross = (y0 > 0) != (y1 > 0)
            x = seg[cross, 0] - d[0] - y0[cross] * (seg[cross, 2] - seg[cross, 0]) / (y1 - y0)[cross]
            inside = bool((x > 0).sum() % 2)
            near = np.hypot(*(seg[:, :2] - d).T).min() < 1.0
            assert inside == (depth > 0) or near or depth < 2.0


@pytest.mark.parametrize("name,mode", [("228", "free_180"), ("Z80252", "one_way"), ("9968", "bundle_one_way")])
@pytest.mark.parametrize("engine", [False, True])
def test_shorter_and_valid(data, name, mode, engine):
    inst = data[name]
    m = shelf_marker(inst, 1, mode)
    before = [list(map(list, p.vertices)) for p in m.placements]
    out = finish_marker(inst, m, mode, time_s=5.0 if engine else 2.0, workers=2, engine=engine)
    assert "error" not in finish_marker.last, finish_marker.last
    assert valid(inst, out, mode) and out.length < m.length - 1.0
    assert [(p.set_id, p.size, p.piece_id) for p in out.placements] == \
           [(p.set_id, p.size, p.piece_id) for p in m.placements]
    assert min(x for p in out.placements for x, _ in p.vertices) == pytest.approx(0.0, abs=1e-9)
    assert [p.vertices for p in m.placements] == before                     # the input marker is not modified
    if mode != "free_180":
        assert [p.angle for p in out.placements] == [p.angle for p in m.placements]


def test_custom_angle_kept(data):
    inst = data["228"]
    pid = inst.pieces_of(inst.sizes()[0])[0].id
    custom = {pid: 180}
    m = shelf_marker(inst, 1, "free_180", custom)
    out = finish_marker(inst, m, "free_180", time_s=4.5, workers=2, custom_piece_angles=custom)
    assert "error" not in finish_marker.last, finish_marker.last
    assert valid(inst, out, "free_180", custom)
    assert Counter(p.angle for p in out.placements if p.piece_id == pid).keys() == {180}


def test_unusable_input_comes_back(data):
    inst = data["228"]
    m = shelf_marker(inst, 1, "one_way")
    p0, p1 = m.placements[:2]
    bad = Marker(1, m.ratio, m.spreads, [p0, make_placement(inst.piece(p1.size, p1.piece_id), 0, p0.tx, p0.ty,
                                                            marker_id=1, set_id=p1.set_id), *m.placements[2:]])
    assert finish_marker(inst, bad, "one_way", time_s=2.0) is bad
    assert finish_marker(inst, m, "one_way", time_s=0.2) is m
    locked = Marker(1, m.ratio, m.spreads, [make_placement(inst.piece(p.size, p.piece_id), p.angle, p.tx, p.ty,
                                                           marker_id=1, set_id=p.set_id, locked=(i == 0))
                                            for i, p in enumerate(m.placements)])
    assert finish_marker(inst, locked, "one_way", time_s=2.0) is locked
