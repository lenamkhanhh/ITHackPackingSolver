"""Tests of finals_core.nesting.columns: layouts of long pieces built from stacks, and their use in nest_big_first."""
from __future__ import annotations

from collections import Counter

import pytest

from finals_core.nesting import lns
from finals_core.nesting.columns import column_skeleton
from finals_core.nesting.fallback import check_one_marker
from finals_core.nesting.spyrrow_engine import NestRequest
from finals_core.schema import Instance, Piece, marker_length


def _leg(name: str, size: str, k: float, quantity: int = 1) -> Piece:
    """A trouser leg: narrow hem on the left, crotch point near the right end; input corner away from the origin."""
    v = ((0, 90), (500, 60), (800, 0), (830, 60), (1000, 80), (990, 330), (600, 300), (0, 260))
    return Piece(name, size, quantity, tuple((x * k - 70.0, y * k + 40.0) for x, y in v))


def _pocket(size: str) -> Piece:
    return Piece("P", size, 2, ((0.0, 0.0), (120.0, 0.0), (120.0, 90.0), (0.0, 90.0)))


LEGS = (_leg("F", "S", 0.9), _leg("B", "S", 1.0, 2), _leg("F", "M", 0.95), _leg("B", "M", 1.05, 2))
TROUSERS = Instance("legs", 1500.0, {"S": 2, "M": 2}, LEGS)


@pytest.mark.parametrize("ratio", [{"S": 1}, {"S": 2, "M": 1}])
def test_layout_is_valid_and_has_every_leg_once(ratio):
    out = column_skeleton(TROUSERS, ratio, seed=1, time_s=2.0)
    assert out is not None
    assert Counter((p.size, p.piece_id) for p in out) == {
        (p.size, p.id): p.quantity * ratio[p.size] for p in LEGS if p.size in ratio}
    assert {p.angle for p in out} == {0}
    assert check_one_marker(TROUSERS, ratio, out, "one_way").ok
    assert marker_length(out) < sum(1050.0 for _ in out) / 2         # legs do lie above each other


def test_none_instead_of_an_exception():
    tall = Instance("tall", 300.0, {"S": 1}, (LEGS[1],))
    assert column_skeleton(tall, {"S": 1}, time_s=0.5) is None         # higher than the fabric is wide
    assert column_skeleton(TROUSERS, {}, time_s=0.5) is None
    assert column_skeleton(TROUSERS, {"XL": 1}, time_s=0.5) is None    # a size without pieces
    assert column_skeleton(TROUSERS, {"S": 1}, time_s=0.0) is None     # no time


def test_big_first_takes_part_in_the_contest_only_when_asked():
    inst = Instance("trousers", 1500.0, {"S": 1, "M": 1}, LEGS + (_pocket("S"), _pocket("M")))
    ratio = {"S": 1, "M": 1}
    out = lns.nest_big_first(inst, NestRequest(ratio, "one_way", 8.0, sep_mm=0.04, workers=2), columns=True)
    info = out.meta["big_first"]
    assert "why" not in info and len(info["lengths"]) == 2 and info["big_length"] == min(info["lengths"])
    assert check_one_marker(inst, ratio, out.placements, "one_way").ok


@pytest.mark.parametrize("mode,columns", [("one_way", False), ("free_180", True)])
def test_no_columns_by_default_or_in_other_modes(monkeypatch, mode, columns):
    def never(*_a, **_k):
        raise AssertionError("columns must not be built")

    monkeypatch.setattr(lns, "column_skeleton", never)
    inst = Instance("trousers", 1500.0, {"S": 1}, LEGS[:2] + (_pocket("S"),))
    out = lns.nest_big_first(inst, NestRequest({"S": 1}, mode, 6.0, sep_mm=0.04, workers=2), columns=columns)
    assert "lengths" not in out.meta["big_first"]
