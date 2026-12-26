"""Periodic tiles (period P along x) from the patched spyrrow: p1 = translation, p2 = alternating half turn.

Import spyrrow only through finals_core (env FINALS_SPYRROW_DIR = folder with the patched wheel).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from finals_core.nesting import spyrrow_engine as E  # noqa: E402
from finals_core.schema import make_placement, marker_length, normalize_left  # noqa: E402

SAFETY = E.Y_SAFETY_MM
SEP = 0.04


@dataclass
class Tile:
    ratio: dict
    mode: str
    kind: str                 # "p1" | "p2"
    period: float
    placed: dict              # item id -> [(tx, ty, angle)] as returned by the engine (y without SAFETY)
    time_s: float


def make_items(inst, specs, mult=1):
    sp = E._load_spyrrow()
    return [sp.Item(s.item_id, [tuple(v) for v in inst.piece(s.size, s.piece_id).vertices], s.demand * mult,
                    [float(a) for a in s.angles]) for s in specs]


def solve_tile(inst, ratio, mode, kind, time_s, seed, workers=2, sep=SEP, **cfg):
    if kind == "p2" and mode == "one_way":
        raise ValueError("p2 turns every second copy: not legal in one_way")
    sp = E._load_spyrrow()
    specs = E.build_specs(inst, ratio, mode)
    H = float(inst.W) - 2 * SAFETY
    problem = sp.StripPackingInstance("tile", H, make_items(inst, specs))
    config = sp.StripPackingConfig(min_items_separation=sep, total_computation_time=int(time_s), num_workers=workers,
                                   seed=seed, **cfg)
    t0 = time.perf_counter()
    sol = problem.solve(config, None, None, {"periodic": 1.0 if kind == "p1" else 2.0})
    placed = defaultdict(list)
    for pi in sol.placed_items:
        placed[pi.id].append((*map(float, pi.translation), E._rotation_to_angle(pi.rotation)))
    return Tile(dict(ratio), mode, kind, float(sol.width), dict(placed), time.perf_counter() - t0)


def best_cut(inst, tile):
    """p1 only: use for every piece the copy whose left edge is in [c, c + P), with the c giving the least overhang."""
    if tile.kind != "p1":
        return tile
    P = tile.period
    rows = []
    for iid, copies in tile.placed.items():
        piece = inst.piece(*iid.split("#")[0].split(":", 1))
        for tx, ty, a in copies:
            xs = [x for x, _ in piece.placed(a, tx, ty)]
            rows.append((iid, tx, ty, a, min(xs), max(xs)))
    best = None
    for c in [r[4] for r in rows]:
        # -1e-9: the piece defining the cut must stay at c itself
        sh = [-(((r[4] - c + 1e-9) // P) * P) for r in rows]
        span = max(r[5] + d for r, d in zip(rows, sh)) - min(r[4] + d for r, d in zip(rows, sh))
        if best is None or span < best[0]:
            best = (span, sh)
    placed = defaultdict(list)
    for r, d in zip(rows, best[1]):
        placed[r[0]].append((r[1] + d, r[2], r[3]))
    return Tile(tile.ratio, tile.mode, tile.kind, P, dict(placed), tile.time_s)


def copy_of(inst, tile, m):
    """Placed items of copy m."""
    P, H = tile.period, float(inst.W) - 2 * SAFETY
    if tile.kind == "p1" or m % 2 == 0:
        return {i: [(x + m * P, y, a) for x, y, a in v] for i, v in tile.placed.items()}
    return {i: [((m + 1) * P - x, H - y, (a + 180) % 360) for x, y, a in v] for i, v in tile.placed.items()}


def unroll(inst, tile, k):
    """Finite marker of k copies (placements with set ids, left edge at 0) and its ratio."""
    specs = E.build_specs(inst, tile.ratio, tile.mode)
    n = sum(tile.ratio.values())
    out = []
    for m in range(k):
        for p in E.assign_sets(inst, specs, copy_of(inst, tile, m), SAFETY):
            p.set_id += m * n
            out.append(p)
    # set ids must be grouped by size over the whole marker only by meaning, not by order: the checker reads p.size
    return normalize_left(out), {s: c * k for s, c in tile.ratio.items()}


def strict_errors(inst, ratio, mode, placements):
    return E.check_marker_strict(inst, ratio, mode, placements)


def efficiency(inst, ratio, length):
    return 100.0 * inst.ratio_area(ratio) / (length * inst.W)


# ---------------------------- finite markers: UNTESTED, never run (step 3 was not reached)

def _bounds(inst, iid, it):
    xs = [x for x, _ in inst.piece(*iid.split("#")[0].split(":", 1)).placed(it[2], it[0], it[1])]
    return min(xs), max(xs)


def flatten_right(inst, tile, pinned, free, barrier, time_s, seed, workers=2, turned=False, sep=SEP):
    """Shorten the right end: `free` pieces move, `pinned` stay. All dicts item id -> [(tx, ty, angle)].

    turned: the whole sub-problem is given a half turn first, so the LEFT end becomes the right one. The shapes are
    turned too (vertices negated), so every piece keeps its allowed angles: legal in one_way as well.
    Returns the new `free` (old one when nothing was gained).
    """
    sp = E._load_spyrrow()
    H = float(inst.W) - 2 * SAFETY
    sgn = -1.0 if turned else 1.0
    f = (lambda t: (-t[0], H - t[1], t[2])) if turned else (lambda t: t)
    specs = E.build_specs(inst, tile.ratio, tile.mode)
    n_copies = (sum(map(len, pinned.values())) + sum(map(len, free.values()))) // sum(s.demand for s in specs)
    items = [sp.Item(s.item_id, [(sgn * x, sgn * y) for x, y in inst.piece(s.size, s.piece_id).vertices],
                     s.demand * n_copies, [float(a) for a in s.angles]) for s in specs]
    bx = [b for d in (pinned, free) for i, v in d.items() for it in v for b in _bounds(inst, i, it)]
    x0, x1 = (-max(bx), -min(bx)) if turned else (min(bx), max(bx))
    old_end = max(b for i, v in free.items() for it in v for b in (sgn * _bounds(inst, i, it)[0], sgn * _bounds(inst, i, it)[1]))
    for cut in (0.002, 0.006, 0.012):          # the start must be feasible: ask for a little less clearance
        s2 = sep - cut
        off = 2 * sep + 0.01 - x0
        g = lambda t: (t[0] + off, t[1], t[2])
        P0 = [(i, g(f(t))) for i, v in pinned.items() for t in v]
        F0 = [(i, g(f(t))) for i, v in free.items() for t in v]
        init = sp.StripPackingSolution(x1 - x0 + 4 * sep + 0.02,
                                       [sp.PlacedItem(i, (t[0], t[1]), float(t[2])) for i, t in P0 + F0])
        ov = {"pin_first_n": float(len(P0))}
        if barrier is not None:
            ov["free_x_min"] = float(sgn * barrier + off + 2 * sep)
        try:
            cfg = sp.StripPackingConfig(min_items_separation=s2, total_computation_time=int(time_s),
                                        num_workers=workers, seed=seed)
            sol = sp.StripPackingInstance("cap", H, items).solve(cfg, None, init, ov)
            break
        except (ValueError, RuntimeError) as exc:
            err = exc
    else:
        return free, {"ok": False, "why": str(err)[:200]}
    pool = [(p.id, (*map(float, p.translation), E._rotation_to_angle(p.rotation))) for p in sol.placed_items]
    for i, t in P0:
        for j, (pi, pt) in enumerate(pool):
            if pi == i and pt[2] == t[2] and abs(pt[0] - t[0]) < 0.01 and abs(pt[1] - t[1]) < 0.01:
                del pool[j]
                break
        else:
            return free, {"ok": False, "why": "a pinned piece moved"}
    new = defaultdict(list)
    for i, t in pool:
        new[i].append(f((t[0] - off, t[1], t[2])))       # f is its own inverse
    end = max(b for i, v in new.items() for it in v for b in (sgn * _bounds(inst, i, it)[0], sgn * _bounds(inst, i, it)[1]))
    if end >= old_end:
        return free, {"ok": True, "gain": 0.0}
    return dict(new), {"ok": True, "gain": old_end - end}


def finite_marker(inst, tile, k, cap_time, seed, workers=2):
    """k copies, first and last copy re-nested against flat ends, the copies between them untouched (k >= 3)."""
    if k < 3:
        raise ValueError("k >= 3: one free copy at each end and at least one pinned copy")
    copies = [copy_of(inst, tile, m) for m in range(k)]
    right = lambda c: max(_bounds(inst, i, it)[1] for i, v in c.items() for it in v)
    left = lambda c: min(_bounds(inst, i, it)[0] for i, v in c.items() for it in v)
    info = {}
    t = max(1, int(cap_time // 2))
    copies[-1], info["right"] = flatten_right(inst, tile, copies[-2], copies[-1], right(copies[-3]), t, seed, workers)
    # k = 3: the only pinned copy serves both ends, and the new right copy must not be hit by the left one
    copies[0], info["left"] = flatten_right(inst, tile, copies[1], copies[0], left(copies[2]), t, seed, workers, True)
    specs = E.build_specs(inst, tile.ratio, tile.mode)
    out = []
    for m, c in enumerate(copies):
        for p in E.assign_sets(inst, specs, c, SAFETY):
            p.set_id += m * sum(tile.ratio.values())
            out.append(p)
    return normalize_left(out), {s: c * k for s, c in tile.ratio.items()}, info
