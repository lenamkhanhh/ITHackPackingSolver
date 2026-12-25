#!/usr/bin/env python
"""BOLT v3 Stage 0 geometry probe (lattice density, clipped bands, Y-band DP, voids, wp22 comparison).

Reproducible and deterministic (no RNG). Usage (from the repo root):
    python experiments/lattice_bitgrid/probe/stage0_probe.py --workers 6            # full run
    python experiments/lattice_bitgrid/probe/stage0_probe.py --cases set_000153 --types 1 --quick
    python experiments/lattice_bitgrid/probe/stage0_probe.py --aggregate-only       # rebuild json/png from cache

Pipeline per (case, piece type) [worker]:
  1. raster no-fit (FFT autocorrelation of the piece dilated by GAP/2) -> P1 / P2 lattices at 3 deg steps,
     refined at 0.5 / 0.25 deg around the best angles (plus angles that align the longest edges with x)
  2. exact shapely polish (compass search, distance >= GAP) of the best P1 and the best P2 lattice
  3. exact patch check (all pairs of a >= 4x5 patch, min distance >= 1.0001)
  4. clipped bands for the strip W, Pareto band pool (quick exact polish), void/pocket analysis
Aggregation [main]: Y-band DP, kit-proportional ILP, wp22 comparison, integer-kit ceiling, json, png.
"""
import os
for _k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")
import sys
import json
import math
import time
import argparse
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import Polygon
import scipy.fft as sfft

ROOT = Path(__file__).resolve().parents[3]
PROBE = Path(__file__).resolve().parent
CACHE = PROBE / "_cache"
GAP = 1.006          # contact gap used for lattice periods (spec)
CHECK_GAP = 1.0001   # margin_audit threshold for the final exact patch check
SHEET_L, SHEET_W = 6000.0, 1500.0
TOP_K = 5


# ----------------------------------------------------------------------------- data
def dev30_cases():
    sys.path.insert(0, str(ROOT / "experiments" / "bolt_z300"))
    sys.path.insert(0, str(ROOT))
    from build_configs import build_dev_plan  # read-only import, verifies the frozen checker hash
    plan = build_dev_plan(ROOT, seeds=[42], budget=300)
    return [j["case"] for j in plan["jobs"]]


def load_types(cid):
    d = json.load(open(ROOT / "bench" / "data" / "dev" / (cid + ".json")))
    types = []
    for i, p in enumerate(d["pieces"]):
        if "vertices" not in p:
            raise RuntimeError("circle pieces are not part of DEV30: " + cid)
        co = np.array(p["vertices"], float)
        P = Polygon(co)
        if not P.is_valid:
            raise RuntimeError("invalid polygon %s %s" % (cid, p["id"]))
        cen = P.centroid
        co0 = co - np.array([cen.x, cen.y])
        hull = P.convex_hull
        mrr = P.minimum_rotated_rectangle
        e = np.array(mrr.exterior.coords)
        sides = sorted([np.linalg.norm(e[1] - e[0]), np.linalg.norm(e[2] - e[1])])
        types.append(dict(idx=i, id=p["id"], qty=int(p["quantity"]), coords=co0, area=float(P.area),
                          convexity=float(P.area / hull.area), nverts=len(co),
                          aspect=float(sides[1] / max(sides[0], 1e-9)),
                          bbox_w=float(np.ptp(co[:, 0])), bbox_h=float(np.ptp(co[:, 1]))))
    return float(d["L"]), float(d["W"]), types


