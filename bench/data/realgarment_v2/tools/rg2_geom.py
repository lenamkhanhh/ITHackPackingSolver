"""Geometry helpers for building RealGarment v2 (pattern outlines -> BTC polygons).

Everything here is deterministic and works in millimetres. Coordinates written to the case files are
rounded to 3 decimals, normalised so the bounding box starts at (0, 0), counter-clockwise, with no
repeated or collinear vertices.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Polygon
from shapely.ops import unary_union

Point = tuple[float, float]

# ------------------------------------------------------------------------------------------------
# Curve flattening (FreeSewing paths: move / line / cubic curve / close)
# ------------------------------------------------------------------------------------------------


def _bezier(p0, p1, p2, p3, tol, out, depth=0):
    """Adaptive subdivision of a cubic Bezier until the control polygon is within `tol` of the chord."""
    x0, y0 = p0
    x3, y3 = p3
    dx, dy = x3 - x0, y3 - y0
    chord = math.hypot(dx, dy)
    if chord < 1e-12:
        d1 = math.hypot(p1[0] - x0, p1[1] - y0)
        d2 = math.hypot(p2[0] - x0, p2[1] - y0)
    else:
        d1 = abs((p1[0] - x0) * dy - (p1[1] - y0) * dx) / chord
        d2 = abs((p2[0] - x0) * dy - (p2[1] - y0) * dx) / chord
    if depth >= 18 or max(d1, d2) <= tol:
        out.append(p3)
        return
    # de Casteljau split at t = 0.5
    p01 = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
    p12 = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
    p23 = ((p2[0] + p3[0]) / 2, (p2[1] + p3[1]) / 2)
    p012 = ((p01[0] + p12[0]) / 2, (p01[1] + p12[1]) / 2)
    p123 = ((p12[0] + p23[0]) / 2, (p12[1] + p23[1]) / 2)
    mid = ((p012[0] + p123[0]) / 2, (p012[1] + p123[1]) / 2)
    _bezier(p0, p01, p012, mid, tol, out, depth + 1)
    _bezier(mid, p123, p23, p3, tol, out, depth + 1)


def flatten_ops(ops: Sequence[dict], tol: float = 0.15) -> list[Point]:
    """Flatten one closed FreeSewing path into a vertex ring (first vertex not repeated at the end)."""
    pts: list[Point] = []
    cur = None
    for op in ops:
        t = op["type"]
        if t == "move":
            if pts:
                raise ValueError("path has more than one sub-path")
            cur = tuple(op["to"])
            pts.append(cur)
        elif t == "line":
            cur = tuple(op["to"])
            pts.append(cur)
        elif t == "curve":
            seg: list[Point] = []
            _bezier(cur, tuple(op["cp1"]), tuple(op["cp2"]), tuple(op["to"]), tol, seg)
            pts.extend(seg)
            cur = tuple(op["to"])
        elif t == "close":
            break
        else:
            raise ValueError(f"unknown op {t}")
    return dedupe(pts, closed=True)


def dedupe(pts: Iterable[Point], closed: bool = True, eps: float = 1e-9) -> list[Point]:
    out: list[Point] = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > eps:
            out.append((float(p[0]), float(p[1])))
    if closed and len(out) > 1 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= eps:
        out.pop()
    return out


# ------------------------------------------------------------------------------------------------
# Polygon construction
# ------------------------------------------------------------------------------------------------


def polygon(pts: Sequence[Point]) -> Polygon:
    poly = Polygon(pts)
    if not poly.is_valid:
        fixed = poly.buffer(0)
        if isinstance(fixed, MultiPolygon):
            fixed = max(fixed.geoms, key=lambda g: g.area)
        poly = fixed
    return poly


def reflect_across_line(pts: Sequence[Point], a: Point, b: Point) -> list[Point]:
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    n = math.hypot(dx, dy)
    ux, uy = dx / n, dy / n
    out = []
    for x, y in pts:
        px, py = x - ax, y - ay
        d = px * ux + py * uy
        fx, fy = ax + d * ux, ay + d * uy
        out.append((2 * fx - x, 2 * fy - y))
    return out


def unfold(pts: Sequence[Point], a: Point, b: Point, tol: float = 0.05) -> list[Point]:
    """Open a cut-on-fold half piece: mirror the outline across the fold line a-b and join the halves.

    The fold edge itself disappears. Vertices that lie on the fold line are kept only at the two ends of
    the fold, so the result has no collinear junk on the old fold.
    """
    ring = list(pts)
    n = len(ring)
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    ln = math.hypot(dx, dy)

    def dist(p):
        return abs((p[0] - ax) * dy - (p[1] - ay) * dx) / ln

    on = [dist(p) <= tol for p in ring]
    if sum(on) < 2:
        raise ValueError("fold line does not touch the outline")
    # the fold edge = the longest cyclic run of consecutive on-line vertices
    best = None
    for start in range(n):
        if not on[start] or on[start - 1]:
            continue
        k = start
        run = [k]
        while on[(k + 1) % n] and len(run) < n:
            k = (k + 1) % n
            run.append(k)
        span = math.hypot(ring[run[-1]][0] - ring[run[0]][0], ring[run[-1]][1] - ring[run[0]][1])
        if best is None or span > best[0]:
            best = (span, run)
    if best is None:  # every vertex on the line: degenerate
        raise ValueError("degenerate fold")
    run = best[1]
    first, last = run[0], run[-1]
    # walk from `last` forward around the outline back to `first` (the non-fold side)
    side = []
    k = last
    while True:
        side.append(ring[k])
        if k == first:
            break
        k = (k + 1) % n
    mirrored = reflect_across_line(side, a, b)
    # project the two fold ends exactly onto the line so both halves share them
    full = side + list(reversed(mirrored))[1:-1]
    return dedupe(full, closed=True)


def offset_outline(poly: Polygon, sa: float) -> Polygon:
    """Seam allowance: a mitred outward offset (mitre limit 2 = bevel very sharp corners like CAD)."""
    if sa <= 0:
        return poly
    out = poly.buffer(sa, join_style="mitre", mitre_limit=2.0)
    if isinstance(out, MultiPolygon):
        out = max(out.geoms, key=lambda g: g.area)
    return out


def remove_collinear(pts: Sequence[Point], eps: float = 0.01) -> list[Point]:
    """Drop vertices that sit (within `eps` mm) on the segment between their neighbours."""
    ring = list(pts)
    changed = True
    while changed and len(ring) > 3:
        changed = False
        out = []
        n = len(ring)
        i = 0
        keep = [True] * n
        for i in range(n):
            a, b, c = ring[i - 1], ring[i], ring[(i + 1) % n]
            dx, dy = c[0] - a[0], c[1] - a[1]
            ln = math.hypot(dx, dy)
            if ln < 1e-12:
                keep[i] = False
                continue
            d = abs((b[0] - a[0]) * dy - (b[1] - a[1]) * dx) / ln
            t = ((b[0] - a[0]) * dx + (b[1] - a[1]) * dy) / (ln * ln)
            if d <= eps and 0.0 < t < 1.0:
                keep[i] = False
        # never drop two neighbours in one pass (keeps the test exact)
        for i in range(n):
            if not keep[i] and not keep[i - 1]:
                keep[i] = True
        out = [p for p, k in zip(ring, keep) if k]
        if len(out) != len(ring):
            changed = True
            ring = out
    return ring


def simplify_ring(poly: Polygon, tol: float) -> list[Point]:
    simp = poly.simplify(tol, preserve_topology=True)
    pts = list(simp.exterior.coords)[:-1]
    return remove_collinear(pts)


def rotate_pts(pts: Sequence[Point], deg: float) -> list[Point]:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    if abs(deg % 90) < 1e-12:  # exact quarter turns: no trigonometric noise
        k = int(round(deg / 90.0)) % 4
        c, s = [(1, 0), (0, 1), (-1, 0), (0, -1)][k]
    return [(x * c - y * s, x * s + y * c) for x, y in pts]


def mirror_x(pts: Sequence[Point]) -> list[Point]:
    return [(-x, y) for x, y in pts]


def finalize(pts: Sequence[Point], ndigits: int = 3) -> list[list[float]]:
    """CCW, bbox at (0,0), rounded, no repeated / collinear vertices. Raises if the result is invalid."""
    ring = list(pts)
    if Polygon(ring).exterior.is_ccw is False:
        ring.reverse()
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    x0, y0 = min(xs), min(ys)
    ring = [(round(x - x0, ndigits) + 0.0, round(y - y0, ndigits) + 0.0) for x, y in ring]
    ring = dedupe(ring, closed=True, eps=0.0)
    ring = remove_collinear(ring, eps=0.011)
    # re-normalise in case a bounding-box vertex was dropped as collinear (it cannot be, but be exact)
    x0 = min(p[0] for p in ring)
    y0 = min(p[1] for p in ring)
    if x0 != 0 or y0 != 0:
        ring = [(round(x - x0, ndigits) + 0.0, round(y - y0, ndigits) + 0.0) for x, y in ring]
    poly = Polygon(ring)
    if not poly.is_valid or not poly.exterior.is_simple or poly.area <= 0:
        raise ValueError("invalid polygon after finalize")
    if not poly.exterior.is_ccw:
        raise ValueError("finalize did not give CCW")
    return [[x, y] for x, y in ring]


# ------------------------------------------------------------------------------------------------
# Shape relations
# ------------------------------------------------------------------------------------------------


def _resample(poly: Polygon, step: float = 2.0) -> np.ndarray:
    ring = np.asarray(poly.exterior.coords)
    seg = np.diff(ring, axis=0)
    lens = np.hypot(seg[:, 0], seg[:, 1])
    total = float(lens.sum())
    m = max(256, int(total / step))
    s = np.linspace(0.0, total, m, endpoint=False)
    cum = np.concatenate([[0.0], np.cumsum(lens)])
    idx = np.clip(np.searchsorted(cum, s, side="right") - 1, 0, len(seg) - 1)
    t = (s - cum[idx]) / np.where(lens[idx] > 0, lens[idx], 1.0)
    return ring[idx] + seg[idx] * t[:, None]


def congruence_error(a: Sequence[Point], b: Sequence[Point], allow_mirror: bool = False,
                     coarse_step: float = 1.0) -> tuple[float, float, bool]:
    """Smallest symmetric max-distance between boundary samples of `a` and `b` over proper rotations
    (and reflections when `allow_mirror`). Returns (error_mm, best_angle_deg, mirrored)."""
    from scipy.spatial import cKDTree

    pa, pb = Polygon(a), Polygon(b)
    if abs(pa.area - pb.area) > 0.01 * max(pa.area, pb.area):
        return float("inf"), 0.0, False
    sa_ = _resample(pa) - np.asarray(pa.centroid.coords[0])
    sb_ = _resample(pb) - np.asarray(pb.centroid.coords[0])
    tree_b = cKDTree(sb_)
    best = (float("inf"), 0.0, False)

    def err(q, deg):
        r = math.radians(deg)
        rot = np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])
        qq = q @ rot.T
        d1 = tree_b.query(qq)[0].max()
        d2 = cKDTree(qq).query(sb_)[0].max()
        return max(d1, d2)

    for mirrored in ([False, True] if allow_mirror else [False]):
        q = sa_ * np.array([-1.0, 1.0]) if mirrored else sa_
        coarse = [(err(q, d), d) for d in np.arange(0.0, 360.0, coarse_step)]
        coarse.sort()
        for e0, d0 in coarse[:3]:
            lo, hi = d0 - coarse_step, d0 + coarse_step
            for _ in range(30):  # golden-section refine on the angle
                m1 = lo + (hi - lo) * 0.382
                m2 = lo + (hi - lo) * 0.618
                if err(q, m1) < err(q, m2):
                    hi = m2
                else:
                    lo = m1
            d = (lo + hi) / 2
            e = err(q, d)
            if e < best[0]:
                best = (float(e), float(d % 360.0), mirrored)
    return best


def is_mirror_symmetric(pts: Sequence[Point], tol: float = 0.5) -> bool:
    """True when the reflected shape equals a properly rotated copy (the shape has a mirror axis)."""
    return congruence_error(pts, mirror_x(pts))[0] <= tol


def mirror_y(pts: Sequence[Point]) -> list[Point]:
    """Mirror across the grain (X) axis: the other piece of a face-to-face pair, grain still along X."""
    return [(x, -y) for x, y in pts]


def _principal_angle(poly: Polygon) -> tuple[float, float]:
    """Angle (deg) of the major principal axis of the area and the ratio minor/major second moment."""
    c = np.asarray(poly.centroid.coords[0])
    ring = np.asarray(poly.exterior.coords) - c
    x, y = ring[:-1, 0], ring[:-1, 1]
    x1, y1 = ring[1:, 0], ring[1:, 1]
    cross = x * y1 - x1 * y
    ixx = np.sum((y * y + y * y1 + y1 * y1) * cross) / 12.0
    iyy = np.sum((x * x + x * x1 + x1 * x1) * cross) / 12.0
    ixy = np.sum((x * y1 + 2 * x * y + 2 * x1 * y1 + x1 * y) * cross) / 24.0
    m = np.array([[iyy, ixy], [ixy, ixx]])
    w, v = np.linalg.eigh(m)
    major = v[:, int(np.argmax(w))]
    return math.degrees(math.atan2(major[1], major[0])), float(min(w) / max(w)) if max(w) > 0 else 1.0


def _hausdorff_after(a: Polygon, b: Polygon, deg: float) -> float:
    ca = a.centroid
    cb = b.centroid
    ra = affinity.rotate(a, deg, origin=ca)
    ra = affinity.translate(ra, cb.x - ca.x, cb.y - ca.y)
    return float(ra.exterior.hausdorff_distance(b.exterior))


def mirror_symmetric(pts: Sequence[Point], tol: float = 0.5) -> bool:
    """True when the mirror image (across X) is a proper rotation of the piece (it has a mirror axis).

    A mirror axis of a shape is always a principal axis of its area; reflecting across X equals
    reflecting across that axis (no change) and rotating by -2*phi. So only a few rotations need testing;
    near-isotropic shapes fall back to a 1-degree scan.
    """
    a = Polygon(pts)
    b = Polygon(mirror_y(pts))
    phi, ratio = _principal_angle(a)
    cands = [(-2 * phi) % 360, (-2 * phi + 180) % 360]
    if ratio > 0.97:
        cands = [float(d) for d in range(0, 360)]
    best = min(_hausdorff_after(a, b, d) for d in cands)
    if ratio > 0.97 and best <= 3 * tol:
        d0 = min(cands, key=lambda d: _hausdorff_after(a, b, d))
        best = min(_hausdorff_after(a, b, d0 + k * 0.05) for k in range(-20, 21))
    return best <= tol


def despike(pts: Sequence[Point], min_deg: float = 3.0) -> tuple[list[Point], int]:
    """Remove needle vertices (interior angle < min_deg or > 360 - min_deg) left by image tracing.

    A vertex is removed only if the polygon stays valid; returns (ring, removed_count)."""
    ring = list(pts)
    removed = 0
    changed = True
    while changed and len(ring) > 3:
        changed = False
        ang = interior_angles(ring)
        order = sorted(range(len(ring)), key=lambda i: min(ang[i], 360.0 - ang[i]))
        for i in order:
            a = ang[i]
            if min(a, 360.0 - a) >= min_deg:
                break
            cand = ring[:i] + ring[i + 1:]
            poly = Polygon(cand)
            if poly.is_valid and poly.area > 0:
                ring = cand
                removed += 1
                changed = True
                break
    return ring, removed


def smooth_short_runs(pts: Sequence[Point], max_len: float = 15.0, sigma: float = 7.0,
                      min_run: int = 3) -> list[Point]:
    """Low-pass the staircases that pixel tracing leaves on curves, and nothing else.

    A run = consecutive vertices whose two edges are both shorter than `max_len` (at least `min_run` of
    them). Each run, between its two fixed anchor vertices, is resampled every 1 mm and smoothed with a
    Gaussian of `sigma` mm along the arc; long edges, their corners and the anchors are kept exactly.
    """
    ring = list(pts)
    n = len(ring)

    def short(i):
        a, b, c = ring[i - 1], ring[i], ring[(i + 1) % n]
        return (math.hypot(b[0] - a[0], b[1] - a[1]) < max_len
                and math.hypot(c[0] - b[0], c[1] - b[1]) < max_len)

    flags = [short(i) for i in range(n)]
    if all(flags) or not any(flags):
        return ring
    start = next(i for i in range(n) if not flags[i])   # begin the scan on a kept vertex
    order = [(start + k) % n for k in range(n)]
    out: list[Point] = []
    k = 0
    while k < n:
        i = order[k]
        if not flags[i]:
            out.append(ring[i])
            k += 1
            continue
        run = []
        while k < n and flags[order[k]]:
            run.append(order[k])
            k += 1
        if len(run) < min_run:
            out.extend(ring[j] for j in run)
            continue
        a_idx = (run[0] - 1) % n
        b_idx = (run[-1] + 1) % n
        chain = np.array([ring[a_idx]] + [ring[j] for j in run] + [ring[b_idx]], dtype=float)
        seg = np.diff(chain, axis=0)
        lens = np.hypot(seg[:, 0], seg[:, 1])
        cum = np.concatenate([[0.0], np.cumsum(lens)])
        half = int(3 * sigma)
        s = np.linspace(0.0, cum[-1], max(2 * half + 3, int(cum[-1] / 1.0) + 1))
        xs = np.interp(s, cum, chain[:, 0])
        ys = np.interp(s, cum, chain[:, 1])
        kern = np.exp(-0.5 * (np.arange(-half, half + 1) / sigma) ** 2)
        kern /= kern.sum()
        # pinned ends: odd reflection about the anchors keeps them fixed under the filter
        px = np.concatenate([2 * xs[0] - xs[half:0:-1], xs, 2 * xs[-1] - xs[-2:-half - 2:-1]])
        py = np.concatenate([2 * ys[0] - ys[half:0:-1], ys, 2 * ys[-1] - ys[-2:-half - 2:-1]])
        sx = np.convolve(px, kern, mode="valid")
        sy = np.convolve(py, kern, mode="valid")
        out.extend((float(x), float(y)) for x, y in zip(sx[1:-1], sy[1:-1]))
    return dedupe(out, closed=True)


def interior_angles(pts: Sequence[Point]) -> list[float]:
    n = len(pts)
    out = []
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        v1 = (a[0] - b[0], a[1] - b[1])
        v2 = (c[0] - b[0], c[1] - b[1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        cosang = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)))
        ang = math.degrees(math.acos(cosang))
        cross = v1[0] * v2[1] - v1[1] * v2[0]
        # interior angle of a CCW polygon: convex vertex when the turn is to the left
        turn = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        out.append(ang if turn > 0 else 360.0 - ang)
        _ = cross
    return out


def spikes(pts: Sequence[Point], max_deg: float = 3.0) -> list[int]:
    """Convex vertices sharper than `max_deg` (needle spikes from tracing)."""
    return [i for i, a in enumerate(interior_angles(pts)) if a < max_deg]


def bbox_wh(pts: Sequence[Point]) -> tuple[float, float]:
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return max(xs) - min(xs), max(ys) - min(ys)


def min_rect_aspect(pts: Sequence[Point]) -> float:
    rect = Polygon(pts).minimum_rotated_rectangle
    c = list(rect.exterior.coords)
    a = math.hypot(c[1][0] - c[0][0], c[1][1] - c[0][1])
    b = math.hypot(c[2][0] - c[1][0], c[2][1] - c[1][1])
    return max(a, b) / max(1e-9, min(a, b))


__all__ = [
    "flatten_ops", "dedupe", "polygon", "reflect_across_line", "unfold", "offset_outline",
    "remove_collinear", "simplify_ring", "rotate_pts", "mirror_x", "finalize", "congruence_error",
    "is_mirror_symmetric", "interior_angles", "spikes", "bbox_wh", "min_rect_aspect", "LineString",
    "unary_union", "affinity",
]
