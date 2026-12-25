"""Independent cross-validation of rust_core geom.rs / layout.rs against shapely (the checker's GEOS).

    python xval_geom.py [--procs 3] [--scale 1.0] [--seed N] [--bench]

For every op (dist, first_contact, last_exit, push_limit, can_place, self_check) the script generates
deterministic queries from REAL pieces (DEV30 + RealGarment-v2, circles included), runs them through the
release `geom_probe` binary, and checks the answers against shapely with the checker's own distance
(max(0, a.distance(b) - ra - rb)). Failures are saved to failures/*.json; counts and errors go to
results/summary.json (read by XVAL_REPORT.md).
"""
from __future__ import annotations

import argparse
import ctypes
import json
import math
import os
import re
import subprocess
import sys
import time
import traceback
from collections import Counter, defaultdict
from functools import lru_cache
from multiprocessing import get_context

import numpy as np
import shapely

from xval_lib import (GAP, GAP_BLOCK, GAP_VALID, PROBE_EXE, XVAL_DIR, Shape, axis_dirs, dist, dist_along,
                      load_pieces, min_dist_along, scan_below, unit)

MUTATE = bool(os.environ.get("XVAL_MUTATE"))
MASTER_SEED = 20261226
WORK = XVAL_DIR / "work"
FAILURES = XVAL_DIR / "failures"
RESULTS = XVAL_DIR / "results"
THR_BLOCK = GAP_BLOCK - 1e-9      # "dense sampling never below GAP_BLOCK - 1e-9"
THR_GAP = GAP - 1e-9
OP_ID = {"dist": 1, "first_contact": 2, "last_exit": 3, "layout": 4}


# ------------------------------------------------------------------------------------------------
# pool of real pieces
# ------------------------------------------------------------------------------------------------

class Pool:
    def __init__(self):
        pcs = load_pieces()
        self.polys = [p for p in pcs if p["kind"] == "poly"]
        self.circs = [p for p in pcs if p["kind"] == "circle"]
        self.by_src: dict[str, list[dict]] = defaultdict(list)
        for p in pcs:
            self.by_src[p["src"]].append(p)
        self.srcs = sorted(s for s, v in self.by_src.items() if len(v) >= 4)


@lru_cache(maxsize=1)
def get_pool() -> Pool:
    return Pool()


ODD_ANGLES = [0.001, 0.5, 1.0, 7.5, 13.0, 29.999, 30.0, 44.9999, 45.0, 60.0, 89.9999, 90.0001, 120.0, 135.0,
              179.5, 180.0001, 233.3, 270.0001, 315.0, 359.9, 359.999999, -90.0, 450.0, -0.25]


def rand_angle(rng) -> float:
    u = rng.random()
    if u < 0.25:
        return float(rng.choice([0.0, 90.0, 180.0, 270.0]))
    if u < 0.40:
        return float(rng.choice(ODD_ANGLES))
    if u < 0.45:
        return float(rng.integers(0, 360))
    return float(rng.uniform(0.0, 360.0))


def rand_dir(rng) -> np.ndarray:
    u = rng.random()
    if u < 0.40:
        return axis_dirs()[int(rng.integers(0, 4))]
    if u < 0.50:
        return unit([float(rng.choice([-1, 1])), float(rng.choice([-1, 1]))])
    a = rng.uniform(0.0, 2.0 * math.pi)
    return unit([math.cos(a), math.sin(a)])


def rand_piece(rng, pool: Pool, circle_p: float = 0.12) -> dict:
    if pool.circs and rng.random() < circle_p:
        return pool.circs[int(rng.integers(0, len(pool.circs)))]
    return pool.polys[int(rng.integers(0, len(pool.polys)))]


def rand_origin(rng, p: dict) -> tuple[float, float]:
    if rng.random() < 0.5:
        return (0.0, 0.0)
    return (float(rng.uniform(0.0, p["L"])), float(rng.uniform(0.0, p["W"])))


# ------------------------------------------------------------------------------------------------
# geometry helpers for generation
# ------------------------------------------------------------------------------------------------

def near_list(m: Shape, others: list[Shape], d, t0: float, t1: float, margin: float) -> list[Shape]:
    b = m.bb
    x0 = min(b[0] + d[0] * t0, b[0] + d[0] * t1) - margin
    x1 = max(b[2] + d[0] * t0, b[2] + d[0] * t1) + margin
    y0 = min(b[1] + d[1] * t0, b[1] + d[1] * t1) - margin
    y1 = max(b[3] + d[1] * t0, b[3] + d[1] * t1) + margin
    out = []
    for o in others:
        ob = o.bb
        if ob[0] <= x1 and ob[2] >= x0 and ob[1] <= y1 and ob[3] >= y0:
            out.append(o)
    return out


def approach(m: Shape, others: list[Shape], d, delta: float, tmax: float, n: int = 128):
    """Largest t of the first crossing of dist(m + t d, others) = delta (value stays >= delta), or None."""
    near = near_list(m, others, d, 0.0, tmax, delta + GAP + 1.0)
    if not near:
        return None
    ts = np.linspace(0.0, tmax, n)
    ds = min_dist_along(m, near, d, ts)
    if ds[0] <= delta:
        return None
    idx = np.nonzero(ds <= delta)[0]
    if len(idx) == 0:
        return None
    i = int(idx[0])
    lo, hi = float(ts[i - 1]), float(ts[i])
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if min_dist_along(m, near, d, [mid])[0] > delta:
            lo = mid
        else:
            hi = mid
    return lo


