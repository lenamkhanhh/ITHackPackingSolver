#!/usr/bin/env python
"""Build the Mini Real-Garment Suite (nesting problems from real GarmentCode sewing patterns).

Pipeline (deterministic):
  GarmentCode (MetaGarment, graded body yaml, design overrides)
    -> raw spec JSON saved under bench/data/mini_garment/source/        (--garmentcode <dir>)
    -> panel outline (curves flattened, cm -> mm, grain rotation, 10 mm seam allowance)
    -> problem JSON (BTC schema) + bench/splits/mini_garment_manifest.jsonl row.

`--from-source` rebuilds every problem from the saved specs only (no GarmentCode needed).

Conventions (also written into every manifest row):
  * Source: GarmentCode (maria-korosteleva/GarmentCode), commit 3b3c23c, MIT licence.
  * Units: GarmentCode panels are in cm (units_in_meter = 100); x10 -> mm.
  * Grain: 0 deg = sheet X axis. Panel classes:
      body   (torso, skirts, pants, godets, ...)  grain = panel local vertical axis (y), garment top -> +X
      sleeve (sleeve panels, not cuffs)           grain = sleeve length axis (see SLEEVE_AXIS)
      band   (waistband, cuffs, collars, lapels)  grain = long axis of the band
    Rotations are proper (det = +1). Mirroring is never applied: left/right panels are separate
    piece types unless identical up to translation after the grain rotation.
  * Seam allowance 10 mm on every panel: shapely buffer, mitre joins, mitre_limit 2.0.
  * Curves: sampled densely from the exact GarmentCode curve definitions (quadratic / cubic Bezier,
    circle arc), reduced with Douglas-Peucker at CURVE_TOL_MM (<= 0.5 mm chord deviation); after the
    seam allowance the outline is simplified again at COLLINEAR_TOL_MM (<= 0.05 mm).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
from shapely import affinity
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "bench" / "data" / "mini_garment"
SOURCE_DIR = DATA_DIR / "source"
PREVIEW_DIR = DATA_DIR / "previews"
MANIFEST = ROOT / "bench" / "splits" / "mini_garment_manifest.jsonl"

GC_COMMIT = "3b3c23c"
SHEET_W = 1500                # strip width (mm); the length L is per problem (v2: 12000-15000, set in PROBLEMS)
SEAM_MM = 10.0
CM_TO_MM = 10.0
CURVE_TOL_MM = 0.45          # Douglas-Peucker tolerance on densely sampled curves (limit 0.5)
COLLINEAR_TOL_MM = 0.05      # collinear-vertex removal after seam allowance
MAX_VERTS = 150

# ----------------------------------------------------------------------------------------------
# Curve flattening (re-implements pygarment.pattern.core._edge_as_curve without svgpathtools)
# ----------------------------------------------------------------------------------------------


def _rel_to_abs(start, end, rel):
    """pygarment.pattern.utils.rel_to_abs_2d (valid in the y-up panel frame, see module notes)."""
    e = end - start
    perp = np.array([-e[1], e[0]])
    return start + rel[0] * e + rel[1] * perp


def _arc_points(start, end, radius, large_arc, right, n=200):
    """svgpathtools.Arc(start, r+ir, rot=0, large_arc, sweep=not right, end) in the y-down frame
    used by GarmentCode's drawing code (vertices * [1,-1]); returned in the y-up frame."""
    s = np.array([start[0], -start[1]], float)
    e = np.array([end[0], -end[1]], float)
    sweep = not right
    chord = np.linalg.norm(e - s)
    r = max(float(radius), chord / 2.0)  # SVG rule: radius is scaled up if too small
    mid = (s + e) / 2.0
    d = (e - s) / chord
    h = math.sqrt(max(r * r - (chord / 2.0) ** 2, 0.0))
    # SVG F.6.5: centre offset sign = + if large_arc != sweep
    sign = 1.0 if bool(large_arc) != bool(sweep) else -1.0
    normal = np.array([d[1], -d[0]])  # (x1'-x2')/2 side convention below
    # centre = mid + sign*h*perp where perp such that formulas of F.6.5 hold:
    # F.6.5: c' = sign * sqrt(..) * (rx*y1'/ry, -ry*x1'/rx) with (x1',y1') = (s-e)/2
    x1p, y1p = (s - e) / 2.0
    cprime = sign * h * np.array([y1p, -x1p]) / (chord / 2.0)
    centre = cprime + mid
    a0 = math.atan2(s[1] - centre[1], s[0] - centre[0])
    a1 = math.atan2(e[1] - centre[1], e[0] - centre[0])
    da = a1 - a0
    if sweep and da < 0:
        da += 2 * math.pi
    elif (not sweep) and da > 0:
        da -= 2 * math.pi
    t = np.linspace(0.0, 1.0, n + 1)
    ang = a0 + da * t
    pts = np.stack([centre[0] + r * np.cos(ang), centre[1] + r * np.sin(ang)], axis=1)
    pts[:, 1] *= -1.0
    del normal
    return pts


