"""The `max` profile: optimistic plan-and-nest search. The engine is replaced by the shelf nester (instant, always
valid) with an artificial seed-dependent shortfall, so the tests exercise the search and not spyrrow."""
from __future__ import annotations

from dataclasses import replace
import threading
import time

import pytest

from finals_core import nesting, optimizer, pipeline
from finals_core.checker import check_solution
from finals_core.nesting import bundle_split
from finals_core.pipeline import choose_theta, nest_single_marker, solve_order
from finals_core.schema import Limits, Marker, Solution, load_instance, make_placement, ratio_key, rotate_instance
from finals_core.tests.conftest import EX1_INPUT, EX2_INPUT

SQUARE = [[0, 0], [100, 0], [100, 100], [0, 100]]
SHAPE = [[0, 0], [300, 0], [300, 40], [120, 90], [0, 60]]


def order(quantities, W=500.0, quantity=1):
    return load_instance({"W": W, "order": quantities, "pieces": [
        {"id": pid, "size": s, "quantity": q, "vertices": v}
        for s in quantities for pid, v, q in (("A", SQUARE, 1), ("B", SHAPE, quantity))]}, "toy")


@pytest.fixture
def fake_engine(monkeypatch):
    """Counts the calls; every call sleeps a little like a real nest."""
    calls = []

    def nest(instance, req):
        calls.append(req)
        time.sleep(0.02)
        return nesting.shelf_nest(instance, req)

    monkeypatch.setattr(nesting, "nest_marker", nest)
    return calls


def solve(inst, mode="free_180", limits=None, budget=3.0, **kw):
    return solve_order(inst, mode, limits, profile="max", time_budget_s=budget, options={"workers": 4, "slp": kw.pop("slp", False)}, **kw)


@pytest.mark.parametrize("mode", ["one_way", "bundle_one_way", "free_180"])
@pytest.mark.parametrize("quantities", [{"M": 105}, {"S": 7}, {"S": 1}, {"S": 13, "M": 29, "XL": 1},
                                        {"S": 245, "M": 245, "L": 190, "XL": 130}])
def test_exact_order_in_every_mode(fake_engine, mode, quantities):
    inst = order(quantities)
    res = solve(inst, mode)
    assert fake_engine
    for plan in res.plans:
        assert check_solution(inst, plan.solution.to_output_json(), mode, Limits(max_plies=100)).ok


def test_limits_are_hard_and_missing_ones_come_from_the_best_plan(fake_engine):
    inst = order({"S": 200, "M": 275, "L": 250, "XL": 200})
    user = Limits(max_plies=30, max_sets=3)
    res = solve(inst, limits=user)
    assert res.best.valid and all(h <= 30 for m in res.best.solution.markers for h in m.spreads)
    assert all(m.n_sets <= 3 for m in res.best.solution.markers)
    assert (res.effective_limits.max_plies, res.effective_limits.max_sets) == (30, 3)
    longest = max(m.length for m in res.best.solution.markers)
    assert longest <= res.proposed_limits.max_table_len < longest + 10.0 + 1e-6
    assert check_solution(inst, res.best.solution.to_output_json(), "free_180", res.effective_limits).ok


def test_one_set_per_marker(fake_engine):
    inst = order({"S": 5, "M": 3})
    res = solve(inst, limits=Limits(max_sets=1), budget=3.0)
    assert res.best.valid and all(m.n_sets == 1 for m in res.best.solution.markers)


def test_impossible_table_is_reported_not_hidden(fake_engine):
    res = solve(order({"S": 5}), limits=Limits(max_table_len=50.0), budget=3.0)
    assert not res.best.valid


def test_three_different_plans(fake_engine):
    res = solve(order({"S": 60, "M": 90, "L": 45}))
    shapes = {tuple(sorted((tuple(sorted(m.ratio.items())), m.plies) for m in p.solution.markers)) for p in res.plans}
    assert len(shapes) == len(res.plans) >= 3
    assert res.best.fabric_mm == min(p.fabric_mm for p in res.plans)


def test_custom_angles_only_use_the_free_engine(fake_engine):
    inst = order({"S": 20, "M": 20})
    res = solve(inst, custom_piece_angles={"A": 180}, budget=3.0)
    assert {r.mode for r in fake_engine} == {"free_180"}
    assert check_solution(inst, res.best.solution.to_output_json(), "free_180", None, {"A": 180}).ok


def test_every_incumbent_is_a_complete_valid_plan_and_shrinks(fake_engine):
    inst = order({"S": 60, "M": 90, "L": 45})
    seen = []
    solve(inst, progress=lambda ev: seen.append(ev) if ev["event"] == "incumbent" else None)
    assert seen and seen[0]["t"] < 1.5
    for ev in seen:
        assert check_solution(inst, Solution(ev["markers"]).to_output_json(), "free_180").ok
    assert all(b["fabric_m"] < a["fabric_m"] for a, b in zip(seen, seen[1:]))