def place_pair(rng, pool: Pool, d, extra: float = 0.0):
    """A fixed piece and a moving piece placed upstream of it along -d (bounding boxes separated)."""
    pa, pb = rand_piece(rng, pool), rand_piece(rng, pool)
    fixed = Shape.from_piece(pb, rand_angle(rng), rand_origin(rng, pb))
    mov0 = Shape.from_piece(pa, rand_angle(rng), (0.0, 0.0))
    R = fixed.diag() + mov0.diag() + extra
    lat = rng.uniform(-0.5, 0.5) * min(fixed.diag(), mov0.diag())
    perp = np.array([-d[1], d[0]])
    target = fixed.center() - d * R + perp * lat
    mov = mov0.translated(target - mov0.center())
    return mov, fixed, R


def sep_last(m: Shape, f: Shape, d, t_lo: float) -> float:
    """Last t >= t_lo at which m + t d is still within GAP of f in the L-infinity box sense (else -inf)."""
    mb, fb = m.bb, f.bb
    lim = math.inf
    for ax in (0, 1):
        m0, m1 = mb[ax], mb[ax + 2]
        f0, f1 = fb[ax] - GAP, fb[ax + 2] + GAP
        di = d[ax]
        if di > 0:
            lim = min(lim, (f1 - m0) / di)
        elif di < 0:
            lim = min(lim, (f0 - m1) / di)
        elif not (m0 <= f1 and m1 >= f0):
            return -math.inf
    return lim if lim >= t_lo else -math.inf


# ------------------------------------------------------------------------------------------------
# accumulators
# ------------------------------------------------------------------------------------------------

class Acc:
    def __init__(self, op: str):
        self.op = op
        self.n = 0
        self.skipped = 0
        self.fail = 0
        self.cats: Counter = Counter()
        self.reasons: Counter = Counter()
        self.mx: dict[str, float] = {}
        self.cnt: Counter = Counter()
        self.cert: list[float] = []
        self.probe_s = 0.0
        self.rust_us = 0.0
        self.circle_q = 0
        self.failures: list[dict] = []

    def upd(self, key: str, v: float):
        if v > self.mx.get(key, -math.inf):
            self.mx[key] = float(v)

    def bad(self, reason: str, query: dict, result: dict, **detail):
        self.fail += 1
        self.reasons[reason] += 1
        if len([f for f in self.failures if f["reason"] == reason]) < 6:
            self.failures.append({"op": self.op, "reason": reason, "query": query, "result": result, "detail": detail})


# ------------------------------------------------------------------------------------------------
# dist
# ------------------------------------------------------------------------------------------------

def gen_dist_exact(rng, pool: Pool):
    p = rand_piece(rng, pool, 0.05)
    ang = float(rng.choice([0.0, 90.0, 180.0, 270.0]))
    fixed = Shape.from_piece(p, ang, rand_origin(rng, p))
    b = fixed.bb
    w, h = b[2] - b[0], b[3] - b[1]
    g = float(rng.choice([0.0, 0.5, 1.0, GAP, 1e-9, 2.0, GAP_BLOCK, GAP_VALID]))
    k = rng.integers(0, 5)
    if k == 0:
        v = np.array([0.0, 0.0])
    elif k == 1:
        v = np.array([float(rng.choice([-1, 1])) * (w + g), 0.0])
    elif k == 2:
        v = np.array([0.0, float(rng.choice([-1, 1])) * (h + g)])
    elif k == 3 and not fixed.is_circle:
        i, j = rng.integers(0, len(fixed.xy), 2)
        v = fixed.xy[i] - fixed.xy[j]
    else:
        v = np.array([w * 0.5, h * 0.5])
    if rng.random() < 0.3 and not fixed.is_circle:
        mov = Shape.from_piece(p, float(rng.choice([0.0, 90.0, 180.0, 270.0])), (0.0, 0.0))
        mov = mov.translated(fixed.center() - mov.center() + v)
    else:
        mov = fixed.translated(v)
    return mov, fixed, "exact"


def gen_dist_contain(rng, pool: Pool):
    p1, p2 = rand_piece(rng, pool, 0.2), rand_piece(rng, pool, 0.2)
    s1, s2 = Shape.from_piece(p1, rand_angle(rng)), Shape.from_piece(p2, rand_angle(rng))
    big, small = (s1, s2) if s1.diag() >= s2.diag() else (s2, s1)
    pos = big.translated(rand_origin(rng, p1))
    big = pos
    pt = big.c if big.is_circle else np.array(shapely.point_on_surface(big.g).coords[0])
    small = small.translated(pt - small.center())
    return (small, big, "contain") if rng.random() < 0.5 else (big, small, "contain")


def gen_dist(rng, pool: Pool) -> dict:
    while True:
        u = rng.random()
        if u < 0.10:
            a, b, cat = gen_dist_exact(rng, pool)
        elif u < 0.17:
            a, b, cat = gen_dist_contain(rng, pool)
        else:
            d = rand_dir(rng)
            mov0, fixed, R = place_pair(rng, pool, d, extra=130.0)
            if u < 0.25:
                delta, cat = float(rng.uniform(5.0, 120.0)), "far"
            elif u < 0.45:
                delta, cat = 0.0, "overlap"
            else:
                v = rng.random()
                if v < 0.10:
                    delta, cat = 0.0, "touch0"
                elif v < 0.70:
                    delta, cat = float(rng.uniform(0.0, 5.0)), "near0_5"
                elif v < 0.80:
                    delta, cat = GAP, "near_gap"
                elif v < 0.90:
                    delta, cat = GAP + float(rng.choice([-1e-5, -2e-6, -1e-9, 1e-9, 2e-6, 1e-5])), "near_gap_eps"
                else:
                    delta, cat = float(rng.uniform(1e-9, 0.05)), "near_tiny"
            t = approach(mov0, [fixed], d, delta, 2.0 * R, n=160)
            if t is None:
                continue
            a = mov0.translated(d * t)
            b = fixed
            if cat == "overlap":
                depth = float(rng.uniform(1e-4, 1.0)) * 0.5 * min(a.diag(), b.diag())
                for _ in range(6):
                    a2 = mov0.translated(d * (t + depth))
                    if dist(a2, b) == 0.0:
                        a = a2
                        break
                    depth *= 0.3
        if rng.random() < 0.5:
            a, b = b, a
        q = {"op": "dist", "a": a.to_json(), "b": b.to_json()}
        return {"q": q, "a": a, "b": b, "cat": cat}