def edge_points(vertices, edge, n=200):
    """Dense polyline (y-up, cm) of one panel edge, endpoints included."""
    s = np.asarray(vertices[edge["endpoints"][0]], float)
    e = np.asarray(vertices[edge["endpoints"][1]], float)
    cur = edge.get("curvature")
    if cur is None:
        return np.array([s, e])
    t = np.linspace(0.0, 1.0, n + 1)[:, None]
    if isinstance(cur, list) or cur.get("type") == "quadratic":
        rel = cur if isinstance(cur, list) else cur["params"][0]
        c = _rel_to_abs(s, e, rel)
        return (1 - t) ** 2 * s + 2 * (1 - t) * t * c + t ** 2 * e
    if cur["type"] == "cubic":
        c1, c2 = (_rel_to_abs(s, e, p) for p in cur["params"])
        return (1 - t) ** 3 * s + 3 * (1 - t) ** 2 * t * c1 + 3 * (1 - t) * t ** 2 * c2 + t ** 3 * e
    if cur["type"] == "circle":
        radius, large_arc, right = cur["params"]
        return _arc_points(s, e, radius, large_arc, right, n)
    raise NotImplementedError(f"curvature type {cur['type']}")


def _dp(points: np.ndarray, tol: float) -> np.ndarray:
    """Douglas-Peucker on an open polyline (endpoints kept)."""
    from shapely.geometry import LineString
    if len(points) <= 2:
        return points
    line = LineString(points).simplify(tol, preserve_topology=False)
    return np.asarray(line.coords)


def panel_outline_cm(panel: dict) -> np.ndarray:
    """Closed panel outline (y-up, cm, no repeated closing vertex) following the edge loop."""
    verts = np.asarray(panel["vertices"], float)
    out = []
    for edge in panel["edges"]:
        pts = edge_points(verts, edge)
        if len(pts) > 2:
            pts = _dp(pts, CURVE_TOL_MM / CM_TO_MM)
        out.extend(pts[:-1].tolist())
    return np.asarray(out, float)


# ----------------------------------------------------------------------------------------------
# Grain handling
# ----------------------------------------------------------------------------------------------

BAND_WORDS = ("cuff", "wb_", "band", "collar", "lapel", "hood")


def panel_class(name: str) -> str:
    low = name.lower()
    if any(w in low for w in BAND_WORDS):
        return "band"
    if "sleeve" in low:
        return "sleeve"
    return "body"


# Sleeve panels are modelled along their local x axis (verified in the preview loop):
SLEEVE_AXIS = "x"


def grain_rotation_deg(cls: str, pts: np.ndarray) -> float:
    """Proper rotation (deg, CCW) that puts the grain axis on +X. Garment top / cuff-to-cap sense is
    taken as the local +y (body) or +x (sleeve) direction mapped to +X."""
    w = np.ptp(pts[:, 0])
    h = np.ptp(pts[:, 1])
    if cls == "body":
        axis = "y"
    elif cls == "sleeve":
        axis = SLEEVE_AXIS
    else:
        axis = "x" if w >= h else "y"
    return 0.0 if axis == "x" else -90.0