def test_base_angle_is_exact_and_only_found_on_request(fake_engine):
    tall = [[0, 0], [100, 0], [100, 150], [0, 150]]            # upright 4 x 100 mm, lying 2 x 150 mm for four sets
    inst = load_instance({"W": 210, "order": {"S": 8}, "pieces": [{"id": "A", "size": "S", "quantity": 1, "vertices": tall}]})
    assert rotate_instance(inst, 0) is inst and rotate_instance(inst, 360) is inst
    assert rotate_instance(inst, 90).pieces[0].vertices[2] == (-150, 100)
    theta, start = choose_theta(inst, "one_way", time_s=4.0)
    assert theta == 90.0 and len(start) == 2
    lying = rotate_instance(inst, theta)
    first = solve(lying, "one_way", start=start)
    assert first.best.valid and all(p.angle == 0 for m in first.best.solution.markers for p in m.placements)
    res = solve(inst, "one_way")
    assert all(p.angle == 0 for m in res.best.solution.markers for p in m.placements)
    assert check_solution(inst, res.best.solution.to_output_json(), "one_way").ok
    turned = rotate_instance(inst, 90)
    out = solve(turned, "one_way").best.solution.to_output_json()
    assert check_solution(turned, out, "one_way").ok and not check_solution(inst, out, "free_180").ok


def test_single_marker_tries_many_seeds(fake_engine):
    marker, info = nest_single_marker(order({"S": 20, "M": 20}), {"S": 2, "M": 1}, "free_180", time_s=2.0, workers=4)
    assert info["valid"] and marker.n_sets == 3 and len({r.seed for r in fake_engine}) == len(fake_engine) > 2


def test_stop_returns_complete_plans_at_once(monkeypatch):
    stop = threading.Event()

    def slow(instance, req):
        time.sleep(0.1 if req.seed < 12 else 5.0)
        return nesting.shelf_nest(instance, req)

    monkeypatch.setattr(nesting, "nest_marker", slow)
    threading.Timer(1.5, stop.set).start()
    t = time.perf_counter()
    res = solve(order({"S": 60, "M": 90, "L": 45}), budget=60.0, stop=stop)
    assert time.perf_counter() - t < 4.0
    assert len(res.plans) >= 3 and all(p.valid for p in res.plans)


def test_finished_plan_is_valid_and_never_longer(fake_engine):
    inst = order({"S": 60, "M": 90, "L": 45})
    res = solve(inst, "bundle_one_way", budget=5.0, slp=True)
    assert res.best.fabric_mm <= min(p.fabric_mm for p in res.plans) + 1e-6
    assert check_solution(inst, res.best.solution.to_output_json(), "bundle_one_way").ok


def test_plies_are_shared_out_again_after_the_finisher():
    """10 S and 12 M. With M at 150 mm too long the best plan is 10 x (S + M) and 2 x M. The finisher takes the 150 mm
    away, and now single sizes need 500 mm less than that plan: 12 x M and 10 x S."""
    inst = order({"S": 10, "M": 12})
    run = pipeline._Run(inst, "free_180", None, profile="max", seed=0, custom_piece_angles=None, time_budget_s=30.0,
                        progress=None, options={"workers": 1})
    run.eff = Limits(max_plies=100)

    def layout(ratio, extra):
        r = nesting.shelf_nest(inst, nesting.NestRequest(ratio, "free_180", 1.0))
        single = nesting.shelf_nest(inst, nesting.NestRequest({"M": 1}, "free_180", 1.0)).length
        dx = sum(ratio.values()) * single + extra - r.length
        moved = [make_placement(inst.piece(p.size, p.piece_id), p.angle, p.tx + dx, p.ty, set_id=p.set_id) for p in r.placements]
        return replace(r, placements=moved, length=r.length + dx)

    for ratio, extra in (({"S": 1, "M": 1}, 100.0), ({"M": 1}, 150.0), ({"S": 1}, 50.0)):
        key, r = ratio_key(ratio), layout(ratio, extra)
        run.layouts[key], run.length[key], run.colchk[key] = r, r.length, (True, [], set())

    def marker(i, ratio, plies, placements):
        return Marker(i, ratio, [plies], [replace(p, marker_id=i) for p in placements])

    finished = [marker(1, {"S": 1, "M": 1}, 10, run.layouts[ratio_key({"S": 1, "M": 1})].placements),
                marker(2, {"M": 1}, 2, layout({"M": 1}, 0.0).placements)]
    before = run.grade(Solution(finished), "x", composed=False)
    after = run.replan(before)
    assert before.valid and after.valid
    assert before.fabric_mm - after.fabric_mm == pytest.approx(500.0, abs=1e-6)
    assert {ratio_key(m.ratio): m.plies for m in after.solution.markers} == {(("M", 1),): 12, (("S", 1),): 10}
    assert run.replan(after) is None


