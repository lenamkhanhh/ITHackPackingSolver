"""A layout of one size ratio becomes the start of another one: change the size of whole sets, separate, re-nest.

The sizes of a garment are the same pieces graded up or down, so a dense layout stays nearly right when one set changes
size. Going down leaves small gaps; going up makes small overlaps, which a linear program removes (all pieces move at
once, the marker may grow). The engine then continues from that layout instead of starting from nothing. Changing a size
and changing it back is also a way out of a layout the engine can no longer shorten.

Angles are kept, so a layout stays legal in its orientation mode; in free_180 the engine may still turn pieces.
"""
from __future__ import annotations

import time

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix

from ..schema import Instance, Marker, Placement, make_placement, marker_length
from . import nfp_lp
from .fallback import check_one_marker
from .finisher import _engine_restart, _State

OVERLAP_COST = 100.0        # mm of marker length one mm of remaining overlap is worth
DEEP_MM = 1e-4              # penetration below this is rounding, nfp_lp handles it


def change_sizes(instance: Instance, placements: list[Placement], new_size: dict[int, str]) -> list[Placement]:
    """The same layout with the sets of `new_size` (set_id -> size) in another size, each piece on its old centre.
    The result may overlap."""
    out = []
    for p in placements:
        size = new_size.get(p.set_id, p.size)
        if size == p.size:
            out.append(p)
            continue
        old = np.asarray(p.vertices, float)
        piece = instance.piece(size, p.piece_id)
        new = np.asarray(piece.placed(p.angle, 0.0, 0.0), float)
        t = (old.min(0) + old.max(0) - new.min(0) - new.max(0)) / 2
        out.append(make_placement(piece, p.angle, t[0], t[1], marker_id=p.marker_id, set_id=p.set_id))
    return out