def verify_dist(rec, res, acc: Acc):
    a, b = rec["a"], rec["b"]
    exp = dist(a, b)
    got = res["v"]
    sc = max(a.scale(), b.scale())
    err = abs(got - exp)
    acc.upd("abs_err", err)
    acc.upd("rel_err", err / max(1.0, sc))
    if not a.is_circle and not b.is_circle:
        inter = bool(shapely.intersects(a.g, b.g))
        if inter != (exp == 0.0):
            acc.cnt["shapely_intersects_vs_distance_disagree"] += 1
    if exp == 0.0:
        acc.cnt["zero_cases"] += 1
        if got != 0.0:
            # exact boundary touch (zero overlap area) may come out as rounding noise instead of 0.0
            touch_only = (not a.is_circle and not b.is_circle and shapely.intersection(a.g, b.g).area == 0.0)
            if touch_only and got <= 1e-12 * max(1.0, sc):
                acc.cnt["touch_only_tiny_nonzero"] += 1
                acc.upd("touch_only_nonzero_value", got)
            else:
                acc.bad("not_exact_zero", rec["q"], res, expected=exp, got=got)
    elif err > 1e-9 * max(1.0, sc):
        acc.bad("dist_mismatch", rec["q"], res, expected=exp, got=got, err=err, scale=sc)


# ------------------------------------------------------------------------------------------------
# first_contact
# ------------------------------------------------------------------------------------------------

def tangent_dirs(m: Shape, f: Shape, rng):
    line = shapely.shortest_line(m.g, f.g)
    c = np.array(line.coords)
    if len(c) < 2:
        return None
    v = c[-1] - c[0]
    n = math.hypot(v[0], v[1])
    if n < 1e-12:
        return None
    n = v / n
    tang = np.array([-n[1], n[0]]) * float(rng.choice([-1.0, 1.0]))
    k = rng.random()
    if k < 0.35:
        return unit(tang), "tangent"
    if k < 0.50:
        ang = float(rng.uniform(1e-3, 0.1))
        s, c_ = math.sin(ang), math.cos(ang)
        return unit(tang * c_ + n * s), "tilt_in"
    if k < 0.60:
        ang = float(rng.uniform(1e-3, 0.1))
        s, c_ = math.sin(ang), math.cos(ang)
        return unit(tang * c_ - n * s), "tilt_out"
    if k < 0.75:
        return unit(n), "normal_in"
    if k < 0.85:
        return unit(-n), "normal_out"
    if k < 0.95:
        return rand_dir(rng), "random"
    return axis_dirs()[int(rng.integers(0, 4))], "axis"


def choose_tmax(rng, m, f, d, R) -> float:
    u = rng.random()
    if u < 0.12:
        return 1e9
    if u < 0.20:
        return float(rng.choice([0.0, 1e-6, 1e-3]))
    ts = np.linspace(0.0, 2.0 * R, 64)
    ds = dist_along(m, f, d, ts)
    hit = np.nonzero(ds < GAP_BLOCK)[0]
    if u < 0.60 and len(hit):
        return float(ts[hit[0]] * rng.uniform(0.2, 2.0))
    return float(2.0 * R * rng.uniform(0.02, 1.0))


def gen_first_contact(rng, pool: Pool) -> dict:
    while True:
        u = rng.random()
        if u < 0.65:
            d = rand_dir(rng)
            mov0, fixed, R = place_pair(rng, pool, d, extra=130.0)
            if u < 0.40:
                delta, cat = float(rng.uniform(5.0, 120.0)), "far"
            else:
                delta, cat = float(rng.uniform(GAP + 1e-3, GAP + 5.0)), "near"
            t = approach(mov0, [fixed], d, delta, 2.0 * R, n=160)
            if t is None:
                continue
            m = mov0.translated(d * t)
        else:
            d0 = rand_dir(rng)
            mov0, fixed, R = place_pair(rng, pool, d0, extra=130.0)
            delta = float(rng.choice([GAP, GAP, GAP, GAP + 1e-9, GAP_BLOCK + 1e-6, GAP_BLOCK + 5e-7, GAP + 1e-4]))
            t = approach(mov0, [fixed], d0, delta, 2.0 * R, n=160)
            if t is None:
                continue
            m = mov0.translated(d0 * t)
            td = tangent_dirs(m, fixed, rng)
            if td is None:
                continue
            d, sub = td
            cat = "rest_" + sub
        if dist(m, fixed) < GAP_BLOCK - 1e-9:
            continue
        tm = choose_tmax(rng, m, fixed, d, R)
        q = {"op": "first_contact", "moving": m.to_json(), "fixed": fixed.to_json(),
             "d": [float(d[0]), float(d[1])], "t_max": float(tm)}
        return {"q": q, "m": m, "f": fixed, "d": d, "tmax": float(tm), "cat": cat}


