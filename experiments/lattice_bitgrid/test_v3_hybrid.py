"""Tests for the pure helpers of v3_hybrid.py (no solver, no spyrrow)."""
from __future__ import annotations

import math
from pathlib import Path
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import v3_hybrid as H  # noqa: E402


def _poly(local, ang_deg, t):
    c, s = math.cos(math.radians(ang_deg)), math.sin(math.radians(ang_deg))
    return [[x * c - y * s + t[0], x * s + y * c + t[1]] for x, y in local]


def test_placement_tuple_recovers_rigid_motion():
    local = [(0.0, 0.0), (120.0, 0.0), (120.0, 40.0), (30.0, 70.0)]
    piece = SimpleNamespace(vertices=local, radius=None)
    for ang in (0.0, 37.25, 180.0, 271.5):
        pl = {"piece_id": "a", "set_id": 0, "vertices": _poly(local, ang, (500.0, 300.0))}
        pid, a, tx, ty = H.placement_tuple(pl, piece)
        assert pid == "a" and abs((a - ang + 180.0) % 360.0 - 180.0) < 1e-9
        assert abs(tx - 500.0) < 1e-6 and abs(ty - 300.0) < 1e-6
    circ = {"piece_id": "c", "set_id": 0, "center": [10.0, 20.0]}
    assert H.placement_tuple(circ, SimpleNamespace(vertices=None, radius=5.0)) == ("c", 0.0, 10.0, 20.0)


def test_shelf_append_boxes_disjoint_inside_height_after_start():
    local = [(0.0, 0.0), (100.0, 0.0), (100.0, 300.0), (0.0, 300.0)]
    pieces = {"r": SimpleNamespace(vertices=local, radius=None), "c": SimpleNamespace(vertices=None, radius=40.0)}
    extra = [{"piece_id": "r", "set_id": 5, "vertices": _poly(local, 90.0 * (i % 2), (1000.0 * i, 50.0))}
             for i in range(5)]
    extra.append({"piece_id": "c", "set_id": 5, "center": [7.0, 900.0]})
    out, end = H.shelf_append(extra, pieces, 2000.0, 700.0)
    assert len(out) == len(extra)
    boxes = []
    for (pid, ang, tx, ty), pl in zip(out, sorted(extra, key=lambda p: -(H.bbox(p, pieces)[3] - H.bbox(p, pieces)[1]))):
        if pid == "c":
            b = (tx - 40.0, ty - 40.0, tx + 40.0, ty + 40.0)
        else:
            pts = _poly(local, ang, (tx, ty))
            b = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
        assert b[0] >= 2000.0 and b[1] >= -1e-9 and b[3] <= 700.0 + 1e-9 and b[2] <= end + 1e-9
        boxes.append(b)
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (a, b)


def test_complete_kits_needs_exact_quantities():
    pls = [{"piece_id": "a", "set_id": 0}, {"piece_id": "a", "set_id": 0}, {"piece_id": "b", "set_id": 0},
           {"piece_id": "a", "set_id": 1}, {"piece_id": "b", "set_id": 1},
           {"piece_id": "a", "set_id": 2}, {"piece_id": "a", "set_id": 2}, {"piece_id": "b", "set_id": 2}]
    assert H.complete_kits(pls, {"a": 2, "b": 1}) == [0, 2]