def _penetration(seg: np.ndarray, own: np.ndarray, d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """For every pair: is d inside the forbidden region, and the shortest vector that brings it out."""
    P, Q = seg[:, :2] - d[own], seg[:, 2:] - d[own]
    up = (P[:, 1] <= 0) != (Q[:, 1] <= 0)
    dy = np.where(up, Q[:, 1] - P[:, 1], 1.0)
    hit = up & (P[:, 0] - P[:, 1] * (Q[:, 0] - P[:, 0]) / dy > 0)
    inside = np.bincount(own[hit], minlength=len(d)) % 2 == 1
    e = Q - P
    s = np.clip(-np.einsum("ij,ij->i", P, e) / np.maximum(np.einsum("ij,ij->i", e, e), 1e-18), 0.0, 1.0)
    c = P + s[:, None] * e
    order = np.lexsort((np.hypot(c[:, 0], c[:, 1]), own))
    first = order[np.r_[True, own[order][1:] != own[order][:-1]]]
    way = np.zeros((len(d), 2))
    way[own[first]] = c[first]
    return inside & (np.hypot(way[:, 0], way[:, 1]) > DEEP_MM), way


def separate(lay: nfp_lp.Layout, T: np.ndarray, deadline: float, *, delta: float = 60.0,
             max_iter: int = 25) -> np.ndarray | None:
    """Positions without overlap near T, or None. Pairs that overlap are pushed apart along the shortest way out (soft
    constraints), all other pairs keep the exact constraints of nfp_lp."""
    n = len(T)
    ymin = -lay.bb[:, 1]
    ymax = np.maximum(lay.W - lay.bb[:, 3], ymin)
    for _ in range(max_iter):
        T = np.column_stack([T[:, 0], np.clip(T[:, 1], ymin, ymax)])
        I, J = lay.pairs(T, 2 * delta + 1.0)
        d = T[J] - T[I]
        ids = np.array([lay.bank.get(a, b) for a, b in zip(lay.kind[I].tolist(), lay.kind[J].tolist())], dtype=int)
        seg, own = nfp_lp.gather(lay.bank, ids)
        deep, way = _penetration(seg, own, d)
        if not deep.any():
            return T
        if time.perf_counter() > deadline:
            return None
        clear = ~deep[own]
        cuts = nfp_lp.convex_cuts(seg[clear], own[clear], d, 2 * delta)
        hard = len(cuts)
        w = np.nonzero(deep)[0]
        dist = np.hypot(way[w, 0], way[w, 1])
        normal = way[w] / dist[:, None]
        push = np.column_stack([w, normal, dist + np.einsum("ij,ij->i", normal, d[w])])
        cuts = np.concatenate([cuts, push])
        m, k = len(cuts), cuts[:, 0].astype(int)
        nx, ny = cuts[:, 1], cuts[:, 2]
        # variables: dx (n), dy (n), L, one slack per overlapping pair
        r, i, q = np.arange(m), np.arange(n), m + np.arange(n)
        rows = np.concatenate([r, r, r, r, q, q, np.arange(hard, m)])
        cols = np.concatenate([J[k], n + J[k], I[k], n + I[k], i, np.full(n, 2 * n), 2 * n + 1 + np.arange(len(w))])
        vals = np.concatenate([-nx, -ny, nx, ny, np.ones(n), -np.ones(n), -np.ones(len(w))])
        x1 = T[:, 0] + lay.bb[:, 2]
        ub = np.concatenate([nx * d[k, 0] + ny * d[k, 1] - cuts[:, 3] - nfp_lp.GAP_MM, -x1])
        lo = np.concatenate([np.full(n, -delta), np.maximum(ymin - T[:, 1], -delta), [0.0], np.zeros(len(w))])
        hi = np.concatenate([np.full(n, delta), np.minimum(ymax - T[:, 1], delta), [x1.max() + delta],
                             np.full(len(w), np.inf)])
        c = np.concatenate([np.full(n, 1e-4 / n), np.zeros(n), [1.0], np.full(len(w), OVERLAP_COST)])
        A = csr_matrix((vals, (rows, cols)), shape=(m + n, 2 * n + 1 + len(w)))
        res = linprog(c, A_ub=A, b_ub=ub, bounds=np.column_stack([lo, hi]), method="highs-ds",
                      options={"time_limit": max(0.5, deadline - time.perf_counter())})
        if res.x is None or not res.success:
            return None
        T = T + np.column_stack([res.x[:n], res.x[n:2 * n]])
    return None


def inherit(instance: Instance, placements: list[Placement], new_size: dict[int, str], mode: str, *, time_s: int = 8,
            workers: int = 2, seed: int = 0, explore: float = 0.8) -> tuple[Marker, dict[str, float]] | None:
    """Marker of the new ratio grown from `placements`, strictly valid, or None. `new_size` = {} just continues.

    Second value: lengths after the separation and after the engine, and the seconds the separation took."""
    t0 = time.perf_counter()
    start = change_sizes(instance, placements, new_size)
    ratio: dict[str, int] = {}
    for size in {p.set_id: p.size for p in start}.values():
        ratio[size] = ratio.get(size, 0) + 1
    marker = Marker(0, ratio, [1], start)
    st = _State(instance, marker, mode, None, workers)
    ang = [int(p.angle) for p in start]
    T = np.array([[p.tx, p.ty] for p in start], float)
    lay = st.layout(ang)
    lay.preload(T, 60.0, workers)
    T = separate(lay, T, t0 + 0.5 * time_s)
    if T is None:
        return None
    T = st.lp(ang, T, t0 + 0.6 * time_s, True, 20.0)
    info = {"separated_mm": lay.length(T), "separate_s": time.perf_counter() - t0}
    left = max(2, round(time_s - info["separate_s"]))
    a2, T2 = _engine_restart(st, ang, T, left, workers, seed, max(1, round(explore * left)), {})
    T2 = st.lp(a2, T2, time.perf_counter() + 1.0, True, 10.0)
    for a, pos in ((a2, T2), (ang, T)):                     # the engine result, else the separated layout
        out = st.placements(a, pos)
        if check_one_marker(instance, ratio, out, mode, None, marker_id=0, spreads=[1]).ok:
            info["length_mm"] = marker_length(out)
            return Marker(0, ratio, [1], out), info
    return None
