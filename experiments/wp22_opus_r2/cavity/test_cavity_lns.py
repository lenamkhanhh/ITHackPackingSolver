"""Unit test thuan Python cho cavity_lns (khong can solver). pytest experiments/wp22_opus_r2/cavity/test_cavity_lns.py"""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cavity_lns as cl  # noqa: E402


def rect(w, h):
    return SimpleNamespace(vertices=[(0, 0), (w, 0), (w, h), (0, h)], radius=0, quantity=1)


PIECES = {"a": rect(100, 100), "b": rect(50, 200)}
W = 400.0


def layout_with_gap():
    # cot day 0..600 (x), khoang rong 600..1200, cot day 1200..1500
    out = []
    for i in range(6):
        out.append(("a", 0.0, i * 101.0, 0.0))
    for i in range(3):
        out.append(("a", 0.0, 1200.0 + i * 101.0, 0.0))
    return out


def test_find_cavity_in_middle_not_at_end():
    cfg = cl.CavityConfig(win_w_mm=300.0, slab_mm=50.0)
    cav = cl.find_cavity(layout_with_gap(), PIECES, W, cfg)
    assert cav is not None
    assert 0.1 <= cav["center_frac"] <= 0.85
    assert 600.0 <= cav["xa"] and cav["xb"] <= 1210.0
    assert cav["free_frac"] > 0.9


def test_cavity_never_in_right_end_zone():
    cfg = cl.CavityConfig(win_w_mm=300.0, slab_mm=50.0, x_hi_frac=0.5)
    cav = cl.find_cavity(layout_with_gap(), PIECES, W, cfg)
    assert cav["center_frac"] <= 0.5


def test_split_partitions_all_pieces():
    pl = layout_with_gap()
    cav = {"xa": 700.0, "xb": 1000.0}
    pin, ru, rt = cl.split_ruin(pl, PIECES, cav)
    assert len(pin) + len(ru) + len(rt) == len(pl)
    assert len(rt) == 3 and len(pin) == 6 and not ru
    assert all(cl.piece_geom(*t, PIECES)[1][2] <= 700.0 for t in pin)
    assert all(cl.piece_geom(*t, PIECES)[1][0] >= 1000.0 for t in rt)


def test_split_margin_moves_boundary_pieces_to_ruined():
    pl = layout_with_gap()
    cav = {"xa": 700.0, "xb": 1000.0}
    _, ru, _ = cl.split_ruin(pl, PIECES, cav, margin=150.0)
    assert len(ru) >= 1


def test_stage_columns_no_overlap_and_height():
    from shapely.ops import unary_union
    rn = [("a", 0.0, 0.0, 0.0), ("b", 0.0, 0.0, 0.0), ("a", 0.0, 0.0, 0.0), ("b", 0.0, 0.0, 0.0), ("a", 0.0, 0.0, 0.0)]
    out = cl.stage_columns(rn, PIECES, 2000.0, 400.0, "area_desc", 1)
    assert len(out) == len(rn)
    geoms = [cl.piece_geom(*t, PIECES)[0] for t in out]
    for i in range(len(geoms)):
        assert geoms[i].bounds[0] >= 2000.0 - 1e-9 and geoms[i].bounds[3] <= 400.0 + 1e-9 and geoms[i].bounds[1] >= -1e-9
        for j in range(i):
            assert geoms[i].intersection(geoms[j]).area < 1e-9
    assert unary_union(geoms).area == sum(g.area for g in geoms)


def test_stage_order_shuffle_is_seeded_and_keeps_multiset():
    rn = [("a", 0.0, 0.0, 0.0), ("b", 0.0, 0.0, 0.0)] * 4
    o1 = cl.stage_columns(rn, PIECES, 0.0, 400.0, "shuffle", 7)
    o2 = cl.stage_columns(rn, PIECES, 0.0, 400.0, "shuffle", 7)
    assert o1 == o2
    assert sorted(t[0] for t in o1) == sorted(t[0] for t in rn)


def test_extent_of():
    assert abs(cl.extent_of(layout_with_gap(), PIECES) - 1500.0 + 0.0) < 10.0
