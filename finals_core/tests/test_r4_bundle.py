"""R4 / W1-A: half-turn symmetry of the bundle splits and the one_way variant of bundle_one_way (fake engine)."""
from __future__ import annotations

import itertools
import time

import pytest

from finals_core import nesting, optimizer
from finals_core.nesting import bundle_split as bs
from finals_core.nesting.spyrrow_engine import NestRequest, build_specs
from finals_core.optimizer import Layout, Search
from finals_core.pipeline import _Run, solve_order
from finals_core.schema import ratio_key
from finals_core.tests.test_optimizer import order

RATIOS = [
    {"S": 2, "M": 2, "L": 1, "XL": 1}, {"S": 2, "M": 2, "L": 2, "XL": 1}, {"S": 2, "M": 2}, {"S": 1}, {"S": 2},
    {"S": 1, "M": 1}, {"S": 3, "M": 1, "L": 3}, {"S": 4, "M": 4, "L": 4, "XL": 4}, {"S": 5, "M": 2, "L": 1, "XL": 3},
    {"S": 1, "M": 1, "L": 1, "XL": 1, "XXL": 1, "XXXL": 1},
]


def n_classes(ratio):
    return len({bs.canonical_k(ratio, dict(zip(ratio, k))) for k in itertools.product(*(range(c + 1) for c in ratio.values()))})


@pytest.mark.parametrize("ratio", RATIOS)
def test_symmetric_variants_never_offer_a_split_and_its_complement(ratio):
    got = bs.symmetric_variants(ratio, 4)
    classes = [bs.canonical_k(ratio, k) for k in got]
    assert len(set(classes)) == len(classes) == min(4, n_classes(ratio))
    assert got[0] == bs.default_k(ratio)                       # the engine default stays first
    for k in got:
        assert bs.normalize_k(ratio, k) == k                    # a valid split of this ratio
    for a, b in itertools.combinations(got, 2):
        assert bs.k_key(a) != bs.k_key(bs.complement_k(ratio, b))


@pytest.mark.parametrize("ratio", RATIOS)
def test_all_zero_split_is_offered_when_it_is_a_new_class(ratio):
    all0 = dict(ratio)
    got = bs.symmetric_variants(ratio, 4)
    assert bs.canonical_k(ratio, all0) in {bs.canonical_k(ratio, k) for k in got}
    assert bs.canonical_k(ratio, {s: 0 for s in ratio}) == bs.canonical_k(ratio, all0)      # all-0 is the complement of all-180


def test_class_count_formula_and_the_legacy_list_wastes_nests():
    r = {"S": 2, "M": 2, "L": 1, "XL": 1}
    assert n_classes(r) == 18                                   # docs/research/bolt-r4: (3*3*2*2) / 2
    old = bs.phase_variants(r, 4)
    assert len({bs.canonical_k(r, k) for k in old}) == 2        # four nests, two problems
    assert len({bs.canonical_k(r, k) for k in bs.symmetric_variants(r, 4)}) == 4


def test_exclude_skips_the_class_of_a_split():
    r = {"S": 2, "M": 2, "L": 1, "XL": 1}
    got = bs.symmetric_variants(r, 4, exclude=(dict(r),))
    assert len(got) == 4
    assert bs.canonical_k(r, dict(r)) not in {bs.canonical_k(r, k) for k in got}


def test_single_class_ratio_returns_one_split():
    assert bs.symmetric_variants({"S": 1}, 4) == [{"S": 0}]


def test_one_way_ids_make_all_zero_bundle_items_equal_to_one_way():
    inst = order({"S": 4, "M": 4})
    r = {"S": 2, "M": 1}
    plain = build_specs(inst, r, "one_way")
    k0 = build_specs(inst, r, "bundle_one_way", None, dict(r), one_way_ids=True)
    assert [(s.item_id, s.angles, s.demand, s.sets) for s in k0] == [(s.item_id, s.angles, s.demand, s.sets) for s in plain]
    assert any("#s@0" in s.item_id for s in build_specs(inst, r, "bundle_one_way", None, dict(r)))   # off: unchanged
    mixed = build_specs(inst, r, "bundle_one_way", None, {"S": 1, "M": 1}, one_way_ids=True)
    assert all("#s@" in s.item_id for s in mixed)


