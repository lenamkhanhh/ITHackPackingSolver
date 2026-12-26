"""Residual pairs and 2-for-2 exchanges of the `max` profile (fake engine; the geometry is the toy shelf nester)."""
from __future__ import annotations

import math

import numpy as np
import pytest

from finals_core.checker import check_solution
from finals_core.cop.column_gen import Column
from finals_core.cop.milp_planner import _prune_by_reduced_cost
from finals_core.cop.pairs import exchange_targets, residual_pairs
from finals_core.optimizer import Search
from finals_core.pipeline import _Run
from finals_core.schema import Limits
from finals_core.tests.test_optimizer import fake_engine, order, solve  # noqa: F401 - the fixture is used by name

STRUCTURED = {"S": 160, "M": 160, "L": 125, "XL": 85}        # S = M and gcd 5: the remainder of a is a multiple of a ratio
PLAIN = {"S": 197, "M": 181, "L": 139}                          # coprime quantities, remainders have gcd 1


def make_search(quantities, *, pairs="auto", limits=None, **opts):
    inst = order(quantities, quantity=18)                     # 19 pieces a set: 8 sets a marker
    run = _Run(inst, "free_180", limits, profile="max", seed=1, custom_piece_angles=None, time_budget_s=20.0,
               progress=None, options={"workers": 4, "pairs": pairs, **opts})
    return Search(run, 20.0)


def vectors(search):
    return [search.vec(k) for k in search.columns]


def test_residual_pairs_cover_the_order_exactly_and_respect_the_sets():
    D = (160, 160, 125, 85)
    pairs = residual_pairs(D, [(2, 2, 1, 1), (1, 1, 1, 1), (3, 3, 2, 1)], max_sets=12)
    assert pairs
    for p in pairs:
        assert p.a != p.b and 1 <= sum(p.b) <= 12 and p.k >= 1 and p.h >= 1
        assert all(p.k * x + p.h * y == d for x, y, d in zip(p.a, p.b, D))
    assert any(p.a == (2, 2, 1, 1) and p.b == (0, 0, 9, 1) and (p.k, p.h) == (80, 5) for p in pairs)
    assert residual_pairs(D, [(2, 2, 1, 1)], max_sets=9) == [p for p in pairs if p.a == (2, 2, 1, 1) and sum(p.b) <= 9]


def test_residual_pairs_need_a_remainder_with_structure():
    assert residual_pairs((197, 181, 139), [(2, 2, 2), (1, 1, 1), (3, 2, 2)], max_sets=6) == []
    assert all(p.k * p.a[0] + p.h * p.b[0] == 10 for p in residual_pairs((10,), [(1,)], max_sets=4))   # no empty tail


def test_exchange_keeps_the_sets_and_only_proposes_what_is_not_measured():
    a, b, c = (2, 1, 0), (0, 1, 2), (1, 1, 1)
    measured = {a: 100.0, b: 100.0, c: 70.0, (1, 0, 0): 40.0}
    plan = {a: 10, b: 6}
    out = exchange_targets(plan, measured, lambda v: 60.0, lambda v: min(v) >= 0 and sum(v) <= 6, 5)
    assert [e.d for e in out] == [(1, 1, 1)] or all(e.d not in measured for e in out)
    for e in out:
        assert tuple(x + y for x, y in zip(e.a, e.b)) == tuple(x + y for x, y in zip(e.c, e.d))
        assert e.plies == min(plan[e.a], plan[e.b]) if e.a != e.b else plan[e.a] // 2
        assert math.isclose(e.gain, e.plies * (measured[e.a] + measured[e.b] - measured[e.c] - 60.0))
    assert exchange_targets(plan, measured, lambda v: 1e9, lambda v: True, 5) == []        # d predicted too long