def to_piece_polygon(panel: dict, name: str) -> tuple[Polygon, dict]:
    pts = panel_outline_cm(panel) * CM_TO_MM
    cls = panel_class(name)
    rot = grain_rotation_deg(cls, pts)
    poly = Polygon(pts)
    if not poly.is_valid:
        poly = poly.buffer(0)
    poly = affinity.rotate(poly, rot, origin=(0, 0))
    poly = poly.buffer(SEAM_MM, join_style=2, mitre_limit=2.0)
    if poly.geom_type != "Polygon":
        poly = max(poly.geoms, key=lambda g: g.area)
    poly = poly.simplify(COLLINEAR_TOL_MM, preserve_topology=True)
    poly = orient(poly, 1.0)
    poly = _cap_vertices(_drop_short_edges(poly))
    minx, miny, _, _ = poly.bounds
    poly = affinity.translate(poly, -minx, -miny)
    coords = [[round(x, 4), round(y, 4)] for x, y in list(poly.exterior.coords)[:-1]]
    return Polygon(coords), {"class": cls, "grain_rot_deg": rot}


def _drop_short_edges(poly: Polygon, min_len: float = 0.15) -> Polygon:
    """Remove vertices that create edges shorter than min_len mm (tiny DP/buffer artefacts)."""
    pts = [tuple(c) for c in list(poly.exterior.coords)[:-1]]
    changed = True
    while changed and len(pts) > 3:
        changed = False
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            if math.hypot(a[0] - b[0], a[1] - b[1]) < min_len:
                del pts[(i + 1) % len(pts)]
                changed = True
                break
    out = Polygon(pts)
    return out if out.is_valid and out.area > 0.99 * poly.area else poly


def _cap_vertices(poly: Polygon) -> Polygon:
    """Keep <= MAX_VERTS vertices by growing the simplification tolerance (still <= 0.5 mm total)."""
    tol = COLLINEAR_TOL_MM
    while len(poly.exterior.coords) - 1 > MAX_VERTS and tol < 0.25:
        tol *= 1.5
        poly = orient(poly.simplify(tol, preserve_topology=True), 1.0)
    return poly


def canon_key(poly: Polygon) -> tuple:
    """Translation-only identity key: coordinates rounded to 0.01 mm after normalising to bbox origin,
    starting from the lexicographically smallest vertex."""
    c = [(round(x, 2), round(y, 2)) for x, y in list(poly.exterior.coords)[:-1]]
    i = min(range(len(c)), key=lambda k: c[k])
    return tuple(c[i:] + c[:i])


# ----------------------------------------------------------------------------------------------
# Body grading
# ----------------------------------------------------------------------------------------------

# Size chart (cm), step per size from M, in the style of EN 13402-3 / ASTM D5585 women's grading
# (bust/waist/hip +-4 cm per size step, height +-3 cm, arm length +-1 cm, shoulder +-1 cm, neck +-0.5 cm...).
SIZES = ["S", "M", "L", "XL"]
SIZE_STEP = {"S": -1, "M": 0, "L": 1, "XL": 2}
GRADE_PER_STEP = {
    "bust": 4.0, "underbust": 3.0, "waist": 4.0, "hips": 4.0, "leg_circ": 2.0,
    "height": 3.0, "arm_length": 1.0, "shoulder_w": 1.0, "neck_w": 0.5, "back_width": 1.0,
    "waist_back_width": 1.0, "hip_back_width": 1.0, "wrist": 0.5,
    "waist_line": 0.8, "bust_line": 0.5, "hips_line": 0.3, "armscye_depth": 0.4,
    "waist_over_bust_line": 0.6, "vert_bust_line": 0.4, "bust_points": 0.3, "bum_points": 0.3,
}


