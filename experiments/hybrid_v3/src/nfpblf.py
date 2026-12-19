"""NFP bottom-left fill for kits dominated by large concave "frame" pieces (HYBRID V3 branch).

Our own implementation on shapely/GEOS (no code from other teams). Idea, as in the classic
nesting literature (Burke et al. 2006; Bennell & Oliveira 2008): the positions where piece B
overlaps a placed piece A form the no-fit polygon NFP = A (+) (-B), a Minkowski sum. Feasible
positions are the inner-fit rectangle minus the union of translated NFPs; the bottom-left vertex
of that region is a touching position. Holes and channels of the NFP union are kept, so an arm
of one frame can be threaded into the slot of another, which sampling optimisers rarely find.

Gap: every piece is offset by D (mitre joins, so the offset contains the true rounded offset) and
offsets may touch, so the true gap is >= 2 D. The original shape may touch the sheet border.

Search: the frame type is placed first by BLF in a long strip (prefix lengths give the largest
frame count that fits); the other pieces of n kits are then placed by BLF inside the sheet on top
of the n-frame prefix; tiny circles ("guests") are dropped on a hexagonal lattice of free points.
A portfolio of seeded variants (criterion, angle order, random tie-breaks) is run until the time
budget ends, as BLF outcomes are chaotic.

    python nfpblf.py input.json output.json seconds
"""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

import numpy as np
import shapely
from shapely.affinity import rotate as srotate
from shapely.affinity import translate as stranslate
from shapely.geometry import MultiPoint, Polygon, box

D = 0.5025            # half separation: pair gap >= 1.005 mm
CIRCLE_SIDES = 24     # circles are packed as circumscribed polygons, output as exact centres
GUEST_FRAC = 0.002    # circle types below this share of the kit area are guests
EPS = 1e-7
ARC_ADJ = 1.0 / math.cos(math.pi / 16)  # GEOS arcs (quad_segs=4) are inscribed chords


def piece_area(p):
    return math.pi * p["radius"] ** 2 if "radius" in p else Polygon(p["vertices"]).area


def kit_area(data):
    return sum(p["quantity"] * piece_area(p) for p in data["pieces"])


def frame_type(data, share=0.35, fill=0.45, max_vertices=64):
    """Index of a polygon type that carries a large share of the kit area but fills little of its hull."""
    ka = kit_area(data)
    best = None
    for t, p in enumerate(data["pieces"]):
        if "radius" in p or len(p["vertices"]) > max_vertices:
            continue
        poly = Polygon(p["vertices"])
        s = p["quantity"] * poly.area / ka
        if s >= share and poly.area / poly.convex_hull.area <= fill and (best is None or s > best[0]):
            best = (s, t)
    return None if best is None else best[1]


def convex_parts(poly: Polygon) -> list[np.ndarray]:
    if poly.convex_hull.area - poly.area <= 1e-9 * poly.area:
        return [np.asarray(poly.exterior.coords[:-1])]
    tris = shapely.get_parts(shapely.constrained_delaunay_triangles(poly))
    return [np.asarray(t.exterior.coords[:-1]) for t in tris if t.area > 1e-9]


class Kind:
    """One piece type at one rotation angle; the reference point is the type's local origin."""

    def __init__(self, t: int, piece: dict, angle: float):
        self.t, self.angle = t, angle
        self.circle = "radius" in piece
        if self.circle:
            r = float(piece["radius"])
            R = r / math.cos(math.pi / CIRCLE_SIDES)
            pts = [(R * math.cos(2 * math.pi * (j + 0.5) / CIRCLE_SIDES), R * math.sin(2 * math.pi * (j + 0.5) / CIRCLE_SIDES))
                   for j in range(CIRCLE_SIDES)]
            self.orig = Polygon(pts)
            self.true_bounds = (-r, -r, r, r)
        else:
            self.orig = srotate(Polygon(piece["vertices"]), angle, origin=(0, 0), use_radians=False)
            self.true_bounds = self.orig.bounds
        self.off = self.orig.buffer(D, join_style="mitre", mitre_limit=4.0)
        self.parts = convex_parts(self.off)
        self.area = self.orig.area


def nfp(a: Kind, b: Kind):
    """A.off (+) (-B.off) as the union of pairwise convex sums."""
    hulls = []
    for pa in a.parts:
        for pb in b.parts:
            pts = (pa[:, None, :] - pb[None, :, :]).reshape(-1, 2)
            hulls.append(MultiPoint(pts).convex_hull)
    return shapely.union_all(hulls)