def rotc(co, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return co @ np.array([[c, s], [-s, c]])


def poly_of(co):
    return shapely.polygons(np.asarray(co, float))


# ----------------------------------------------------------------------------- raster no-fit
def raster(co_rot, c, dil):
    poly = Polygon(co_rot).buffer(dil, quad_segs=4)
    minx, miny, maxx, maxy = poly.bounds
    ix0, ix1 = math.floor(minx / c), math.ceil(maxx / c)
    iy0, iy1 = math.floor(miny / c), math.ceil(maxy / c)
    xs = np.arange(ix0, ix1 + 1) * c
    ys = np.arange(iy0, iy1 + 1) * c
    X, Y = np.meshgrid(xs, ys)
    return shapely.contains_xy(poly, X, Y), (iy0, ix0)


def xcorr_forb(A, a0, B, b0):
    """forb[iy,ix] True when B translated by d=(ix+k0x, iy+k0y) cells overlaps A. Returns (forb, k0y, k0x)."""
    hA, wA = A.shape
    hB, wB = B.shape
    sy = sfft.next_fast_len(hA + hB - 1)
    sx = sfft.next_fast_len(wA + wB - 1)
    FA = sfft.rfft2(A.astype(np.float64), (sy, sx))
    FB = sfft.rfft2(B.astype(np.float64), (sy, sx))
    cc = sfft.irfft2(FA * np.conj(FB), (sy, sx))
    cc = np.roll(cc, (hB - 1, wB - 1), axis=(0, 1))[: hA + hB - 1, : wA + wB - 1]
    return cc > 0.5, -(hB - 1) + a0[0] - b0[0], -(wB - 1) + a0[1] - b0[1]


def reduce_mod(forb, k0x, dx):
    h, w = forb.shape
    shift = k0x % dx
    P = -(-(w + shift) // dx) * dx
    pad = np.zeros((h, P), bool)
    pad[:, shift:shift + w] = forb
    return pad.reshape(h, P // dx, dx).any(axis=1)


class FreeMod:
    """free[y, r] for translations (x mod dx = r, y) of a forbidden raster."""

    def __init__(self, forb, k0y, k0x, dx):
        self.dx = dx
        self.free = np.pad(~reduce_mod(forb, k0x, dx), ((1, 1), (0, 0)), constant_values=True)
        self.y0 = k0y - 1

    def at(self, y, r):
        iy = np.clip(y - self.y0, 0, self.free.shape[0] - 1)
        return self.free[iy, r % self.dx]


def row_periods(F, k0y, k0x):
    row = F[-k0y]
    xmax = k0x + len(row) - 1
    out = []
    for t in range(1, xmax + 2):
        idx = np.arange(t, xmax + 1, t) - k0x
        if idx.size == 0 or not row[idx].any():
            out.append(t)
    return out


def p1_best(F, k0y, k0x, dx, area_c, min_dens=0.6):
    fm = FreeMod(F, k0y, k0x, dx)
    ylo = max(1, int(0.8 * area_c / dx))
    yhi = int(area_c / dx / min_dens) + 1
    ys = np.arange(ylo, yhi + 1)[:, None]
    ss = np.arange(dx)[None, :]
    cond = fm.at(ys, ss) & fm.at(2 * ys, 2 * ss) & fm.at(3 * ys, 3 * ss) & fm.at(4 * ys, 4 * ss)
    ok = cond.any(0)
    if not ok.any():
        return None
    dys = np.where(ok, ylo + cond.argmax(0), 10 ** 9)
    s = int(dys.argmin())
    return int(dys[s]), s


def p2_best(F, Fk, G, Gk, dx, area_c, sstr, txstr, tystr, min_dens=0.72):
    fa = FreeMod(F, Fk[0], Fk[1], dx)
    zb = FreeMod(G, Gk[0], Gk[1], dx)
    ylo = max(1, int(0.9 * 2 * area_c / dx))
    yhi = int(2 * area_c / dx / min_dens) + 1
    ys = np.arange(ylo, yhi + 1)[:, None]
    ss = np.arange(0, dx, sstr)[None, :]
    acond = fa.at(ys, ss) & fa.at(2 * ys, 2 * ss) & fa.at(3 * ys, 3 * ss)
    yi, si = np.nonzero(acond)
    if yi.size == 0:
        return None
    Y1 = ylo + yi            # ascending
    S1 = si * sstr
    tys = np.arange(1, yhi + 1, tystr)
    best = (10 ** 9, 0, 0, 0)
    for tx in range(0, dx, txstr):
        nsub = len(Y1) if best[0] >= 10 ** 9 else int(np.searchsorted(Y1, best[0], side="left"))
        if nsub == 0:
            break
        Yv = Y1[None, :nsub]
        Sv = S1[None, :nsub]
        cand = tys if best[0] >= 10 ** 9 else tys[tys < best[0]]
        tyc = cand[zb.at(cand, np.full(cand.shape, tx))]
        if tyc.size == 0:
            continue
        T = tyc[:, None]
        v = (zb.at(T - Yv, tx - Sv) & zb.at(T + Yv, tx + Sv)
             & zb.at(T - 2 * Yv, tx - 2 * Sv) & zb.at(T + 2 * Yv, tx + 2 * Sv))
        if not v.any():
            continue
        m = np.where(v, Yv, 10 ** 9)
        k = np.unravel_index(m.argmin(), m.shape)
        if m[k] < best[0]:
            best = (int(m[k]), int(Sv[0, k[1]]), tx, int(tyc[k[0]]))
    if best[0] >= 10 ** 9:
        return None
    return best  # dy, s, tx, ty (cells)


def eval_theta(co0, theta, area, c, cfg, want=("P1", "P2")):
    """Raster evaluation of one angle. Returns dict with P1 / P2 candidates in mm (or None)."""
    co = rotc(co0, theta)
    A, a0 = raster(co, c, GAP / 2 + cfg["dil"] * c)
    B = A[::-1, ::-1]
    b0 = (-(a0[0] + A.shape[0] - 1), -(a0[1] + A.shape[1] - 1))
    F, fy, fx = xcorr_forb(A, a0, A, a0)
    area_c = area / (c * c)
    per = row_periods(F, fy, fx)
    t0 = per[0]
    ymin, ymax = float(co[:, 1].min()), float(co[:, 1].max())
    out = dict(theta=float(theta), c=c, dx0=t0 * c, ymin=ymin, ymax=ymax)
    if "P1" in want:
        best = None
        seen = set()
        for f in cfg["p1_dx_f"]:
            tgt = t0 * f
            t = next((u for u in per if u >= tgt), None)
            if t is None or t in seen:
                continue
            seen.add(t)
            r = p1_best(F, fy, fx, t, area_c)
            if r is None:
                continue
            dens = area_c / (t * r[0])
            if best is None or dens > best["dens"]:
                best = dict(dens=dens, dx=t * c, dy=r[0] * c, s=r[1] * c)
        out["P1"] = best
    if "P2" in want:
        G, gy, gx = xcorr_forb(A, a0, B, b0)
        r = p2_best(F, (fy, fx), G, (gy, gx), t0, area_c, max(1, round(cfg["str_mm"] / c)),
                    max(1, round(cfg["str_mm"] / c)), max(1, round(2 * cfg["str_mm"] / c)))
        if r is None:
            out["P2"] = None
        else:
            out["P2"] = dict(dens=2 * area_c / (t0 * r[0]), dx=t0 * c, dy=r[0] * c, s=r[1] * c,
                             tx=r[2] * c, ty=r[3] * c)
    return out


# ----------------------------------------------------------------------------- exact geometry
class Exact:
    """Exact (shapely) distance checks for a piece rotated by theta (centroid at the origin)."""

    def __init__(self, co_rot):
        self.co = np.asarray(co_rot, float)
        self.co180 = -self.co
        self.Q = poly_of(self.co)
        self.bb = np.array([self.co[:, 0].min(), self.co[:, 1].min(), self.co[:, 0].max(), self.co[:, 1].max()])
        self.bb180 = np.array([-self.bb[2], -self.bb[3], -self.bb[0], -self.bb[1]])
        self.bw = self.bb[2] - self.bb[0]
        self.bh = self.bb[3] - self.bb[1]
        self.neval = 0

    def dists(self, offs, flip, thr=GAP):
        """Distances from Q to (Q or Q180) + off; only copies whose bbox is closer than thr are measured."""
        offs = np.asarray(offs, float).reshape(-1, 2)
        if offs.shape[0] == 0:
            return np.array([np.inf])
        bb = (self.bb180 if flip else self.bb)
        lo = bb[None, :2] + offs
        hi = bb[None, 2:] + offs
        gx = np.maximum(0.0, np.maximum(lo[:, 0] - self.bb[2], self.bb[0] - hi[:, 0]))
        gy = np.maximum(0.0, np.maximum(lo[:, 1] - self.bb[3], self.bb[1] - hi[:, 1]))
        keep = np.hypot(gx, gy) < thr + 1e-6
        if not keep.any():
            return np.array([np.inf])
        o = offs[keep]
        stack = (self.co180 if flip else self.co)[None, :, :] + o[:, None, :]
        self.neval += o.shape[0]
        return shapely.distance(self.Q, shapely.polygons(stack))

    def _lat_offsets(self, dx, s, dy, jmax_extra=1):
        """Lattice vectors in the upper half plane (j>=1 any i, j=0 i>=1) near the base piece."""
        reach = self.bw + 2.0
        J = int(math.ceil((self.bh + 2.0) / max(dy, 1.0))) + jmax_extra
        offs = []
        for j in range(0, J + 1):
            i0 = int(math.floor((-reach - j * s) / dx)) - 1
            i1 = int(math.ceil((reach - j * s) / dx)) + 1
            for i in range(i0, i1 + 1):
                if j == 0 and i < 1:
                    continue
                offs.append((i * dx + j * s, j * dy))
        return np.array(offs)

    def row_ok(self, dx):
        K = int(math.ceil((self.bw + 2.0) / dx)) + 1
        offs = np.array([(k * dx, 0.0) for k in range(1, K + 1)])
        return float(self.dists(offs, False).min())

    def gap_p1(self, dx, s, dy):
        d = self.dists(self._lat_offsets(dx, s, dy), False)
        return float(d.min())

    def gap_p2(self, dx, s, dy, tx, ty):
        offs = self._lat_offsets(dx, s, dy)
        m = float(self.dists(offs, False).min())
        reach = self.bw + 2.0
        J = int(math.ceil((self.bh + 2.0) / max(dy, 1.0))) + 2
        o2 = []
        for j in range(-J, J + 1):
            i0 = int(math.floor((-reach - tx - j * s) / dx)) - 1
            i1 = int(math.ceil((reach - tx - j * s) / dx)) + 1
            for i in range(i0, i1 + 1):
                o2.append((tx + i * dx + j * s, ty + j * dy))
        m2 = float(self.dists(np.array(o2), True).min())
        return min(m, m2)


def solve_min(feas, guess, step, lo_floor=1.0, tol=1e-3, grow=80):
    """Smallest value v near `guess` with feas(v) True (scan from the guess, then bisect)."""
    if feas(guess):
        hi = guess
        lo = hi - step
        n = 0
        while lo > lo_floor and feas(lo) and n < grow:
            hi, lo, n = lo, lo - step, n + 1
    else:
        lo = guess
        hi = lo + step
        n = 0
        while not feas(hi):
            lo, hi, n = hi, hi + step, n + 1
            if n > grow:
                return None
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        if feas(mid):
            hi = mid
        else:
            lo = mid
    return hi


def polish(ex, fam, p, area, c, budget):
    """Compass search on the exact distance. p = dict(dx,s,dy[,tx,ty]) in mm. Returns improved dict + stats."""
    target = GAP - 1e-7
    step0 = 2.0 * c

    def dy_for(dx, s, tx=None, ty=None, guess=None):
        if ex.row_ok(dx) < target:
            return None
        if fam == "P1":
            feas = lambda dy: ex.gap_p1(dx, s, dy) >= target
        else:
            feas = lambda dy: ex.gap_p2(dx, s, dy, tx, ty) >= target
        return solve_min(feas, guess, c, lo_floor=0.2 * guess)

    nominal = 2 if fam == "P2" else 1

    def dens(dx, dy):
        return nominal * area / (dx * dy)

    dx_start = solve_min(lambda v: ex.row_ok(v) >= target, p["dx"], c, lo_floor=0.5 * p["dx"])
    if dx_start is None:
        dx_start = p["dx"] + 3 * c
    cur = dict(dx=dx_start, s=p["s"], dy=p["dy"], tx=p.get("tx", 0.0), ty=p.get("ty", 0.0))
    dy = dy_for(cur["dx"], cur["s"], cur["tx"], cur["ty"], cur["dy"])
    if dy is None:
        return None
    cur["dy"] = dy
    best = dens(cur["dx"], cur["dy"])
    names = ["dx", "s"] if fam == "P1" else ["dx", "s", "tx", "ty"]
    dirs = []
    n = len(names)
    for i in range(n):
        for sg in (1, -1):
            v = np.zeros(n)
            v[i] = sg
            dirs.append(v)
    for i in range(n):
        for j in range(i + 1, n):
            for a in (1, -1):
                for b in (1, -1):
                    v = np.zeros(n)
                    v[i], v[j] = a, b
                    dirs.append(v / math.sqrt(2))
    step = step0
    evals = 0
    while step > 0.03 and evals < budget:
        improved = False
        for v in dirs:
            if evals >= budget:
                break
            cand = dict(cur)
            for k, nm in enumerate(names):
                cand[nm] = cur[nm] + step * v[k]
            if cand["dx"] <= 1:
                continue
            evals += 1
            dy = dy_for(cand["dx"], cand["s"], cand["tx"], cand["ty"], cur["dy"])
            if dy is None:
                continue
            d = dens(cand["dx"], dy)
            if d > best + 1e-9:
                best = d
                cur = dict(cand)
                cur["dy"] = dy
                improved = True
        if not improved:
            step *= 0.5
    cur["dens"] = best
    cur["evals"] = evals
    return cur


def quick_polish(ex, fam, p, area, c):
    """Cheap exact fix-up used for the band pool: exact dx, then exact dy for the raster s/tx/ty."""
    target = GAP - 1e-7
    dx = solve_min(lambda v: ex.row_ok(v) >= target, p["dx"], c, lo_floor=0.5 * p["dx"])
    if dx is None:
        return None
    if fam == "P1":
        feas = lambda dy: ex.gap_p1(dx, p["s"], dy) >= target
    else:
        feas = lambda dy: ex.gap_p2(dx, p["s"], dy, p["tx"], p["ty"]) >= target
    dy = solve_min(feas, p["dy"], c, lo_floor=0.2 * p["dy"])
    if dy is None:
        return None
    q = dict(p)
    q.update(dx=dx, dy=dy)
    q["dens"] = (2 if fam == "P2" else 1) * area / (dx * dy)
    return q


def patch_check(co_rot, fam, p, rows=6, cols=5):
    """Exact all-pairs min distance on a patch of the lattice. Returns (min_gap, ncopies)."""
    co = np.asarray(co_rot, float)
    polys = []
    dx, s, dy = p["dx"], p["s"], p["dy"]
    for j in range(rows):
        for i in range(cols):
            x = i * dx + j * s
            y = j * dy
            polys.append(co + np.array([x, y]))
            if fam == "P2":
                polys.append(-co + np.array([x + p["tx"], y + p["ty"]]))
    g = shapely.polygons(np.stack(polys))
    tree = shapely.STRtree(g)
    a, b = tree.query(g, predicate="dwithin", distance=4.0)
    m = a < b
    a, b = a[m], b[m]
    if a.size == 0:
        return float("inf"), len(polys)
    d = shapely.distance(g[a], g[b])
    return float(d.min()), len(polys)


def lattice_polys(co_rot, fam, p, rows, cols):
    out = []
    co = np.asarray(co_rot, float)
    for j in range(rows):
        for i in range(cols):
            x = i * p["dx"] + j * p["s"]
            y = j * p["dy"]
            out.append(co + np.array([x, y]))
            if fam == "P2":
                out.append(-co + np.array([x + p["tx"], y + p["ty"]]))
    return out


# ----------------------------------------------------------------------------- bands
def bands_of(fam, p, ymin, ymax, area, W, rmax_cap=40):
    """All row counts r that fit in W. Returns list of dict(r, H, dx, copies_per_mm, area_rate)."""
    out = []
    dx, dy = p["dx"], p["dy"]
    if fam == "P1":
        h = ymax - ymin
        r = 1
        while r <= rmax_cap:
            H = h + (r - 1) * dy
            if H > W + 1e-9:
                break
            out.append((r, H, 0))
            r += 1
    else:
        ty = p["ty"]
        rows = []
        for j in range(0, rmax_cap // 2 + 3):
            rows.append((j * dy, j * dy + ymin, j * dy + ymax))
            rows.append((j * dy + ty, j * dy + ty - ymax, j * dy + ty - ymin))
        rows.sort()
        for r in range(1, rmax_cap + 1):
            Hs = []
            for st in (0, 1, 2, 3):
                seg = rows[st:st + r]
                if len(seg) < r:
                    continue
                Hs.append(max(x[2] for x in seg) - min(x[1] for x in seg))
            H = min(Hs)
            if H > W + 1e-9:
                break
            out.append((r, H, Hs.index(H)))
    return [dict(r=o[0], H=o[1], st=(o[2] if len(o) > 2 else 0), dx=dx, copies_per_mm=o[0] / dx,
                 area_rate=o[0] * area / dx) for o in out]


# ----------------------------------------------------------------------------- voids / pockets
def free_pockets(co_rot, fam, p, window=None):
    """Free region (>= GAP away from every lattice piece) pockets inside the central lattice cell."""
    reach = 2.2 * max(np.ptp(co_rot[:, 0]), np.ptp(co_rot[:, 1]))
    rows = 9
    cols = 9
    shift = np.array([-4 * p["dx"] - 4 * p["s"], -4 * p["dy"]])
    polys = []
    for P in lattice_polys(co_rot, fam, p, rows, cols):
        polys.append(P + shift)
    geoms = shapely.polygons(np.stack(polys))
    big = shapely.union_all(shapely.buffer(geoms, GAP, quad_segs=4))
    # fundamental domain of the cell anchored at the base piece (index 0,0 after shift): parallelogram
    o = np.array([0.0, 0.0])
    u = np.array([p["dx"], 0.0])
    v = np.array([p["s"], p["dy"]])
    dom = Polygon([o, o + u, o + u + v, o + v])
    box = dom.buffer(reach, join_style=2)
    free = box.difference(big)
    comps = [g for g in getattr(free, "geoms", [free])]
    pockets = []
    for g in comps:
        if g.is_empty or g.area < 1.0:
            continue
        if g.intersects(box.boundary) or g.distance(box.boundary) < 1e-6:
            continue  # reaches the window border: not an enclosed pocket
        if dom.contains(g.representative_point()):
            pockets.append(g)
    cell_area = p["dx"] * p["dy"]
    return pockets, dom, cell_area


def max_rect_hist(mask):
    """Largest all-True axis-aligned rectangle (cells) via the histogram stack."""
    h, w = mask.shape
    heights = np.zeros(w, int)
    best = (0, 0, 0)
    for r in range(h):
        heights = np.where(mask[r], heights + 1, 0)
        stack = []
        for i in range(w + 1):
            cur = heights[i] if i < w else 0
            start = i
            while stack and stack[-1][1] >= cur:
                st, hh = stack.pop()
                area = hh * (i - st)
                if area > best[0]:
                    best = (area, hh, i - st)
                start = st
            stack.append((start, cur))
    return best


def pocket_stats(pk, c=1.0):
    from shapely.ops import polylabel
    pl = polylabel(pk, tolerance=0.5)
    r_in = float(pk.boundary.distance(pl))
    best = (0, 0, 0)
    for ang in range(0, 90, 15):
        g = shapely.affinity.rotate(pk, -ang, origin=(0, 0))
        minx, miny, maxx, maxy = g.bounds
        xs = np.arange(math.floor(minx), math.ceil(maxx) + 1) * c
        ys = np.arange(math.floor(miny), math.ceil(maxy) + 1) * c
        X, Y = np.meshgrid(xs, ys)
        m = shapely.contains_xy(g, X, Y)
        b = max_rect_hist(m)
        if b[0] > best[0]:
            best = b
    return dict(area=float(pk.area), r_in=r_in, rect_h=float(best[1] * c), rect_w=float(best[2] * c),
                rect_area=float(best[0] * c * c))


def piece_place(pk, co_small, angles, c=1.0):
    """Placed coordinates of the small piece (first angle / position that lies exactly inside `pk`), else None."""
    minx, miny, maxx, maxy = pk.bounds
    ix0, ix1 = math.floor(minx / c) - 1, math.ceil(maxx / c) + 1
    iy0, iy1 = math.floor(miny / c) - 1, math.ceil(maxy / c) + 1
    xs = np.arange(ix0, ix1 + 1) * c
    ys = np.arange(iy0, iy1 + 1) * c
    X, Y = np.meshgrid(xs, ys)
    M = shapely.contains_xy(pk, X, Y)
    bad = (~M).astype(np.float64)
    for ang in angles:
        co = rotc(co_small, ang)
        R, r0 = raster(co, c, 0.0)
        sy = sfft.next_fast_len(bad.shape[0] + R.shape[0])
        sx = sfft.next_fast_len(bad.shape[1] + R.shape[1])
        cc = sfft.irfft2(sfft.rfft2(bad, (sy, sx)) * np.conj(sfft.rfft2(R.astype(np.float64), (sy, sx))), (sy, sx))
        # cc[k] = sum_a bad[a] R[a-k]; piece cell b placed at absolute cell a = b + k + r0 -> grid offset
        hb, wb = bad.shape
        hr, wr = R.shape
        cc = np.roll(cc, (hr - 1, wr - 1), axis=(0, 1))[: hb + hr - 1, : wb + wr - 1]
        zy, zx = np.nonzero(cc < 0.5)
        for t in range(min(len(zy), 6)):
            ky = zy[t] - (hr - 1)
            kx = zx[t] - (wr - 1)
            # piece cell b -> grid index a=b+k ; absolute cell index = grid + (iy0, ix0); piece cell abs = b + r0
            # => translation (cells) = a_abs - b_abs = k + (iy0 - r0y), k + (ix0 - r0x)
            ty = (ky + iy0 - r0[0]) * c
            tx = (kx + ix0 - r0[1]) * c
            g = shapely.polygons(co + np.array([tx, ty]))
            if pk.contains(g):
                return co + np.array([tx, ty])
    return None


def pk_r_in(pk):
    from shapely.ops import polylabel
    return float(pk.boundary.distance(polylabel(pk, tolerance=0.5)))


def greedy_fill(pockets, smalls, angles, c=1.0, max_place=60):
    """Greedy upper-bound fill of the pockets with unlimited copies of the small types (largest first)."""
    stack = sorted(pockets, key=lambda g: -g.area)
    placed = []
    types_used = {}
    min_area = min([s["area"] for s in smalls], default=1e18)
    while stack and len(placed) < max_place:
        pk = stack.pop(0)
        if pk.area < min_area:
            continue
        rin = pk_r_in(pk)
        hit = None
        for sm in smalls:
            if sm["area"] > pk.area or sm["r_in"] > rin + 0.5:
                continue
            co_p = piece_place(pk, sm["coords"], angles, c)
            if co_p is not None:
                hit = (sm, co_p)
                break
        if hit is None:
            continue
        sm, co_p = hit
        placed.append((sm["idx"], co_p))
        types_used[sm["idx"]] = types_used.get(sm["idx"], 0) + 1
        rest = pk.difference(Polygon(co_p).buffer(GAP, quad_segs=2))
        parts = [g for g in getattr(rest, "geoms", [rest]) if g.area >= min_area]
        stack = sorted(stack + parts, key=lambda g: -g.area)
    return placed, types_used


# ----------------------------------------------------------------------------- per (case, type) worker
CFG = dict(dil=0.35, p1_dx_f=[1.0, 1.04, 1.08], str_mm=4.0)
VOID_RANK = 2          # void / pocket analysis for the top-2 types of every case
FIT_ANGLES = [15.0 * k for k in range(24)]


def edge_seeds(co):
    e = np.roll(co, -1, axis=0) - co
    ln = np.hypot(e[:, 0], e[:, 1])
    ang = np.degrees(np.arctan2(e[:, 1], e[:, 0]))
    seeds = []
    for k in np.argsort(-ln)[:16]:
        if ln[k] < 0.15 * ln.max():
            break
        th = (-ang[k]) % 180.0
        for cand in (th, (th + 90.0) % 180.0):
            cand = round(cand * 4) / 4.0 % 180.0
            if all(min(abs(cand - s), 180 - abs(cand - s)) > 0.6 for s in seeds):
                seeds.append(cand)
    return seeds[:8]


def ang_dist(a, b):
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


def run_type(cid, tidx, rank, scale=1.0):
    """All measurements for one piece type of one case. Deterministic."""
    T0 = time.time()
    L, W, types = load_types(cid)
    t = types[tidx]
    area, co0 = t["area"], t["coords"]
    cache = {}

    def ev(theta, c):
        theta = round(theta % 180.0, 4)
        key = (theta, c)
        if key not in cache:
            cache[key] = eval_theta(co0, theta, area, c, CFG)
        return cache[key]

    seeds = edge_seeds(co0)
    coarse = [float(a) for a in np.arange(0.0, 180.0, 3.0)] + seeds
    for th in coarse:
        ev(th, 2.0)
    tA = time.time() - T0

    def ranked(fam, c):
        rs = [r for (th, cc), r in cache.items() if cc == c and r.get(fam)]
        return sorted(rs, key=lambda r: -r[fam]["dens"])

    centers = []
    for fam in ("P1", "P2"):
        n = 0
        for r in ranked(fam, 2.0):
            if all(ang_dist(r["theta"], c0) > 1.5 for c0 in centers):
                centers.append(r["theta"])
                n += 1
            if n >= 2:
                break
    for c0 in centers:
        for k in range(-4, 5):
            ev(c0 + 0.5 * k, 1.0)
    for fam in ("P1", "P2"):
        rs = ranked(fam, 1.0)
        if rs:
            for d in (-0.25, 0.25):
                ev(rs[0]["theta"] + d, 1.0)
    tB = time.time() - T0

    out = dict(case=cid, tidx=tidx, rank=rank, piece_id=t["id"], area=area, qty=t["qty"],
               convexity=t["convexity"], nverts=t["nverts"], aspect=t["aspect"],
               bbox_w=t["bbox_w"], bbox_h=t["bbox_h"], L=L, W=W, edge_seeds=seeds, centers=centers)
    out["scan3deg"] = {fam: [[r["theta"], r[fam]["dens"] if r.get(fam) else None]
                            for r in sorted([x for (th, cc), x in cache.items() if cc == 2.0 and th % 3.0 == 0.0],
                                            key=lambda r: r["theta"])] for fam in ("P1", "P2")}
    finals = {}
    for fam in ("P1", "P2"):
        rs = ranked(fam, 1.0)
        picks = []
        for r in rs:
            if all(ang_dist(r["theta"], q["theta"]) >= 0.4 for q in picks):
                picks.append(r)
            if len(picks) >= 2:
                break
        best = None
        for r in picks:
            co = rotc(co0, r["theta"])
            ex = Exact(co)
            q = polish(ex, fam, r[fam], area, 1.0, int((120 if fam == "P2" else 60) * scale))
            if q is None:
                q = quick_polish(ex, fam, r[fam], area, 1.0)
            if q is None:
                continue
            q = {k: float(v) for k, v in q.items()}
            q["theta"] = r["theta"]
            q["raster_dens"] = r[fam]["dens"]
            q["ymin"], q["ymax"] = r["ymin"], r["ymax"]
            # exact patch check; nudge the periods up if the margin audit would fail
            for _ in range(6):
                mg, ncop = patch_check(co, fam, q)
                if mg >= CHECK_GAP:
                    break
                q["dx"] *= 1.0005
                q["dy"] *= 1.0005
            q["min_gap"] = mg
            q["patch_copies"] = ncop
            q["patch_ok"] = bool(mg >= CHECK_GAP)
            q["dens"] = (2 if fam == "P2" else 1) * area / (q["dx"] * q["dy"])
            if best is None or q["dens"] > best["dens"]:
                best = q
        finals[fam] = best
        out[fam] = best
    cands = [f for f in ("P1", "P2") if finals.get(f)]
    out["best_fam"] = max(cands, key=lambda f: finals[f]["dens"]) if cands else None
    out["best_dens"] = finals[out["best_fam"]]["dens"] if cands else None
    tC = time.time() - T0

    # ---- band pool: Pareto over (height, area rate) of all raster lattices, then exact quick polish
    opts = []
    for (th, cc), r in cache.items():
        for fam in ("P1", "P2"):
            p = r.get(fam)
            if not p:
                continue
            for b in bands_of(fam, p, r["ymin"], r["ymax"], area, W):
                opts.append((b["H"], b["area_rate"], fam, th, cc, b["r"]))
    opts.sort(key=lambda o: (o[0], -o[1]))
    pareto, bestrate = [], -1.0
    for o in opts:
        if o[1] > bestrate + 1e-9:
            pareto.append(o)
            bestrate = o[1]
    byr = {}
    for o in opts:
        if o[5] not in byr or o[1] > byr[o[5]][1]:
            byr[o[5]] = o
    chosen = {}
    for o in sorted(pareto + list(byr.values()), key=lambda o: -o[1]):
        chosen.setdefault((o[2], o[3], o[4]), o)
        if len(chosen) >= int(14 * scale):
            break
    pool = []
    seen_fin = set()
    for fam in ("P1", "P2"):
        if finals.get(fam):
            q = finals[fam]
            pool.append(dict(fam=fam, theta=q["theta"], p=q, exact="polish"))
            seen_fin.add((fam, round(q["theta"], 3)))
    for (fam, th, cc), o in chosen.items():
        if (fam, round(th, 3)) in seen_fin:
            continue
        r = cache[(th, cc)]
        co = rotc(co0, th)
        ex = Exact(co)
        q = quick_polish(ex, fam, r[fam], area, cc)
        if q is None:
            continue
        q = {k: float(v) for k, v in q.items()}
        mg, ncop = patch_check(co, fam, q)
        if mg < CHECK_GAP:
            q["dx"] *= 1.001
            q["dy"] *= 1.001
            mg, ncop = patch_check(co, fam, q)
        if mg < CHECK_GAP:
            continue
        q["min_gap"] = mg
        q["dens"] = (2 if fam == "P2" else 1) * area / (q["dx"] * q["dy"])
        q["ymin"], q["ymax"] = r["ymin"], r["ymax"]
        pool.append(dict(fam=fam, theta=th, p=q, exact="quick"))
    for e in pool:
        q = e["p"]
        e["bands"] = bands_of(e["fam"], q, q["ymin"], q["ymax"], area, W)
        e["dens"] = q["dens"]
        e["min_gap"] = q.get("min_gap")
    out["pool"] = [dict(fam=e["fam"], theta=e["theta"], exact=e["exact"], dens=e["dens"], min_gap=e["min_gap"],
                        dx=e["p"]["dx"], dy=e["p"]["dy"], s=e["p"]["s"], tx=e["p"].get("tx", 0.0),
                        ty=e["p"].get("ty", 0.0), ymin=e["p"]["ymin"], ymax=e["p"]["ymax"], bands=e["bands"])
                   for e in pool]
    # clipped summary of the two polished lattices and of the best clipped pool lattice
    clip = {}
    for e in pool:
        if not e["bands"]:
            continue
        b = max(e["bands"], key=lambda b: b["r"])
        rec = dict(fam=e["fam"], theta=e["theta"], r=b["r"], H=b["H"], dx=b["dx"],
                   band_dens=b["r"] * area / (b["dx"] * W), waste_top=W - b["H"], unclipped=e["dens"],
                   exact=e["exact"])
        if e["exact"] == "polish":
            clip[e["fam"]] = rec
        if "best" not in clip or rec["band_dens"] > clip["best"]["band_dens"]:
            clip["best"] = rec
    out["clip"] = clip
    tD = time.time() - T0

    # ---- voids of the best lattice (top-2 types)
    if rank < VOID_RANK and out["best_fam"]:
        fam = out["best_fam"]
        q = finals[fam]
        co = rotc(co0, q["theta"])
        top_ids = set(t2["idx"] for t2 in sorted(types, key=lambda x: -x["area"])[:TOP_K])
        smalls = []
        from shapely.ops import polylabel
        for t2 in types:
            if t2["idx"] in top_ids:
                continue
            P = Polygon(t2["coords"])
            smalls.append(dict(idx=t2["idx"], coords=t2["coords"], area=t2["area"], qty=t2["qty"],
                               r_in=float(P.boundary.distance(polylabel(P, tolerance=0.5))),
                               w=t2["bbox_w"], h=t2["bbox_h"]))
        smalls.sort(key=lambda s: -s["area"])
        pockets, dom, cell_area = free_pockets(co, fam, q)
        n = 2 if fam == "P2" else 1
        v = dict(fam=fam, cell_area=cell_area, void_area=cell_area - n * area, n_pockets=len(pockets),
                 pocket_area=float(sum(pk.area for pk in pockets)),
                 pockets=[pocket_stats(pk) for pk in sorted(pockets, key=lambda g: -g.area)[:6]],
                 n_small_types=len(smalls), small_area_kit=float(sum(s["area"] * s["qty"] for s in smalls)),
                 small_min_width=[min(s["w"], s["h"]) for s in smalls][:20])
        fits = []
        for sm in smalls:
            ok = False
            for pk in pockets:
                if sm["area"] <= pk.area and sm["r_in"] <= pk_r_in(pk) + 0.5:
                    if piece_place(pk, sm["coords"], FIT_ANGLES) is not None:
                        ok = True
                        break
            fits.append(ok)
        v["small_fit_types"] = int(sum(fits))
        v["small_fit_area_share"] = float(sum(s["area"] * s["qty"] for s, f in zip(smalls, fits) if f) /
                                         max(1e-9, v["small_area_kit"]))
        placed, used = greedy_fill(pockets, smalls, FIT_ANGLES)
        v["fill_area_cell"] = float(sum(Polygon(p).area for _, p in placed))
        v["fill_n_cell"] = len(placed)
        v["fill_types_used"] = {str(k): c for k, c in used.items()}
        v["fill_frac_pockets"] = v["fill_area_cell"] / max(1e-9, v["pocket_area"])
        v["fill_frac_void"] = v["fill_area_cell"] / max(1e-9, v["void_area"])
        if rank == 0:
            v["viz"] = dict(pockets=[np.round(np.array(pk.exterior.coords), 1).tolist() for pk in pockets],
                            placed=[np.round(p, 1).tolist() for _, p in placed])
        out["void"] = v
    out["timing"] = dict(coarse=tA, refine=tB, polish=tC, pool=tD, total=time.time() - T0,
                         n_raster=len(cache), exact_dist=0)
    return out


def task_path(cid, tidx):
    return CACHE / ("%s_t%d.json" % (cid, tidx))


def worker_init():
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)  # BELOW_NORMAL
    except Exception:
        pass


def worker(args):
    cid, tidx, rank, scale, force = args
    path = task_path(cid, tidx)
    if path.exists() and not force:
        return cid, tidx, rank, "cached", 0.0
    t0 = time.time()
    try:
        res = run_type(cid, tidx, rank, scale)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(res))
        os.replace(tmp, path)
        return cid, tidx, rank, "ok best=%s %.3f" % (res["best_fam"], res["best_dens"] or 0), time.time() - t0
    except Exception as e:  # keep the pool alive, report the failure
        import traceback
        return cid, tidx, rank, "FAIL " + repr(e) + traceback.format_exc()[-400:], time.time() - t0


# ----------------------------------------------------------------------------- aggregation
def load_wp22():
    rows = {}
    for line in open(ROOT / "results" / "wallpaper_router" / "rows_wp22_final_z_btc1000_s42.jsonl"):
        r = json.loads(line)
        rows[r["case_id"]] = r
    rep = json.load(open(ROOT / "results" / "wallpaper_router" / "report_wp22_final_z_btc60_6seed.json"))
    summ = {k: v for k, v in rep["summary"].items() if isinstance(v, dict) and "trial_cov" in v}
    return rows, summ


def kit_of(cid):
    L, W, types = load_types(cid)
    kit = sum(t["area"] * t["qty"] for t in types)
    return L, W, types, kit


def dp_height(options, W):
    """Unbounded knapsack over the strip height (1 mm steps). options: dicts with H, val. Returns (best, picks)."""
    cap = int(math.floor(W + GAP + 1e-9))
    items = {}
    for o in options:
        hb = int(math.ceil(o["H"] + GAP - 1e-9))
        if hb > cap:
            continue
        if hb not in items or o["val"] > items[hb]["val"]:
            items[hb] = o
    hs = sorted(items)
    f = np.zeros(cap + 1)
    arg = [None] * (cap + 1)
    for h in range(1, cap + 1):
        f[h], arg[h] = f[h - 1], None
        for hb in hs:
            if hb > h:
                break
            v = f[h - hb] + items[hb]["val"]
            if v > f[h] + 1e-12:
                f[h], arg[h] = v, hb
    picks, h = [], cap
    while h > 0:
        if arg[h] is None:
            h -= 1
        else:
            picks.append(items[arg[h]])
            h -= arg[h]
    return float(f[cap]), picks


def kit_ilp(options, qty_by_type, W):
    """max lambda s.t. copies/mm of every type >= lambda*qty, stacked height <= W. options: type, H, cps."""
    from scipy.optimize import milp, LinearConstraint, Bounds
    cap = int(math.floor(W + GAP + 1e-9))
    types = sorted(qty_by_type)
    nb = len(options)
    if nb == 0:
        return 0.0, []
    c = np.zeros(nb + 1)
    c[-1] = -1.0
    A = np.zeros((1 + len(types), nb + 1))
    for k, o in enumerate(options):
        A[0, k] = math.ceil(o["H"] + GAP - 1e-9)
    ub = np.full(1 + len(types), np.inf)
    lb = np.full(1 + len(types), -np.inf)
    ub[0] = cap
    for ti, tt in enumerate(types):
        for k, o in enumerate(options):
            if o["type"] == tt:
                A[1 + ti, k] = -o["cps"]
        A[1 + ti, -1] = qty_by_type[tt]
        ub[1 + ti] = 0.0
    integrality = np.ones(nb + 1)
    integrality[-1] = 0
    bounds = Bounds(np.zeros(nb + 1), np.r_[np.full(nb, 12.0), np.inf])
    r = milp(c, constraints=LinearConstraint(A, lb, ub), integrality=integrality, bounds=bounds,
             options=dict(time_limit=20))
    if r.x is None:
        return 0.0, []
    picks = [(options[k], int(round(r.x[k]))) for k in range(nb) if r.x[k] > 0.5]
    return float(r.x[-1]), picks


def kit_cg(options, qty_by_type, W, iters=60):
    """x-sequential Y-stacks (column generation). Choose lengths l_s of stack configurations s (each a height-W DP
    stack of bands) so that copies/mm of every type >= lambda*qty. Initial columns = single-type stacks (the
    'independent blocks'); pricing = height DP with dual-weighted copy rates. Returns (lambda, columns, lengths)."""
    from scipy.optimize import linprog
    types = sorted(qty_by_type)
    cols = []

    def col_from(picks):
        v = np.zeros(len(types))
        for o in picks:
            v[types.index(o["type"])] += o["cps"]
        return v

    for ti in types:
        sub = [dict(o, val=o["cps"]) for o in options if o["type"] == ti]
        _, pk = dp_height(pareto_options(sub), W)
        cols.append((col_from(pk), pk))
    lam, x, duals = 0.0, None, None
    for _ in range(iters):
        n = len(cols)
        c = np.zeros(n + 1)
        c[-1] = -1.0
        A_ub = np.zeros((len(types), n + 1))
        for s, (v, _) in enumerate(cols):
            A_ub[:, s] = -v
        A_ub[:, -1] = [qty_by_type[t] for t in types]
        A_eq = np.zeros((1, n + 1))
        A_eq[0, :n] = 1.0
        r = linprog(c, A_ub=A_ub, b_ub=np.zeros(len(types)), A_eq=A_eq, b_eq=[1.0], bounds=(0, None), method="highs")
        if r.status != 0:
            break
        lam, x = float(r.x[-1]), r.x[:n]
        w = -np.asarray(r.ineqlin.marginals)
        y_eq = float(r.eqlin.marginals[0])
        sub = [dict(o, val=w[types.index(o["type"])] * o["cps"]) for o in options]
        best, pk = dp_height(pareto_options(sub), W)
        if best <= -y_eq + 1e-9:
            break
        cols.append((col_from(pk), pk))
    return lam, cols, x


def pareto_options(opts, key_h="H", key_v="val"):
    opts = sorted(opts, key=lambda o: (o[key_h], -o[key_v]))
    out, best = [], -1.0
    for o in opts:
        if o[key_v] > best + 1e-12:
            out.append(o)
            best = o[key_v]
    return out


def summarize(a):
    a = np.asarray([x for x in a if x is not None], float)
    if a.size == 0:
        return dict(n=0)
    return dict(n=int(a.size), mean=float(a.mean()), median=float(np.median(a)), min=float(a.min()),
                max=float(a.max()), p25=float(np.percentile(a, 25)), p75=float(np.percentile(a, 75)))


def aggregate(cases, scale_note=""):
    from scipy.stats import spearmanr
    wp_rows, wp_sum = load_wp22()
    out = dict(meta=dict(gap=GAP, check_gap=CHECK_GAP, sheet=[SHEET_L, SHEET_W], top_k=TOP_K, note=scale_note),
               cases={})
    flat = []
    for cid in cases:
        L, W, types, kit = kit_of(cid)
        order = sorted(range(len(types)), key=lambda i: -types[i]["area"])
        top = order[:TOP_K]
        res = {}
        for ti in top:
            p = task_path(cid, ti)
            if p.exists():
                res[ti] = json.loads(p.read_text())
        if not res:
            continue
        A5 = sum(types[i]["area"] * types[i]["qty"] for i in top)
        case = dict(case=cid, L=L, W=W, kit_area=kit, n_types=len(types), pieces_per_kit=sum(t["qty"] for t in types),
                    top5_area_share=A5 / kit, top5_area=A5, small_area=kit - A5, types=[])
        # ---- per type
        for rank, ti in enumerate(top):
            r = res.get(ti)
            if not r:
                continue
            rec = dict(rank=rank, tidx=ti, piece_id=r["piece_id"], area=r["area"], qty=r["qty"],
                       convexity=r["convexity"], nverts=r["nverts"], aspect=r["aspect"], bbox=[r["bbox_w"], r["bbox_h"]],
                       P1=r["P1"], P2=r["P2"], best_fam=r["best_fam"], best_dens=r["best_dens"],
                       clip=r["clip"], n_pool=len(r["pool"]), timing=r["timing"],
                       scan3deg=r["scan3deg"], void=({k: v for k, v in r["void"].items() if k != "viz"}
                                                       if r.get("void") else None))
            case["types"].append(rec)
            flat.append(dict(case=cid, rank=rank, area=r["area"], qty=r["qty"], convexity=r["convexity"],
                             aspect=r["aspect"], nverts=r["nverts"],
                             p1=r["P1"]["dens"] if r["P1"] else None, p2=r["P2"]["dens"] if r["P2"] else None,
                             best=r["best_dens"], clip_best=(r["clip"].get("best") or {}).get("band_dens"),
                             clip_best_unclipped=(r["clip"].get("best") or {}).get("unclipped"),
                             waste_top=(r["clip"].get("best") or {}).get("waste_top")))
        # ---- bands / DP
        options, qty = [], {}
        for ti, r in res.items():
            qty[ti] = types[ti]["qty"]
            for pi, e in enumerate(r["pool"]):
                for b in e["bands"]:
                    options.append(dict(type=ti, H=b["H"], val=b["area_rate"], cps=b["copies_per_mm"], r=b["r"],
                                        fam=e["fam"], theta=e["theta"], dens=e["dens"], st=b.get("st", 0), pi=pi))
        opt_p = pareto_options(options)
        best_dp, picks = dp_height(opt_p, W)
        single = max((o["val"] for o in options if o["H"] <= W + 1e-9), default=0.0)
        single_by_type = {ti: max((o["val"] for o in options if o["type"] == ti), default=0.0) / W for ti in res}
        single_o = max(options, key=lambda o: o["val"]) if options else None
        # same-type-only DP (stacking several bands of one type)
        same_dp = {ti: dp_height(pareto_options([o for o in options if o["type"] == ti]), W)[0] / W for ti in res}
        # kit proportional (ILP) and independent blocks
        per_type_opts = []
        for ti in res:
            per_type_opts += pareto_options([dict(o, Hh=o["H"]) for o in options if o["type"] == ti], "H", "cps")
        lam, kpicks = kit_ilp(per_type_opts, qty, W)
        lam_cg, cg_cols, cg_x = kit_cg([o for o in options], qty, W)
        A5s = sum(types[ti]["area"] * qty[ti] for ti in res)
        rho_cps = {ti: max((o["cps"] for o in options if o["type"] == ti and o["H"] <= W + 1e-9), default=0.0)
                   for ti in res}
        lam_ind = 1.0 / sum(qty[ti] / rho_cps[ti] for ti in res if rho_cps[ti] > 0)
        unclipped_best = {ti: res[ti]["best_dens"] for ti in res}
        cov_unclipped = A5s / sum(types[ti]["area"] * qty[ti] / unclipped_best[ti] for ti in res)
        case["dp"] = dict(
            n_options=len(options), n_pareto=len(opt_p),
            single_best_block_dens=single / W, single_best_type=(single_o["type"] if single_o else None),
            single_best_desc=(dict(fam=single_o["fam"], theta=single_o["theta"], r=single_o["r"], H=single_o["H"])
                              if single_o else None),
            dp_dens=best_dp / W, dp_gain_pp=(best_dp - single) / W * 100.0,
            dp_picks=[dict(type=o["type"], r=o["r"], H=o["H"], fam=o["fam"], theta=o["theta"],
                           val=o["val"], st=o["st"], pi=o["pi"]) for o in picks],
            same_type_dp_dens=same_dp,
            single_by_type=single_by_type,
            kit_prop_lambda=lam, kit_prop_cov=lam * A5s / W,
            kit_prop_picks=[dict(n=n, type=o["type"], r=o["r"], H=o["H"], fam=o["fam"], theta=o["theta"],
                                 st=o["st"], pi=o["pi"])
                            for o, n in kpicks],
            indep_cov=lam_ind * A5s / W, indep_note="top-5 sub-kit, one full-W block per type laid along x",
            unclipped_kit_dens=cov_unclipped,
            cg_cov=lam_cg * A5s / W, cg_gain_vs_indep_pp=(lam_cg - lam_ind) * A5s / W * 100.0,
            cg_n_stacks=int(sum(1 for v in (cg_x if cg_x is not None else []) if v > 1e-6)),
            kitprop_gain_vs_indep_pp=(lam - lam_ind) * A5s / W * 100.0,
            kitprop_vs_unclipped_pp=(lam * A5s / W - cov_unclipped) * 100.0)
        # ---- voids / model of lattice + fill
        voids = [rec["void"] for rec in case["types"] if rec["void"]]
        if voids:
            kappa = float(np.mean([v["pocket_area"] / max(1e-9, v["void_area"]) for v in voids]))
            phi = float(np.mean([v["fill_frac_pockets"] for v in voids]))
        else:
            kappa, phi = 0.0, 0.0
        rho_top = max(1e-9, case["dp"]["cg_cov"], case["dp"]["kit_prop_cov"])
        S_big = A5 / rho_top
        V = S_big - A5
        absorb = min(case["small_area"], phi * kappa * V)
        rest = case["small_area"] - absorb
        S_tot = S_big + rest / 0.80
        cov_model = kit / S_tot
        n_model = math.floor(cov_model * L * W / kit)
        case["model"] = dict(void_per_kit=V, small_area=case["small_area"], void_over_small=V / max(1e-9, case["small_area"]),
                             pocket_over_void=kappa, fill_frac_pockets=phi, absorbed=absorb, rest=rest,
                             cov_model=cov_model, n_model=n_model, cov_model_int=n_model * kit / (L * W),
                             assumption="rest placed at 0.80 density outside the lattice; strip ends and integer copies ignored")
        # ---- wp22 and ceilings
        row = wp_rows.get(cid)
        n_wp = row["n"] if row else None
        case["wp22"] = dict(n=n_wp, cov=(n_wp * kit / (L * W) if n_wp is not None else None),
                            u_reported=(row["u"] if row else None), v1_n=(row["v1_n"] if row else None),
                            done_reason=(row.get("done_reason") if row else None),
                            best_source=(row.get("best_source") if row else None))
        case["ceiling"] = {}
        for rho in (0.87, 0.89, 0.90, 0.92):
            n = math.floor(rho * L * W / kit)
            case["ceiling"][str(rho)] = dict(n=n, cov=n * kit / (L * W), dn_vs_wp22=(n - n_wp if n_wp is not None else None))
        case["ub_n"] = math.floor(L * W / kit)
        out["cases"][cid] = case

    # ---- global summary
    cs = out["cases"]
    S = {}
    keys = ["p1", "p2", "best", "clip_best"]
    S["n_case_types"] = len(flat)
    for k in keys:
        S[k] = summarize([f[k] for f in flat])
    S["best_ge_0.895_frac"] = float(np.mean([f["best"] >= 0.895 for f in flat if f["best"]]))
    S["best_ge_0.87_frac"] = float(np.mean([f["best"] >= 0.87 for f in flat if f["best"]]))
    w = np.array([f["area"] * f["qty"] for f in flat if f["best"]], float)
    S["best_area_qty_weighted_mean"] = float(np.sum(w * np.array([f["best"] for f in flat if f["best"]])) / w.sum())
    S["best_rank0"] = summarize([f["best"] for f in flat if f["rank"] == 0])
    S["best_by_rank"] = {str(r): summarize([f["best"] for f in flat if f["rank"] == r]) for r in range(TOP_K)}
    S["p2_wins_frac"] = float(np.mean([(f["p2"] or 0) > (f["p1"] or 0) for f in flat]))
    S["p2_minus_p1_pp"] = summarize([((f["p2"] or 0) - (f["p1"] or 0)) * 100 for f in flat])
    S["clip_loss_pp"] = summarize([(f["clip_best_unclipped"] - f["clip_best"]) * 100 for f in flat
                                    if f["clip_best"] and f["clip_best_unclipped"]])
    S["waste_top_mm"] = summarize([f["waste_top"] for f in flat])
    S["best_minus_fixed_dx_note"] = "P1 searched dx in {min, 1.04, 1.08}*min; P2 at the minimal row period"
    def sp(a, b):
        pairs = [(f[a], f[b]) for f in flat if f[a] is not None and f[b] is not None]
        x, y = zip(*pairs)
        rho, p = spearmanr(x, y)
        return dict(rho=float(rho), p=float(p), n=len(pairs))
    S["spearman"] = dict(best_vs_convexity=sp("best", "convexity"), best_vs_aspect=sp("best", "aspect"),
                         best_vs_nverts=sp("best", "nverts"), best_vs_qty=sp("best", "qty"),
                         best_vs_area=sp("best", "area"))
    bins = {}
    for name, lo, hi in (("convexity<0.85", 0, 0.85), ("0.85-0.90", 0.85, 0.90), ("0.90-0.95", 0.90, 0.95), (">=0.95", 0.95, 2)):
        bins[name] = summarize([f["best"] for f in flat if lo <= f["convexity"] < hi])
    S["by_convexity"] = bins
    bins = {}
    for name, lo, hi in (("aspect<2", 0, 2), ("2-2.5", 2, 2.5), ("2.5-3", 2.5, 3), (">=3", 3, 99)):
        bins[name] = summarize([f["best"] for f in flat if lo <= f["aspect"] < hi])
    S["by_aspect"] = bins
    case_list = list(cs.values())
    S["dp"] = dict(
        single_block_dens=summarize([c["dp"]["single_best_block_dens"] for c in case_list]),
        dp_dens=summarize([c["dp"]["dp_dens"] for c in case_list]),
        dp_gain_pp=summarize([c["dp"]["dp_gain_pp"] for c in case_list]),
        kit_prop_cov=summarize([c["dp"]["kit_prop_cov"] for c in case_list]),
        indep_cov=summarize([c["dp"]["indep_cov"] for c in case_list]),
        unclipped_kit_dens=summarize([c["dp"]["unclipped_kit_dens"] for c in case_list]),
        cg_cov=summarize([c["dp"]["cg_cov"] for c in case_list]),
        cg_gain_vs_indep_pp=summarize([c["dp"]["cg_gain_vs_indep_pp"] for c in case_list]),
        kitprop_gain_vs_indep_pp=summarize([c["dp"]["kitprop_gain_vs_indep_pp"] for c in case_list]),
        kitprop_vs_unclipped_pp=summarize([c["dp"]["kitprop_vs_unclipped_pp"] for c in case_list]))
    S["voids"] = dict(
        top5_area_share=summarize([c["top5_area_share"] for c in case_list]),
        void_over_small=summarize([c["model"]["void_over_small"] for c in case_list]),
        pocket_over_void=summarize([c["model"]["pocket_over_void"] for c in case_list]),
        fill_frac_pockets=summarize([c["model"]["fill_frac_pockets"] for c in case_list]),
        cov_model=summarize([c["model"]["cov_model"] for c in case_list]),
        cov_model_int=summarize([c["model"]["cov_model_int"] for c in case_list]))
    wp_cov = [c["wp22"]["cov"] for c in case_list if c["wp22"]["cov"] is not None]
    allrows = [r["u"] for r in wp_rows.values() if r.get("valid")]
    S["wp22"] = dict(dev30_s42_cov=summarize(wp_cov), btc1000_s42_mean_u=float(np.mean(allrows)), n_rows=len(allrows),
                     report_6seed=wp_sum)
    ceil = {}
    for rho in ("0.87", "0.89", "0.9", "0.92"):
        covs = [c["ceiling"][rho]["cov"] for c in case_list]
        dn = [c["ceiling"][rho]["dn_vs_wp22"] for c in case_list if c["ceiling"][rho]["dn_vs_wp22"] is not None]
        ceil[rho] = dict(mean_cov=float(np.mean(covs)), mean_floor_loss_pp=float((float(rho) - np.mean(covs)) * 100),
                         mean_dn_vs_wp22=float(np.mean(dn)), n_cases_gt_wp22=int(sum(d > 0 for d in dn)),
                         n_cases_eq=int(sum(d == 0 for d in dn)), n_cases_lt=int(sum(d < 0 for d in dn)),
                         mean_gain_pp_vs_wp22=float((np.mean(covs) - np.mean(wp_cov)) * 100))
    S["ceiling"] = ceil
    # density at which the integer-kit ceiling equals wp22's mean coverage
    for rho in np.arange(0.80, 0.96, 0.0025):
        m = np.mean([math.floor(rho * c["L"] * c["W"] / c["kit_area"]) * c["kit_area"] / (c["L"] * c["W"]) for c in case_list])
        if m >= np.mean(wp_cov):
            S["wp22_equivalent_sheet_density"] = float(rho)
            break
    S["model_vs_wp22_pp"] = summarize([(c["model"]["cov_model_int"] - c["wp22"]["cov"]) * 100 for c in case_list
                                      if c["wp22"]["cov"] is not None])
    S["model_n_gt_wp22"] = int(sum(c["model"]["n_model"] > (c["wp22"]["n"] or 0) for c in case_list))
    S["model_n_lt_wp22"] = int(sum(c["model"]["n_model"] < (c["wp22"]["n"] or 0) for c in case_list))
    S["runtime_cpu_s"] = float(sum(t["timing"]["total"] for c in case_list for t in c["types"]))
    out["summary"] = S
    out["flat"] = flat
    return out


# ----------------------------------------------------------------------------- png
def _fill(ax, co, color, alpha=0.75, lw=0.4):
    from matplotlib.patches import Polygon as MP
    ax.add_patch(MP(co, closed=True, facecolor=color, edgecolor="k", linewidth=lw, alpha=alpha))


def png_lattice(path, cid, tidx, fam, title, rows=5, cols=4):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    r = json.loads(task_path(cid, tidx).read_text())
    q = r[fam]
    L, W, types = load_types(cid)
    co = rotc(types[tidx]["coords"], q["theta"])
    fig, ax = plt.subplots(figsize=(11, 8))
    for j in range(rows):
        for i in range(cols):
            x = i * q["dx"] + j * q["s"]
            y = j * q["dy"]
            _fill(ax, co + np.array([x, y]), "tab:blue")
            if fam == "P2":
                _fill(ax, -co + np.array([x + q["tx"], y + q["ty"]]), "tab:orange")
    ax.set_aspect("equal")
    ax.autoscale_view()
    ax.set_title("%s | %s %s | %s theta=%.2f dx=%.1f dy=%.1f s=%.1f | density %.2f%% | min gap %.4f mm" %
                 (title, cid, r["piece_id"], fam, q["theta"], q["dx"], q["dy"], q["s"], q["dens"] * 100, q["min_gap"]),
                 fontsize=8)
    fig.savefig(path, dpi=110, bbox_inches="tight")
    plt.close(fig)


def png_bands(path, cid, case):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    L, W, types = load_types(cid)
    picks = case["dp"]["kit_prop_picks"] or case["dp"]["dp_picks"]
    fig, ax = plt.subplots(figsize=(13, 5))
    ybase = 0.0
    xmax = 2400.0
    cols = ["tab:blue", "tab:green", "tab:red", "tab:purple", "tab:brown", "tab:olive"]
    for k, pk in enumerate(picks):
        n = pk.get("n", 1)
        r = json.loads(task_path(cid, pk["type"]).read_text())
        e = r["pool"][pk["pi"]]
        co = rotc(types[pk["type"]]["coords"], e["theta"])
        for _ in range(n):
            rows = []
            for j in range(0, 25):
                rows.append((j * e["dy"], "A", j))
                if e["fam"] == "P2":
                    rows.append((j * e["dy"] + e["ty"], "B", j))
            rows.sort()
            seg = rows[pk["st"]:pk["st"] + pk["r"]]
            lo = 1e18
            for (yr, kind, j) in seg:
                c2 = co if kind == "A" else -co
                lo = min(lo, yr + c2[:, 1].min())
            for (yr, kind, j) in seg:
                c2 = co if kind == "A" else -co
                x0 = (j * e["s"] + (e["tx"] if kind == "B" else 0.0)) % e["dx"]
                for i in range(-1, int(xmax / e["dx"]) + 2):
                    P = c2 + np.array([x0 + i * e["dx"], yr - lo + ybase])
                    if P[:, 0].max() < 0 or P[:, 0].min() > xmax:
                        continue
                    _fill(ax, P, cols[pk["type"] % len(cols)] if kind == "A" else "tab:orange", 0.7)
            ybase += pk["H"] + GAP
    ax.axhline(W, color="k", lw=1)
    ax.axhline(0, color="k", lw=1)
    ax.set_xlim(0, xmax)
    ax.set_ylim(-20, W + 40)
    ax.set_aspect("equal")
    ax.set_title("%s Y-band layout (kit-proportional ILP): coverage of top-5 %.2f%% vs independent blocks %.2f%%, "
                 "unclipped %.2f%%" % (cid, case["dp"]["kit_prop_cov"] * 100, case["dp"]["indep_cov"] * 100,
                                       case["dp"]["unclipped_kit_dens"] * 100), fontsize=9)
    fig.savefig(path, dpi=100, bbox_inches="tight")
    plt.close(fig)


def png_void(path, cid, tidx):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    r = json.loads(task_path(cid, tidx).read_text())
    v = r["void"]
    fam = v["fam"]
    q = r[fam]
    L, W, types = load_types(cid)
    co = rotc(types[tidx]["coords"], q["theta"])
    fig, ax = plt.subplots(figsize=(11, 8))
    shift = np.array([-4 * q["dx"] - 4 * q["s"], -4 * q["dy"]])
    for P in lattice_polys(co, fam, q, 9, 9):
        P = P + shift
        if abs(P[:, 0].mean()) < 1.7 * q["dx"] and abs(P[:, 1].mean()) < 3.0 * q["dy"] + 100:
            _fill(ax, P, "lightsteelblue", 0.9)
    for pk in v["viz"]["pockets"]:
        _fill(ax, np.array(pk), "tab:red", 0.55, 0.3)
    for p in v["viz"]["placed"]:
        _fill(ax, np.array(p), "tab:green", 0.9, 0.5)
    ax.set_aspect("equal")
    ax.autoscale_view()
    ax.set_title("%s %s %s density %.2f%% | free pockets (red) %.0f mm2 of void %.0f mm2 | greedy fill (green) %.0f mm2 (%d pieces)" %
                 (cid, r["piece_id"], fam, q["dens"] * 100, v["pocket_area"], v["void_area"], v["fill_area_cell"],
                  v["fill_n_cell"]), fontsize=8)
    fig.savefig(path, dpi=110, bbox_inches="tight")
    plt.close(fig)


def make_pngs(res):
    (PROBE / "png").mkdir(exist_ok=True)
    flat = [f for f in res["flat"] if f["best"]]
    cs = res["cases"]

    def fam_of(f):
        t = [x for x in cs[f["case"]]["types"] if x["rank"] == f["rank"]][0]
        return t["tidx"], t["best_fam"]
    best = max(flat, key=lambda f: f["best"])
    worst = min(flat, key=lambda f: f["best"])
    ti, fam = fam_of(best)
    png_lattice(PROBE / "png" / "best_lattice.png", best["case"], ti, fam, "BEST of DEV30 top-5 types")
    ti, fam = fam_of(worst)
    png_lattice(PROBE / "png" / "worst_lattice.png", worst["case"], ti, fam, "WORST of DEV30 top-5 types")
    gcase = max(cs.values(), key=lambda c: c["dp"]["kitprop_gain_vs_indep_pp"])
    png_bands(PROBE / "png" / ("yband_layout_%s.png" % gcase["case"]), gcase["case"], gcase)
    cands = [(c["case"], t) for c in cs.values() for t in c["types"] if t["rank"] == 0 and t["void"]]
    if cands:
        cid, t = max(cands, key=lambda ct: ct[1]["void"]["fill_n_cell"])
        png_void(PROBE / "png" / ("void_fill_%s.png" % cid), cid, t["tidx"])


# ----------------------------------------------------------------------------- markdown tables (Vietnamese)
def pct(x, d=2):
    return "-" if x is None else ("%.*f" % (d, x * 100))


def md_tables(res):
    cs = res["cases"]
    S = res["summary"]
    L = []
    A = L.append
    A("### B1. Bảng theo ca (DEV30; mật độ %, top-1 = mảnh có diện tích lớn nhất)\n")
    A("| ca | loại | mảnh/bộ | top5 % bộ | top1 P1 | top1 P2 | top1 tốt nhất | TB tốt nhất top5 | band cắt W (top1) | kit-prop CG % | block độc lập % | wp22 n | wp22 cov % | mô hình cov % |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for cid, c in cs.items():
        t0 = [t for t in c["types"] if t["rank"] == 0][0]
        avg = np.mean([t["best_dens"] for t in c["types"]])
        A("| %s | %d | %d | %s | %s | %s | %s (%s) | %s | %s | %s | %s | %s | %s | %s |" % (
            cid, c["n_types"], c["pieces_per_kit"], pct(c["top5_area_share"], 1), pct(t0["P1"]["dens"]) if t0["P1"] else "-",
            pct(t0["P2"]["dens"]) if t0["P2"] else "-", pct(t0["best_dens"]), t0["best_fam"], pct(avg),
            pct((t0["clip"].get("best") or {}).get("band_dens")), pct(c["dp"]["cg_cov"]), pct(c["dp"]["indep_cov"]),
            c["wp22"]["n"], pct(c["wp22"]["cov"]), pct(c["model"]["cov_model_int"])))
    A("")
    A("### B2. Từng loại mảnh (top-5 mỗi ca)\n")
    A("| ca | hạng | diện tích cm² | qty | lồi | tỉ lệ | P1 % | P2 % | tốt nhất | θ* | dx | dy | band cắt tốt nhất % | r hàng | lãng phí đỉnh mm |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for cid, c in cs.items():
        for t in c["types"]:
            b = t[t["best_fam"]]
            cb = t["clip"].get("best") or {}
            A("| %s | %d | %.1f | %d | %.2f | %.1f | %s | %s | %s %s | %.2f | %.1f | %.1f | %s | %s | %s |" % (
                cid, t["rank"], t["area"] / 100.0, t["qty"], t["convexity"], t["aspect"],
                pct(t["P1"]["dens"]) if t["P1"] else "-", pct(t["P2"]["dens"]) if t["P2"] else "-", pct(t["best_dens"]),
                t["best_fam"], b["theta"], b["dx"], b["dy"], pct(cb.get("band_dens")), cb.get("r", "-"),
                "%.0f" % cb["waste_top"] if cb else "-"))
    A("")
    A("### B3. Thống kê Gate-0 (150 loại = 30 ca × top-5)\n")
    A("| chỉ số | n | TB | trung vị | min | p25 | p75 | max |")
    A("|---|---|---|---|---|---|---|---|")
    for name, key in (("P1 (tịnh tiến)", "p1"), ("P2 (đôi 180°)", "p2"), ("tốt nhất(P1,P2)", "best"), ("band cắt W=1500 (tốt nhất)", "clip_best"), ("tốt nhất, chỉ hạng 1", "best_rank0")):
        s = S[key]
        A("| %s | %d | %s | %s | %s | %s | %s | %s |" % (name, s["n"], pct(s["mean"]), pct(s["median"]), pct(s["min"]), pct(s["p25"]), pct(s["p75"]), pct(s["max"])))
    for r in range(TOP_K):
        s = S["best_by_rank"][str(r)]
        A("| tốt nhất, hạng %d theo diện tích | %d | %s | %s | %s | %s | %s | %s |" % (r + 1, s["n"], pct(s["mean"]), pct(s["median"]), pct(s["min"]), pct(s["p25"]), pct(s["p75"]), pct(s["max"])))
    A("")
    A("Trung bình có trọng số diện tích×qty: %s %%. Tỉ lệ loại đạt ≥89.5%%: %s %%. P2 thắng P1: %s %% loại; P2−P1 TB %.2f pp." % (
        pct(S["best_area_qty_weighted_mean"]), pct(S["best_ge_0.895_frac"], 1), pct(S["p2_wins_frac"], 1), S["p2_minus_p1_pp"]["mean"]))
    A("")
    A("Theo độ lồi (area/convex hull): " + "; ".join("%s: TB %s%% (n=%d)" % (k, pct(v.get("mean")), v["n"]) for k, v in S["by_convexity"].items()))
    A("")
    A("Theo tỉ lệ khung (cạnh dài/ngắn của hộp xoay nhỏ nhất): " + "; ".join("%s: TB %s%% (n=%d)" % (k, pct(v.get("mean")), v["n"]) for k, v in S["by_aspect"].items()))
    A("")
    A("Spearman (mật độ tốt nhất vs đặc trưng): " + "; ".join("%s ρ=%.2f (p=%.3f)" % (k.replace("best_vs_", ""), v["rho"], v["p"]) for k, v in S["spearman"].items()))
    A("")
    A("### B4. Y-Band DP (diện tích phủ trên dải W=1500, % của W×chiều dài)\n")
    A("| ca | block 1 loại tốt nhất | DP không ràng buộc | gain DP pp | khối độc lập theo bộ (top5) | ILP 1 stack theo bộ | CG stacks nối x theo bộ | gain CG vs độc lập pp | không cắt W (cận) |")
    A("|---|---|---|---|---|---|---|---|---|")
    for cid, c in cs.items():
        d = c["dp"]
        A("| %s | %s | %s | %.2f | %s | %s | %s | %.2f | %s |" % (cid, pct(d["single_best_block_dens"]), pct(d["dp_dens"]), d["dp_gain_pp"], pct(d["indep_cov"]),
                                                            pct(d["kit_prop_cov"]), pct(d["cg_cov"]), d["cg_gain_vs_indep_pp"], pct(d["unclipped_kit_dens"])))
    for key, name in (("dp_gain_pp", "gain DP vs block 1 loại (pp)"), ("cg_gain_vs_indep_pp", "gain CG vs khối độc lập (pp)"), ("kitprop_gain_vs_indep_pp", "ILP 1 stack vs độc lập (pp)")):
        s = S["dp"][key]
        A("| **%s** | n=%d | TB %.2f | trung vị %.2f | min %.2f | max %.2f | | | |" % (name, s["n"], s["mean"] * (100 if key == "x" else 1), s["median"], s["min"], s["max"]))
    A("")
    A("### B5. Khe hở (void) và mảnh nhỏ\n")
    A("| ca | top5 % bộ | void/bộ mm² | mảnh nhỏ/bộ mm² | void/nhỏ | pocket kín / void | loại nhỏ vừa pocket | fill greedy / pocket | cov mô hình % | n mô hình | n wp22 |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for cid, c in cs.items():
        m = c["model"]
        vs = [t["void"] for t in c["types"] if t["void"]]
        fit = "/".join("%d/%d" % (v["small_fit_types"], v["n_small_types"]) for v in vs)
        A("| %s | %s | %.0f | %.0f | %.1f | %s | %s | %s | %s | %d | %s |" % (cid, pct(c["top5_area_share"], 1), m["void_per_kit"], m["small_area"], m["void_over_small"],
                                                                       pct(m["pocket_over_void"], 0), fit, pct(m["fill_frac_pockets"], 1), pct(m["cov_model"]),
                                                                       m["n_model"], c["wp22"]["n"]))
    A("")
    A("### B6. wp22_final_z và trần số bộ nguyên\n")
    w = S["wp22"]
    A("wp22 (seed 42, DEV30): TB coverage %s %% (trung vị %s %%). BTC-1000 seed 42 TB u = %s %% (n=%d). Báo cáo 6 seed: %s" % (
        pct(w["dev30_s42_cov"]["mean"]), pct(w["dev30_s42_cov"]["median"]), pct(w["btc1000_s42_mean_u"]), w["n_rows"],
        "; ".join("%s=%.2f%%" % (k, v["trial_cov"]) for k, v in w["report_6seed"].items() if "dev30" in k or "combined" in k)))
    A("")
    A("| ρ cả tấm | TB cov trần % | mất do làm tròn bộ pp | n_trần − n_wp22 (TB) | số ca n>wp22 / = / < | lợi thế TB so với wp22 pp |")
    A("|---|---|---|---|---|---|")
    for rho, v in S["ceiling"].items():
        A("| %s | %s | %.2f | %.2f | %d / %d / %d | %.2f |" % (rho, pct(v["mean_cov"]), v["mean_floor_loss_pp"], v["mean_dn_vs_wp22"], v["n_cases_gt_wp22"], v["n_cases_eq"], v["n_cases_lt"], v["mean_gain_pp_vs_wp22"]))
    A("")
    A("Mật độ cả tấm tương đương với wp22 (trần số nguyên đạt đúng cov TB của wp22): %.4f" % S.get("wp22_equivalent_sheet_density", float("nan")))
    A("")
    return "\n".join(L)


# ----------------------------------------------------------------------------- main
def main():
    global TOP_K
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--cases", default="", help="comma list; default DEV30")
    ap.add_argument("--types", type=int, default=TOP_K, help="top-N types per case")
    ap.add_argument("--scale", type=float, default=1.0, help="scales polish budgets / pool size")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--aggregate-only", action="store_true")
    ap.add_argument("--no-png", action="store_true")
    a = ap.parse_args()
    TOP_K = a.types
    CACHE.mkdir(exist_ok=True)
    worker_init()
    cases = a.cases.split(",") if a.cases else dev30_cases()
    print("cases:", len(cases), flush=True)
    t0 = time.time()
    if not a.aggregate_only:
        tasks = []
        for cid in cases:
            L, W, types = load_types(cid)
            order = sorted(range(len(types)), key=lambda i: -types[i]["area"])
            for rank, ti in enumerate(order[:a.types]):
                tasks.append((cid, ti, rank, a.scale, a.force, types[ti]["area"]))
        tasks.sort(key=lambda t: -t[5])      # biggest first: better load balance
        tasks = [t[:5] for t in tasks]
        print("tasks:", len(tasks), "workers:", a.workers, flush=True)
        import multiprocessing as mp
        with mp.Pool(a.workers, initializer=worker_init) as pool:
            for k, (cid, ti, rank, msg, dt) in enumerate(pool.imap_unordered(worker, tasks, chunksize=1), 1):
                print("[%d/%d] %s type#%d rank%d %s (%.0fs) elapsed %.0fs" % (k, len(tasks), cid, ti, rank, msg[:200], dt,
                                                                       time.time() - t0), flush=True)
    res = aggregate(cases, "scale=%s types=%d" % (a.scale, a.types))
    res["meta"]["wall_s"] = time.time() - t0
    (PROBE / "stage0_results.json").write_text(json.dumps(res, indent=1, default=float))
    print("wrote stage0_results.json; summary:")
    print(json.dumps(res["summary"], indent=1, default=float)[:6000])
    (PROBE / "stage0_tables_vi.md").write_text(md_tables(res), encoding="utf-8")
    if not a.no_png:
        make_pngs(res)
    print("done in %.0fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