def graded_body(base: dict, size: str) -> dict:
    out = dict(base)
    k = SIZE_STEP[size]
    for key, step in GRADE_PER_STEP.items():
        if key in out:
            out[key] = round(float(out[key]) + k * step, 4)
    return out


# ----------------------------------------------------------------------------------------------
# GarmentCode wrapper (only used with --garmentcode)
# ----------------------------------------------------------------------------------------------


def generate_spec(gc_dir: Path, body_params: dict, meta: tuple, overrides: dict, name: str) -> dict:
    sys.path.insert(0, str(gc_dir))
    cwd = os.getcwd()
    os.chdir(gc_dir)
    try:
        import yaml
        from assets.bodies.body_params import BodyParameters
        from assets.garment_programs.meta_garment import MetaGarment

        design = yaml.safe_load(open(gc_dir / "assets/design_params/default.yaml", encoding="utf-8"))["design"]
        design["meta"]["upper"]["v"], design["meta"]["wb"]["v"], design["meta"]["bottom"]["v"] = meta
        for key, val in overrides.items():
            node = design
            parts = key.split(".")
            for q in parts[:-1]:
                node = node[q]
            node[parts[-1]]["v"] = val
        tmp = gc_dir.parent / "mg_body_tmp.yaml"
        tmp.write_text("body:\n" + "".join(f"  {k}: {v}\n" for k, v in body_params.items()), encoding="utf-8")
        body = BodyParameters(str(tmp))
        pat = MetaGarment(name, body, design).assembly()
        spec = pat.pattern
        panels = {}
        for pname, p in spec["panels"].items():
            panels[pname] = {
                "vertices": np.asarray(p["vertices"], float).tolist(),
                "edges": json.loads(json.dumps(p["edges"], default=_json_default)),
                "translation": np.asarray(p["translation"], float).tolist(),
                "rotation": np.asarray(p["rotation"], float).tolist(),
            }
        return {
            "garmentcode_commit": GC_COMMIT,
            "units_in_meter": pat.properties.get("units_in_meter", 100),
            "meta": {"upper": meta[0], "wb": meta[1], "bottom": meta[2]},
            "design_overrides": overrides,
            "body_params": body_params,
            "panels": panels,
        }
    finally:
        os.chdir(cwd)
        sys.path.remove(str(gc_dir))


def _json_default(o):
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


# ----------------------------------------------------------------------------------------------
# Suite definition
# ----------------------------------------------------------------------------------------------

_LS = {"sleeve.sleeveless": False, "sleeve.length": 1.0, "sleeve.cuff.type": "CuffBand"}
_TEE = {"sleeve.sleeveless": False, "sleeve.length": 0.3}
_CF = {"sleeve.sleeveless": False, "sleeve.length": 0.25, "sleeve.cuff.type": "CuffBand", "shirt.length": 0.5,
       "sleeve.cuff.cuff_len": 0.05}


def _LVL(base, level, n, length=0.22):
    return {"levels-skirt.base": base, "levels-skirt.level": level, "levels-skirt.num_levels": n,
            "levels-skirt.length": length, "levels-skirt.base_length_frac": 0.65}


