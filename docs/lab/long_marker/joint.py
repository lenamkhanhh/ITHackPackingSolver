"""Long marker from one good short marker (a tile): k copies in a row, with the joint between two copies nested again.

    tile, tile -> slide together -> free the pieces near the joint, everything else becomes two rigid walls
               -> the engine shortens "wall, loose pieces, wall" -> k copies with that joint -> exact LP on all pieces

The joint is a small problem (20-60 pieces) whatever k is, and one joint serves all k - 1 places, so the effort does not
grow with the marker. The two outer ends stay as in the tile. A wall is a full-height engine item: the fixed pieces plus
everything behind them. Set ids are complete sets again: copy c of set s gets s + c * (sets in the tile).
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
import time
from types import SimpleNamespace

import numpy as np
import shapely
from shapely.affinity import translate
from shapely.geometry import Polygon, box

from finals_core.schema import Instance, Marker, Placement, make_placement, marker_length, normalize_left
from finals_core.nesting.fallback import check_one_marker
from finals_core.nesting.finisher import _State, _angle_rule, _engine_restart

DEPTHS_MM = (350.0, 550.0, 800.0)      # how far from the joint pieces are set free
ROUND_S = 8                            # one engine run on a joint
START_GAP_MM = 0.02


@dataclass
class Joint:
    """Pieces near the joint of tile | next tile. Indices < n belong to the left copy, others to the right one (- n)."""

    offset: float                      # shift between the copies
    moved: dict[int, tuple[int, float, float]]      # index -> angle, tx, ty in the frame of the left copy


def shadow(polys: list[np.ndarray], W: float, side: int) -> Polygon:
    """The pieces and everything behind them, up to a straight full-height back. side = +1: behind is to the left."""
    xs = np.concatenate([p[:, 0] for p in polys])
    back = xs.min() - 5.0 if side > 0 else xs.max() + 5.0
    parts = [box(min(back, back + side), 0.0, max(back, back + side), W)]
    for p in polys:
        q = np.roll(p, -1, axis=0)
        for (x1, y1), (x2, y2) in zip(p, q):
            if abs(y1 - y2) > 1e-9:
                parts.append(Polygon([(back, y1), (x1, y1), (x2, y2), (back, y2)]))
    return shapely.union_all([g if g.is_valid else g.buffer(0) for g in parts])


def _largest(g) -> Polygon:
    g = max(shapely.get_parts(g), key=lambda q: q.area)
    return Polygon(g.exterior)


def _trim(wall: Polygon, W: float, side: int) -> Polygon:
    """Cut off the solid part behind the deepest point of the profile: the engine only needs the front."""
    x0, _, x1, _ = wall.bounds
    solid = 0.0
    for d in np.arange(20.0, x1 - x0, 20.0):
        strip = box(x0, 0, x0 + d, W) if side > 0 else box(x1 - d, 0, x1, W)
        if strip.area - strip.intersection(wall).area > 0.5:
            break
        solid = d
    cut = max(0.0, solid - 15.0)
    return _largest(wall.intersection(box(x0 + cut, 0, x1, W) if side > 0 else box(x0, 0, x1 - cut, W)))


def _slide(a: Polygon, b: Polygon, start: float) -> float:
    """Smallest shift of b (to the right) for which the shadows a and b do not overlap."""
    lo, hi = 0.0, start
    for _ in range(40):
        mid = (lo + hi) / 2
        if a.intersection(translate(b, mid)).area > 1e-4:
            lo = mid
        else:
            hi = mid
    return hi


def slide_joint(instance: Instance, tile: list[Placement]) -> Joint:
    pts = [np.asarray(p.vertices, float) for p in tile]
    a, b = shadow(pts, instance.W, 1), shadow(pts, instance.W, -1)
    return Joint(_slide(a, b, marker_length(tile) + 20.0) + START_GAP_MM, {})


def renest_joint(instance: Instance, tile: list[Placement], joint: Joint, mode: str, *, depth: float, seconds: int,
                 workers: int = 2, seed: int = 0, explore: float = 0.7, custom: dict[str, int] | None = None) -> Joint:
    """One engine run on the joint. The result is a proposal: it counts only once the assembled marker is checked."""
    W, n, L = float(instance.W), len(tile), marker_length(tile)
    piece = [instance.piece(p.size, p.piece_id) for p in tile]
    pose = {}
    for i in range(2 * n):
        p = tile[i % n]
        pose[i] = joint.moved.get(i, (int(p.angle), p.tx + (joint.offset if i >= n else 0.0), p.ty))
    pts = {i: np.asarray(piece[i % n].placed(*pose[i]), float) for i in pose}
    shape = {i: Polygon(v) if Polygon(v).is_valid else Polygon(v).buffer(0) for i, v in pts.items()}
    mid = (L + joint.offset) / 2
    left = {i for i in pose if (i < n or i in joint.moved) and pts[i][:, 0].max() < mid - depth}
    right = {i for i in pose if (i >= n or i in joint.moved) and pts[i][:, 0].min() > mid + depth}
    left |= {i for i in range(n) if pts[i][:, 0].max() < mid - depth}
    loose = set(pose) - left - right
    walls = []
    for fixed, side in ((left, 1), (right, -1)):
        while True:                                # a loose piece tucked behind the profile belongs to the wall
            wall = shadow([pts[i] for i in sorted(fixed)], W, side)
            behind = {i for i in loose if shape[i].intersection(wall).area > 0.5}
            if not behind:
                break
            fixed |= behind
            loose -= behind
        wall = wall.buffer(0.1, join_style="mitre").buffer(-0.1, join_style="mitre")       # hairline gaps
        wall = wall.intersection(box(-1e6, 0, 1e6, W))
        if loose:
            wall = wall.difference(shapely.union_all([shape[i] for i in loose]).buffer(0.01))
        wall = _largest(wall).buffer(-0.05, join_style="mitre").buffer(0.05, join_style="mitre")      # hairline spikes
        wall = _largest(wall.intersection(box(-1e6, 0, 1e6, W))).simplify(0.004)
        walls.append(_trim(wall, W, side))
    order = sorted(loose)
    if not order:
        return joint
    st = SimpleNamespace(W=W, pls=[], pieces=[], free=[], shapes=[], kinds={})
    ang, T = [], []

    def add(size: str, pid: str, a: int, local: np.ndarray, t: tuple[float, float], free: bool) -> None:
        st.kinds[(size, pid, a)] = len(st.shapes)
        st.shapes.append(local)
        st.pls.append(SimpleNamespace(size=size))
        st.pieces.append(SimpleNamespace(size=size, id=pid))
        st.free.append(free)
        ang.append(a)
        T.append(t)

    add("wall", "left", 0, np.asarray(walls[0].exterior.coords)[:-1], (0.0, 0.0), False)
    for i in order:
        a, tx, ty = pose[i]
        pc = piece[i % n]
        add(str(i), pc.id, a, np.asarray(pc.placed(a, 0.0, 0.0), float), (tx, ty),
            mode == "free_180" and _angle_rule(custom, pc.size, pc.id) is None)
    add("wall", "right", 0, np.asarray(walls[1].exterior.coords)[:-1], (0.0, 0.0), False)
    a2, T2 = _engine_restart(st, ang, np.array(T, float), seconds, workers, seed, max(1, round(explore * seconds)), {})
    T2 = T2 - np.array([T2[0][0], 0.0])
    gain = -float(T2[-1][0])                       # how far the right wall came closer
    moved = {i: (a2[k + 1], float(T2[k + 1][0]), float(T2[k + 1][1])) for k, i in enumerate(order)}
    for i, m in joint.moved.items():               # pieces moved earlier that were part of a wall this time
        if i not in moved:
            moved[i] = (m[0], m[1] - (gain if i in right else 0.0), m[2])
    return Joint(joint.offset - gain, moved)


def assemble(instance: Instance, tile: list[Placement], joint: Joint, k: int) -> list[Placement]:
    """k copies with the same joint between neighbours; the outer ends are those of the tile."""
    n, sets = len(tile), max(p.set_id for p in tile)
    out = []
    for c in range(k):
        for i, p in enumerate(tile):
            pose = (int(p.angle), p.tx + c * joint.offset, p.ty)
            if i in joint.moved and c < k - 1:                        # right end: joint after this copy
                a, x, y = joint.moved[i]
                pose = (a, x + c * joint.offset, y)
            elif i + n in joint.moved and c > 0:                      # left end: joint before this copy
                a, x, y = joint.moved[i + n]
                pose = (a, x + (c - 1) * joint.offset, y)
            out.append(make_placement(instance.piece(p.size, p.piece_id), *pose, set_id=p.set_id + c * sets))
    return out


def squeeze(instance: Instance, ratio: dict[str, int], placements: list[Placement], mode: str, seconds: float,
            workers: int = 2, custom: dict[str, int] | None = None) -> Marker | None:
    """Exact LP on all pieces, which also repairs overlaps of a few micrometres; None unless strictly valid."""
    m = Marker(1, dict(ratio), [1], placements)
    st = _State(instance, m, mode, custom, workers)
    T = np.array([[p.tx, p.ty] for p in placements], float)
    T = st.lp([int(p.angle) for p in placements], T, time.perf_counter() + seconds, True, 10.0)
    pls = [replace(p, marker_id=1) for p in normalize_left(st.placements([int(p.angle) for p in placements], T))]
    ok = check_one_marker(instance, ratio, pls, mode, custom, marker_id=1, spreads=[1]).ok
    return Marker(1, dict(ratio), [1], pls) if ok else None


def long_marker(instance: Instance, ratio: dict[str, int], tiles: list[list[Placement]], k: int, mode: str, *,
                time_s: float, workers: int = 4, seed: int = 0, custom_piece_angles: dict[str, int] | None = None,
                trace: list | None = None) -> Marker | None:
    """The shortest strictly valid marker of k copies of one of `tiles` (layouts of `ratio`, best first), or None.

    The first runs share the time over the tiles, later ones go to the tile with the shortest marker of k copies: half
    of them continue its best joint, half start again from the plain slide with another depth and seed."""
    end = time.perf_counter() + time_s
    slots = max(1, workers // 2)
    long_ratio = {s: c * k for s, c in ratio.items()}
    squeezed = [squeeze(instance, ratio, t, mode, 5.0, workers, custom_piece_angles) for t in tiles]
    tiles = [m.placements if m else t for m, t in zip(squeezed, tiles)]
    lengths = [marker_length(t) for t in tiles]
    plain = [slide_joint(instance, t) for t in tiles]
    best = list(plain)
    opening = [0, 1, 0, 2, 1, 0]
    final_s = 1.0 + 0.01 * k * len(tiles[0])
    runs: list[int] = []

    def total(i: int) -> float:
        return lengths[i] + (k - 1) * best[i].offset

    def slot(_: int) -> None:
        while (left := end - final_s - time.perf_counter()) > 3.0:
            r = len(runs)
            runs.append(r)
            i = min(range(len(tiles)), key=total)
            if r < len(opening) and opening[r] < len(tiles):
                i = opening[r]
            again = r >= len(opening) and r % 2 == 0
            try:
                new = renest_joint(instance, tiles[i], best[i] if again else plain[i], mode, custom=custom_piece_angles,
                                   depth=DEPTHS_MM[(r + r // len(DEPTHS_MM)) % len(DEPTHS_MM)], seed=seed * 1000 + r,
                                   seconds=max(2, min(ROUND_S, int(left - 1.0))), workers=max(1, workers // slots))
            except Exception as exc:  # noqa: BLE001 - one failed joint never stops the others
                if trace is not None:
                    trace.append(repr(exc)[:200])
                continue
            if new.offset < best[i].offset - 1e-3:
                best[i] = new

    with ThreadPoolExecutor(slots) as pool:
        list(pool.map(slot, range(slots)))
    out = None
    for i in sorted(range(len(tiles)), key=total)[:2]:
        for joint in (best[i], plain[i]):
            m = squeeze(instance, long_ratio, assemble(instance, tiles[i], joint, k), mode, 20.0, workers, custom_piece_angles)
            if m is not None:
                out = m if out is None or m.length < out.length else out
                break
    if trace is not None:
        trace.append({"runs": len(runs), "tiles": [round(x, 1) for x in lengths], "saved": [round(x - j.offset, 1) for x, j in zip(lengths, best)],
                      "slide": [round(x - j.offset, 1) for x, j in zip(lengths, plain)]})
    return out
