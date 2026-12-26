"""Exact no-fit polygons and the linear program that moves all pieces of a marker at once (translation only).

NfpBank   : NFP(A, B) = {t_B - t_A : the interiors of A and B + t overlap}, built once per pair of oriented shapes from
            the reduced convolution of the two outlines (shapely nodes and polygonises the segments).
convex_cuts: for each pair, half-planes whose intersection is a convex piece of the allowed region around the current
            relative position, so every point of the LP is a valid layout: no line search is needed. All pairs are
            processed together in numpy.
compact   : repeats the LP (minimise the length inside a trust box) until it stops gaining.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import time

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix
import shapely
from shapely.geometry import Polygon

GAP_MM = 0.002          # clearance kept by the LP; the strict checker allows 1e-6 mm^2 of overlap, 6 decimals written


def _ccw(v: np.ndarray) -> np.ndarray:
    keep = np.any(np.abs(v - np.roll(v, 1, axis=0)) > 1e-9, axis=1)
    v = v[keep]
    x, y = v[:, 0], v[:, 1]
    area = np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))
    return v if area > 0 else v[::-1]


def _half_convolution(A: np.ndarray, C: np.ndarray) -> np.ndarray:
    """Segments (edge of A) + (convex vertex of C whose outgoing/incoming directions bracket the edge direction)."""
    e = np.roll(A, -1, axis=0) - A
    d_in = C - np.roll(C, 1, axis=0)
    d_out = np.roll(C, -1, axis=0) - C
    convex = d_in[:, 0] * d_out[:, 1] - d_in[:, 1] * d_out[:, 0] >= -1e-12
    c1 = d_in[None, :, 0] * e[:, None, 1] - d_in[None, :, 1] * e[:, None, 0]
    c2 = e[:, None, 0] * d_out[None, :, 1] - e[:, None, 1] * d_out[None, :, 0]
    eps = 1e-9
    i, j = np.nonzero((c1 >= -eps) & (c2 >= -eps) & convex[None, :])
    return np.stack([A[i] + C[j], np.roll(A, -1, axis=0)[i] + C[j]], axis=1)


def nfp_segments(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    """Boundary of the NFP as directed segments (k, 4): the forbidden side is on the left of each segment."""
    A, C = _ccw(np.asarray(A, float)), _ccw(-np.asarray(B, float))
    s = np.concatenate([_half_convolution(A, C), _half_convolution(C, A)])
    faces = shapely.get_parts(shapely.polygonize([shapely.union_all(shapely.linestrings(s))]))
    big = shapely.area(faces) > 1.0
    rep = shapely.point_on_surface(faces)
    inside = ~big
    if big.any():
        pa = Polygon(A)
        shapely.prepare(pa)
        r = shapely.get_coordinates(rep[big])
        shifted = shapely.polygons(np.asarray(B, float)[None, :, :] + r[:, None, :])
        inside[big] = shapely.intersects(pa, shifted)
    region = shapely.union_all(faces[inside])
    out = []
    for g in shapely.get_parts(shapely.normalize(region)):
        g = shapely.geometry.polygon.orient(g, 1.0)
        for ring in (g.exterior, *g.interiors):
            c = np.asarray(ring.coords)
            out.append(np.hstack([c[:-1], c[1:]]))
    seg = np.concatenate(out)
    return seg[np.hypot(seg[:, 2] - seg[:, 0], seg[:, 3] - seg[:, 1]) > 1e-9]


class NfpBank:
    """NFP segments of every pair of oriented shapes met so far, in one flat array."""

    def __init__(self, shapes: list[np.ndarray]):
        self.shapes = shapes
        self.idx: dict[tuple[int, int], int] = {}
        self.start: list[int] = []
        self.count: list[int] = []
        self.flat = np.zeros((4096, 4))
        self.used = 0

    def add(self, a: int, b: int, seg: np.ndarray) -> None:
        for key, sg in (((a, b), seg), ((b, a), -seg)):           # point reflection keeps the orientation
            if key in self.idx:
                continue
            while self.used + len(sg) > len(self.flat):
                self.flat = np.concatenate([self.flat, np.zeros_like(self.flat)])
            self.flat[self.used:self.used + len(sg)] = sg
            self.idx[key] = len(self.start)
            self.start.append(self.used)
            self.count.append(len(sg))
            self.used += len(sg)

    def get(self, a: int, b: int) -> int:
        if (a, b) not in self.idx:
            self.add(a, b, nfp_segments(self.shapes[a], self.shapes[b]))
        return self.idx[(a, b)]


def gather(bank: NfpBank, ids: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    st, ct = np.asarray(bank.start)[ids], np.asarray(bank.count)[ids]
    own = np.repeat(np.arange(len(ids)), ct)
    pos = np.arange(len(own)) - np.repeat(np.cumsum(ct) - ct, ct) + np.repeat(st, ct)
    return bank.flat[pos], own


def convex_cuts(seg: np.ndarray, own: np.ndarray, d: np.ndarray, reach: float, rng=None, max_rounds: int = 80):
    """Half-planes (pair, nx, ny, b): n . t >= b for the relative translation t of each pair, |t - d| <= reach.

    seg: NFP segments relative to nothing (absolute relative-translation space), own: pair index (sorted)."""
    P = seg[:, :2] - d[own]
    Q = seg[:, 2:] - d[own]
    near = ((np.minimum(P[:, 0], Q[:, 0]) <= reach) & (np.maximum(P[:, 0], Q[:, 0]) >= -reach)
            & (np.minimum(P[:, 1], Q[:, 1]) <= reach) & (np.maximum(P[:, 1], Q[:, 1]) >= -reach))
    P, Q, own = P[near], Q[near], own[near]
    e = Q - P
    n = np.column_stack([e[:, 1], -e[:, 0]]) / np.hypot(e[:, 0], e[:, 1])[:, None]     # away from the forbidden side
    off = np.einsum("ij,ij->i", n, P)                                                 # line: n . x = off (d at 0)
    out = []
    for _ in range(max_rounds):
        if len(own) == 0:
            break
        e = Q - P
        ll = np.maximum(np.einsum("ij,ij->i", e, e), 1e-18)
        s = np.clip(-np.einsum("ij,ij->i", P, e) / ll, 0.0, 1.0)
        c = P + s[:, None] * e
        dist = np.hypot(c[:, 0], c[:, 1])
        # nearest first; among equal distances the line with the most slack (d on its allowed side)
        order = np.lexsort((off + (rng.random(len(off)) * 0.5 if rng is not None else 0.0),
                            np.round(dist, 4) + 1e6 * (off > 1e-7), own))
        first = order[np.r_[True, own[order][1:] != own[order][:-1]]]
        o, nn, bb = own[first], n[first], off[first].copy()
        bad = bb > 1e-7                       # d is behind every remaining line (numerics): use the radial direction
        if bad.any():
            dd = np.maximum(dist[first][bad], 1e-9)
            nn = nn.copy()
            nn[bad] = -c[first][bad] / dd[:, None]
            bb[bad] = -dd
        out.append(np.column_stack([o, nn, bb]))
        lut = np.full(int(own.max()) + 1, -1)
        lut[o] = np.arange(len(o))
        k = lut[own]
        N, B = nn[k], bb[k]
        hp = np.einsum("ij,ij->i", N, P) - B
        hq = np.einsum("ij,ij->i", N, Q) - B
        keep = np.maximum(hp, hq) > 1e-6                # the rest lies in the half-plane already cut away
        den = np.where(np.abs(hp - hq) < 1e-15, 1.0, hp - hq)
        X = P + (hp / den)[:, None] * (Q - P)
        P = np.where((hp < 0)[:, None], X, P)[keep]
        Q = np.where((hq < 0)[:, None], X, Q)[keep]
        own, n, off = own[keep], n[keep], off[keep]
        near = ((np.minimum(P[:, 0], Q[:, 0]) <= reach) & (np.maximum(P[:, 0], Q[:, 0]) >= -reach)
                & (np.minimum(P[:, 1], Q[:, 1]) <= reach) & (np.maximum(P[:, 1], Q[:, 1]) >= -reach))
        P, Q, own, n, off = P[near], Q[near], own[near], n[near], off[near]
    if not out:
        return np.zeros((0, 4))
    cuts = np.concatenate(out)
    cuts[:, 3] += np.einsum("ij,ij->i", cuts[:, 1:3], d[cuts[:, 0].astype(int)])
    return cuts


class Layout:
    """Shapes and boxes of one marker's pieces; positions are an (n, 2) array."""

    def __init__(self, kind: list[int], W: float, bank: NfpBank):
        self.kind = np.asarray(kind)
        self.W = float(W)
        self.bank = bank
        bb = np.array([[s[:, 0].min(), s[:, 1].min(), s[:, 0].max(), s[:, 1].max()] for s in bank.shapes])
        self.bb = bb[self.kind]

    def preload(self, T: np.ndarray, delta: float, workers: int) -> None:
        """Build the missing NFPs of the first LP in threads (shapely releases the interpreter lock)."""
        I, J = self.pairs(T, 2 * delta + 1.0)
        need = {(min(a, b), max(a, b)) for a, b in zip(self.kind[I].tolist(), self.kind[J].tolist())}
        need = [k for k in sorted(need) if k not in self.bank.idx]
        with ThreadPoolExecutor(max(1, workers)) as ex:
            segs = list(ex.map(lambda k: nfp_segments(self.bank.shapes[k[0]], self.bank.shapes[k[1]]), need))
        for k, seg in zip(need, segs):
            self.bank.add(k[0], k[1], seg)

    def pairs(self, T: np.ndarray, pad: float) -> tuple[np.ndarray, np.ndarray]:
        lo, hi = T + self.bb[:, :2], T + self.bb[:, 2:]
        ok = ((lo[:, None, 0] <= hi[None, :, 0] + pad) & (lo[None, :, 0] <= hi[:, None, 0] + pad)
              & (lo[:, None, 1] <= hi[None, :, 1] + pad) & (lo[None, :, 1] <= hi[:, None, 1] + pad))
        return np.nonzero(np.triu(ok, 1))

    def length(self, T: np.ndarray) -> float:
        return float((T[:, 0] + self.bb[:, 2]).max() - (T[:, 0] + self.bb[:, 0]).min())