def verify_fc(rec, res, acc: Acc):
    m, f, d, tmax = rec["m"], rec["f"], rec["d"], rec["tmax"]
    t = res["t"]
    if not (math.isfinite(t) and -1e-12 <= t <= tmax + 1e-12):
        acc.bad("out_of_range", rec["q"], res, tmax=tmax)
        return
    d0 = float(dist_along(m, f, d, [0.0])[0])
    if d0 < GAP_BLOCK - 1e-9:
        acc.skipped += 1
        return
    fn = lambda ts: dist_along(m, f, d, ts)  # noqa: E731
    bad_t, bad_d, cert, _ = scan_below(fn, 0.0, t, THR_BLOCK)
    acc.cert.append(cert)
    if bad_t is not None:
        acc.bad("tunnelling", rec["q"], res, t_bad=bad_t, dist_bad=bad_d, gap_block=GAP_BLOCK)
        acc.upd("tunnel_depth", GAP_BLOCK - bad_d)
        return
    stopped = t < tmax - 1e-9
    dt = float(fn([t])[0])
    if stopped:
        acc.cnt["stopped"] += 1
        acc.upd("gap_band_err", max(GAP_BLOCK - dt, dt - GAP, 0.0))
        if not (GAP_BLOCK - 1e-7 <= dt <= GAP + 1e-7):
            acc.bad("stop_gap", rec["q"], res, dist_at_t=dt)
            return
        # the stop must be a real block: further along d the distance has to drop below GAP_BLOCK
        extra = np.array([1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1.0, 5.0]) + t
        if dist_along(m, f, d, extra).min() >= GAP_BLOCK:
            acc.cnt["soft_stop_without_block_within_5mm"] += 1
    else:
        acc.cnt["free_to_tmax"] += 1
        # nothing to add: the no-tunnelling scan above covered [0, t_max]


# ------------------------------------------------------------------------------------------------
# last_exit
# ------------------------------------------------------------------------------------------------

def gen_last_exit(rng, pool: Pool) -> dict:
    while True:
        u = rng.random()
        if u < 0.35:
            p = rand_piece(rng, pool, 0.10)
            fixed = Shape.from_piece(p, rand_angle(rng), rand_origin(rng, p))
            m = Shape(xy=None if fixed.is_circle else fixed.xy.copy(), c=fixed.c, r=fixed.r)
            d = axis_dirs()[int(rng.integers(0, 4))] if rng.random() < 0.7 else rand_dir(rng)
            cat = "self"
        else:
            d = rand_dir(rng)
            mov0, fixed, R = place_pair(rng, pool, d, extra=20.0)
            delta = 0.0 if u < 0.65 else float(rng.uniform(0.0, 5.0))
            t = approach(mov0, [fixed], d, delta, 2.0 * R, n=160)
            if t is None:
                continue
            depth = float(rng.uniform(0.0, 0.4)) * min(mov0.diag(), fixed.diag()) if delta == 0.0 else 0.0
            m = mov0.translated(d * (t + depth))
            cat = "overlap" if delta == 0.0 else "near"
        t_lo = float(rng.choice([0.0, 0.0, -1.0, 0.5]))
        tl = sep_last(m, fixed, d, t_lo)
        if not math.isfinite(tl):
            tl = t_lo + 10.0
        if rng.random() < 0.7:
            t_hi, win = tl + float(rng.uniform(0.0, 2.0)), "full"
        else:
            t_hi, win = t_lo + (tl - t_lo) * float(rng.uniform(0.0, 1.0)), "part"
        q = {"op": "last_exit", "moving": m.to_json(), "fixed": fixed.to_json(), "d": [float(d[0]), float(d[1])],
             "t_lo": t_lo, "t_hi": float(t_hi)}
        return {"q": q, "m": m, "f": fixed, "d": d, "t_lo": t_lo, "t_hi": float(t_hi), "tl": tl,
                "cat": f"{cat}_{win}", "full": win == "full"}


def swallowed_with_circle(m: Shape, f: Shape, d, t: float) -> bool:
    """True when one shape lies strictly inside the other with every boundary pair >= GAP apart."""
    if m.is_circle and f.is_circle:
        return float(np.hypot(*(m.c + d * t - f.c))) <= abs(m.r - f.r) - GAP
    if m.is_circle:
        c = m.c + d * t
        pt = shapely.points(c[0], c[1])
        disk_in_poly = bool(shapely.contains(f.g, pt)) and float(shapely.distance(shapely.boundary(f.g), pt)) - m.r >= GAP
        poly_in_disk = float(np.hypot(*(f.xy - c).T).max()) <= m.r - GAP
        return disk_in_poly or poly_in_disk
    if f.is_circle:
        poly_in_disk = float(np.hypot(*(m.xy + d * t - f.c).T).max()) <= f.r - GAP
        mp = shapely.polygons(m.xy + d * t)
        pt = shapely.points(f.c[0], f.c[1])
        disk_in_poly = bool(shapely.contains(mp, pt)) and float(shapely.distance(shapely.boundary(mp), pt)) - f.r >= GAP
        return poly_in_disk or disk_in_poly
    return False


def verify_le(rec, res, acc: Acc):
    m, f, d, t_lo, t_hi, tl = rec["m"], rec["f"], rec["d"], rec["t_lo"], rec["t_hi"], rec["tl"]
    tr = res["t"]  # None = -inf
    fn = lambda ts: dist_along(m, f, d, ts)  # noqa: E731
    if tr is not None and not math.isfinite(tr):
        acc.bad("non_finite", rec["q"], res)
        return
    start = t_lo if tr is None else max(t_lo, tr + 1e-7)
    if start <= t_hi:
        bad_t, bad_d, cert, _ = scan_below(fn, start, t_hi, THR_GAP)
        acc.cert.append(cert)
        if bad_t is not None:
            # Documented contract: sweeps follow BOUNDARIES (a shape cannot enter another without its
            # boundary passing within g). A moving polygon swallowed whole by the fixed one inside a
            # partial window has shape distance 0 but boundaries >= GAP apart. Re-scan on boundaries.
            if not (m.is_circle or f.is_circle):
                fb = shapely.boundary(f.g)

                def bfn(ts):
                    off = ts[:, None] * d[None, :]
                    geoms = shapely.polygons(m.xy[None, :, :] + off[:, None, :])
                    return shapely.distance(shapely.boundary(geoms), fb)

                if float(bfn(np.array([bad_t]))[0]) >= THR_GAP:
                    acc.cnt["limit_swallowed_in_partial_window"] += 1
                    bad_t, bad_d, _, _ = scan_below(bfn, start, t_hi, THR_GAP)
            elif swallowed_with_circle(m, f, d, bad_t):
                acc.cnt["limit_swallowed_in_partial_window"] += 1
                bad_t = None
            if bad_t is not None:
                acc.bad("missed_exit" if tr is not None else "missed_all", rec["q"], res,
                        t_bad=bad_t, dist_bad=bad_d, full=rec["full"])
                return
    if tr is None:
        acc.cnt["never_within_gap"] += 1
        return
    dt = float(fn([tr])[0])
    acc.upd("gap_err_hi", max(0.0, dt - GAP))
    if dt > GAP + 1e-7:
        acc.bad("exit_too_late", rec["q"], res, dist_at_t=dt)
        return
    if rec["full"]:
        acc.upd("gap_err", abs(dt - GAP))
        if dt < GAP - 1e-7:
            acc.bad("exit_gap", rec["q"], res, dist_at_t=dt)
            return
        acc.cnt["full_window_finite"] += 1
    else:
        acc.cnt["part_window_finite"] += 1