# Round 2 (v2): group B keeps real adult garment lengths (shirt.length 1.5 -> torso ~600-630 mm, no squashing).
GARMENTS: dict = {
    # --- group A (unchanged garment programs from v1; only the sheet changes) ---
    "trousers": {"body": "mean_female", "meta": (None, None, "Pants"), "overrides": {"pants.length": 0.9}},
    "jeans_slim": {"body": "f_smpl_average_A40", "meta": (None, "StraightWB", "Pants"),
                   "overrides": {"pants.length": 0.9, "pants.flare": 0.6}},
    "shirt_ls": {"body": "f_smpl_average_A40", "meta": ("Shirt", None, None),
                 "overrides": {**_LS, "shirt.length": 1.6, "sleeve.length": 0.85}},
    "dress_fitted": {"body": "f_smpl_average_A40", "meta": ("FittedShirt", "FittedWB", "PencilSkirt"),
                     "overrides": {"sleeve.sleeveless": True, "pencil-skirt.length": 0.7}},
    "pants_bootcut": {"body": "mean_all", "meta": (None, "StraightWB", "Pants"),
                      "overrides": {"pants.length": 0.85, "pants.flare": 1.0}},
    "shirt_male": {"body": "m_smpl_average_A40", "meta": ("Shirt", None, None),
                   "overrides": {**_LS, "shirt.length": 1.3, "sleeve.length": 0.6}},
    # --- group B (full adult lengths) ---
    "tee": {"body": "mean_female", "meta": ("Shirt", None, None), "overrides": {**_TEE, "shirt.length": 1.5}},
    "tank": {"body": "mean_female", "meta": ("Shirt", None, None),
             "overrides": {"sleeve.sleeveless": True, "shirt.length": 1.45}},
    "skirt_circle": {"body": "mean_female", "meta": (None, None, "SkirtCircle"),
                     "overrides": {"flare-skirt.length": 0.4, "flare-skirt.suns": 0.3}},
    "shorts": {"body": "mean_female", "meta": (None, None, "Pants"), "overrides": {"pants.length": 0.27}},
    "tee_crop": {"body": "mean_female", "meta": ("Shirt", None, None),
                 "overrides": {"shirt.length": 1.15, "sleeve.sleeveless": False, "sleeve.length": 0.2,
                               "sleeve.armhole_shape": "ArmholeSquare"}},
    "top_strapless": {"body": "mean_female", "meta": ("Shirt", None, None),
                      "overrides": {"shirt.length": 1.45, "shirt.strapless": True, "sleeve.armhole_shape": "ArmholeAngle"}},
    # --- group C: 3 deepest-concave tiered-skirt kits kept from v1 + 3 new structures without ring skirts ---
    "kit_hood_levels": {"body": "f_smpl_average_A40", "meta": ("Shirt", "StraightWB", "SkirtLevels"),
                        "overrides": {**_CF, "collar.component.style": "Hood2Panels", **_LVL("Skirt2", "AsymmSkirtCircle", 3)}},
    "kit_fitted_asym": {"body": "f_smpl_average_A40", "meta": ("FittedShirt", "FittedWB", "SkirtLevels"),
                        "overrides": {**_CF, "sleeve.length": 0.15, "collar.component.style": "SimpleLapel",
                                      **_LVL("AsymmSkirtCircle", "AsymmSkirtCircle", 2, 0.05), "levels-skirt.base_length_frac": 0.95}},
    "kit_turtle_levels": {"body": "f_smpl_average_A40", "meta": ("Shirt", "StraightWB", "SkirtLevels"),
                          "overrides": {**_CF, "collar.component.style": "Turtle", **_LVL("Skirt2", "AsymmSkirtCircle", 3, 0.21)}},
    "kit_jumpsuit": {"body": "f_smpl_average_A40", "meta": ("FittedShirt", "FittedWB", "Pants"),
                     "overrides": {**_CF, "sleeve.length": 0.3, "collar.component.style": "SimpleLapel",
                                   "pants.length": 0.55, "pants.flare": 0.8}},
    "kit_coat_pants": {"body": "f_smpl_average_A40", "meta": ("Shirt", "StraightWB", "Pants"),
                       "overrides": {**_LS, "shirt.length": 1.5, "sleeve.length": 0.4,
                                     "collar.component.style": "SimpleLapel", "pants.length": 0.3, "pants.flare": 1.0}},
    "kit_dress_panels": {"body": "f_smpl_average_A40", "meta": ("FittedShirt", "FittedWB", "SkirtManyPanels"),
                         "overrides": {**_CF, "sleeve.length": 0.2, "collar.component.style": "SimpleLapel",
                                       "flare-skirt.length": 0.2}},
}


def _p(pid, group, garment, items, L):
    return {"id": pid, "group": group, "garment": garment, "items": items, "L": L}


