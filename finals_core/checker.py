"""Strict checker for the final round output (statement section 6) + the 8 KPIs (section 3.2).

Owner after the scaffold: SA-1 (this is the v0 written for the scaffold; SA-1 hardens it and adds tests).

    python -m finals_core.checker INPUT.json OUTPUT.json --mode free_180 [--max-plies N] [--max-sets N]
        [--max-table-len MM] [--official]

`strict=True` (default) never relies on the 0.01 mm tolerance: overlaps must have area <= 1e-6 mm^2 and pieces must
stay inside the fabric within 1e-6 mm. `strict=False` applies the official 0.01 mm tolerance (pieces may overlap or
cross the fabric edge by up to 0.01 mm). Vertex positions must match an exact 0/180 rigid motion within 0.01 mm in
both modes. Every produced solution must pass strict mode.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import json
import math
from typing import Any, Iterable, Mapping

from shapely.geometry import Polygon
from shapely.strtree import STRtree

from .schema import MODES, TOL_MM, Instance, Limits, load_instance, read_json

STRICT_AREA_MM2 = 1e-6
STRICT_EDGE_MM = 1e-6
ROOT_KEYS = {"markers", "placements"}
MARKER_KEYS = {"marker_id", "spreads"}
PLACEMENT_KEYS = {"marker_id", "set_id", "size", "piece_id", "vertices"}


@dataclass
class Violation:
    code: str
    message: str
    marker_id: int | None = None
    set_id: int | None = None
    piece: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if v is not None}


@dataclass
class CheckReport:
    ok: bool
    violations: list[Violation]
    metrics: dict[str, Any] = field(default_factory=dict)
    stats: dict[str, Any] = field(default_factory=dict)

    def to_dict(self, max_violations: int = 50) -> dict[str, Any]:
        return {"ok": self.ok, "n_violations": len(self.violations),
                "violations": [v.to_dict() for v in self.violations[:max_violations]],
                "metrics": self.metrics, "stats": self.stats}


def rigid_match(local: list[tuple[float, float]], placed: list[list[float]]) -> tuple[int, float, float, float] | None:
    """Best (angle, tx, ty, max_err) over angle 0 / 180 with the vertex order kept; None if counts differ."""
    if len(local) != len(placed) or not local:
        return None
    best = None
    n = len(local)
    for ang in (0, 180):
        sg = 1.0 if ang == 0 else -1.0
        tx = sum(float(q[0]) - sg * p[0] for p, q in zip(local, placed)) / n
        ty = sum(float(q[1]) - sg * p[1] for p, q in zip(local, placed)) / n
        err = max(math.hypot(tx + sg * p[0] - float(q[0]), ty + sg * p[1] - float(q[1])) for p, q in zip(local, placed))
        if best is None or err < best[3]:
            best = (ang, tx, ty, err)
    return best


def _angle_rule(custom: Mapping[str, int] | None, size: str, piece_id: str) -> int | None:
    if not custom:
        return None
    for k in (f"{size}:{piece_id}", piece_id):
        if k in custom:
            return int(custom[k])
    return None


def compute_metrics(instance: Instance, doc: Mapping[str, Any], processing_time_s: float | None = None) -> dict[str, Any]:
    """The 8 KPIs of statement 3.2 from an output document (lengths in m, efficiencies in %)."""
    W = instance.W
    spreads = {int(m["marker_id"]): [int(h) for h in m.get("spreads", [])] for m in doc.get("markers", [])}
    per_marker: dict[int, dict[str, Any]] = {}
    sets: dict[int, dict[int, str]] = defaultdict(dict)
    area: dict[int, float] = defaultdict(float)
    length: dict[int, float] = defaultdict(float)
    for pl in doc.get("placements", []):
        mid = int(pl["marker_id"])
        sets[mid][int(pl["set_id"])] = str(pl["size"])
        verts = pl["vertices"]
        a = 0.0
        for i in range(len(verts)):
            x0, y0 = verts[i]
            x1, y1 = verts[(i + 1) % len(verts)]
            a += x0 * y1 - x1 * y0
        area[mid] += abs(a) / 2.0
        length[mid] = max(length[mid], max(float(x) for x, _ in verts))
    fabric_mm = 0.0
    size_fabric: dict[str, float] = defaultdict(float)
    for mid, sp in spreads.items():
        H = sum(sp)
        L = length.get(mid, 0.0)
        ratio = Counter(sets[mid].values())
        kit_area = {s: instance.kit_area(s) for s in ratio}
        tot = sum(ratio[s] * kit_area[s] for s in ratio) or 1.0
        for s in ratio:
            size_fabric[s] += H * (L / 1000.0) * ratio[s] * kit_area[s] / tot
        fabric_mm += H * L
        per_marker[mid] = {
            "marker_id": mid, "ratio": dict(sorted(ratio.items())), "n_sets": sum(ratio.values()),
            "spreads": sp, "plies": H, "length_m": round(L / 1000.0, 6),
            "efficiency_pct": round(100.0 * area[mid] / (L * W), 4) if L > 0 else 0.0,
            "fabric_m": round(H * L / 1000.0, 6),
        }
    order_area = instance.order_area
    fabric_m = fabric_mm / 1000.0
    products = instance.total_products
    return {
        "n_markers": len(spreads),                                               # 1
        "n_spreads": sum(len(sp) for sp in spreads.values()),                    # 2
        "marker_length_m": {mid: v["length_m"] for mid, v in per_marker.items()},  # 3
        "marker_efficiency_pct": {mid: v["efficiency_pct"] for mid, v in per_marker.items()},  # 4
        "total_fabric_m": round(fabric_m, 6),                                    # 5
        "consumption_avg_m_per_product": round(fabric_m / products, 6) if products else 0.0,  # 6
        "consumption_per_size_m": {s: round(size_fabric[s] / instance.order[s], 6)
                                   for s in size_fabric if instance.order.get(s)},
        "waste_m": round(fabric_m - order_area / (1000.0 * W), 6),               # 7
        "processing_time_min": None if processing_time_s is None else round(processing_time_s / 60.0, 4),  # 8
        "order_efficiency_pct": round(100.0 * order_area / (W * fabric_mm), 4) if fabric_mm > 0 else 0.0,
        "order_area_mm2": order_area,
        "fabric_area_mm2": W * fabric_mm,
        "markers": [per_marker[k] for k in sorted(per_marker)],
    }


def check_bundle_completeness(instance: Instance, placements: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Per (marker_id, set_id): missing / extra pieces against the size's kit. Empty list = every set complete."""
    groups: dict[tuple[int, int], list[Mapping[str, Any]]] = defaultdict(list)
    for pl in placements:
        groups[(int(pl["marker_id"]), int(pl["set_id"]))].append(pl)
    out = []
    for (mid, sid), pls in sorted(groups.items()):
        sizes = sorted({str(p["size"]) for p in pls})
        if len(sizes) != 1:
            out.append({"marker_id": mid, "set_id": sid, "sizes": sizes, "problem": "mixed_sizes"})
            continue
        size = sizes[0]
        need = {p.id: p.quantity for p in instance.pieces_of(size)}
        have = Counter(str(p["piece_id"]) for p in pls)
        missing = {k: q - have.get(k, 0) for k, q in need.items() if have.get(k, 0) < q}
        extra = {k: c - need.get(k, 0) for k, c in have.items() if c > need.get(k, 0)}
        if missing or extra:
            out.append({"marker_id": mid, "set_id": sid, "size": size, "missing": missing, "extra": extra})
    return out


