"""Move small pieces that hold the length of a marker into holes that are empty elsewhere in it.

The LP and the engine only slide pieces around: a small piece in a cluster at the end never jumps over a trouser leg to
an empty wedge in the middle, because the jump alone does not shorten anything. Here the small pieces that hold the length
(non-zero dual values of the compaction LP) and those standing at the two ends are lifted out and put into the tightest hole found on a coarse raster,
then the LP runs again. The large pieces keep their arrangement and nothing is ever longer than before.
"""
from __future__ import annotations

import time
from typing import Callable

import numpy as np
from scipy.ndimage import binary_dilation, label
from scipy.signal import fftconvolve
import shapely

from . import nfp_lp

CELL_MM = 3.0
SMALL = 0.3            # part of the largest piece's area below which a piece counts as small
AWAY_MM = 60.0         # a hole closer than this to the old place is reached by the LP and the engine anyway
CLEAR_MM2 = 1e-7       # overlap allowed when a hole is tested exactly
END = 0.12             # part of the length that counts as an end
MOVES = 2              # times one piece may jump


def _fill(v: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    """Cells (row = y, column = x) whose centre lies in the polygon `v`, given in cells."""
    grid = np.zeros((shape[0], shape[1] + 1), dtype=np.int32)
    for (x0, y0), (x1, y1) in zip(v, np.roll(v, -1, axis=0)):
        if y0 == y1:
            continue
        lo, hi = sorted((y0, y1))
        rows = np.arange(max(0, int(np.ceil(lo - 0.5))), min(shape[0], int(np.ceil(hi - 0.5))))
        if len(rows):
            x = x0 + (rows + 0.5 - y0) * (x1 - x0) / (y1 - y0)
            np.add.at(grid, (rows, np.clip(np.ceil(x - 0.5).astype(int), 0, shape[1])), 1)
    return np.cumsum(grid, axis=1)[:, :-1] % 2 == 1


class _Raster:
    def __init__(self, W: float, L: float):
        self.shape = (int(W / CELL_MM), int(L / CELL_MM))
        self.count = np.zeros(self.shape, dtype=np.int16)

    def add(self, v: np.ndarray, sign: int) -> None:
        r0, c0 = np.maximum(np.floor(v.min(0) / CELL_MM).astype(int)[::-1] - 1, 0)
        r1, c1 = np.minimum(np.ceil(v.max(0) / CELL_MM).astype(int)[::-1] + 1, self.shape)
        if r1 > r0 and c1 > c0:
            body = _fill(v / CELL_MM - (c0, r0), (r1 - r0, c1 - c0))
            self.count[r0:r1, c0:c1] += sign * binary_dilation(body, np.ones((3, 3)))

    def holes(self, v: np.ndarray) -> list[tuple[int, np.ndarray]]:
        """(size, corner in mm) of every connected set of places for the piece `v` (its box at the origin), tightest first."""
        rows, cols = (np.ceil(v.max(0) / CELL_MM).astype(int)[::-1]).tolist()
        if rows > self.shape[0] or cols > self.shape[1]:
            return []
        hit = fftconvolve((self.count > 0).astype(np.float32), _fill(v / CELL_MM, (rows, cols))[::-1, ::-1].astype(np.float32), mode="valid")
        parts, n = label(hit < 0.5)
        if not n:
            return []
        r, c = np.nonzero(parts)
        own = parts[r, c]
        size = np.bincount(own, minlength=n + 1)
        out = []
        for k in np.argsort(size[1:], kind="stable") + 1:
            mine = own == k
            rr, cc = r[mine], c[mine]
            i = np.argmin((rr - rr.mean()) ** 2 + (cc - cc.mean()) ** 2)     # the middle: the LP decides the rest
            out.append((int(size[k]), np.array([cc[i], rr[i]]) * CELL_MM))
        return out


def refill(layout: Callable[[list[int]], nfp_lp.Layout], ang: list[int], T: np.ndarray, turn: list[bool],
           deadline: float) -> tuple[list[int], np.ndarray, int]:
    """New angles and positions, and the number of jumps. `layout(ang)` as in finisher._State, `turn[i]`: piece i may
    also be placed turned by 180 degrees."""
    ang, T, jumps, times = list(ang), T.copy(), 0, [0] * len(ang)
    while time.perf_counter() < deadline:
        lay = layout(ang)
        tight: set[int] = set()
        T2 = nfp_lp.lp_step(lay, T, 20.0, tight=tight)
        if T2 is None:
            break
        if lay.length(T2) <= lay.length(T):
            T = T2
        other = [(a + 180) % 360 if t else a for a, t in zip(ang, turn)]
        shapes = {(i, a): lay.bank.shapes[k] for la, al in ((lay, ang), (layout(other), other))
                  for i, (a, k) in enumerate(zip(al, la.kind))}
        T[:, 0] -= (T[:, 0] + lay.bb[:, 0]).min()
        body = [lay.bank.shapes[k] + t for k, t in zip(lay.kind, T)]
        area = shapely.area(shapely.polygons([shapely.linearrings(b) for b in body]))
        length = lay.length(T)
        tight.update(i for i, b in enumerate(body) if b[:, 0].min() > (1 - END) * length or b[:, 0].max() < END * length)
        order = [i for i in sorted(tight, key=lambda i: -area[i]) if area[i] < SMALL * area.max() and times[i] < MOVES]
        raster = _Raster(lay.W, length)
        for b in body:
            raster.add(b, 1)
        moved = 0
        for i in order:
            if time.perf_counter() > deadline:
                break
            raster.add(body[i], -1)
            others = shapely.polygons([shapely.linearrings(b) for j, b in enumerate(body) if j != i])
            best = None
            for a in dict.fromkeys((ang[i], other[i])):
                v = shapes[i, a]
                low = v.min(0)
                for size, corner in raster.holes(v - low):
                    if best is not None and size >= best[0]:
                        break
                    if min(corner[0] + np.ptp(v[:, 0]), length - corner[0]) < END * length:
                        continue                                             # from one end to the other gains nothing
                    if np.abs(corner - body[i].min(0)).max() < AWAY_MM:
                        continue
                    if shapely.area(shapely.intersection(others, shapely.Polygon(v - low + corner))).sum() < CLEAR_MM2:
                        best = (size, a, corner - low)
                        break
            if best is not None:
                ang[i], T[i] = best[1], best[2]
                body[i] = shapes[i, ang[i]] + T[i]
                times[i] += 1
                moved += 1
            raster.add(body[i], 1)
        jumps += moved
        if not moved:
            break
        lay = layout(ang)
        T, _ = nfp_lp.compact(lay, T, deadline, delta=20.0)
    return ang, T, jumps