_BUN3 = lambda g: [(g, "S", 1), (g, "M", 1), (g, "L", 1)]
_BUN4 = lambda g: [(g, "S", 1), (g, "M", 2), (g, "L", 1)]

PROBLEMS: list = [
    _p("mg_A01_trousers_f_v2", "A", "trousers", [("trousers", "M", 1)], 12000),
    _p("mg_A02_jeans_slim_v2", "A", "slim jeans with waistband", [("jeans_slim", "M", 1)], 12000),
    _p("mg_A03_shirt_ls_f_v2", "A", "long-sleeve shirt", [("shirt_ls", "M", 1)], 12000),
    _p("mg_A04_dress_fitted_v2", "A", "long fitted dress", [("dress_fitted", "M", 1)], 12000),
    _p("mg_A05_pants_bootcut_v2", "A", "pants with waistband", [("pants_bootcut", "M", 1)], 12000),
    _p("mg_A06_shirt_ls_m_v2", "A", "long-sleeve shirt (male body)", [("shirt_male", "M", 1)], 12000),
    _p("mg_B01_tee_SMLx_v2", "B", "full-length t-shirt", _BUN3("tee"), 13000),
    _p("mg_B02_tank_SMMLx_v2", "B", "full-length tank top", _BUN4("tank"), 13000),
    _p("mg_B03_circskirt_SMLx_v2", "B", "circle skirt", _BUN3("skirt_circle"), 14000),
    _p("mg_B04_shorts_SMLx_v2", "B", "shorts", _BUN3("shorts"), 12000),
    _p("mg_B05_croptee_SMLx_v2", "B", "square-armhole tee (hip length)", _BUN3("tee_crop"), 12000),
    _p("mg_B06_strapless_SMMLx_v2", "B", "strapless top", _BUN4("top_strapless"), 13200),
    _p("mg_C01_jumpsuit_v2", "C", "jumpsuit: fitted top + lapel + cuffs + waistband + short-leg pants", [("kit_jumpsuit", "S", 1)], 12000),
    _p("mg_C02_coat_pants_v2", "C", "jacket with lapel + cuffs + waistband + trousers", [("kit_coat_pants", "S", 1)], 12000),
    _p("mg_C03_hood_levels_v2", "C", "hooded tee + cuffs + waistband + asym 3-level skirt", [("kit_hood_levels", "M", 1)], 12000),
    _p("mg_C04_fitted_asym_v2", "C", "fitted top + lapel + cuffs + waistband + asym 2-level skirt", [("kit_fitted_asym", "S", 1)], 12000),
    _p("mg_C05_turtle_levels_v2", "C", "turtle tee + cuffs + waistband + asym 3-level skirt", [("kit_turtle_levels", "M", 1)], 12000),
    _p("mg_C06_panel_dress_v2", "C", "multi-panel dress: fitted top + lapel + cuffs + waistband + gored skirt", [("kit_dress_panels", "S", 1)], 12000),
]


def read_body_yaml(path: Path) -> dict:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].rstrip()
        if ":" in line and not line.startswith("body"):
            k, v = line.split(":", 1)
            out[k.strip()] = float(v)
    return out


def source_key(garment: str, size: str) -> str:
    return f"{garment}__{size}"


def ensure_sources(args) -> None:
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    needed = {}
    for prob in PROBLEMS:
        for g, size, _ in prob["items"]:
            needed[(g, size)] = True
    if not args.garmentcode:
        return
    gc_dir = Path(args.garmentcode).resolve()
    base_cache = {}
    for (g, size) in needed:
        gdef = GARMENTS[g]
        base_name = gdef["body"]
        if base_name not in base_cache:
            base_cache[base_name] = read_body_yaml(gc_dir / "assets" / "bodies" / f"{base_name}.yaml")
        body = graded_body(base_cache[base_name], size)
        spec = generate_spec(gc_dir, body, tuple(gdef["meta"]), gdef["overrides"], f"{g}_{size}")
        spec["body_file"] = f"{base_name}.yaml"
        spec["size"] = size
        spec["garment"] = g
        path = SOURCE_DIR / f"{source_key(g, size)}.json"
        path.write_text(json.dumps(spec, indent=1, sort_keys=True), encoding="utf-8")
        print("source", path.name, len(spec["panels"]), "panels")