def check_solution(instance: Instance, doc: Mapping[str, Any], mode: str, limits: Limits | None = None,
                   custom_piece_angles: Mapping[str, int] | None = None, *, strict: bool = True,
                   tol: float = TOL_MM, processing_time_s: float | None = None) -> CheckReport:
    """All validity conditions of statement section 6. `doc` is the output JSON (2 root keys)."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    limits = limits or Limits()
    V: list[Violation] = []
    edge_tol = STRICT_EDGE_MM if strict else tol
    if not isinstance(doc, Mapping) or set(doc.keys()) != ROOT_KEYS:
        V.append(Violation("format", f"root keys must be exactly {sorted(ROOT_KEYS)}"))
        if not isinstance(doc, Mapping) or not ROOT_KEYS <= set(doc.keys()):
            return CheckReport(False, V)
    markers = list(doc["markers"])
    placements = list(doc["placements"])
    spreads: dict[int, list[int]] = {}
    for m in markers:
        if strict and set(m.keys()) != MARKER_KEYS:
            V.append(Violation("format", f"marker keys must be exactly {sorted(MARKER_KEYS)}"))
        try:
            mid = int(m["marker_id"])
            sp = [int(h) for h in m["spreads"]]
        except (KeyError, TypeError, ValueError):
            V.append(Violation("format", "marker needs integer marker_id and a list of integer spreads"))
            continue
        if mid in spreads:
            V.append(Violation("format", "duplicate marker_id", mid))
        if not sp or any(h <= 0 for h in sp):
            V.append(Violation("spreads", "spreads must be a non-empty list of positive integers", mid))
        if limits.max_plies is not None and any(h > limits.max_plies for h in sp):
            V.append(Violation("limit_plies", f"a spread exceeds max_plies={limits.max_plies}: {sp}", mid))
        spreads[mid] = sp
    by_marker: dict[int, list[tuple[int, Mapping[str, Any]]]] = defaultdict(list)
    angles: dict[tuple[int, int], set[int]] = defaultdict(set)
    worst_vertex_err = 0.0
    for i, pl in enumerate(placements):
        if strict and set(pl.keys()) != PLACEMENT_KEYS:
            V.append(Violation("format", f"placement keys must be exactly {sorted(PLACEMENT_KEYS)}"))
        try:
            mid, sid = int(pl["marker_id"]), int(pl["set_id"])
            size, pid = str(pl["size"]), str(pl["piece_id"])
            verts = [[float(x), float(y)] for x, y in pl["vertices"]]
        except (KeyError, TypeError, ValueError):
            V.append(Violation("format", f"placement #{i} malformed"))
            continue
        if mid not in spreads:
            V.append(Violation("format", "placement refers to an unknown marker", mid, sid, pid))
        try:
            piece = instance.piece(size, pid)
        except KeyError:
            V.append(Violation("piece", f"unknown piece {size}:{pid}", mid, sid, pid))
            continue
        rm = rigid_match(list(piece.vertices), verts)
        if rm is None:
            V.append(Violation("shape", "vertex count differs from the pattern", mid, sid, f"{size}:{pid}"))
            continue
        ang, _, _, err = rm
        worst_vertex_err = max(worst_vertex_err, err)
        if err > tol:
            V.append(Violation("transform", f"not a 0/180 rigid placement with the original vertex order "
                                            f"(max error {err:.4g} mm)", mid, sid, f"{size}:{pid}"))
            continue
        if mode == "one_way" and ang != 0:
            V.append(Violation("orientation", "one_way requires 0 degrees", mid, sid, f"{size}:{pid}"))
        req = _angle_rule(custom_piece_angles, size, pid)
        if req is not None and ang != req:
            V.append(Violation("orientation", f"custom angle {req} required", mid, sid, f"{size}:{pid}"))
        angles[(mid, sid)].add(ang)
        xs = [x for x, _ in verts]
        ys = [y for _, y in verts]
        if min(xs) < -edge_tol or min(ys) < -edge_tol or max(ys) > instance.W + edge_tol:
            V.append(Violation("bounds", f"outside the fabric (x>=0, 0<=y<=W={instance.W})", mid, sid, f"{size}:{pid}"))
        by_marker[mid].append((i, pl))
    if mode == "bundle_one_way":
        for (mid, sid), a in angles.items():
            if len(a) > 1:
                V.append(Violation("orientation", "bundle_one_way: one set has pieces at 0 and 180", mid, sid))
    for prob in check_bundle_completeness(instance, (pl for pls in by_marker.values() for _, pl in pls)):
        V.append(Violation("bundle", f"incomplete or mixed set: {prob}", prob["marker_id"], prob["set_id"]))
    produced: Counter[str] = Counter()
    lengths: dict[int, float] = {}
    max_overlap = 0.0
    for mid in sorted(spreads):
        pls = by_marker.get(mid, [])
        if not pls:
            V.append(Violation("format", "marker without placements", mid))
            continue
        set_size = {int(pl["set_id"]): str(pl["size"]) for _, pl in pls}
        if limits.max_sets is not None and len(set_size) > limits.max_sets:
            V.append(Violation("limit_sets", f"{len(set_size)} sets > max_sets={limits.max_sets}", mid))
        for s in set_size.values():
            produced[s] += sum(spreads[mid])
        L = max(float(x) for _, pl in pls for x, _ in pl["vertices"])
        lengths[mid] = L
        if limits.max_table_len is not None and L > limits.max_table_len + edge_tol:
            V.append(Violation("limit_length", f"length {L:.3f} > max_table_len={limits.max_table_len}", mid))
        polys = [Polygon(pl["vertices"]) for _, pl in pls]
        for k, poly in enumerate(polys):
            if not poly.is_valid:
                polys[k] = poly.buffer(0)
        tree = STRtree(polys)
        shrink = None if strict else [p.buffer(-tol / 2.0, join_style="mitre") for p in polys]
        for a_idx, poly in enumerate(polys):
            for b_idx in tree.query(poly):
                b_idx = int(b_idx)
                if b_idx <= a_idx:
                    continue
                other = polys[b_idx]
                if not poly.intersects(other):
                    continue
                inter = poly.intersection(other).area
                max_overlap = max(max_overlap, inter)
                bad = inter > STRICT_AREA_MM2 if strict else shrink[a_idx].intersection(shrink[b_idx]).area > 1e-9
                if bad:
                    pa, pb = pls[a_idx][1], pls[b_idx][1]
                    V.append(Violation("overlap", f"overlap {inter:.6g} mm^2 between set {pa['set_id']} "
                                                  f"{pa['size']}:{pa['piece_id']} and set {pb['set_id']} "
                                                  f"{pb['size']}:{pb['piece_id']}", mid, int(pa["set_id"])))
    for s in set(produced) | {s for s, q in instance.order.items() if q > 0}:
        if produced.get(s, 0) != instance.order.get(s, 0):
            V.append(Violation("order", f"size {s}: cut {produced.get(s, 0)} != ordered {instance.order.get(s, 0)}"))
    metrics = compute_metrics(instance, doc, processing_time_s) if not any(v.code == "format" for v in V) else {}
    stats = {"strict": strict, "tol_mm": tol, "max_vertex_err_mm": worst_vertex_err,
             "max_overlap_area_mm2": max_overlap, "marker_lengths_mm": lengths}
    return CheckReport(not V, V, metrics, stats)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--mode", required=True, choices=MODES)
    ap.add_argument("--max-plies", type=int, default=None)
    ap.add_argument("--max-sets", type=int, default=None)
    ap.add_argument("--max-table-len", type=float, default=None)
    ap.add_argument("--official", action="store_true", help="apply the 0.01 mm tolerance instead of strict mode")
    a = ap.parse_args(argv)
    inst = load_instance(a.input)
    rep = check_solution(inst, read_json(a.output), a.mode, Limits(a.max_plies, a.max_sets, a.max_table_len),
                         strict=not a.official)
    print(json.dumps(rep.to_dict(), ensure_ascii=False, indent=1, default=str))
    return 0 if rep.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