# ------------------------------------------------------------------------------------------------ the search

def make_search(mode, options=None):
    inst = order({"S": 60, "M": 90, "L": 45})
    run = _Run(inst, mode, None, profile="max", seed=1, custom_piece_angles=None, time_budget_s=60, progress=None,
               options=options)
    return Search(run, 50.0)


def test_variants_by_option():
    assert make_search("bundle_one_way").variants() == ("bundle",)
    assert make_search("bundle_one_way", {"bundle_one_variant": True}).variants() == ("bundle", "one")
    assert make_search("free_180").variants() == ("free", "bundle")                 # unchanged
    assert make_search("free_180", {"free_one_variant": True}).variants() == ("free", "bundle", "one")
    assert make_search("one_way").variants() == ("one",)
    s = make_search("bundle_one_way", {"bundle_one_variant": True})
    assert set(s.variant_scores) == {"bundle", "one"}


def test_splits_follow_the_symmetry_option():
    key = ratio_key({"S": 2, "M": 2, "L": 1, "XL": 1})
    on = make_search("bundle_one_way").splits(key)
    off = make_search("bundle_one_way", {"bundle_sym": False}).splits(key)
    assert off == bs.phase_variants(dict(key), 4)
    assert len({bs.canonical_k(dict(key), k) for k in on}) == len(on) == 4
    with_one = make_search("bundle_one_way", {"bundle_one_variant": True}).splits(key)
    assert bs.canonical_k(dict(key), dict(key)) not in {bs.canonical_k(dict(key), k) for k in with_one}
    assert make_search("free_180").splits(key) == bs.phase_variants(dict(key), 4)       # free_180 unchanged


@pytest.mark.parametrize("ratio", [{"S": 1}, {"M": 3}, {"XL": 1}])
def test_single_class_ratio_with_the_one_variant_still_has_a_split(ratio):
    """A/B1 regression: 9968 bundle_one_way with bundle_one_variant crashed the search (modulo by zero) on a ratio
    whose only class is 'every set at 0'."""
    key = ratio_key(ratio)
    s = make_search("bundle_one_way", {"bundle_one_variant": True})
    got = s.splits(key)
    assert got
    if sum(ratio.values()) == 1:             # one set: its only class is "at 0", nested as that split itself
        assert got == [dict(key)]
    for _ in range(4):                       # both variants come up in the first rounds; none may raise
        task = s.make_task(key)
        assert task is not None
        assert task.variant == "one" or task.bundle_k in got


def one_way_parent(search, key):
    res = nesting.shelf_nest(search.inst, NestRequest(ratio=dict(key), mode="one_way", time_s=1.0))
    res.meta = dict(res.meta or {}, solution=object(), sep_used=0.04, bundle_k=None)
    return res


def test_continuation_of_a_one_way_layout_in_bundle_mode_carries_the_all_zero_split(monkeypatch):
    s = make_search("bundle_one_way", {"bundle_one_variant": True})
    key = ratio_key({"S": 2, "M": 1, "L": 1})
    parent = one_way_parent(s, key)
    e = s.entry(key)
    e.runs = 7
    e.alive = [Layout(parent)]
    task = s.make_task(key)
    assert task.parent is e.alive[0] and task.variant == "bundle"
    assert task.bundle_k == dict(key)
    seen = []
    monkeypatch.setattr(nesting, "nest_marker", lambda inst, req: seen.append(req) or nesting.shelf_nest(inst, req))
    s.execute(task)
    req = seen[0]
    assert req.mode == "bundle_one_way" and req.one_way_ids and req.continue_from is parent
    assert req.bundle_k == dict(key) and bs.normalize_k(dict(key), req.bundle_k) == dict(key)
    specs = build_specs(s.inst, dict(key), req.mode, None, req.bundle_k, one_way_ids=req.one_way_ids)
    assert [x.item_id for x in specs] == [x.item_id for x in build_specs(s.inst, dict(key), "one_way")]


