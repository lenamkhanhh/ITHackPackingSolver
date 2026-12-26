"""The `max` profile: optimistic plan-and-nest search. The engine is replaced by the shelf nester (instant, always
valid) with an artificial seed-dependent shortfall, so the tests exercise the search and not spyrrow."""
from __future__ import annotations

from concurrent.futures import Future
from dataclasses import replace
import threading
import time

import pytest

from finals_core import nesting, optimizer, pipeline
from finals_core.checker import check_solution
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
    plain = next(p for p in res.plans if p.strategy == "max_efficiency")
    assert res.best.fabric_mm <= plain.fabric_mm + 1e-6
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


@pytest.mark.parametrize("shortening, wins", [(0.98, True), (0.999, False), (None, False)])
def test_race_keeps_big_pieces_first_only_when_clearly_shorter(monkeypatch, shortening, wins):
    seen = []

    def plain(instance, req):
        seen.append(("plain", req.ratio, req.bundle_k, req.time_s, req.seed))
        return nesting.shelf_nest(instance, req)

    def big_first(instance, req, **kw):
        seen.append(("big", req.ratio, req.bundle_k, req.time_s, req.seed))
        if shortening is None:
            raise nesting.NestError("no layout")
        r = nesting.shelf_nest(instance, req)
        return replace(r, length=r.length * shortening)

    monkeypatch.setattr(nesting, "nest_marker", plain)
    monkeypatch.setattr(optimizer.lns, "nest_big_first", big_first)
    monkeypatch.setattr(optimizer, "LEGS_SEEDS", 3)
    monkeypatch.setattr(optimizer, "LEGS_SHARE", 0.0)
    run = pipeline._Run(order({"S": 20, "M": 20}), "bundle_one_way", None, profile="max", seed=1, custom_piece_angles=None,
                        time_budget_s=60.0, progress=None, options={"workers": 4})
    search = optimizer.Search(run, 60.0)
    search.race()
    assert search.legs is wins
    assert {s[0] for s in seen} == {"plain", "big"} and seen[0][1:] == seen[1][1:]          # the same marker both ways


KEY = ratio_key({"S": 1, "M": 1})


@pytest.fixture
def mix(monkeypatch):
    """Makes one_way searches with LEGS_MIX on."""
    monkeypatch.setattr(optimizer, "LEGS_SEEDS", 3)
    monkeypatch.setattr(optimizer, "LEGS_SHARE", 0.0)
    monkeypatch.setattr(optimizer, "LEGS_MIX", True)

    def search(mode="one_way"):
        run = pipeline._Run(order({"S": 20, "M": 20}), mode, None, profile="max", seed=1, custom_piece_angles=None,
                            time_budget_s=600.0, progress=None, options={"workers": 4})
        return optimizer.Search(run, 600.0)

    return search


def begin(search, key=KEY):
    """The next task for `key`, from scratch, as the main loop starts it."""
    search.entry(key).alive = []
    task = search.make_task(key)
    search.entry(key).running += 1
    return task


def end(search, task, factor=1.0, why=None, error=None):
    """Finish `task` with the shelf layout, its length times `factor`. Returns whether it was big pieces first."""
    future = Future()
    if error:
        future.set_exception(error)
    else:
        r = nesting.shelf_nest(search.inst, nesting.NestRequest(dict(task.key), search.mode, 1.0))
        if task.legs:
            r.meta["big_first"] = {"why": why} if why else {"big_length": 1.0}
        future.set_result(replace(r, length=r.length * factor))
    search.finished(task, future)
    return task.legs


@pytest.mark.parametrize("big_factor, better", [(1.05, False), (0.95, True)])
def test_mix_three_each_way_then_the_better_way_gets_four_of_five(mix, big_factor, better):
    search = mix()

    def one():
        task = begin(search)
        assert task.time_s == int((optimizer.LEGS_TIME if task.legs else 1.0) * search.nest_seconds(KEY))
        return end(search, task, big_factor if task.legs else 1.0)

    assert [one() for _ in range(6)] == [False, True] * 3
    ways = [one() for _ in range(20)]
    assert all(ways[i:i + 5].count(better) == 4 for i in range(16))