# ------------------------------------------------------------------------------------------------
# layouts: push_limit / can_place / self_check
# ------------------------------------------------------------------------------------------------

def border_t(s: Shape, d, L: float, W: float, tmax: float) -> float:
    b = s.bb
    t = tmax
    if d[0] < 0:
        t = min(t, b[0] / -d[0])
    elif d[0] > 0:
        t = min(t, (L - b[2]) / d[0])
    if d[1] < 0:
        t = min(t, b[1] / -d[1])
    elif d[1] > 0:
        t = min(t, (W - b[3]) / d[1])
    return max(t, 0.0)


def sheet_margin(s: Shape, L: float, W: float) -> float:
    b = s.bb
    return min(b[0], b[1], L - b[2], W - b[3])


def min_pair_dist(s: Shape, others: list[Shape]) -> float:
    return min((dist(s, o) for o in near_list(s, others, np.array([0.0, 0.0]), 0.0, 0.0, 60.0)), default=math.inf)


def gen_layout(rng, pool: Pool):
    for _ in range(20):
        src = pool.srcs[int(rng.integers(0, len(pool.srcs)))]
        pcs = pool.by_src[src]
        diags = [Shape.from_piece(p).diag() for p in pcs]
        med = float(np.median(diags))
        W = float(rng.uniform(1.3, 2.6) * med)
        L = float(rng.uniform(1.5, 3.5) * W)
        target = int(rng.integers(5, 15))
        placed: list[Shape] = []
        for _ in range(60):
            if len(placed) >= target:
                break
            p = pcs[int(rng.integers(0, len(pcs)))] if rng.random() < 0.9 else rand_piece(rng, pool)
            s0 = Shape.from_piece(p, rand_angle(rng))
            b = s0.bb
            w, h = b[2] - b[0], b[3] - b[1]
            if w > L or h > W:
                continue
            x0, y0 = float(rng.uniform(0.0, L - w)), float(rng.uniform(0.0, W - h))
            s = s0.translated([x0 - b[0], y0 - b[1]])
            if min_pair_dist(s, placed) < GAP_VALID + 1e-3:
                continue
            gravity = rng.random() < 0.6
            dirs = [np.array([-1.0, 0.0]), np.array([0.0, -1.0])] if gravity else [rand_dir(rng)]
            for d in dirs:
                tb = border_t(s, d, L, W, 1e9)
                v = rng.random()
                delta = GAP if v < 0.7 else (GAP + 1e-9 if v < 0.75 else GAP + float(rng.uniform(0.0, 3.0)))
                d0 = min_pair_dist(s, placed)
                if d0 <= delta:
                    t = 0.0
                else:
                    ta = approach(s, placed, d, delta, tb, n=96) if placed and tb > 0 else None
                    t = tb if ta is None else min(ta, tb)
                s = s.translated(d * t)
            if sheet_margin(s, L, W) >= -1e-9 and min_pair_dist(s, placed) >= GAP_VALID:
                placed.append(s)
        if len(placed) >= 4:
            return L, W, placed
    raise RuntimeError("could not build a layout")