def test_continuation_keeps_the_split_of_a_bundle_parent():
    s = make_search("bundle_one_way", {"bundle_one_variant": True})
    key = ratio_key({"S": 2, "M": 1, "L": 1})
    parent = one_way_parent(s, key)
    parent.meta["bundle_k"] = {"L": 0, "M": 1, "S": 1}
    e = s.entry(key)
    e.runs, e.alive = 7, [Layout(parent)]
    assert s.make_task(key).bundle_k == {"L": 0, "M": 1, "S": 1}


def test_without_the_option_a_one_way_layout_never_enters_bundle_mode():
    s = make_search("bundle_one_way")
    key = ratio_key({"S": 2, "M": 1})
    assert s.variants() == ("bundle",) and s.choose_variant() == "bundle"
    assert s.make_task(key).variant == "bundle"


@pytest.fixture
def engine(monkeypatch):
    """Shelf nester with the metadata of the real engine (solution, clearance, split); records every request."""
    calls = []

    def nest(instance, req):
        calls.append(req)
        time.sleep(0.01)
        res = nesting.shelf_nest(instance, req)
        ratio = {s: c for s, c in req.ratio.items() if c > 0}
        kk = bs.normalize_k(ratio, req.bundle_k) if req.mode == "bundle_one_way" or req.bundle_k is not None else None
        had = req.continue_from.meta["sep_used"] if req.continue_from else None
        res.meta = dict(res.meta or {}, solution=object(), sep_used=(had - 0.002) if had else 0.04, bundle_k=kk)
        res.mode = req.mode
        return res

    monkeypatch.setattr(nesting, "nest_marker", nest)
    return calls


@pytest.mark.parametrize("opts", [{}, {"bundle_one_variant": True}, {"bundle_one_variant": True, "bundle_sym": False}])
def test_bundle_search_end_to_end(engine, opts, monkeypatch):
    monkeypatch.setattr(optimizer, "FRESH_NESTS", 1)                 # continuations start at once
    inst = order({"S": 60, "M": 90, "L": 45})
    res = solve_order(inst, "bundle_one_way", None, profile="max", time_budget_s=4.0,
                      options={"workers": 4, "slp": False, **opts})
    assert res.best.valid
    fresh: dict[tuple, list] = {}
    for r in engine:
        ratio = {s: c for s, c in r.ratio.items() if c > 0}
        if r.continue_from is not None:
            if r.continue_from.mode == "one_way":                     # a one_way layout continues as the all-0 split
                assert r.mode == "bundle_one_way" and r.bundle_k == ratio and r.one_way_ids
            if r.bundle_k is not None:
                bs.normalize_k(ratio, r.bundle_k)
        elif r.mode == "bundle_one_way":
            fresh.setdefault(ratio_key(ratio), []).append(r.bundle_k)
    if opts.get("bundle_one_variant"):
        assert any(r.continue_from is not None and r.continue_from.mode == "one_way" for r in engine)
        assert {r.mode for r in engine} == {"bundle_one_way", "one_way"}
    else:
        assert {r.mode for r in engine} == {"bundle_one_way"}
    if opts.get("bundle_sym", True):
        for key, ks in fresh.items():
            first = ks[:len(make_splits(key, opts))]
            cls = [bs.canonical_k(dict(key), k) for k in first]
            assert len(set(cls)) == len(cls), (key, first)


def make_splits(key, opts):
    return make_search("bundle_one_way", opts).splits(key)