def lp_step(lay: Layout, T: np.ndarray, delta: float, *, gap: float = GAP_MM, rng=None, pull: float = 1e-4,
            time_limit: float = 5.0, tight: set[int] | None = None) -> np.ndarray | None:
    """One LP in a trust box of +-delta mm around T; the new positions, or None when it has no solution. `tight` receives
    the pieces that hold the length: those with a constraint whose dual value is far above the small pull to the left."""
    n = len(T)
    ymin = -lay.bb[:, 1]
    ymax = np.maximum(lay.W - lay.bb[:, 3], ymin)
    # HiGHS leaves border excesses of about 1e-5 mm alone, the strict checker does not: clamp before and after
    T = np.column_stack([T[:, 0], np.clip(T[:, 1], ymin, ymax)])
    I, J = lay.pairs(T, 2 * delta + 1.0)
    d = T[J] - T[I]
    cuts = np.zeros((0, 4))
    if len(I):
        ids = np.array([lay.bank.get(a, b) for a, b in zip(lay.kind[I].tolist(), lay.kind[J].tolist())], dtype=int)
        seg, own = gather(lay.bank, ids)
        cuts = convex_cuts(seg, own, d, 2 * delta, rng)
    m = len(cuts)
    k = cuts[:, 0].astype(int)
    nx, ny = cuts[:, 1], cuts[:, 2]
    # variables: dx (n), dy (n), L.   pairs: n . (dj - di) >= b + gap - n . d;   end: dx_i - L <= -(right end of i)
    r, q, i = np.arange(m), m + np.arange(n), np.arange(n)
    rows = np.concatenate([r, r, r, r, q, q])
    cols = np.concatenate([J[k], n + J[k], I[k], n + I[k], i, np.full(n, 2 * n)])
    vals = np.concatenate([-nx, -ny, nx, ny, np.ones(n), -np.ones(n)])
    x1 = T[:, 0] + lay.bb[:, 2]
    ub = np.concatenate([nx * d[k, 0] + ny * d[k, 1] - cuts[:, 3] - gap, -x1])
    lo = np.concatenate([np.clip(-T[:, 0] - lay.bb[:, 0], -delta, delta), np.maximum(ymin - T[:, 1], -delta), [0.0]])
    hi = np.concatenate([np.full(n, delta), np.minimum(ymax - T[:, 1], delta), [x1.max() + delta]])
    c = np.concatenate([np.full(n, pull / n), np.zeros(n), [1.0]])
    A = csr_matrix((vals, (rows, cols)), shape=(m + n, 2 * n + 1))
    res = linprog(c, A_ub=A, b_ub=ub, bounds=np.column_stack([lo, hi]), method="highs-ds",
                  options={"time_limit": time_limit})
    if res.x is None or not res.success:
        return None
    if tight is not None:
        hot = np.nonzero(-res.ineqlin.marginals > 0.02)[0]
        pair = k[hot[hot < m]]
        tight.update(I[pair].tolist() + J[pair].tolist() + (hot[hot >= m] - m).tolist())
    T = T + np.column_stack([res.x[:n], res.x[n:2 * n]])
    T[:, 1] = np.clip(T[:, 1], ymin, ymax)
    return T


def compact(lay: Layout, T: np.ndarray, deadline: float, *, delta: float = 20.0, gap: float = GAP_MM, rng=None,
            max_iter: int = 200, tol: float = 0.01, patience: int = 3, repair: bool = False) -> tuple[np.ndarray, int]:
    """LP until `patience` steps in a row gain less than `tol` mm."""
    L = lay.length(T)
    calm = it = 0
    while it < max_iter and calm < patience and (it == 0 or time.perf_counter() < deadline):
        it += 1
        T2 = lp_step(lay, T, delta, gap=gap, rng=rng, time_limit=max(0.5, deadline - time.perf_counter()))
        if T2 is None:
            delta *= 0.4
            calm += 1
            continue
        L2 = lay.length(T2)
        calm = calm + 1 if L2 > L - tol else 0
        if L2 <= L + 1e-7 or (repair and it == 1):
            T, L = T2, L2
    return T, it