def layout_recs(rng, pool: Pool) -> list[dict]:
    L, W, placed = gen_layout(rng, pool)
    recs: list[dict] = []
    js = [s.to_json() for s in placed]

    def sc_rec(shapes, cat):
        recs.append({"q": {"op": "self_check", "L": L, "W": W, "shapes": [s.to_json() for s in shapes]},
                     "kind": "self_check", "L": L, "W": W, "shapes": list(shapes), "cat": cat})

    sc_rec(placed, "base")
    # mutated: move one piece against its neighbours until a target gap
    for _ in range(2):
        k = int(rng.integers(0, len(placed)))
        s, others = placed[k], placed[:k] + placed[k + 1:]
        d = rand_dir(rng)
        target = float(rng.choice([0.0, 0.2, 0.9, GAP_VALID - 3e-6, GAP_VALID + 3e-6, GAP_VALID - 1e-4,
                                   GAP_VALID + 1e-4]))
        t = approach(s, others, d, target, 0.6 * s.diag(), n=96)
        if t is None:
            continue
        extra = float(rng.uniform(0.05, 1.0)) if target == 0.0 else 0.0
        mv = s.translated(d * (t + extra))
        sc_rec(others[:k] + [mv] + others[k:], f"mutated_{target:.6g}")
    # border: slide the left-most piece slightly outside / on the border
    k = int(np.argmin([p.bb[0] for p in placed]))
    eps = float(rng.choice([1e-12, 5e-10, 2e-9, 1e-6, 1e-3]))
    mv = placed[k].translated([-placed[k].bb[0] - eps, 0.0])
    sc_rec(placed[:k] + [mv] + placed[k + 1:], f"border_{eps:g}")

    for _ in range(8):
        k = int(rng.integers(0, len(placed)))
        s, others = placed[k], placed[:k] + placed[k + 1:]
        d = rand_dir(rng)
        u = rng.random()
        tm = 1e9 if u < 0.4 else (float(rng.uniform(1, 500)) if u < 0.8 else float(rng.choice([0.0, 1e-3, 0.5])))
        recs.append({"q": {"op": "push_limit", "L": L, "W": W, "placed": [o.to_json() for o in others],
                           "s": s.to_json(), "d": [float(d[0]), float(d[1])], "t_max": float(tm)},
                     "kind": "push_limit", "L": L, "W": W, "s": s, "others": others, "d": d, "tmax": float(tm),
                     "cat": "layout"})

    def cp_rec(s, others, cat):
        recs.append({"q": {"op": "can_place", "L": L, "W": W, "placed": [o.to_json() for o in others],
                           "s": s.to_json()},
                     "kind": "can_place", "L": L, "W": W, "s": s, "others": others, "cat": cat})

    for i in range(6):
        k = int(rng.integers(0, len(placed)))
        s, others = placed[k], placed[:k] + placed[k + 1:]
        if i < 2:
            v = rand_dir(rng) * float(rng.uniform(0.0, 4.0))
            cp_rec(s.translated(v), others, "shift")
        elif i == 2:
            p = rand_piece(rng, pool)
            s2 = Shape.from_piece(p, rand_angle(rng))
            b = s2.bb
            cp_rec(s2.translated([rng.uniform(0, L) - b[0], rng.uniform(0, W) - b[1]]), others, "random")
        elif i < 5:
            d = rand_dir(rng)
            target = float(rng.choice([GAP_VALID - 3e-6, GAP_VALID + 3e-6, GAP, 0.5]))
            t = approach(s, others, d, target, 0.6 * s.diag(), n=96)
            if t is not None:
                cp_rec(s.translated(d * t), others, "borderline")
        else:
            eps = float(rng.choice([1e-12, 5e-10, 2e-9, 1e-6]))
            side = int(rng.integers(0, 2))
            b = s.bb
            v = [-b[0] - eps, 0.0] if side == 0 else [0.0, -b[1] - eps]
            cp_rec(s.translated(v), others, f"sheet_border_{eps:g}")
    return recs


def verify_self_check(rec, res, acc: Acc):
    L, W, shapes = rec["L"], rec["W"], rec["shapes"]
    n = len(shapes)
    margin = min(sheet_margin(s, L, W) for s in shapes)
    # all-pairs reference (box-filtered at 60 mm; farther pairs cannot be < GAP)
    mind = math.inf
    mind_in = math.inf          # pairs the Rust query covers: L-inf box gap <= 2 GAP
    mind_in_strict = math.inf
    worst_pair = None
    for i in range(n):
        bi = shapes[i].bb
        for k in range(i + 1, n):
            bk = shapes[k].bb
            gx = max(bk[0] - bi[2], bi[0] - bk[2], 0.0)
            gy = max(bk[1] - bi[3], bi[1] - bk[3], 0.0)
            linf = max(gx, gy)
            if linf > 60.0:
                continue
            d = dist(shapes[i], shapes[k])
            if d < mind:
                mind, worst_pair = d, (i, k)
            if linf <= 2 * GAP + 1e-9:
                mind_in = min(mind_in, d)
            if linf <= 2 * GAP - 1e-9:
                mind_in_strict = min(mind_in_strict, d)
    amb = abs(margin + 1e-9) < 2e-10 or abs(mind - GAP_VALID) < 2e-9
    exp_ok = margin >= -1e-9 and mind >= GAP_VALID
    if amb:
        acc.cnt["ambiguous_skipped"] += 1
        acc.skipped += 1
        return
    got_ok = bool(res["ok"])
    acc.cnt["expect_ok" if exp_ok else "expect_err"] += 1
    if got_ok != exp_ok:
        acc.bad("ok_mismatch", rec["q"], res, expected_ok=exp_ok, margin=margin, min_pair=mind, pair=worst_pair)
        return
    if got_ok:
        got = res["min"]
        sc = max(s.scale() for s in shapes)
        lo = min(mind_in_strict, 10.0)
        hi = min(mind_in, 10.0)
        if got is None:
            if mind_in_strict < 10.0:
                acc.bad("min_missing", rec["q"], res, ref_min=mind_in_strict)
            return
        err = max(lo - got, got - hi, 0.0) if min(hi, lo) < 10.0 else (0.0 if got >= 10.0 - 1e-9 else 10.0 - got)
        acc.upd("min_abs_err", err)
        acc.upd("min_rel_err", err / max(1.0, sc))
        if err > 1e-9 * max(1.0, sc):
            acc.bad("min_mismatch", rec["q"], res, ref_lo=lo, ref_hi=hi, got=got)
    else:
        m = re.search(r"pieces (\d+) and (\d+) are ([0-9.eE+-]+) mm apart", res.get("err", ""))
        if m:
            i, k, dv = int(m.group(1)), int(m.group(2)), float(m.group(3))
            ref = dist(shapes[i], shapes[k])
            acc.upd("err_pair_dist_err", abs(ref - dv))
            if abs(ref - dv) > 1e-8 or ref >= GAP_VALID + 1e-9:
                acc.bad("err_pair_wrong", rec["q"], res, ref=ref, reported=dv)
        elif "outside the sheet" in res.get("err", ""):
            if margin >= -1e-9 + 1e-12:
                acc.bad("err_outside_wrong", rec["q"], res, margin=margin)