def test_an_error_while_sharing_out_plies_keeps_the_finished_plan(fake_engine, monkeypatch):
    def shorter(instance, marker, mode, **kw):
        """The shelf layout without the 40 mm of slack: stands in for the real finisher."""
        return replace(marker, placements=nesting.shelf_nest(instance, nesting.NestRequest(marker.ratio, mode, 1.0)).placements)

    def broken(*a, **kw):
        raise RuntimeError("planner failed")

    inst = order({"S": 10, "M": 12})
    run = pipeline._Run(inst, "free_180", None, profile="max", seed=0, custom_piece_angles=None, time_budget_s=30.0,
                        progress=None, options={"workers": 1})
    run.eff = Limits(max_plies=100)
    r = nesting.shelf_nest(inst, nesting.NestRequest({"S": 5, "M": 6}, "free_180", 1.0))
    loose = [make_placement(inst.piece(p.size, p.piece_id), p.angle, p.tx + 40.0, p.ty, marker_id=1, set_id=p.set_id)
             for p in r.placements]
    before = run.grade(Solution([Marker(1, {"S": 5, "M": 6}, [2], loose)]), "x", composed=False)
    monkeypatch.setattr(pipeline, "finish_marker", shorter)
    monkeypatch.setattr(pipeline.optimizer, "least_fabric", broken)
    after = run.finisher_pass(before)
    assert before.valid and after is not None and after.valid
    assert before.fabric_mm - after.fabric_mm == pytest.approx(80.0, abs=1e-6)
    assert any("planner failed" in e for e in run.errors)


@pytest.mark.parametrize("on", [None, set(), {"free_180"}])
def test_mixed_splits_only_in_the_modes_listed(monkeypatch, on):
    if on is None:
        on = {"bundle_one_way"}                              # the default
        assert optimizer.MIXED_SPLITS == on
    else:
        monkeypatch.setattr(optimizer, "MIXED_SPLITS", frozenset(on))
    inst = order({"S": 20, "M": 20, "L": 10, "XL": 10})
    ratio = {"S": 2, "M": 2, "L": 1, "XL": 1}
    for mode in ("one_way", "bundle_one_way", "free_180"):
        run = pipeline._Run(inst, mode, Limits(max_sets=6), profile="max", seed=1, custom_piece_angles=None, time_budget_s=60.0,
                            progress=None, options={"workers": 4})
        search = optimizer.Search(run, 60.0)
        used = [search.make_task(ratio_key(ratio)).bundle_k for _ in range(4)]
        if mode == "one_way":
            assert used == [None] * 4
        elif mode in on:
            assert used == bundle_split.mixed_splits(ratio, {s: inst.kit_area(s) for s in ratio})
        else:
            assert used == bundle_split.phase_variants(ratio, 4)


@pytest.mark.parametrize("mode", ["bundle_one_way", "free_180"])
def test_exact_order_with_mixed_splits(fake_engine, monkeypatch, mode):
    monkeypatch.setattr(optimizer, "MIXED_SPLITS", frozenset({mode}))
    inst = order({"S": 13, "M": 29, "XL": 1})
    res = solve(inst, mode, Limits(max_sets=6))
    assert res.best.valid and check_solution(inst, res.best.solution.to_output_json(), mode, strict=True).ok


def test_tiny_kits_keep_the_old_directions(monkeypatch):
    """Example 2 puts up to 170 sets into one marker. The mixed list made it clearly worse there."""
    monkeypatch.setattr(optimizer, "mixed_splits", lambda *a: pytest.fail("mixed list used for a tiny kit"))
    run = pipeline._Run(load_instance(EX2_INPUT, "example"), "bundle_one_way", None, profile="max", seed=0,
                        custom_piece_angles=None, time_budget_s=30.0, progress=None, options={"workers": 2})
    search = optimizer.Search(run, 30.0)
    key = search.first_ratios()[0]
    assert search.max_sets > optimizer.SETS_RANGE[1]
    assert search.make_task(key).bundle_k == optimizer.phase_variants(dict(key), 4)[0]


@pytest.mark.parametrize("quantities, limits", [({"S": 13, "M": 29, "XL": 5}, Limits(max_sets=1)),
                                                ({"S": 40, "M": 60}, Limits(max_table_len=420.0)), ({"M": 30}, None)])
