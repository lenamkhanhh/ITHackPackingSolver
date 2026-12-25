"""Shared helpers for the geom.rs / layout.rs cross-validation against shapely (the checker's GEOS).

Shapes mirror the checker: a polygon is shapely.Polygon(vertices), a circle is a Point with a radius, and
distance(a, b) = max(0, a.distance(b) - ra - rb) (checker/checker.py lines ~200-210).
"""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import Point

XVAL_DIR = Path(__file__).resolve().parent
REPO = XVAL_DIR.parents[2]
PROBE_EXE = REPO / "experiments" / "lattice_bitgrid" / "rust_core" / "target" / "release" / "geom_probe.exe"

GAP = 1.006
GAP_BLOCK = GAP - 2e-6
GAP_VALID = GAP - 1e-5


# ------------------------------------------------------------------------------------------------
# pieces
# ------------------------------------------------------------------------------------------------

def _load_build_configs():
    path = REPO / "experiments" / "bolt_z300" / "build_configs.py"
    spec = importlib.util.spec_from_file_location("bolt_z300_build_configs", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # read-only import
    return mod


def dev30_case_ids() -> list[str]:
    plan = _load_build_configs().build_dev_plan(REPO, seeds=[0])
    ids = []
    for job in plan["jobs"]:
        if job["case"] not in ids:
            ids.append(job["case"])
    return ids


def _pieces_of(path: Path, tag: str) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for p in data["pieces"]:
        base = {"src": tag, "id": p["id"], "L": float(data["L"]), "W": float(data["W"])}
        if "radius" in p:
            out.append({**base, "kind": "circle", "r": float(p["radius"])})
        else:
            out.append({**base, "kind": "poly", "xy": np.array(p["vertices"], dtype=np.float64)})
    return out


def load_pieces() -> list[dict]:
    """Real pieces: DEV30 sets (bench/data/dev) + RealGarment-v2 sets (bench/data/realgarment_v2)."""
    pieces: list[dict] = []
    for cid in dev30_case_ids():
        pieces += _pieces_of(REPO / "bench" / "data" / "dev" / f"{cid}.json", cid)
    for f in sorted((REPO / "bench" / "data" / "realgarment_v2").glob("rg2_*.json")):
        pieces += _pieces_of(f, f.stem)
    return pieces


# ------------------------------------------------------------------------------------------------
# poses (mirror of geom.rs cos_sin_deg: exact at quarter turns)
# ------------------------------------------------------------------------------------------------

def cos_sin_deg(deg: float) -> tuple[float, float]:
    r = deg % 360.0
    q = math.floor(r / 90.0 + 0.5)
    if abs(r - q * 90.0) < 1e-12:
        return [(1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0)][int(q) % 4]
    t = math.radians(r)
    return math.cos(t), math.sin(t)


# ------------------------------------------------------------------------------------------------
# world-space shapes
# ------------------------------------------------------------------------------------------------

class Shape:
    """A world-space polygon (xy: n x 2) or circle (c: 2, r)."""

    __slots__ = ("xy", "c", "r", "_g", "_bb")

    def __init__(self, xy=None, c=None, r=0.0):
        self.xy = None if xy is None else np.ascontiguousarray(xy, dtype=np.float64)
        self.c = None if c is None else np.asarray(c, dtype=np.float64)
        self.r = float(r)
        self._g = None
        self._bb = None

    @property
    def is_circle(self) -> bool:
        return self.xy is None

    @staticmethod
    def from_piece(p: dict, angle: float = 0.0, pos=(0.0, 0.0)) -> "Shape":
        cs, sn = cos_sin_deg(angle)
        if p["kind"] == "circle":
            return Shape(c=np.array([0.0 * cs + pos[0], 0.0 * sn + pos[1]]), r=p["r"])
        xy = p["xy"]
        x = xy[:, 0] * cs - xy[:, 1] * sn + pos[0]
        y = xy[:, 0] * sn + xy[:, 1] * cs + pos[1]
        return Shape(xy=np.stack([x, y], axis=1))

    @property
    def g(self):
        if self._g is None:
            self._g = Point(self.c[0], self.c[1]) if self.is_circle else shapely.polygons(self.xy)
        return self._g

    @property
    def bb(self) -> tuple[float, float, float, float]:
        if self._bb is None:
            if self.is_circle:
                self._bb = (self.c[0] - self.r, self.c[1] - self.r, self.c[0] + self.r, self.c[1] + self.r)
            else:
                self._bb = (self.xy[:, 0].min(), self.xy[:, 1].min(), self.xy[:, 0].max(), self.xy[:, 1].max())
        return self._bb

    def center(self) -> np.ndarray:
        b = self.bb
        return np.array([(b[0] + b[2]) * 0.5, (b[1] + b[3]) * 0.5])

    def diag(self) -> float:
        b = self.bb
        return math.hypot(b[2] - b[0], b[3] - b[1])

    def scale(self) -> float:
        b = self.bb
        return max(abs(b[0]), abs(b[1]), abs(b[2]), abs(b[3]), 1.0)

    def translated(self, v) -> "Shape":
        v = np.asarray(v, dtype=np.float64)
        if self.is_circle:
            return Shape(c=self.c + v, r=self.r)
        return Shape(xy=self.xy + v)

    def to_json(self) -> dict:
        if self.is_circle:
            return {"circle": [float(self.c[0]), float(self.c[1]), self.r]}
        return {"poly": self.xy.tolist()}

    @staticmethod
    def from_json(j: dict) -> "Shape":
        if "circle" in j:
            return Shape(c=j["circle"][:2], r=j["circle"][2])
        return Shape(xy=np.array(j["poly"]))


def dist(a: Shape, b: Shape) -> float:
    """The checker's distance."""
    return max(0.0, float(shapely.distance(a.g, b.g)) - a.r - b.r)


def dist_along(m: Shape, f: Shape, d, ts) -> np.ndarray:
    """Checker distance between m + t*d and f for every t in ts (vectorised)."""
    ts = np.asarray(ts, dtype=np.float64)
    off = ts[:, None] * np.asarray(d, dtype=np.float64)[None, :]
    if m.is_circle:
        geoms = shapely.points(m.c[None, :] + off)
    else:
        geoms = shapely.polygons(m.xy[None, :, :] + off[:, None, :])
    out = shapely.distance(geoms, f.g) - m.r - f.r
    return np.maximum(out, 0.0)


def min_dist_along(m: Shape, others: list[Shape], d, ts) -> np.ndarray:
    """min over `others` of the checker distance between m + t*d and each of them."""
    best = np.full(len(ts), np.inf)
    for o in others:
        best = np.minimum(best, dist_along(m, o, d, ts))
    return best


def unit(v) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    return v / math.hypot(v[0], v[1])


def axis_dirs() -> list[np.ndarray]:
    return [np.array(v, dtype=np.float64) for v in ((1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0))]


# ------------------------------------------------------------------------------------------------
# certified sampling of a 1-Lipschitz distance profile
# ------------------------------------------------------------------------------------------------

def scan_below(fn, t0: float, t1: float, thr: float, extra=(), h_min: float = 0.02, budget: int = 900,
               n0: int = 48):
    """Looks for t in [t0, t1] with fn(t) < thr, where fn is 1-Lipschitz in t (unit direction).

    Starts from a uniform grid + geometric points at both ends (+ `extra` times), then keeps halving
    every interval whose Lipschitz lower bound (D_i + D_j - h) / 2 is still below thr, down to h_min.
    Returns (violation_t or None, D at violation, certified_fraction, evals).
    """
    if t1 < t0:
        t0, t1 = t1, t0
    span = t1 - t0
    pts = [t0 + span * i / n0 for i in range(n0 + 1)]
    for e in (1e-9, 1e-7, 1e-5, 1e-4, 1e-3, 1e-2, 0.1, 1.0):
        if e < span:
            pts += [t0 + e, t1 - e]
    pts += [x for x in extra if t0 <= x <= t1]
    ts = np.unique(np.array(pts))
    ds = fn(ts)
    evals = len(ts)
    k = int(np.argmin(ds))
    if ds[k] < thr:
        return float(ts[k]), float(ds[k]), 0.0, evals
    total = max(len(ts) - 1, 1)
    while True:
        h = np.diff(ts)
        lb = (ds[:-1] + ds[1:] - h) * 0.5
        todo = np.nonzero((lb < thr) & (h > h_min))[0]
        if len(todo) == 0 or evals > budget:
            break
        if len(todo) > 200:
            todo = todo[np.argsort(lb[todo])[:200]]
        mid = (ts[todo] + ts[todo + 1]) * 0.5
        dm = fn(mid)
        evals += len(mid)
        k = int(np.argmin(dm))
        if dm[k] < thr:
            return float(mid[k]), float(dm[k]), 0.0, evals
        ts = np.concatenate([ts, mid])
        ds = np.concatenate([ds, dm])
        o = np.argsort(ts)
        ts, ds = ts[o], ds[o]
    h = np.diff(ts)
    lb = (ds[:-1] + ds[1:] - h) * 0.5
    cert = float(np.mean(lb >= thr)) if len(h) else 1.0
    return None, None, cert, evals