# ----------------------------------------------------------------------------------------------
# Problem assembly
# ----------------------------------------------------------------------------------------------


def convert_source(key: str, drop: tuple = ()) -> list[dict]:
    spec = json.loads((SOURCE_DIR / f"{key}.json").read_text(encoding="utf-8"))
    assert spec["units_in_meter"] == 100, "unexpected GarmentCode units"
    out = []
    for name in sorted(spec["panels"]):
        if any(d in name for d in drop):
            continue
        poly, info = to_piece_polygon(spec["panels"][name], name)
        out.append({"name": name, "poly": poly, **info})
    return out


def assemble(prob: dict) -> tuple[dict, dict]:
    """-> (problem json, feature/meta dict)"""
    types: list[dict] = []  # {id, poly, quantity, class, merged}
    seen: dict[tuple, dict] = {}
    for g, size, qty in prob["items"]:
        gdef = GARMENTS[g]
        pieces = convert_source(source_key(g, size), tuple(gdef.get("drop", ())))
        prefix = f"{size}_" if prob["group"] == "B" else ""
        for p in pieces:
            key = (prefix, canon_key(p["poly"]))
            if key in seen:
                seen[key]["quantity"] += qty
                seen[key]["merged"].append(p["name"])
            else:
                rec = {"id": prefix + p["name"], "poly": p["poly"], "quantity": qty, "class": p["class"],
                       "merged": [p["name"]], "grain_rot_deg": p["grain_rot_deg"]}
                seen[key] = rec
                types.append(rec)
    problem = {
        "L": prob["L"],
        "W": SHEET_W,
        "pieces": [
            {"id": t["id"], "quantity": t["quantity"],
             "vertices": [[x, y] for x, y in list(t["poly"].exterior.coords)[:-1]]}
            for t in types
        ],
    }
    return problem, {"types": types}