def test_mix_compares_both_ways_with_the_model_of_the_moment(mix, monkeypatch):
    keys = ratio_key({"S": 1}), ratio_key({"S": 4})          # one for each way
    predicted = {k: nesting.shelf_nest(order({"S": 20, "M": 20}), nesting.NestRequest(dict(k), "one_way", 1.0)).length for k in keys}
    monkeypatch.setattr(optimizer.LengthModel, "length", lambda self, key: predicted[key])
    search = mix()
    shelf = predicted[keys[1]]
    predicted[keys[1]] = 1.05 * shelf                        # big pieces first looks 5 % shorter than expected ...
    assert [end(search, begin(search, keys[i % 2])) for i in range(6)] == [False, True] * 3
    predicted[keys[1]] = 0.95 * shelf                        # ... until the model has learnt that ratio
    assert not begin(search, keys[0]).legs


def test_mix_leaves_continuations_alone(mix):
    search = mix()
    e = search.entry(KEY)
    e.runs = optimizer.FRESH_NESTS + 1
    e.alive = [optimizer.Layout(nesting.shelf_nest(search.inst, nesting.NestRequest(dict(KEY), "one_way", 1.0)))]
    task = search.make_task(KEY)
    assert task.parent is not None and not task.legs and task.time_s == int(search.nest_seconds(KEY))
    e.running += 1
    end(search, task)
    assert search.way_started == [0, 0] and search.way_results == ([], [])


def test_mix_a_fallback_is_no_sample_and_three_of_them_end_big_pieces_first(mix):
    search = mix()
    ways = [end(search, begin(search), why="nothing to split") for _ in range(12)]
    assert ways.count(True) == 3 and not any(ways[-6:])
    assert search.way_results[True] == [] and len(search.way_results[False]) == 9
    assert search.entry(KEY).runs == 12                      # their layouts are used all the same


@pytest.mark.parametrize("flags, mode, legs", [
    ({"LEGS_MIX": False}, "one_way", True), ({"LEGS_RACE": True}, "one_way", True), ({}, "bundle_one_way", True),
    ({"LEGS_SEEDS": 0}, "one_way", False), ({"LEGS_SEEDS": 0, "LEGS_MIX": False}, "one_way", False), ({}, "free_180", False)])
def test_mix_is_off_with_the_race_in_other_modes_and_without_seeds(mix, monkeypatch, flags, mode, legs):
    for name, value in flags.items():
        monkeypatch.setattr(optimizer, name, value)
    search = mix(mode)
    ways = []
    for _ in range(8):
        task = begin(search)
        ways.append(end(search, task))
    assert ways == [legs] * 8 and search.way_started == [0, 0] and search.way_results == ([], [])


def test_mix_first_ratios_know_the_cost_of_big_pieces_first(mix, monkeypatch):
    monkeypatch.setattr(optimizer, "FIRST_SHARE", 0.06)
    monkeypatch.setattr(optimizer.Search, "nest_seconds", lambda self, key: 10.0)
    assert len(mix().first_ratios()) == 4                    # 2 slots x 600 s: 80 nests, half of them twice as long
    monkeypatch.setattr(optimizer, "LEGS_MIX", False)
    assert len(mix().first_ratios()) == 7                    # 120 nests


def test_engine_failure_still_gives_a_valid_plan(monkeypatch):
    def broken(instance, req):
        raise nesting.NestError("no engine")

    monkeypatch.setattr(nesting, "nest_marker", broken)
    t = time.perf_counter()
    res = solve(order({"S": 12, "M": 30}), budget=2.0)
    assert res.best.valid and time.perf_counter() - t < 6.0


def test_mix_counts_finished_and_running_nests(mix):
    search = mix()
    tasks = [begin(search) for _ in range(8)]
    assert [t.legs for t in tasks] == [False, True] * 4      # nothing is finished: still alternating
    for t in tasks[:5]:
        end(search, t, 0.95 if t.legs else 1.0)
    assert not begin(search).legs                            # 3 and 2 finished, 4 and 4 with those running


def test_mix_failed_and_invalid_nests_do_not_block(mix, monkeypatch):
    def ways(search, broken):
        out = []
        for _ in range(12):
            task = begin(search)
            out.append(end(search, task, error=nesting.NestError("no layout") if task.legs in broken else None))
        return out

    got = ways(mix(), {False})
    assert got.count(False) == 3 and all(got[-5:])
    got = ways(mix(), {True})
    assert got.count(True) == 3 and not any(got[-5:])
    assert not any(ways(mix(), {True, False})[-5:])          # no way works: the plain one goes on
    search = mix()
    monkeypatch.setattr(search.run, "check_marker", lambda *a, **kw: (False, ["overlap"], {"overlap"}))
    end(search, begin(search))
    assert search.way_results == ([], []) and search.way_failed == [1, 0]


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
