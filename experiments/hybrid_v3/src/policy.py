"""CPU allocation between the block chain and the tile branch.

decide(data, cpus) -> {"block_cpus": [...], "tile_cpus": [...], "rule": str}

BOLT_POLICY selects the rule (default "v1"):
  v1      V1: block gets 2 of 3 CPUs if the kit has <= 8 pieces or vertices x quantity > 1800, else 1
  block3  all CPUs to the block chain, no tile branch (ULTIMATE Final alone)
  tile3   all CPUs to the tile branch; the block chain gets none and is skipped
  b2t1 / b1t2  fixed splits
"""
from __future__ import annotations

import math
import os


def kit_area(data: dict) -> float:
    total = 0.0
    for p in data["pieces"]:
        q = int(p["quantity"])
        if "radius" in p:
            total += q * math.pi * float(p["radius"]) ** 2
        else:
            v = p["vertices"]
            s = 0.0
            for i in range(len(v)):
                x1, y1 = v[i]
                x2, y2 = v[(i + 1) % len(v)]
                s += x1 * y2 - x2 * y1
            total += q * abs(s) / 2.0
    return total


def _area(v):
    s = 0.0
    for i in range(len(v)):
        x1, y1 = v[i]
        x2, y2 = v[(i + 1) % len(v)]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def _hull_area(v):
    pts = sorted(map(tuple, v))
    if len(pts) < 3:
        return 0.0

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return _area(lower[:-1] + upper[:-1])


def frame_type(data: dict, share=0.35, fill=0.45, max_vertices=64):
    """Same rule as nfpblf.frame_type, without importing shapely in the orchestrator."""
    ka = kit_area(data)
    best = None
    for t, p in enumerate(data["pieces"]):
        if "radius" in p or len(p["vertices"]) > max_vertices:
            continue
        a = _area(p["vertices"])
        s = int(p["quantity"]) * a / ka
        h = _hull_area(p["vertices"])
        if h > 0 and s >= share and a / h <= fill and (best is None or s > best[0]):
            best = (s, t)
    return None if best is None else best[1]


def features(data: dict) -> dict:
    npk = sum(int(p["quantity"]) for p in data["pieces"])
    verts = sum(len(p.get("vertices", [])) * int(p["quantity"]) for p in data["pieces"])
    a = kit_area(data)
    ub = int(math.floor(float(data["L"]) * float(data["W"]) / a + 1e-9)) if a > 0 else 0
    return {"npk": npk, "verts": verts, "ub": ub, "types": len(data["pieces"]),
            "has_disk": any("radius" in p for p in data["pieces"]), "frame": frame_type(data)}


def decide(data: dict, cpus: list[int], rule: str | None = None) -> dict:
    rule = rule or os.environ.get("BOLT_POLICY", "v1")
    k = list(cpus[:3])
    f = features(data)
    blf = os.environ.get("BOLT_BLF", "0") != "0" and f["frame"] is not None
    extra = {"blf_end": float(os.environ.get("BOLT_BLF_END", "40")) if blf else None}
    if len(k) <= 1:
        return {"block_cpus": k, "tile_cpus": [], "rule": rule + ":single", **f, **extra}
    if rule == "block3":
        return {"block_cpus": k, "tile_cpus": [], "rule": rule, **f, **extra}
    if rule == "tile3":
        return {"block_cpus": [], "tile_cpus": k, "rule": rule, **f, **extra}
    if rule == "b2t1":
        u = 2
    elif rule == "b1t2":
        u = 1
    else:
        heavy = f["verts"] > 1800
        u = 2 if heavy or f["npk"] <= 8 else 1
    u = min(u, len(k) - 1)
    return {"block_cpus": k[:u], "tile_cpus": k[u:], "rule": rule, **f, **extra}
