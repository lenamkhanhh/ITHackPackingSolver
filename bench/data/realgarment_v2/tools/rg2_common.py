"""Shared constants and checks for RealGarment v2 (used by the builder, the validator and the pytest gate)."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
DATA_DIR = TOOLS.parent                      # bench/data/realgarment_v2
ROOT = DATA_DIR.parents[2]                   # repository root
MANIFEST = DATA_DIR / "manifest.json"
PREVIEW_DIR = DATA_DIR / "previews"
CHECKER_SHA = "532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b"

# Factory roll sizes allowed by the handoff spec.
ALLOWED_W = (1100, 1450, 1500, 1600, 1800)
ALLOWED_L = (6000, 9000, 12000, 15000)
UB_MIN, UB_MAX = 5, 35                       # Gate 2: 5 <= floor(L*W / kit area) <= 35
PIECE_MIN_MM, PIECE_MAX_MM = 40.0, 1400.0    # Gate 2: longest side of every piece at its grain angle
EDGE_CLEARANCE_MM = 10.0                     # Gate 1: every piece fits at 0 deg with 10 mm to spare
MAX_VERTICES = 150                           # Gate 1: solver-friendly outlines (checker allows 256)
MIN_EDGE_MM = 0.05                           # Gate 1: no collapsed edges
SPIKE_DEG = 3.0                              # Gate 1/3: no needle vertex sharper than this
COLLINEAR_MM = 0.01                          # Gate 1: no vertex within 0.01 mm of its neighbours' chord
ROTATIONS = ("Z", "B", "S")
FORBIDDEN_PARTS = ("bench/data/locked", "bench/data/val", "test_locked")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def load_case(row: dict) -> dict:
    return json.loads((ROOT / row["file"]).read_text(encoding="utf-8"))


def piece_area(p: dict) -> float:
    from shapely.geometry import Polygon
    if "radius" in p:
        return math.pi * p["radius"] ** 2
    return Polygon(p["vertices"]).area


def kit_area(case: dict) -> float:
    return math.fsum(piece_area(p) * p["quantity"] for p in case["pieces"])


def compute_ub(case: dict) -> int:
    return int(math.floor(case["L"] * case["W"] / kit_area(case)))


def piece_wh(p: dict) -> tuple[float, float]:
    if "radius" in p:
        return 2.0 * p["radius"], 2.0 * p["radius"]
    xs = [v[0] for v in p["vertices"]]
    ys = [v[1] for v in p["vertices"]]
    return max(xs) - min(xs), max(ys) - min(ys)


def case_features(case: dict) -> dict:
    """Numbers reported per case in the manifest and README."""
    from shapely.geometry import Polygon
    areas, conv, nv, dims = [], [], [], []
    for p in case["pieces"]:
        a = piece_area(p)
        areas.append(a)
        dims.append(piece_wh(p))
        if "vertices" in p:
            poly = Polygon(p["vertices"])
            conv.append(poly.area / poly.convex_hull.area)
            nv.append(len(p["vertices"]))
    ka = kit_area(case)
    return {
        "types": len(case["pieces"]),
        "pieces_per_kit": sum(p["quantity"] for p in case["pieces"]),
        "kit_area_mm2": round(ka, 1),
        "kit_pct": round(100.0 * ka / (case["L"] * case["W"]), 3),
        "ub": compute_ub(case),
        "circles": sum(1 for p in case["pieces"] if "radius" in p),
        "max_piece_w": round(max(d[0] for d in dims), 1),
        "max_piece_h": round(max(d[1] for d in dims), 1),
        "min_piece_longest": round(min(max(d) for d in dims), 1),
        "area_ratio": round(max(areas) / min(areas), 2),
        "convexity_min": round(min(conv), 4) if conv else 1.0,
        "vertices_max": max(nv) if nv else 0,
    }


# ------------------------------------------------------------------------------------------------
# Gate 1 / Gate 2 checks on one case file (pure functions, also used by scripts/test_realgarment_v2.py)
# ------------------------------------------------------------------------------------------------


def gate1_errors(case: dict) -> list[str]:
    import sys
    from shapely.geometry import Polygon
    sys.path.insert(0, str(ROOT / "checker"))
    import checker  # noqa: E402

    errs = []
    if set(case) != {"L", "W", "rotation", "pieces"}:
        errs.append(f"top-level keys {sorted(case)} != L, W, rotation, pieces")
    if case.get("rotation") not in ROTATIONS:
        errs.append(f"rotation {case.get('rotation')!r} not in Z/B/S")
    try:
        checker.parse_instance(case)
    except Exception as exc:  # noqa: BLE001
        errs.append(f"checker.parse_instance: {exc}")
        return errs
    if not 1 <= len(case["pieces"]) <= 30:
        errs.append(f"{len(case['pieces'])} piece types outside 1..30")
    if sum(p["quantity"] for p in case["pieces"]) > 40:
        errs.append("more than 40 pieces per kit")
    L, W = case["L"], case["W"]
    for p in case["pieces"]:
        pid = p["id"]
        w, h = piece_wh(p)
        # Fit at the grain orientation (0 deg): legal in Z, B ({0,180}) and S ({0}) alike.
        if h > W - EDGE_CLEARANCE_MM or w > L - EDGE_CLEARANCE_MM:
            errs.append(f"{pid}: {w:.1f} x {h:.1f} does not fit {L} x {W} at 0 deg with "
                        f"{EDGE_CLEARANCE_MM:g} mm clearance")
        if "radius" in p:
            continue
        v = p["vertices"]
        poly = Polygon(v)
        if not (poly.is_valid and poly.exterior.is_simple and poly.exterior.is_ccw and poly.area > 0):
            errs.append(f"{pid}: not a valid simple CCW polygon")
            continue
        if len(v) > MAX_VERTICES:
            errs.append(f"{pid}: {len(v)} vertices > {MAX_VERTICES}")
        if min(q[0] for q in v) != 0 or min(q[1] for q in v) != 0:
            errs.append(f"{pid}: bounding box not at (0, 0)")
        if any(round(c, 3) != c for q in v for c in q):
            errs.append(f"{pid}: coordinates not rounded to 3 decimals")
        n = len(v)
        for i in range(n):
            a, b, c = v[i - 1], v[i], v[(i + 1) % n]
            e = math.hypot(c[0] - b[0], c[1] - b[1])
            if e < MIN_EDGE_MM:
                errs.append(f"{pid}: edge {i} is {e:.4f} mm (collapsed)")
            dx, dy = c[0] - a[0], c[1] - a[1]
            ln = math.hypot(dx, dy)
            if ln > 0:
                d = abs((b[0] - a[0]) * dy - (b[1] - a[1]) * dx) / ln
                t = ((b[0] - a[0]) * dx + (b[1] - a[1]) * dy) / (ln * ln)
                if d <= COLLINEAR_MM and 0 < t < 1:
                    errs.append(f"{pid}: vertex {i} is collinear junk ({d:.4f} mm off its chord)")
            # needle spikes (convex or reflex)
            v1 = (a[0] - b[0], a[1] - b[1])
            v2 = (c[0] - b[0], c[1] - b[1])
            l1, l2 = math.hypot(*v1), math.hypot(*v2)
            if l1 > 0 and l2 > 0:
                cosang = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)))
                if math.degrees(math.acos(cosang)) < SPIKE_DEG:
                    errs.append(f"{pid}: needle spike at vertex {i}")
    return errs


def gate2_errors(case: dict, row: dict | None = None) -> list[str]:
    errs = []
    L, W = case["L"], case["W"]
    if W not in ALLOWED_W:
        errs.append(f"W={W} not a factory roll width {ALLOWED_W}")
    if L not in ALLOWED_L:
        errs.append(f"L={L} not a factory length {ALLOWED_L}")
    ka = kit_area(case)
    if not (math.isfinite(ka) and ka > 0):
        errs.append("kit area not finite/positive")
        return errs
    ub = compute_ub(case)
    if not UB_MIN <= ub <= UB_MAX:
        errs.append(f"ub {ub} outside {UB_MIN}..{UB_MAX}")
    for p in case["pieces"]:
        a = piece_area(p)
        if not (math.isfinite(a) and a > 0):
            errs.append(f"{p['id']}: degenerate area")
        w, h = piece_wh(p)
        longest = max(w, h)
        if not PIECE_MIN_MM <= longest <= PIECE_MAX_MM:
            errs.append(f"{p['id']}: longest side {longest:.1f} mm outside {PIECE_MIN_MM:g}-{PIECE_MAX_MM:g}")
        if "vertices" in p and any(not math.isfinite(c) or c < 0 for q in p["vertices"] for c in q):
            errs.append(f"{p['id']}: NaN/negative coordinate")
    if row is not None:
        if (row.get("L"), row.get("W"), row.get("rotation")) != (L, W, case["rotation"]):
            errs.append("manifest L/W/rotation differ from the case file")
        if row.get("ub") != ub:
            errs.append(f"manifest ub {row.get('ub')} != {ub}")
    return errs