def test_three_really_different_plans(fake_engine, quantities, limits):
    """The finished plan used to be counted beside the plan it was made from."""
    res = solve(order(quantities), "free_180", limits, budget=4.0, slp=True)
    assert len({pipeline.plan_shape(p) for p in res.plans}) == len(res.plans) >= 3
    assert all(p.valid for p in res.plans)


def test_plans_trade_fabric_for_fewer_markers_and_plies():
    """Lengths chosen so that one marker less costs 0.3 % of the fabric."""
    inst = order({"S": 10, "M": 12})
    run = pipeline._Run(inst, "free_180", None, profile="max", seed=0, custom_piece_angles=None, time_budget_s=30.0,
                        progress=None, options={"workers": 1})
    run.eff = Limits(max_plies=100)
    search = optimizer.Search(run, 20.0)
    unit = 1.1 * inst.ideal_length_mm() / 22                  # 22 sets, 91 % efficiency
    lengths = {(("S", 1), ("M", 1)): 2 * unit, (("M", 1),): unit, (("S", 5), ("M", 6)): 11.03 * unit, (("S", 1),): 1.02 * unit}
    search.measured = lambda: {ratio_key(dict(k)): v for k, v in lengths.items()}
    search.pool = dict.fromkeys(search.measured())
    search.incumbent = search.plan(search.measured(), seconds=2.0)
    plans = {name: plan for plan, name in search.plans()}
    assert len(plans["max_efficiency"].markers) == 2 and plans["max_efficiency"].est_fabric_mm == pytest.approx(22 * unit)
    assert [m.plies for m in plans["min_markers"].markers] == [2]
    assert plans["min_markers"].est_fabric_mm == pytest.approx(22.06 * unit)               # the true length, no surcharge
    assert len({optimizer.plan_signature(p) + tuple(tuple(m.spreads) for m in p.markers) for p in plans.values()}) == len(plans) >= 3


def test_finished_layouts_are_shared_by_every_plan(fake_engine):
    res = solve(order({"S": 60, "M": 90, "L": 45}), "bundle_one_way", budget=6.0, slp=True)
    length: dict = {}
    for p in res.plans:
        for m in p.solution.markers:
            length.setdefault(ratio_key(m.ratio), set()).add(round(m.length, 4))
    assert all(len(v) == 1 for v in length.values()), length


def test_no_first_nest_is_wasted_on_markers_longer_than_the_table():
    inst = order({"S": 200, "M": 275, "L": 250, "XL": 200})
    run = pipeline._Run(inst, "free_180", Limits(max_table_len=150.0), profile="max", seed=0, custom_piece_angles=None,
                        time_budget_s=240.0, progress=None, options={"workers": 4})
    run.eff = Limits(max_plies=80, max_table_len=150.0)
    keys = optimizer.Search(run, 240.0).first_ratios()
    assert keys and all(inst.ratio_area(dict(k)) <= inst.W * 150.0 for k in keys)


def test_angle_respects_a_short_table(fake_engine):
    """Four of these sets need a longer table. Alone, a set fits on 350 mm of table only when turned by 90 degrees."""
    bar = [[0, 0], [400, 0], [400, 150], [0, 150]]
    inst = load_instance({"W": 500.0, "order": {"M": 40}, "pieces": [{"id": "bar", "size": "M", "quantity": 1, "vertices": bar}]}, "bars")
    assert choose_theta(inst, "one_way", Limits(max_table_len=350.0), time_s=3.0, workers=4)[0] == 90.0
    assert choose_theta(inst, "one_way", None, time_s=3.0, workers=4)[1]


def test_engine_failure_still_gives_a_valid_plan(monkeypatch):
    def broken(instance, req):
        raise nesting.NestError("no engine")

    monkeypatch.setattr(nesting, "nest_marker", broken)
    t = time.perf_counter()
    res = solve(order({"S": 12, "M": 30}), budget=2.0)
    assert res.best.valid and time.perf_counter() - t < 6.0


@pytest.mark.parametrize("doc, mode, budget, at_least", [(EX1_INPUT, "bundle_one_way", 8.0, 80.0),
                                                         (EX2_INPUT, "free_180", 30.0, 85.0)])
def test_real_engine_on_the_statement_examples(doc, mode, budget, at_least):
    """Tiny kits: a good marker needs dozens of sets to fill the fabric width, and the odd products left over need small
    markers of their own. Tuning for the ten orders once dropped example 2 from 88 % to 73 % unnoticed."""
    inst = load_instance(doc, "example")
    t = time.perf_counter()
    res = solve_order(inst, mode, profile="max", time_budget_s=budget, options={"workers": 4})
    assert time.perf_counter() - t < budget + 2.0
    assert res.best.valid and res.best.efficiency_pct > at_least