def verify_can_place(rec, res, acc: Acc):
    s, others, L, W = rec["s"], rec["others"], rec["L"], rec["W"]
    margin = sheet_margin(s, L, W)
    mind = min((dist(s, o) for o in others if True), default=math.inf)
    if abs(margin + 1e-9) < 2e-10 or abs(mind - GAP_VALID) < 2e-9:
        acc.cnt["ambiguous_skipped"] += 1
        acc.skipped += 1
        return
    exp = margin >= -1e-9 and mind >= GAP_VALID
    acc.cnt["expect_ok" if exp else "expect_err"] += 1
    if bool(res["ok"]) != exp:
        acc.bad("can_place_mismatch", rec["q"], res, expected=exp, margin=margin, min_dist=mind)


def verify_push_limit(rec, res, acc: Acc):
    s, others, d, tmax, L, W = rec["s"], rec["others"], rec["d"], rec["tmax"], rec["L"], rec["W"]
    t = res["t"]
    tb = border_t(s, d, L, W, tmax)
    if not (math.isfinite(t) and -1e-12 <= t <= tb + 1e-9):
        acc.bad("out_of_range", rec["q"], res, t_bound=tb)
        return
    if sheet_margin(s, L, W) < -1e-9 or min((dist(s, o) for o in others), default=math.inf) < GAP_BLOCK - 1e-9:
        acc.skipped += 1
        return
    near = near_list(s, others, d, 0.0, t, GAP + 2.0)
    fn = (lambda ts: min_dist_along(s, near, d, ts)) if near else (lambda ts: np.full(len(ts), math.inf))
    bad_t, bad_d, cert, _ = scan_below(fn, 0.0, t, THR_BLOCK)
    acc.cert.append(cert)
    if bad_t is not None:
        acc.bad("tunnelling", rec["q"], res, t_bad=bad_t, dist_bad=bad_d)
        acc.upd("tunnel_depth", GAP_BLOCK - bad_d)
        return
    b = s.translated(d * t).bb
    out = max(-b[0], -b[1], b[2] - L, b[3] - W)
    acc.upd("border_overshoot", out)
    if out > 1e-9:
        acc.bad("border_overshoot", rec["q"], res, overshoot=out)
        return
    if t < tb - 1e-7:
        acc.cnt["blocked_by_piece"] += 1
        dt = float(fn([t])[0]) if near else math.inf
        acc.upd("gap_band_err", max(GAP_BLOCK - dt, dt - GAP, 0.0))
        if not (GAP_BLOCK - 1e-7 <= dt <= GAP + 1e-7):
            acc.bad("stop_gap", rec["q"], res, dist_at_t=dt, t_bound=tb)
    else:
        acc.cnt["free_to_bound"] += 1


VERIFY = {"self_check": verify_self_check, "can_place": verify_can_place, "push_limit": verify_push_limit}
GEN = {"dist": gen_dist, "first_contact": gen_first_contact, "last_exit": gen_last_exit}
VERIFY_SIMPLE = {"dist": verify_dist, "first_contact": verify_fc, "last_exit": verify_le}


# ------------------------------------------------------------------------------------------------
# shard driver
# ------------------------------------------------------------------------------------------------

def run_probe(qs: list[dict], tag: str, seed_tag: str):
    WORK.mkdir(exist_ok=True)
    qf, rf = WORK / f"q_{tag}_{seed_tag}.json", WORK / f"r_{tag}_{seed_tag}.json"
    qf.write_text(json.dumps(qs), encoding="utf-8")
    t0 = time.perf_counter()
    cp = subprocess.run([str(PROBE_EXE), str(qf), str(rf)], capture_output=True, text=True,
                        creationflags=0x4000)
    dt = time.perf_counter() - t0
    if cp.returncode != 0:
        raise RuntimeError(f"geom_probe failed: {cp.stderr[:500]}")
    res = json.loads(rf.read_text(encoding="utf-8"))
    qf.unlink()
    rf.unlink()
    return res, dt


def run_shard(task):
    op, shard, n, seed = task
    pool = get_pool()
    rng = np.random.default_rng([seed, OP_ID[op], shard])
    t0 = time.perf_counter()
    if op == "layout":
        recs = []
        for _ in range(n):
            recs += layout_recs(rng, pool)
    else:
        recs = [GEN[op](rng, pool) for _ in range(n)]
    gen_s = time.perf_counter() - t0
    res, probe_s = run_probe([r["q"] for r in recs], op, f"{seed}_{shard}")
    t1 = time.perf_counter()
    accs: dict[str, Acc] = {}
    if MUTATE:  # harness self-test: corrupt the answers a little; every op must then report failures
        for rec, rs in zip(recs, res):
            k = rec["q"]["op"]
            if k == "dist":
                rs["v"] += 1e-6
            elif k in ("first_contact", "push_limit"):
                rs["t"] = rs["t"] * 0.999 + 1e-4 if rs["t"] < 1e8 else rs["t"]
            elif k == "last_exit" and rs["t"] is not None:
                rs["t"] -= 0.01
            elif k in ("can_place", "self_check"):
                rs["ok"] = not rs["ok"]
    for rec, rs in zip(recs, res):
        kind = rec["q"]["op"]
        acc = accs.setdefault(kind, Acc(kind))
        acc.n += 1
        acc.cats[rec["cat"].split("_")[0] if kind != "first_contact" else rec["cat"]] += 1
        qs = json.dumps(rec["q"])
        if '"circle"' in qs:
            acc.circle_q += 1
        if "error" in rs:
            acc.bad("probe_error", rec["q"], rs)
            continue
        acc.rust_us += rs.get("us", 0.0)
        try:
            (VERIFY_SIMPLE.get(kind) or VERIFY[kind])(rec, rs, acc)
        except Exception:  # a verifier bug must not hide the rest of the shard
            acc.bad("verifier_exception", rec["q"], rs, trace=traceback.format_exc()[-800:])
    for a in accs.values():
        a.probe_s = probe_s * a.n / len(recs)
    return {"accs": accs, "gen_s": gen_s, "probe_s": probe_s, "verify_s": time.perf_counter() - t1}