class BLF:
    def __init__(self, data: dict, angles=(0.0, 90.0, 180.0, 270.0)):
        self.data = data
        self.L, self.W = float(data["L"]), float(data["W"])
        ka = kit_area(data)
        self.guest = [("radius" in p and piece_area(p) < GUEST_FRAC * ka) for p in data["pieces"]]
        self.kinds = {}
        for t, p in enumerate(data["pieces"]):
            if self.guest[t]:
                continue
            angs = (0.0,) if "radius" in p else angles
            self.kinds[t] = [Kind(t, p, a) for a in angs]
        self.cache = {}

    def nfp(self, a: Kind, b: Kind):
        key = (a.t, a.angle, b.t, b.angle)
        g = self.cache.get(key)
        if g is None:
            g = self.cache[key] = nfp(a, b)
        return g

    def ifr(self, k: Kind, lmax: float):
        x0, y0, x1, y1 = k.true_bounds
        if x1 - x0 > lmax + EPS or y1 - y0 > self.W + EPS:
            return None
        return box(-x0, -y0, lmax - x1, self.W - y1)

    def run(self, order, lmax, deadline, criterion="right", rng=None, start=(), angle_perm=None, stop_len=None):
        """BLF of the type ids in `order` on top of the placements `start`, inside [0,lmax] x [0,W].
        Returns (placements, prefix_lengths) or None on timeout. Unplaceable items are skipped."""
        placed = list(start)
        forb, union = {}, {}
        for k, x, y in placed:
            for ks in self.kinds.values():
                for k2 in ks:
                    forb.setdefault((k2.t, k2.angle), []).append(stranslate(self.nfp(k, k2), x, y))
        lengths = []
        cur = max((x + k.true_bounds[2] for k, x, y in placed), default=0.0)
        for t in order:
            if time.perf_counter() > deadline:
                return None
            kinds = self.kinds[t]
            if angle_perm is not None and len(kinds) > 1:
                kinds = [kinds[i % len(kinds)] for i in angle_perm]
            cands = []
            for k in kinds:
                key = (k.t, k.angle)
                region = self.ifr(k, lmax)
                if region is None:
                    continue
                pend = forb.get(key)
                if pend:
                    union[key] = shapely.union_all(pend + ([union[key]] if key in union else []))
                    forb[key] = []
                if key in union:
                    region = region.difference(union[key])
                if region.is_empty:
                    continue
                c = shapely.get_coordinates(region)
                if len(c) == 0:
                    continue
                edge = k.true_bounds[2] if criterion == "right" else k.true_bounds[0]
                score = c[:, 0] + edge
                i = int(np.lexsort((c[:, 1], score))[0])
                cands.append((float(score[i]), float(c[i, 1] + k.true_bounds[1]), k, float(c[i, 0]), float(c[i, 1])))
            if not cands:
                lengths.append(cur)
                continue
            best = min(cands, key=lambda z: (z[0], z[1]))
            if rng is not None:
                tied = [z for z in cands if z[0] <= best[0] + 1e-6 and z[1] <= best[1] + 1e-6]
                best = tied[rng.randrange(len(tied))]
            _, _, k, x, y = best
            placed.append((k, x, y))
            cur = max(cur, x + k.true_bounds[2])
            lengths.append(cur)
            if stop_len is not None and cur > stop_len:
                break
            for ks in self.kinds.values():
                for k2 in ks:
                    forb.setdefault((k2.t, k2.angle), []).append(stranslate(self.nfp(k, k2), x, y))
        return placed, lengths


def to_layout(data, placed, guests, n):
    """First n kits in x order; returns an output dict or None if a type is short."""
    by_t = {}
    for k, x, y in sorted(placed, key=lambda z: (z[1], z[2])):
        by_t.setdefault(k.t, []).append((k, x, y))
    for t, pts in guests.items():
        by_t[t] = [(None, x, y) for x, y in pts]
    out = []
    for t, p in enumerate(data["pieces"]):
        lst = by_t.get(t, [])
        q = int(p["quantity"])
        if len(lst) < q * n:
            return None
        for i in range(q * n):
            k, x, y = lst[i]
            sid = i // q
            if "radius" in p:
                out.append({"piece_id": p["id"], "set_id": sid, "center": [x, y]})
            else:
                v = np.asarray(p["vertices"], dtype=float)
                a = math.radians(k.angle)
                c, s = math.cos(a), math.sin(a)
                w = v @ np.array([[c, s], [-s, c]]) + [x, y]
                out.append({"piece_id": p["id"], "set_id": sid, "vertices": w.tolist()})
    return {"placements": out}


