"""Finisher for good marker layouts: exact LP compaction, then the spyrrow engine restarted from that very layout.

    LP (nfp_lp.compact) -> [ spyrrow, warm start, exact outlines, tiny clearance -> LP ] repeated until the time is up

The stock spyrrow takes back only a `StripPackingSolution` it made itself and Python cannot build one. The restart goes
around that with public calls only: a throwaway instance with one tiny rectangle per piece is solved (milliseconds), and
the real outlines are then written relative to the translations of that throwaway solution. The engine reads "this
solution, for these items" as exactly the layout we want to continue.

Every piece is its own engine item, so set ids are kept. In one_way and bundle_one_way no piece can turn; in free_180
each piece may, except those with a custom angle. The result is returned only if shorter and valid for the strict
checker; otherwise the input marker comes back unchanged.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import math
import time
from typing import Any

import numpy as np

from ..schema import Instance, Marker, Placement, make_placement, marker_length, normalize_left
from . import nfp_lp
from .fallback import check_one_marker
from .refill import refill
from .spyrrow_engine import _angle_rule, _load_spyrrow

ENGINE_SEP_MM = 0.0005     # engine clearance; the LP leaves nfp_lp.GAP_MM (0.002) and restores it afterwards
MIN_ENGINE_S = 2           # below this a restart is not worth it (spyrrow counts whole seconds, one per phase)
REFILL = False              # first let small pieces jump into empty holes (docs/lab/refill.md)
REFILL_SHARE = 0.2          # at most this part of the time goes to the jumps
OVERHEAD_S = 1.0            # engine overrun + last LP + strict check, plus 3 ms per piece


class _State:
    """Pieces, angles and positions of one marker, plus the shared NFP bank."""

    def __init__(self, instance: Instance, marker: Marker, mode: str, custom: dict[str, int] | None, workers: int):
        self.W = float(instance.W)
        self.pls = marker.placements
        self.pieces = [instance.piece(p.size, p.piece_id) for p in self.pls]
        self.free = [mode == "free_180" and _angle_rule(custom, p.size, p.piece_id) is None for p in self.pls]
        self.shapes: list[np.ndarray] = []
        self.kinds: dict[tuple[str, str, int], int] = {}
        self.bank = nfp_lp.NfpBank(self.shapes)
        self.pool = max(1, workers)

    def layout(self, ang: list[int]) -> nfp_lp.Layout:
        kind = []
        for p, a in zip(self.pieces, ang):
            k = (p.size, p.id, a)
            if k not in self.kinds:
                self.kinds[k] = len(self.shapes)
                self.shapes.append(np.asarray(p.placed(a, 0.0, 0.0), dtype=float))
            kind.append(self.kinds[k])
        return nfp_lp.Layout(kind, self.W, self.bank)

    def lp(self, ang: list[int], T: np.ndarray, deadline: float, repair: bool, delta: float) -> np.ndarray:
        lay = self.layout(ang)
        lay.preload(T, delta, self.pool)
        return nfp_lp.compact(lay, T, deadline, delta=delta, repair=repair)[0]

    def placements(self, ang: list[int], T: np.ndarray) -> list[Placement]:
        return normalize_left([make_placement(pc, a, tx, ty, marker_id=p.marker_id, set_id=p.set_id, locked=p.locked)
                               for pc, p, a, (tx, ty) in zip(self.pieces, self.pls, ang, T.tolist())])


def _engine_restart(st: _State, ang: list[int], T: np.ndarray, seconds: int, workers: int, seed: int,
                    explore_s: int, kwargs: dict[str, Any]) -> tuple[list[int], np.ndarray]:
    """Continue the layout (ang, T) with spyrrow for about `seconds`; returns the new angles and positions."""
    sp = _load_spyrrow()
    n = len(ang)
    sep = ENGINE_SEP_MM
    border = sep / 2 + 0.001                       # the engine keeps sep / 2 to the edges and works in float32
    H = st.W + 2 * border
    loc = [st.shapes[st.kinds[(p.size, p.id, a)]] for p, a in zip(st.pieces, ang)]
    x0 = min(float(v[:, 0].min() + t[0]) for v, t in zip(loc, T))
    L = max(float(v[:, 0].max() + t[0]) for v, t in zip(loc, T)) - x0
    off = T + np.array([0.02 - x0, border])

    def cfg(**kw):
        return sp.StripPackingConfig(min_items_separation=sep, total_computation_time=None, **kw)

    square = [(0, 0), (1, 0), (1, 1), (0, 1)]
    dummy = [sp.Item("0", [(0, 0), (L + 0.05, 0), (L + 0.05, 1), (0, 1)], 1, [0.0])]
    dummy += [sp.Item(str(i), square, 1, [0.0]) for i in range(1, n)]
    start = sp.StripPackingInstance("start", H, dummy).solve(
        cfg(exploration_time=1, compression_time=1, max_evaluations=1, num_workers=1, seed=0))
    base = np.zeros((n, 2))
    for q in start.placed_items:
        base[int(q.id)] = q.translation
    if start.width < L or start.width > L + 5.0:
        raise RuntimeError(f"throwaway solution is {start.width} wide, expected {L}")
    off = off - base                               # outline i is written as local + off[i]; engine puts it at base[i]
    items = [sp.Item(str(i), [(float(x), float(y)) for x, y in loc[i] + off[i]], 1,
                     [0.0, 180.0] if st.free[i] else [0.0]) for i in range(n)]
    kw = dict(poly_simpl_tolerance=None, num_workers=max(1, workers), seed=seed)
    kw.update(kwargs)
    explore_s = min(max(1, explore_s), seconds - 1)
    sol = sp.StripPackingInstance("finish", H, items).solve(
        cfg(exploration_time=explore_s, compression_time=seconds - explore_s, **kw), None, start)
    new_ang, new_T = list(ang), np.zeros((n, 2))
    for q in sol.placed_items:
        i = int(q.id)
        turn = int(round(float(q.rotation))) % 360
        if turn not in (0, 180):
            raise RuntimeError(f"engine rotation {q.rotation}")
        new_ang[i] = (ang[i] + turn) % 360
        new_T[i] = (off[i] if turn == 0 else -off[i]) + np.asarray(q.translation, dtype=float)
    new_T[:, 1] -= border
    return new_ang, new_T


def finish_marker(instance: Instance, marker: Marker, mode: str, *, time_s: float = 10.0, workers: int = 4,
                  seed: int = 0, custom_piece_angles: dict[str, int] | None = None, engine: bool = True,
                  explore_s: int = 1, chunk_s: int | None = None,
                  spyrrow_kwargs: dict[str, Any] | None = None) -> Marker:
    """Shorter valid marker with the same pieces and set ids, or the input marker itself.

    time_s is the wall budget (the engine counts whole seconds and may overrun by about half a second). chunk_s splits
    the engine time into several restarts. Diagnostics: result.meta["finish"], and `finish_marker.last` for the latest
    call (not thread-safe). A marker with locked pieces is not touched."""
    t0 = time.perf_counter()
    end = t0 + time_s
    pls = marker.placements
    rec: dict[str, Any] = {"input_length": marker.length, "steps": []}
    finish_marker.last = rec
    if len(pls) < 2 or time_s <= 0.3 or any(p.locked for p in pls):
        rec["why"] = "nothing to do"
        return marker

    def valid(cand: list[Placement]) -> bool:
        return check_one_marker(instance, marker.ratio, cand, mode, custom_piece_angles, marker_id=marker.marker_id,
                                spreads=marker.spreads).ok

    if not valid(pls):
        rec["why"] = "input marker is not valid"
        return marker
    best, best_L = pls, marker_length(pls)

    def keep(cand: list[Placement], label: str) -> bool:
        nonlocal best, best_L
        L = marker_length(cand)
        good = L < best_L - 1e-6 and valid(cand)
        rec["steps"].append({"step": label, "length": L, "accepted": good, "t": round(time.perf_counter() - t0, 2)})
        if good:
            best, best_L = cand, L
        return good

    try:
        st = _State(instance, marker, mode, custom_piece_angles, workers)
        ang = [int(p.angle) for p in pls]
        T = np.array([[p.tx, p.ty] for p in pls], dtype=float)
        T = st.lp(ang, T, min(end - 0.2, t0 + 0.4 * time_s), True, 20.0)
        keep(st.placements(ang, T), "lp")
        if REFILL:
            a2, T2, jumps = refill(st.layout, ang, T, st.free, min(end - 0.2, time.perf_counter() + REFILL_SHARE * time_s))
            rec["jumps"] = jumps
            if jumps and valid(st.placements(a2, T2)) and st.layout(a2).length(T2) <= st.layout(ang).length(T) + 1e-6:
                ang, T = a2, T2
                keep(st.placements(ang, T), "refill")
        k = 0
        while engine:
            left = math.floor(end - time.perf_counter() - OVERHEAD_S - 0.003 * len(pls))
            if left < MIN_ENGINE_S:
                break
            secs = left if chunk_s is None or left < chunk_s + MIN_ENGINE_S else chunk_s
            a2, T2 = _engine_restart(st, ang, T, secs, workers, seed + k, explore_s, spyrrow_kwargs or {})
            k += 1
            T2 = st.lp(a2, T2, end - 0.1, True, 10.0)
            if keep(st.placements(a2, T2), f"engine {secs}s + lp"):
                ang, T = a2, T2
    except Exception as exc:  # noqa: BLE001  (a finisher must never break a valid marker)
        rec["error"] = f"{type(exc).__name__}: {exc}"[:300]
    rec.update(length=best_L, gain_mm=rec["input_length"] - best_L, wall_s=time.perf_counter() - t0)
    if best is pls:
        return marker
    return Marker(marker.marker_id, dict(marker.ratio), list(marker.spreads), best, dict(marker.meta, finish=rec))


finish_marker.last = {}
