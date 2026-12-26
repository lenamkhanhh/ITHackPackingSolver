"""lns.nest_big_first: valid in the three modes and continuable, custom angles kept, fallback when nothing can be split."""
from __future__ import annotations

from collections import Counter
from dataclasses import replace

import pytest

from finals_core.nesting.lns import nest_big_first, split_big
from finals_core.nesting.spyrrow_engine import NestRequest, check_marker_strict, continuable, engine_info, nest_marker
from finals_core.schema import dataset_files, load_instance

native = pytest.mark.skipif(not engine_info().get("native"), reason="only our engine build can start from placements")


@pytest.fixture(scope="module")
def data():
    return {p.stem: load_instance(p) for p in dataset_files()}


@native
@pytest.mark.parametrize("name,mode", [("9968", "one_way"), ("228", "bundle_one_way"), ("V3207-BLUE", "free_180")])
def test_valid_and_continuable(data, name, mode):
    inst = data[name]
    ratio = {s: 1 for s in inst.sizes()[:3]}
    res = nest_big_first(inst, NestRequest(ratio, mode, 8.0, seed=1))
    info = res.meta["big_first"]
    assert "why" not in info, info
    assert check_marker_strict(inst, ratio, mode, res.placements) == []
    assert info["big_length"] < res.length < info["filled_length"]
    want = Counter({(s, p.id): p.quantity * c for s, c in ratio.items() for p in inst.pieces_of(s)})
    assert Counter((p.size, p.piece_id) for p in res.placements) == want
    assert continuable(res)
    more = nest_marker(inst, NestRequest(ratio, mode, 2.0, continue_from=res, bundle_k=res.meta["bundle_k"]))
    assert more.length <= res.length + 1.0


@native
def test_custom_angles_are_kept(data):
    inst = data["228"]
    pid = inst.pieces_of(inst.sizes()[0])[-1].id
    req = NestRequest({inst.sizes()[0]: 2}, "free_180", 7.0, custom_piece_angles={pid: 180})
    res = nest_big_first(inst, req)
    assert "why" not in res.meta["big_first"]
    assert {p.angle for p in res.placements if p.piece_id == pid} == {180}


def test_nothing_to_split_falls_back(data):
    inst = data["228"]
    size = inst.sizes()[0]
    big = split_big(inst, {size: 1})
    only = replace(inst, pieces=tuple(p for p in inst.pieces if (p.size, p.id) in big))
    res = nest_big_first(only, NestRequest({size: 1}, "one_way", 7.0))
    assert res.meta["big_first"]["why"] == "nothing to split"
    assert check_marker_strict(only, {size: 1}, "one_way", res.placements) == []