def _init_worker():
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[k] = "1"


def merge(accs: list[Acc]) -> dict:
    out = {"queries": 0, "skipped": 0, "failures": 0, "circle_queries": 0, "categories": Counter(),
           "reasons": Counter(), "max": {}, "counts": Counter(), "cert_mean": None, "cert_min": None,
           "rust_us_mean": 0.0}
    certs = []
    us = 0.0
    for a in accs:
        out["queries"] += a.n
        out["skipped"] += a.skipped
        out["failures"] += a.fail
        out["circle_queries"] += a.circle_q
        out["categories"].update(a.cats)
        out["reasons"].update(a.reasons)
        out["counts"].update(a.cnt)
        for k, v in a.mx.items():
            out["max"][k] = max(out["max"].get(k, -math.inf), v)
        certs += a.cert
        us += a.rust_us
    if certs:
        out["cert_mean"], out["cert_min"] = float(np.mean(certs)), float(np.min(certs))
    out["rust_us_mean"] = us / max(out["queries"], 1)
    for k in ("categories", "reasons", "counts"):
        out[k] = dict(out[k])
    return out


def bench(seed: int, n: int = 3000, reps: int = 30):
    """Microseconds per first_contact for real piece pairs (release build), grouped by vertex product."""
    pool = get_pool()
    rng = np.random.default_rng([seed, 99])
    recs = [gen_first_contact(rng, pool) for _ in range(n)]
    qs = []
    for r in recs:
        q = dict(r["q"])
        q["reps"] = reps
        qs.append(q)
    res, wall = run_probe(qs, "bench", str(seed))
    rows = []
    for r, rs in zip(recs, res):
        nm = 0 if r["m"].is_circle else len(r["m"].xy)
        nf = 0 if r["f"].is_circle else len(r["f"].xy)
        rows.append((max(nm, 1) * max(nf, 1), rs["us"], r["cat"], rs["t"] < r["tmax"] - 1e-9))
    us = np.array([x[1] for x in rows])
    prod = np.array([x[0] for x in rows])
    out = {"n": n, "reps": reps, "mean_us": float(us.mean()), "median_us": float(np.median(us)),
           "p95_us": float(np.percentile(us, 95)), "max_us": float(us.max()), "wall_s": wall,
           "by_vertex_product": {}}
    for lo, hi in ((0, 400), (400, 1000), (1000, 2500), (2500, 20000)):
        sel = (prod >= lo) & (prod < hi)
        if sel.any():
            out["by_vertex_product"][f"{lo}-{hi}"] = {"n": int(sel.sum()), "mean_us": float(us[sel].mean()),
                                                      "median_us": float(np.median(us[sel]))}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=3)
    ap.add_argument("--scale", type=float, default=1.0, help="multiplies the query counts")
    ap.add_argument("--seed", type=int, default=MASTER_SEED)
    ap.add_argument("--bench", action="store_true", help="also time first_contact in release")
    ap.add_argument("--only", default="", help="comma list of dist,first_contact,last_exit,layout")
    args = ap.parse_args()
    if not PROBE_EXE.exists():
        sys.exit(f"build the probe first: cargo build --release --bin geom_probe ({PROBE_EXE})")
    plan = {"dist": (16, 500), "first_contact": (32, 250), "last_exit": (12, 250), "layout": (16, 20)}
    only = [x for x in args.only.split(",") if x]
    tasks = []
    for op, (shards, per) in plan.items():
        if only and op not in only:
            continue
        per = max(1, int(per * args.scale))
        tasks += [(op, s, per, args.seed) for s in range(shards)]
    tasks.sort(key=lambda t: (t[0] != "first_contact", t[0] != "layout"))
    _init_worker()
    FAILURES.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    t0 = time.perf_counter()
    done = []
    with get_context("spawn").Pool(args.procs, initializer=_init_worker) as pool:
        for i, r in enumerate(pool.imap_unordered(run_shard, tasks)):
            done.append(r)
            print(f"shard {i + 1}/{len(tasks)} done ({time.perf_counter() - t0:.0f}s)", flush=True)
    wall = time.perf_counter() - t0
    per_op: dict[str, list[Acc]] = defaultdict(list)
    for r in done:
        for k, a in r["accs"].items():
            per_op[k].append(a)
    summary = {"seed": args.seed, "scale": args.scale, "wall_s": wall, "ops": {},
               "gen_s": sum(r["gen_s"] for r in done), "probe_s": sum(r["probe_s"] for r in done),
               "verify_s": sum(r["verify_s"] for r in done)}
    for k, lst in per_op.items():
        summary["ops"][k] = merge(lst)
        summary["ops"][k]["probe_s"] = sum(a.probe_s for a in lst)
    summary["total_queries"] = sum(v["queries"] for v in summary["ops"].values())
    summary["total_failures"] = sum(v["failures"] for v in summary["ops"].values())
    if args.bench:
        summary["bench_first_contact"] = bench(args.seed)
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    saved = Counter()
    for lst in per_op.values():
        for a in lst:
            for f in a.failures:
                key = (f["op"], f["reason"])
                if saved[key] >= 5:
                    continue
                saved[key] += 1
                (FAILURES / f"{f['op']}_{f['reason']}_{saved[key]}.json").write_text(
                    json.dumps(f, default=lambda o: o.item() if hasattr(o, "item") else str(o)), encoding="utf-8")
    print(json.dumps({k: {"n": v["queries"], "skipped": v["skipped"], "fail": v["failures"], "max": v["max"],
                          "reasons": v["reasons"]} for k, v in summary["ops"].items()}, indent=1))
    print(f"total {summary['total_queries']} queries, {summary['total_failures']} failures, wall {wall:.0f}s")


if __name__ == "__main__":
    main()