def features(problem: dict, types: list[dict]) -> dict:
    areas, ws, hs, vs, conv = [], [], [], [], []
    for p in problem["pieces"]:
        poly = Polygon(p["vertices"])
        a = poly.area
        areas.append(a)
        x0, y0, x1, y1 = poly.bounds
        ws.append(x1 - x0)
        hs.append(y1 - y0)
        vs.append(len(p["vertices"]))
        conv.append(a / poly.convex_hull.area)
    q = [p["quantity"] for p in problem["pieces"]]
    kit = sum(a * k for a, k in zip(areas, q))
    return {
        "types": len(areas),
        "pieces_per_kit": int(sum(q)),
        "kit_area_mm2": round(kit, 1),
        "L": problem["L"],
        "W": problem["W"],
        "kit_pct": round(100.0 * kit / (problem["L"] * problem["W"]), 3),
        "area_UB_kits": int(problem["L"] * problem["W"] // kit),
        "convexity_min": round(min(conv), 4),
        "vertices_max": int(max(vs)),
        "max_piece_w_mm": round(max(ws), 1),
        "max_piece_h_mm": round(max(hs), 1),
        "area_ratio": round(max(areas) / min(areas), 2),
    }


def main_body_len(types: list[dict]) -> float | None:
    """Grain-axis (sheet X) extent in mm of the largest torso/bodice piece (panel names containing
    'torso'); None for garments without a top (trousers, skirts). Used by validator Gate 2b."""
    best = None
    for t in types:
        if any("torso" in m for m in t["merged"]):
            x0, _, x1, _ = t["poly"].bounds
            if best is None or t["poly"].area > best[0]:
                best = (t["poly"].area, x1 - x0)
    return None if best is None else round(best[1], 1)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def provenance(prob: dict) -> dict:
    srcs = []
    for g, size, qty in prob["items"]:
        spec = json.loads((SOURCE_DIR / f"{source_key(g, size)}.json").read_text(encoding="utf-8"))
        srcs.append({
            "garment": g, "size": size, "quantity_in_kit": qty,
            "source_spec": f"bench/data/mini_garment/source/{source_key(g, size)}.json",
            "garment_program": spec["meta"], "design_overrides": spec["design_overrides"],
            "body_file": spec["body_file"], "body_graded_measurements_cm": spec["body_params"],
        })
    return {
        "source": "GarmentCode", "repo": "https://github.com/maria-korosteleva/GarmentCode",
        "commit": GC_COMMIT, "licence": "MIT",
        "reference": "Korosteleva & Sorkine-Hornung, GarmentCode (SIGGRAPH Asia 2023); GarmentCodeData v2 (ECCV 2024)",
        "components": srcs,
        "units": "GarmentCode cm (units_in_meter=100) x10 -> mm",
        "seam_allowance_mm": SEAM_MM, "seam_allowance_method": "shapely buffer, join_style=mitre, mitre_limit=2.0",
        "grain": "0 deg = sheet +X. body panels: local vertical axis (garment top -> +X); sleeves: sleeve "
                 f"length axis (local {SLEEVE_AXIS}); bands (waistband, cuffs, collars, lapels): long axis. "
                 "Proper rotations only, no mirroring; left/right merged only if identical up to translation.",
        "curve_tolerance_mm": {"flatten_max_chord_dev": CURVE_TOL_MM, "collinear_drop": COLLINEAR_TOL_MM},
        "size_chart_cm_per_size_step": GRADE_PER_STEP,
        "size_step_index": SIZE_STEP,
        "size_chart_convention": "linear grading from base body, EN 13402-3 / ASTM D5585-style steps "
                                 "(bust/waist/hips +-4 cm per size, height +-3 cm, arm +-1 cm)",
    }


def build(args) -> int:
    ensure_sources(args)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    old = {}
    if MANIFEST.exists():
        for line in MANIFEST.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                old[row["id"]] = row
    rows = []
    for prob in PROBLEMS:
        problem, meta = assemble(prob)
        path = DATA_DIR / f"{prob['id']}.json"
        path.write_text(json.dumps(problem, separators=(",", ":")), encoding="utf-8")
        feats = features(problem, meta["types"])
        sha = sha256_file(path)
        prev = old.get(prob["id"], {})
        gates = prev.get("gates", {}) if prev.get("sha256") == sha else {}
        rows.append({
            "id": prob["id"], "group": prob["group"], "garment": prob["garment"],
            "sizes": "+".join(f"{q}x{s}" for _, s, q in prob["items"]),
            "file": f"bench/data/mini_garment/{prob['id']}.json", "sha256": sha,
            "L": problem["L"], "W": problem["W"], "ub": feats["area_UB_kits"],
            "main_body_len_mm": main_body_len(meta["types"]),
            # reason string only for a really short real-world top (croptop / tank); None = no exemption
            "exempt_short_top": prob.get("exempt_short_top"),
            "features": feats,
            "piece_classes": {t["id"]: {"class": t["class"], "merged": t["merged"]} for t in meta["types"]},
            "metadata": provenance(prob),
            "gates": gates,
        })
        print(f"{prob['id']:28s} types={feats['types']:2d} n={feats['pieces_per_kit']:2d} kit={feats['kit_pct']:6.2f}% "
              f"conv={feats['convexity_min']:.2f} vmax={feats['vertices_max']:3d} UB={feats['area_UB_kits']}")
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--garmentcode", help="GarmentCode clone dir (regenerates source specs)")
    ap.add_argument("--from-source", action="store_true", help="rebuild from saved source specs only")
    args = ap.parse_args()
    if not args.garmentcode and not args.from_source:
        ap.error("pass --garmentcode <dir> or --from-source")
    return build(args)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main())