def test_prune_keeps_the_requested_keys(fake_engine):
    s = make_search(STRUCTURED, pairs="off")
    cols = [(c, min(s.inst.order[x] // v for x, v in c.ratio.items())) for c in s.columns.values()]
    sizes = s.sizes
    D = np.array([s.inst.order[x] for x in sizes], float)
    kept = _prune_by_reduced_cost(sizes, D, cols, None, 0.0, 10)
    tail = next(c.key for c, _ in cols if c.key not in {k.key for k, _ in kept})
    assert len(kept) < len(cols)
    kept = _prune_by_reduced_cost(sizes, D, cols, None, 0.0, 10, frozenset({tail}))
    assert tail in {c.key for c, _ in kept}


def test_option_off_leaves_the_columns_exactly_as_before(fake_engine):
    off, default, blind = (make_search(STRUCTURED, pairs=p) for p in ("off", None, "always"))
    assert list(off.columns) == list(default.columns) == list(blind.columns)
    assert off.pair_cap == off.max_sets and not off.pair_added
    off.refresh_pairs  # present, but next_key never calls it with the option off
    res = solve(order({"S": 60, "M": 90, "L": 45}))
    assert res.best.valid


def test_signal_gate_follows_the_remainder_structure(fake_engine):
    limits = None
    plain = make_search(PLAIN, limits=limits)
    assert residual_pairs(plain.demand, vectors(plain), plain.pair_cap) == []
    pot = {k: plain.potential(k) for k in plain.columns}
    plain.refresh_pairs(pot, plain.plan(pot))
    assert not plain.pair_keep and not plain.pair_added

    structured = make_search(STRUCTURED, limits=limits, pair_margin=0.5)
    assert residual_pairs(structured.demand, vectors(structured), structured.pair_cap)
    pot = {k: structured.potential(k) for k in structured.columns}
    structured.refresh_pairs(pot, structured.plan(pot))
    assert structured.pair_keep and set(structured.pair_stakes) == set(structured.pair_keep)
    assert all(k in structured.columns for k in structured.pair_keep)

    closed = make_search(STRUCTURED, limits=limits, pair_margin=-0.5)        # structure, but pairs far from competitive
    pot = {k: closed.potential(k) for k in closed.columns}
    closed.refresh_pairs(pot, closed.plan(pot))
    assert not closed.pair_keep

    blind = make_search(PLAIN, pairs="always", limits=limits)                # blind selection: no gate, but still no pair
    pot = {k: blind.potential(k) for k in blind.columns}
    blind.refresh_pairs(pot, blind.plan(pot))
    assert not blind.pair_keep


def test_pair_columns_beyond_the_usual_size_respect_every_limit(fake_engine):
    s = make_search(STRUCTURED, pair_extra_sets=4)
    cap = s.max_sets
    assert cap == 8 and s.pair_cap == 12
    big = s.vec(next(k for k in s.columns))
    assert s.add_column(big) and not s.pair_added                                        # already a column
    wide = (0, 0, s.pair_cap - 1, 1)
    assert s.key_of(wide) not in s.columns and s.add_column(wide)
    assert s.key_of(wide) in s.columns and s.columns[s.key_of(wide)].n_sets == s.pair_cap
    assert not s.add_column((0, 0, s.pair_cap, 1)) and not s.add_column((200, 0, 0, 0))   # too many sets / above the order
    user = make_search(STRUCTURED, limits=Limits(None, 5, None), pair_extra_sets=4)
    assert user.pair_cap <= 5 and user.max_sets <= 5


@pytest.mark.parametrize("mode", ["always", "auto"])
def test_search_with_pairs_returns_valid_exact_plans(fake_engine, mode):
    inst = order(STRUCTURED)
    limits = Limits(max_plies=40, max_sets=6)
    res = solve_order_pairs(inst, mode, limits)
    assert len(res.plans) >= 3 and res.best.valid
    for plan in res.plans:
        out = plan.solution.to_output_json()
        assert check_solution(inst, out, "free_180", limits).ok
        assert all(m.n_sets <= 6 and all(h <= 40 for h in m.spreads) for m in plan.solution.markers)


def solve_order_pairs(inst, mode, limits):
    from finals_core.pipeline import solve_order
    return solve_order(inst, "free_180", limits, profile="max", time_budget_s=4.0,
                       options={"workers": 4, "slp": False, "pairs": mode})