def drop_guests(data, blf: BLF, placed, n, deadline):
    """Hexagonal lattice of free centres for each guest circle type (n * quantity of each)."""
    L, W = blf.L, blf.W
    hosts = shapely.union_all([stranslate(k.off, x, y) for k, x, y in placed]) if placed else None
    taken, res = [], {}
    for t, p in enumerate(data["pieces"]):
        if not blf.guest[t]:
            continue
        r = float(p["radius"])
        need = int(p["quantity"]) * n
        pitch = 2 * r + 2 * D + 1e-4
        free = box(r, r, L - r, W - r)
        if hosts is not None:
            free = free.difference(hosts.buffer((r + D) * ARC_ADJ, quad_segs=4))
        if taken:
            free = free.difference(shapely.union_all([shapely.Point(x, y).buffer((r0 + r + 2 * D) * ARC_ADJ, quad_segs=4)
                                                      for x, y, r0 in taken]))
        if free.is_empty:
            return None
        minx, miny, maxx, maxy = free.bounds
        xs = np.arange(minx, maxx + 1e-9, pitch)
        ys = np.arange(miny, maxy + 1e-9, pitch * math.sqrt(0.75))
        gx, gy = np.meshgrid(xs, ys)
        gx = gx + (np.arange(len(ys))[:, None] % 2) * pitch / 2
        gx, gy = gx.ravel(), gy.ravel()
        ok = shapely.contains_xy(free, gx, gy)
        pts = sorted(zip(gx[ok].tolist(), gy[ok].tolist()))
        if len(pts) < need:
            return None
        res[t] = pts[:need]
        taken += [(x, y, r) for x, y in res[t]]
        if time.perf_counter() > deadline:
            return None
    return res


def solve(data: dict, seconds: float, keep=None, log=print, seed=1, known=lambda: 0):
    """Portfolio of seeded BLF variants. keep(layout, n) is called on every improvement."""
    t_end = time.perf_counter() + seconds
    blf = BLF(data)
    ft = frame_type(data)
    if ft is None:
        return 0
    others = [t for t in blf.kinds if t != ft]
    others.sort(key=lambda t: -blf.kinds[t][0].area)
    ub = int(math.floor(blf.L * blf.W / kit_area(data)))
    qf = int(data["pieces"][ft]["quantity"])
    best_n = 0
    rng = random.Random(seed)
    variant = 0
    while time.perf_counter() < t_end:
        crit = ("right", "left")[variant % 2]
        perm = [0, 1, 2, 3]
        if variant >= 2:
            rng.shuffle(perm)
        vr = random.Random(rng.random()) if variant >= 4 else None
        variant += 1
        res = blf.run([ft] * (qf * ub), 1.6 * blf.L, t_end, crit, vr, angle_perm=perm, stop_len=blf.L + 1)
        if res is None:
            break
        frames, lengths = res
        nmax = 0
        for i, ln in enumerate(lengths):
            if ln <= blf.L + 1e-6 and (i + 1) % qf == 0:
                nmax = (i + 1) // qf
        log(f"variant {variant} {crit} perm={perm} frames->{nmax} kits")
        floor = max(best_n, known())
        for n in range(nmax, floor, -1):
            if time.perf_counter() > t_end:
                break
            order = []
            for t in others:
                order += [t] * (int(data["pieces"][t]["quantity"]) * n)
            r2 = blf.run(order, blf.L, t_end, crit, vr, start=frames[: n * qf], angle_perm=perm)
            if r2 is None:
                break
            placed, _ = r2
            guests = drop_guests(data, blf, placed, n, t_end)
            if guests is None:
                continue
            lay = to_layout(data, placed, guests, n)
            if lay is None:
                continue
            if n > best_n:
                best_n = n
                log(f"  n={n} ok")
                if keep:
                    keep(lay, n)
            break
    return best_n


if __name__ == "__main__":
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    out = Path(sys.argv[2])
    seconds = float(sys.argv[3])

    def keep(lay, n):
        tmp = out.with_suffix(".tmp")
        tmp.write_text(json.dumps(lay))
        tmp.replace(out)
        print(f"keep n={n}", flush=True)

    print("frame type", frame_type(data))
    t0 = time.perf_counter()
    n = solve(data, seconds, keep)
    print("best", n, "seconds", round(time.perf_counter() - t0, 1))
