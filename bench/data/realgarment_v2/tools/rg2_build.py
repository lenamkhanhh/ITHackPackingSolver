#!/usr/bin/env python
"""Build RealGarment v2 (bench/data/realgarment_v2/): case JSON files + manifest.json.

    python bench/data/realgarment_v2/tools/rg2_build.py

Three families, all deterministic (no random numbers):

  rg  RealGarment-100 core. The 28 traced base patterns (RealGarment-100/Individual-18, read only) are
      cleaned (needle spikes / collinear vertices removed), turned so the grainline runs along the roll
      (sheet X), graded with RG-100's own per-case factors (fixing the swapped length/width axes on the
      garments that were drawn sideways), the real_073 type overflow is fixed by merging two small traced
      mirror pairs per size, and every case gets a factory roll size so that 5 <= ub <= 35.
  fs  Industrial archetypes drafted by FreeSewing 4.10.2 (MIT) from standard body measurements
      (tools/freesewing/export_freesewing.mjs -> source/freesewing/*.json): net seam lines + 10 mm seam
      allowance, cut-on-fold parts opened, mirror pairs kept as separate left/right types.
  up  Upholstery and bag cut lists drafted from stated product dimensions (box cushions with bias welt,
      round chair pads, drum pouf, bucket bag, tote, barrel duffel); circles use the BTC radius format.

Each case file holds exactly {"L", "W", "rotation", "pieces"}; everything else is in manifest.json.
"""
from __future__ import annotations

import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from shapely.geometry import Polygon

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rg2_common as C  # noqa: E402
import rg2_geom as G  # noqa: E402

RG100 = C.ROOT / "RealGarment-100"
BASE_DIR = RG100 / "Individual-18"
FS_SRC = C.DATA_DIR / "source" / "freesewing"

SA_MM = 10.0            # seam allowance added to FreeSewing net outlines (standard 1 cm)
FLATTEN_TOL = 0.1       # Bezier flattening tolerance (mm)
SIMPLIFY_TOL = 0.3      # Douglas-Peucker tolerance after offsetting (mm)
STRIP_ASPECT = 4.0      # pieces at least 4x longer than wide are strips: grain along their long side
UB_GOAL = 10            # prefer the shortest roll that gives at least this many kits
MAX_SHEET_PIECES = 600  # ... unless the sheet would then hold more than this many pieces

# Grading table of RealGarment-100 (README section 2): (width factor, length factor) vs size M.
RG_GRADE = {"XS": (0.88, 0.94), "S": (0.94, 0.97), "M": (1.00, 1.00), "L": (1.06, 1.03),
            "XL": (1.12, 1.06), "XXL": (1.18, 1.09)}
# Base garments whose RG-100 drawing already has the grain horizontal (sheet X); all others were drawn
# with the grain vertical (checked on the overlay proofs in RealGarment-100/Individual-18/overlays).
RG_HORIZONTAL = {"dress_midi", "jeans_men_a0"}
# Inside the sideways dress drawing the sleeve (piece5) and the small piece4 are drawn upright.
RG_PIECE_VERTICAL = {("dress_midi", "piece4"), ("dress_midi", "piece5")}
# Hat: circle crown + curved bands with no grainline in the drawing; kept as drawn, RG-100 grading.
RG_AS_DRAWN = {"bucket_hat"}
# real_073 fix: two small traced mirror pairs per size are merged into quantity-2 types (same
# convention RG-100 already uses for every other paired piece). Errors 2.9 / 3.2 mm (tracing noise).
RG_MERGE = {"denim_jacket_full": [("piece7", "piece8"), ("piece9", "piece10")]}
# Rejected at Gate 3 (visual check of previews/): the traced outlines follow annotation lines, so the
# pieces carry ragged edges, stray appendages and 10-16 % staircase vertices. Kept out of v2.
RG_EXCLUDE = {
    "jeans_men_a0": "tracing noise: ragged outlines, appendages from annotation lines, 9.7 % staircase vertices",
    "denim_jacket": "tracing noise: ragged outlines, appendages from annotation lines, 15.9 % staircase vertices",
}
# Pixel staircases (5-10 mm steps) on curved edges, smoothed by local corner cutting (see rg2_geom).
RG_SMOOTH = {"shirt_raglan", "tshirt_basic", "dress_shirt_ls"}
# Pieces at least this many times longer than wide (waistbands, collars, cuffs, yokes, plackets) are laid
# with the long side on the straight grain, the usual cut for bands; others follow the drawing's grain.
BAND_ASPECT = 2.5
# Pieces drawn sideways that are not bands: the long t-shirt sleeve of img_04 (cap to hem along x).
RG_LONG_AXIS = {("tshirt_basic", "piece1")}

RG_FABRIC = {
    "jeans_classic": "denim", "jeans_men_a0": "denim", "jeans_women": "denim", "denim_jacket": "denim",
    "denim_jacket_full": "denim", "cropped_denim_jacket": "denim", "real_denim_table": "denim",
    "aurora_wide_jean": "denim", "flare_jeans": "denim", "blazer_women": "suiting",
    "trousers_dress": "suiting", "mens_pants_classic": "suiting", "wide_leg_pants": "suiting",
    "vest_chaleco": "suiting", "shirt_raglan": "shirting", "shirt_short_sleeve": "shirting",
    "dress_shirt_ls": "shirting", "shirt_long_L": "shirting", "mens_shirt_M": "shirting",
    "camisa_4sizes": "shirting", "tshirt_basic": "jersey", "tshirt_uniform": "jersey",
    "dress_midi": "woven", "casual_shorts": "twill", "cargo_pants": "twill", "field_jacket": "twill",
    "jogger_pants": "fleece", "bucket_hat": "hat_twill",
}
# Roll widths per fabric, in order of preference (all inside the allowed set).
FABRIC_W = {
    "denim": (1500, 1450), "suiting": (1500, 1450), "shirting": (1450, 1500, 1100),
    "jersey": (1800, 1600), "fleece": (1800, 1600), "woven": (1450, 1500), "twill": (1500, 1600),
    "hat_twill": (1100, 1450), "workwear": (1600, 1500), "lycra": (1600, 1800), "swim": (1450, 1500),
    "coating": (1500, 1450), "upholstery": (1450, 1500), "canvas": (1500, 1100), "leather_pu": (1100, 1450),
    "tweed": (1500, 1450),
}
FS_SIZE = {  # FreeSewing model -> size label (2-inch grading steps of the FreeSewing models)
    "cisMaleAdult": {"34": "XS", "36": "S", "38": "M", "40": "L", "42": "XL", "44": "XXL"},
    "cisFemaleAdult": {"30": "XS", "32": "S", "34": "M", "36": "L", "38": "XL", "40": "XXL"},
}


@dataclass
class Pc:
    pid: str
    qty: int
    verts: list | None = None
    radius: int | None = None
    cls: str = "panel"


@dataclass
class Case:
    family: str
    garment: str
    category: str
    archetype: str
    rotation: str
    fabric: str
    sizes: list
    pieces: list
    source: dict
    notes: list = field(default_factory=list)
    ratio: str = ""


# ------------------------------------------------------------------------------------------------
# Small helpers
# ------------------------------------------------------------------------------------------------


def is_strip(pts) -> bool:
    return G.min_rect_aspect(pts) >= STRIP_ASPECT


def strip_turn(pts) -> float:
    """Quarter turn that lays a strip's long side along X."""
    w, h = G.bbox_wh(pts)
    return -90.0 if h > w else 0.0


def finalize_poly(poly_or_pts, simplify=True) -> list:
    poly = poly_or_pts if isinstance(poly_or_pts, Polygon) else Polygon(poly_or_pts)
    if simplify:
        pts = G.simplify_ring(poly, SIMPLIFY_TOL)
    else:
        pts = G.remove_collinear(list(poly.exterior.coords)[:-1])
    return G.finalize(pts)


def add_pair(out: list, pid: str, verts: list, n_pairs: int, cls: str, notes: list):
    """A face-to-face cut pair: left + mirrored right type, merged when the piece is mirror symmetric."""
    if G.mirror_symmetric(verts, tol=0.5):
        out.append(Pc(pid, 2 * n_pairs, verts, cls=cls))
    else:
        out.append(Pc(pid + "_L", n_pairs, verts, cls=cls))
        out.append(Pc(pid + "_R", n_pairs, G.finalize(G.mirror_y(verts)), cls=cls))


# ------------------------------------------------------------------------------------------------
# Family rg: RealGarment-100 base patterns
# ------------------------------------------------------------------------------------------------

_RG_BASE_CACHE: dict = {}


def rg_base(garment: str) -> dict:
    if garment not in _RG_BASE_CACHE:
        f = next(BASE_DIR.glob(f"img_*_{garment}_M_rot*.json"))
        d = json.loads(f.read_text(encoding="utf-8"))
        cleaned = []
        stats = {"spike_vertices_removed": 0, "collinear_vertices_removed": 0}
        for p in d["pieces"]:
            if "radius" in p:
                cleaned.append(dict(p))
                continue
            v0 = [tuple(q) for q in p["vertices"]]
            v1 = G.remove_collinear(v0, eps=0.01)
            stats["collinear_vertices_removed"] += len(v0) - len(v1)
            v2, k = G.despike(v1, C.SPIKE_DEG)
            stats["spike_vertices_removed"] += k
            v3 = G.remove_collinear(v2, eps=0.01)
            stats["collinear_vertices_removed"] += len(v2) - len(v3)
            if garment in RG_SMOOTH:
                sm = G.smooth_short_runs(v3, 25.0, 9.0)
                v4 = G.simplify_ring(G.polygon(sm), 0.4)
                dev = Polygon(v3).exterior.hausdorff_distance(Polygon(v4).exterior)
                stats["smoothed_max_dev_mm"] = round(max(stats.get("smoothed_max_dev_mm", 0.0), dev), 2)
                v3 = v4
            w, h = G.bbox_wh(v3)
            long_axis = max(w, h) / min(w, h) >= BAND_ASPECT or (garment, p["id"]) in RG_LONG_AXIS
            cleaned.append({"id": p["id"], "quantity": p["quantity"], "vertices": v3,
                            "strip": is_strip(v3), "long_axis": long_axis})
        _RG_BASE_CACHE[garment] = {"file": f.relative_to(C.ROOT).as_posix(), "pieces": cleaned,
                                   "stats": stats}
    return _RG_BASE_CACHE[garment]


def rg_case_factors(case_file: Path, garment: str) -> dict:
    """Per-size (fx, fy) image-frame factors used by RG-100 for one of its cases (exact, per bbox)."""
    d = json.loads(case_file.read_text(encoding="utf-8"))
    base = json.loads(next(BASE_DIR.glob(f"img_*_{garment}_M_rot*.json")).read_text(encoding="utf-8"))
    nb = len(base["pieces"])
    j = next(i for i, p in enumerate(base["pieces"]) if "vertices" in p)
    bw, bh = G.bbox_wh(base["pieces"][j]["vertices"])
    out = []
    for k in range(len(d["pieces"]) // nb):
        cw, ch = G.bbox_wh(d["pieces"][k * nb + j]["vertices"])
        out.append((cw / bw, ch / bh))
    return out


def rg_kit(garment: str, fx: float, fy: float) -> tuple[list, list]:
    """One garment in one size. fx/fy = RG-100 image-frame factors (fx: width, fy: length)."""
    base = rg_base(garment)
    horizontal = garment in RG_HORIZONTAL
    merge = {b: a for a, b in RG_MERGE.get(garment, [])}
    merged_into = {a for a, _ in RG_MERGE.get(garment, [])}
    out, notes = [], []
    for p in base["pieces"]:
        if p["id"] in merge:
            continue
        qty = p["quantity"] + (1 if p["id"] in merged_into else 0)
        if "radius" in p:
            out.append(Pc(p["id"], qty, radius=int(round(p["radius"] * (fx + fy) / 2.0)), cls="circle"))
            continue
        v = p["vertices"]
        cls = "strip" if p["strip"] else "panel"
        sideways_drawing = horizontal and (garment, p["id"]) not in RG_PIECE_VERTICAL
        # grading in the drawing frame: RG-100 put the width factor on image x and the length factor on
        # image y; for garments drawn sideways the garment length is image x, so the factors are swapped
        pts = [(x * fy, y * fx) for x, y in v] if sideways_drawing else [(x * fx, y * fy) for x, y in v]
        if p["long_axis"]:
            pts = G.rotate_pts(pts, strip_turn(pts))   # bands, collars, cuffs, yokes, long panels
        elif garment in RG_AS_DRAWN or sideways_drawing:
            pass                                       # grain already along image x / no grain drawn
        else:
            pts = G.rotate_pts(pts, -90.0)             # grainline drawn vertical -> along the roll
        pts, _ = G.despike(pts, C.SPIKE_DEG + 0.5)  # anisotropic grading can sharpen a traced corner
        out.append(Pc(p["id"], qty, G.finalize(pts), cls=cls))
    return out, notes


def rg_rename(pieces: list, size: str) -> list:
    return [Pc(f"{size}_{p.pid.replace('piece', 'p')}", p.qty, p.verts, p.radius, p.cls) for p in pieces]


# ------------------------------------------------------------------------------------------------
# Family fs: FreeSewing exports
# ------------------------------------------------------------------------------------------------

# part -> (how, n): fold = open the cut-on-fold half, n copies; pair = n face-to-face pairs (left + mirrored
# right); same = n identical copies. Main-fabric parts only, per the design's cutting instructions on
# freesewing.eu (lining / canvas / interfacing parts are separate markers and are left out).
FS_PARTS = {
    "hugo": {"hugo.front": ("fold", 1), "hugo.back": ("fold", 1), "hugo.sleeve": ("pair", 1),
             "hugo.pocket": ("fold", 1), "hugo.pocketFacing": ("pair", 1),
             "library.hoodSide": ("pair", 2), "library.hoodCenter": ("pair", 1),
             "hugo.neckBinding": ("same", 1), "hugo.cuff": ("same", 2), "hugo.waistband": ("same", 1)},
    "jaeger": {"jaeger.front": ("pair", 1), "jaeger.frontFacing": ("pair", 1), "jaeger.back": ("pair", 1),
               "jaeger.side": ("pair", 1), "jaeger.topsleeve": ("pair", 1), "jaeger.undersleeve": ("pair", 1),
               "jaeger.collar": ("same", 1), "jaeger.collarStand": ("same", 1), "jaeger.pocket": ("pair", 1),
               "jaeger.chestPocketWelt": ("same", 1)},
    "carlton": {"carlton.front": ("pair", 1), "carlton.frontFacing": ("pair", 1), "carlton.back": ("pair", 1),
                "carlton.topsleeve": ("pair", 1), "carlton.undersleeve": ("pair", 1), "carlton.tail": ("pair", 1),
                "carlton.belt": ("pair", 2), "carlton.collarStand": ("pair", 1), "carlton.collar": ("fold", 2),
                "carlton.cuffFacing": ("pair", 1), "carlton.pocket": ("pair", 1),
                "carlton.pocketFlap": ("pair", 2), "carlton.chestPocketWelt": ("pair", 1),
                "carlton.innerPocketWelt": ("pair", 1)},
    "sandy": {"sandy.skirt": ("fold", None), "sandy.waistband": ("same", 1)},
    "onyx": {"onyx.front": ("pair", 1), "onyx.back": ("fold", 1), "onyx.raglanSleeve": ("pair", 1),
             "onyx.neckband": ("fold", 1), "onyx.zipperGuard": ("fold", 1), "onyx.crotchGusset": ("fold", 1)},
    "lily": {"lily.back": ("pair", 1), "lily.front": ("pair", 1), "lily.waistband": ("same", 1)},
    "lumina": {"lumina.panel": ("pair", 1), "lumina.leg": ("pair", 1), "lumina.waistband": ("fold", 2),
               "lumina.pocket": ("pair", 1)},
    "bee": {"bee.cup": ("pair", 2), "bee.neckTie": ("same", 2), "bee.bandTie": ("fold", 1)},
    "shin": {"shin.back": ("pair", 1), "shin.front": ("pair", 1), "shin.waistband": ("same", 1)},
    "florent": {"florent.top": ("pair", 1), "florent.side": ("fold", 1), "florent.brimBottom": ("same", 1),
                "florent.brimTop": ("same", 1)},
    "charlie": {"charlie.front": ("pair", 1), "charlie.back": ("pair", 1), "charlie.waistband": ("same", 1),
                "charlie.frontPocketFacing": ("pair", 2), "charlie.backPocketFacing": ("pair", 1),
                "charlie.backPocketWelt": ("pair", 2), "charlie.flyFacing": ("same", 1),
                "charlie.flyExtension": ("fold", 1), "charlie.beltLoops": ("same", 1)},
    "simon": {"simon.back": ("fold", 1), "simon.frontRight": ("same", 1), "simon.frontLeft": ("same", 1),
              "simon.sleeve": ("pair", 1), "simon.yoke": ("pair", 1), "simon.collar": ("pair", 1),
              "simon.collarStand": ("pair", 1), "simon.cuff": ("pair", 2),
              "simon.sleevePlacketOverlap": ("pair", 1), "simon.sleevePlacketUnderlap": ("pair", 1)},
    "teagan": {"teagan.front": ("fold", 1), "teagan.back": ("fold", 1), "teagan.sleeve": ("pair", 1)},
    "wahid": {"wahid.front": ("pair", 1), "wahid.back": ("pair", 1), "wahid.frontFacing": ("pair", 1),
              "wahid.pocketWelt": ("pair", 1), "wahid.pocketFacing": ("pair", 1)},
    "waralee": {"waralee.pants": ("pair", 1), "waralee.strapFront": ("same", 1),
                "waralee.strapBack": ("same", 1)},
    "hortensia": {"hortensia.sidePanel": ("pair", 2), "hortensia.frontPanel": ("pair", 1),
                  "hortensia.bottomPanel": ("same", 2), "hortensia.zipperPanel": ("pair", 1),
                  "hortensia.sidePanelReinforcement": ("pair", 1), "hortensia.strap": ("pair", 1)},
}
FS_SHORT = {  # readable piece ids
    "frontFacing": "facing", "topsleeve": "topslv", "undersleeve": "undslv", "collarStand": "stand",
    "chestPocketWelt": "cwelt", "innerPocketWelt": "iwelt", "pocketFacing": "pktfac", "hoodSide": "hoodsd",
    "hoodCenter": "hoodct", "neckBinding": "neckbd", "waistband": "wband", "raglanSleeve": "sleeve",
    "zipperGuard": "zipgd", "crotchGusset": "gusset", "neckband": "nband", "frontPocketFacing": "fpktfac",
    "backPocketFacing": "bpktfac", "backPocketWelt": "bwelt", "flyFacing": "flyfac", "flyExtension": "flyext",
    "beltLoops": "loops", "frontRight": "frontR", "frontLeft": "frontL", "sleevePlacketOverlap": "plko",
    "sleevePlacketUnderlap": "plku", "pocketWelt": "welt", "pocketFlap": "flap", "cuffFacing": "cufffac",
    "strapFront": "strapF", "strapBack": "strapB", "brimBottom": "brimB", "brimTop": "brimT",
    "sidePanel": "side", "frontPanel": "panel", "bottomPanel": "bottom", "zipperPanel": "zip",
    "sidePanelReinforcement": "sidereinf", "neckTie": "necktie", "bandTie": "bandtie",
}

_FS_CACHE: dict = {}


def fs_record(key: str) -> dict:
    if key not in _FS_CACHE:
        _FS_CACHE[key] = json.loads((FS_SRC / f"{key}.json").read_text(encoding="utf-8"))
    return _FS_CACHE[key]


def fs_outline(part: dict, fold: bool) -> list:
    """Cut outline of one FreeSewing part, grain along +X, top of the garment towards +X."""
    pts = G.flatten_ops(part["seam"], FLATTEN_TOL)
    if fold:
        cof = part["cutlist"]["cutOnFold"]
        pts = G.unfold(pts, (cof[0]["x"], cof[0]["y"]), (cof[1]["x"], cof[1]["y"]))
    poly = G.polygon(pts)
    poly = G.offset_outline(poly, SA_MM)
    pts = [(x, -y) for x, y in poly.exterior.coords[:-1]]   # SVG y-down -> y-up
    grain = (part.get("cutlist") or {}).get("grain")
    if grain is None:
        turn = strip_turn(pts) if is_strip(pts) else -90.0
    else:
        turn = -(float(grain) % 180.0)
        if abs(turn - round(turn)) < 1e-6:
            turn = float(round(turn))
    pts = G.rotate_pts(pts, turn)
    return finalize_poly(Polygon(pts))


def fs_kit(key: str, skirt_panels: int | None = None) -> tuple[list, dict]:
    rec = fs_record(key)
    table = FS_PARTS[rec["design"]]
    by_name = {p["name"]: p for p in rec["parts"]}
    out: list = []
    missing = [n for n in table if n not in by_name]
    if missing:
        raise KeyError(f"{key}: parts missing from export: {missing}")
    for name, (how, n) in table.items():
        part = by_name[name]
        short = name.split(".", 1)[1]
        pid = FS_SHORT.get(short, short)
        if how == "fold":
            if n is None:
                n = int(part["cutlist"]["materials"]["fabric"][0]["cut"])
            verts = fs_outline(part, fold=True)
            out.append(Pc(pid, n, verts, cls="strip" if is_strip(verts) else "panel"))
        elif how == "same":
            verts = fs_outline(part, fold=False)
            out.append(Pc(pid, n, verts, cls="strip" if is_strip(verts) else "panel"))
        elif how == "pair":
            verts = fs_outline(part, fold=False)
            add_pair(out, pid, verts, n, "strip" if is_strip(verts) else "panel", [])
        else:
            raise ValueError(how)
    info = {"design": rec["design"], "version": rec["version"], "model": f"{rec['group']}{rec['size']}",
            "options": rec["options"], "export": (FS_SRC / f"{key}.json").relative_to(C.ROOT).as_posix(),
            "chest_mm": rec["measurements"].get("chest")}
    return out, info


# ------------------------------------------------------------------------------------------------
# Family up: upholstery and bags (drafted from the stated finished dimensions + 10 mm seam allowance)
# ------------------------------------------------------------------------------------------------


def rrect(w: float, h: float, r: float, seg: int = 8) -> list:
    """Rounded rectangle (corner radius r), CCW from the bottom-left corner arc."""
    if r <= 0:
        return [(0, 0), (w, 0), (w, h), (0, h)]
    pts = []
    for cx, cy, a0 in ((w - r, r, -90), (w - r, h - r, 0), (r, h - r, 90), (r, r, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90.0 * k / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return G.dedupe(pts)


def l_cushion(wb: float, d: float, ear: float, ear_d: float, r: float) -> list:
    """L-shaped (half-T) sofa end-seat cushion panel: back width wb, depth d (along X), front ear of
    `ear` mm that sticks out on one side over the front `ear_d` mm; corners rounded by r."""
    poly = Polygon([(0, 0), (d, 0), (d, wb + ear), (d - ear_d, wb + ear), (d - ear_d, wb), (0, wb)])
    rounded = poly.buffer(-r, join_style="round").buffer(r, join_style="round", quad_segs=4)
    return list(rounded.exterior.coords)[:-1]


def bias_strip(length: float, width: float) -> list:
    """Welt-cord strip cut on the true bias: its long side at 45 deg to the grain (sheet X)."""
    pts = [(0, 0), (length, 0), (length + width, width), (width, width)]  # 45-degree ends
    return G.rotate_pts(pts, 45.0)


def annular_sector(r_in: float, r_out: float, deg: float, seg: int = 24) -> list:
    half = math.radians(deg) / 2
    outer = [(r_out * math.sin(-half + 2 * half * k / seg), r_out * math.cos(-half + 2 * half * k / seg))
             for k in range(seg + 1)]
    inner = [(r_in * math.sin(half - 2 * half * k / seg), r_in * math.cos(half - 2 * half * k / seg))
             for k in range(seg + 1)]
    return outer + inner


def up_cases() -> list:
    sa = SA_MM
    cases = []

    def P(pid, qty, pts, cls="panel", grain_turn=0.0):
        pts = G.rotate_pts(pts, grain_turn)
        return Pc(pid, qty, finalize_poly(Polygon(pts), simplify=False), cls=cls)

    # U1 sofa: two L-shaped end-seat box cushions (600 x 600 back, 120 mm front ear, 120 mm deep box),
    # front boxing wraps front + ear + sides, zipper boxing in two halves, bias welt cord 40 mm.
    panel = l_cushion(600 + 2 * sa, 600 + 2 * sa, 120, 200 + sa, 25)
    pcs = []
    add_pair(pcs, "seat", G.finalize(panel), 2, "panel", [])  # top + bottom of a left and a right cushion
    pcs.append(P("boxfront", 2, rrect(720 + 200 + 2 * sa, 120 + 2 * sa, 0), "strip"))  # front + ear return
    pcs.append(P("boxside", 2, rrect(600 + 120 + 2 * sa, 120 + 2 * sa, 0), "strip"))   # inner side + ear step
    pcs.append(P("boxzip", 4, rrect(600 + 2 * sa, 60 + 2 * sa, 0), "strip"))
    pcs.append(P("welt", 4, bias_strip(1250, 40), "strip"))
    cases.append(Case("up", "sofa_l_cushions", "upholstery", "upholstery_box_cushion_bias_welt", "B",
                      "upholstery", ["2-seat"], pcs,
                      {"kind": "drafted", "spec": "2 end-seat L cushions 600x600x120, ear 120x200, welt 40 mm bias"}))

    # U2 four round dining-chair pads: diameter 400, 50 mm box, 4 ties each.
    pcs = [Pc("pad", 8, radius=int(round(200 + sa)), cls="circle"),
           P("boxing", 4, rrect(2 * math.pi * 200 + 2 * sa, 50 + 2 * sa, 0), "strip"),
           P("tie", 16, rrect(380, 60, 0), "strip")]
    cases.append(Case("up", "chair_pads_round", "upholstery", "round_cushion_circle_plus_strips", "Z",
                      "upholstery", ["4 pads"], pcs,
                      {"kind": "drafted", "spec": "4 round chair pads D400 x 50 mm box, 4 ties 380x60 each"}))

    # U3 drum pouf: D500 x 400 mm, 4 side panels, 2 carry handles.
    side_w = 2 * math.pi * 250 / 4 + 2 * sa
    pcs = [Pc("top", 2, radius=int(round(250 + sa)), cls="circle"),
           P("side", 4, rrect(400 + 2 * sa, side_w, 0)),
           P("handle", 2, rrect(260, 70, 10), "strip")]
    cases.append(Case("up", "pouf_drum", "upholstery", "pouf_circle_ends_plus_panels", "S", "upholstery",
                      ["D500"], pcs, {"kind": "drafted", "spec": "drum pouf D500 x H400, 4 side panels, 2 handles"}))

    # U4 PU-leather bucket bag: base D240, flared body (top D300) in two halves, 2 straps, 8 eyelet tabs.
    r_in = 320.0 / (150.0 / 120.0 - 1.0)            # cone development of the flared body
    ang = math.degrees(math.pi * 120.0 / r_in)      # half body = half circumference
    body = Polygon(annular_sector(r_in, r_in + 320.0, ang)).buffer(sa, join_style="mitre")
    body_pts = G.rotate_pts([(x, y) for x, y in body.exterior.coords[:-1]], -90.0)
    pcs = [Pc("base", 2, radius=int(round(120 + sa)), cls="circle"),
           Pc("body", 2, finalize_poly(Polygon(body_pts))),
           P("strap", 2, rrect(600, 40, 8), "strip"),
           P("tab", 8, rrect(80, 60, 12)),
           P("pocket", 1, rrect(200, 160, 15))]
    cases.append(Case("up", "bucket_bag", "bag", "leather_bag_circle_base_tiny_tabs", "B", "leather_pu",
                      ["one size"], pcs,
                      {"kind": "drafted", "spec": "bucket bag base D240, top D300, H320; straps 600x40; 8 tabs 80x60"}))

    # U5 canvas tote: 420 x 380 panels (rounded bottom), one-piece gusset, 2 handles, slip pocket, D-ring tabs.
    pcs = [P("panel", 2, rrect(380 + 2 * sa, 420 + 2 * sa, 40)),
           P("gusset", 1, rrect(380 + 420 + 380 + 2 * sa, 120 + 2 * sa, 0), "strip"),
           P("handle", 2, rrect(640, 70, 0), "strip"),
           P("pocket", 1, rrect(200, 250, 20)),
           P("dtab", 2, rrect(70, 50, 8)),
           P("keystrap", 1, rrect(200, 40, 6), "strip")]
    cases.append(Case("up", "tote_canvas", "bag", "bag_big_panels_tiny_tabs", "Z", "canvas", ["one size"],
                      pcs, {"kind": "drafted", "spec": "tote 420x380x120, handles 640x70, D-ring tabs 70x50"}))

    # U6 barrel duffel: round ends D280, body wraps 880 x 500, handles, shoulder strap, zip plackets, tabs.
    pcs = [Pc("end", 2, radius=int(round(140 + sa)), cls="circle"),
           P("body", 1, rrect(500 + 2 * sa, 2 * math.pi * 140 + 2 * sa, 0)),
           P("handle", 2, rrect(700, 80, 0), "strip"),
           P("strap", 1, rrect(1300, 60, 0), "strip"),
           P("zipplacket", 2, rrect(540, 40, 0), "strip"),
           P("dtab", 4, rrect(90, 70, 10))]
    cases.append(Case("up", "barrel_duffel", "bag", "bag_circle_ends_long_strap", "Z", "canvas", ["one size"],
                      pcs, {"kind": "drafted", "spec": "barrel duffel D280 x 500, strap 1300x60, 4 tabs 90x70"}))
    return cases


# ------------------------------------------------------------------------------------------------
# Case assembly and sheet choice
# ------------------------------------------------------------------------------------------------


def bundle(kits: list, shared: tuple = ()) -> list:
    """kits = [(size_label, count, pieces)]. Piece ids get the size prefix; quantities x count.
    `shared` piece ids are ungraded trims: cut once per kit from the last size, quantities summed."""
    out, shared_acc = [], {}
    for size, count, pcs in kits:
        for p in pcs:
            if p.pid in shared:
                acc = shared_acc.setdefault(p.pid, [p, 0])
                acc[0] = p
                acc[1] += p.qty * count
                continue
            out.append(Pc(f"{size}_{p.pid}", p.qty * count, p.verts, p.radius, p.cls))
    for pid, (p, q) in shared_acc.items():
        out.append(Pc(f"all_{pid}", q, p.verts, p.radius, p.cls))
    return out


def kit_stats(pieces: list) -> tuple[float, float, float, int]:
    area, max_h, max_w = 0.0, 0.0, 0.0
    for p in pieces:
        if p.radius is not None:
            a = math.pi * p.radius ** 2
            w = h = 2 * p.radius
        else:
            a = Polygon(p.verts).area
            w, h = G.bbox_wh(p.verts)
        area += a * p.qty
        max_h, max_w = max(max_h, h), max(max_w, w)
    return area, max_h, max_w, sum(p.qty for p in pieces)


def choose_sheet(pieces: list, fabric: str) -> tuple[int, int]:
    area, max_h, max_w, ppk = kit_stats(pieces)
    for W in FABRIC_W[fabric]:
        if max_h > W - C.EDGE_CLEARANCE_MM:
            continue
        ok = []
        for L in C.ALLOWED_L:
            if max_w > L - C.EDGE_CLEARANCE_MM:
                continue
            ub = int(math.floor(L * W / area))
            if C.UB_MIN <= ub <= C.UB_MAX:
                ok.append((L, ub))
        if not ok:
            continue
        good = [(L, ub) for L, ub in ok if ub >= UB_GOAL and ub * ppk <= MAX_SHEET_PIECES]
        if good:
            return W, good[0][0]
        capped = [(L, ub) for L, ub in ok if ub * ppk <= MAX_SHEET_PIECES]
        pick = max(capped or ok, key=lambda t: t[1] if capped else -t[1])
        return W, pick[0]
    raise ValueError(f"no factory roll gives {C.UB_MIN}<=ub<={C.UB_MAX} (kit {area / 1e6:.2f} m2, "
                     f"max height {max_h:.0f} mm, fabric {fabric})")


def case_json(case: Case, L: int, W: int) -> dict:
    pieces = []
    for p in case.pieces:
        if p.radius is not None:
            pieces.append({"id": p.pid, "quantity": int(p.qty), "radius": int(p.radius)})
        else:
            pieces.append({"id": p.pid, "quantity": int(p.qty), "vertices": p.verts})
    return {"L": int(L), "W": int(W), "rotation": case.rotation, "pieces": pieces}


# ------------------------------------------------------------------------------------------------
# Case lists
# ------------------------------------------------------------------------------------------------

RG_RATIOS = {  # new factory ratio markers built from RG-100 bases (table grading), with rotation mode
    "tshirt_uniform": ([("S", 1), ("M", 2), ("L", 2), ("XL", 1)], "B"),
    "tshirt_basic": ([("S", 1), ("M", 2), ("L", 1)], "B"),
    "trousers_dress": ([("S", 1), ("M", 2), ("L", 1)], "Z"),
    "jeans_women": ([("M", 1), ("L", 2), ("XL", 1)], "B"),
    "flare_jeans": ([("S", 1), ("M", 2), ("L", 2), ("XL", 1)], "Z"),
    "vest_chaleco": ([("S", 1), ("M", 2), ("L", 2), ("XL", 1)], "B"),
    "bucket_hat": ([("S", 1), ("M", 2), ("L", 2), ("XL", 1)], "B"),
    "aurora_wide_jean": ([("S", 1), ("M", 2), ("L", 1)], "Z"),
    "casual_shorts": ([("S", 1), ("M", 2), ("L", 2), ("XL", 1)], "Z"),
    "wide_leg_pants": ([("M", 1), ("L", 2), ("XL", 1)], "B"),
}


def rg_cases() -> list:
    man = json.loads((RG100 / "manifest.json").read_text(encoding="utf-8"))
    by_garment: dict = {}
    for t in man["tests"]:
        by_garment.setdefault(t["garment"], []).append(t)
    cases = []
    for garment, tests in by_garment.items():
        if garment in RG_EXCLUDE:
            continue
        singles = [t for t in tests if len(t["sizes"]) == 1]
        multis = [t for t in tests if len(t["sizes"]) > 1]
        picks = []
        if singles:
            picks.append(singles[0])
        # the multi-size case with the smallest kit is the most likely to fit a real roll with ub >= 5
        for t in sorted(multis, key=lambda t: t["set_area_mm2"]):
            picks.append(t)
            break
        for t in picks:
            f = RG100 / t["file"]
            factors = rg_case_factors(f, garment)
            sizes = list(t["sizes"])
            while True:
                kits = []
                for s, (fx, fy) in zip(sizes, factors):
                    pcs, _ = rg_kit(garment, fx, fy)
                    kits.append((s, 1, pcs))
                pieces = bundle(kits)
                pieces = [Pc(p.pid.replace("piece", "p"), p.qty, p.verts, p.radius, p.cls) for p in pieces]
                try:
                    choose_sheet(pieces, RG_FABRIC[garment])
                    break
                except ValueError:
                    if len(sizes) <= 1:
                        raise
                    sizes, factors = sizes[:-1], factors[:-1]
            notes = []
            if garment in RG_AS_DRAWN:
                notes.append("pieces kept as drawn with RG-100 grading (circle crown, curved bands)")
            elif garment in RG_HORIZONTAL:
                notes.append("regraded with the length factor along the grain (RG-100 had the axes swapped); "
                             "sleeve drawn upright turned -90 deg; bands laid lengthwise")
            else:
                notes.append("grainline turned from the drawing's vertical to the roll direction (-90 deg); "
                             "bands/collars/cuffs/yokes laid lengthwise")
            if garment in RG_MERGE:
                notes.append("two traced mirror pairs per size merged into quantity-2 types (real_073 fix)")
            if sizes != t["sizes"]:
                notes.append(f"bundle reduced from {'+'.join(t['sizes'])} to {'+'.join(sizes)} to fit a real roll")
            st = rg_base(garment)["stats"]
            if st["spike_vertices_removed"]:
                notes.append(f"{st['spike_vertices_removed']} needle-spike vertices removed from the traced base")
            if "smoothed_max_dev_mm" in st:
                notes.append(f"pixel staircases on curves smoothed (max deviation {st['smoothed_max_dev_mm']} mm)")
            cases.append(Case("rg", garment, t["category"], f"rg100_{t['category']}", t["rotation_mode"],
                              RG_FABRIC[garment], sizes, pieces,
                              {"kind": "RealGarment-100", "base": rg_base(garment)["file"],
                               "rg100_case": f"RealGarment-100/{t['file']}",
                               "factors": [[round(a, 6), round(b, 6)] for a, b in factors[:len(sizes)]]},
                              notes))
        if garment in RG_RATIOS:
            ratio, rot = RG_RATIOS[garment]
            kits = []
            for s, n in ratio:
                wf, lf = RG_GRADE[s]
                pcs, _ = rg_kit(garment, wf, lf)
                kits.append((s, n, pcs))
            pieces = [Pc(p.pid.replace("piece", "p"), p.qty, p.verts, p.radius, p.cls) for p in bundle(kits)]
            cat = tests[0]["category"]
            cases.append(Case("rg", garment, cat, f"rg100_{cat}_ratio_marker", rot, RG_FABRIC[garment],
                              [s for s, _ in ratio], pieces,
                              {"kind": "RealGarment-100", "base": rg_base(garment)["file"],
                               "grading": "RG-100 table (README section 2)"},
                              ["factory size-ratio marker built from the base pattern"],
                              ratio=":".join(f"{n}{s}" for s, n in ratio)))
    return cases


def fs_size(key: str) -> str:
    rec = fs_record(key)
    return FS_SIZE[rec["group"]][rec["size"]]


def fs_single(key, garment, category, archetype, rot, fabric, notes=(), size_label=None):
    pcs, info = fs_kit(key)
    s = size_label or fs_size(key)
    return Case("fs", garment, category, archetype, rot, fabric, [s], bundle([(s, 1, pcs)]),
                {"kind": "FreeSewing", **info}, list(notes))


def fs_multi(keys_counts, garment, category, archetype, rot, fabric, shared=(), notes=()):
    kits, infos = [], []
    for key, n in keys_counts:
        pcs, info = fs_kit(key)
        kits.append((fs_size(key), n, pcs))
        infos.append(info)
    sizes = [k[0] for k in kits]
    ratio = ":".join(f"{n}{s}" for s, n, _ in kits) if any(n > 1 for _, n, _ in kits) else ""
    src = {"kind": "FreeSewing", "design": infos[0]["design"], "version": infos[0]["version"],
           "models": [i["model"] for i in infos], "options": infos[0]["options"],
           "exports": [i["export"] for i in infos]}
    return Case("fs", garment, category, archetype, rot, fabric, sizes, bundle(kits, shared), src,
                list(notes), ratio=ratio)


def fs_cases() -> list:
    sa_note = "10 mm seam allowance added to the FreeSewing net seam line"
    cs = [
        fs_single("hugo_m40", "hoodie_raglan", "top", "raglan_hoodie_hood_kangaroo_rib", "Z", "fleece",
                  [sa_note, "cuffs and hem band cut from self fabric"]),
        fs_multi([("hugo_m36", 1), ("hugo_m38", 1)], "hoodie_raglan", "top", "raglan_hoodie_hood_kangaroo_rib",
                 "B", "fleece", notes=[sa_note]),
        fs_single("jaeger_m40", "jacket_tailored", "jacket", "tailored_jacket_two_piece_sleeve_lapel_facing",
                  "S", "suiting", [sa_note]),
        fs_multi([("jaeger_m38", 1), ("jaeger_m42", 1)], "jacket_tailored", "jacket",
                 "tailored_jacket_two_piece_sleeve_lapel_facing", "B", "suiting",
                 shared=("pocket_L", "pocket_R", "pocket", "cwelt"),
                 notes=[sa_note, "patch pockets and chest welt shared by both sizes (ungraded trims)"]),
        fs_single("carlton_m38", "coat_long", "coat", "long_coat_belt_strips_two_piece_sleeve", "B", "coating",
                  [sa_note]),
        fs_single("carlton_m42", "coat_long", "coat", "long_coat_belt_strips_two_piece_sleeve", "S", "coating",
                  [sa_note]),
        fs_single("sandy_full2_f32", "skirt_circle_full", "skirt", "circle_skirt_deep_concave_arcs", "S", "woven",
                  [sa_note, "full circle in two half-circle panels"]),
        fs_multi([("sandy_half_f32", 1), ("sandy_half_f34", 2), ("sandy_half_f36", 1)], "skirt_circle_half",
                 "skirt", "half_circle_skirt_ratio_marker", "B", "woven", notes=[sa_note]),
        fs_multi([("sandy_gore4_f34", 1), ("sandy_gore4_f38", 1)], "skirt_circle_4gore", "skirt",
                 "four_gore_circle_skirt", "Z", "woven", notes=[sa_note]),
        fs_single("onyx_cov_f32", "coverall", "workwear", "coverall_continuous_torso_leg_panels", "S",
                  "workwear", [sa_note, "ankle-length legs (FreeSewing legLength 90 %), long sleeves, front zip "
                               "with guard; the inseam gusset runs ankle to ankle in one piece"]),
        fs_multi([("onyx_cov_f32", 1), ("onyx_cov_f34", 1)], "coverall", "workwear",
                 "coverall_continuous_torso_leg_panels", "B", "workwear", notes=[sa_note]),
        fs_single("lily_f34", "leggings", "activewear", "leggings_high_aspect_crotch_curves", "Z", "lycra",
                  [sa_note]),
        fs_multi([("lily_f32", 1), ("lily_f34", 2), ("lily_f36", 1)], "leggings",
                 "activewear", "leggings_ratio_marker", "S", "lycra", notes=[sa_note]),
        fs_single("lumina_f34", "leggings_paneled", "activewear", "paneled_leggings_curved_seams", "B", "lycra",
                  [sa_note]),
        fs_multi([("bee_f30", 1), ("bee_f32", 2), ("bee_f34", 2)], "bikini_top", "swimwear",
                 "swimwear_cups_and_ties", "Z", "swim", notes=[sa_note, "cups cut twice (shell + self lining)"]),
        fs_multi([("shin_m36", 1), ("shin_m38", 2), ("shin_m40", 2), ("shin_m42", 1)], "swim_trunks", "swimwear",
                 "swim_trunks_ratio_marker", "B", "swim", notes=[sa_note]),
        fs_multi([("florent_m36", 1), ("florent_m38", 2), ("florent_m40", 2), ("florent_m42", 1)], "flat_cap",
                 "hat", "flat_cap_ratio_marker", "B", "tweed", notes=[sa_note]),
        fs_single("charlie_m40", "chinos", "pants", "chinos_waistband_belt_loop_strips", "B", "twill",
                  [sa_note, "belt loops cut as one 800 mm strip"]),
        fs_multi([("charlie_m38", 1), ("charlie_m42", 1)], "chinos", "pants", "chinos_waistband_belt_loop_strips",
                 "S", "twill", notes=[sa_note]),
        fs_single("simon_m40", "shirt_dress", "shirt", "shirt_collar_stand_cuffs_plackets", "S", "shirting",
                  [sa_note]),
        fs_multi([("simon_m38", 1), ("simon_m42", 1)], "shirt_dress", "shirt", "shirt_collar_stand_cuffs_plackets",
                 "Z", "shirting", notes=[sa_note]),
        fs_multi([("teagan_m36", 1), ("teagan_m38", 2), ("teagan_m40", 2), ("teagan_m42", 1)], "tshirt",
                 "top", "tshirt_ratio_marker", "Z", "jersey", notes=[sa_note]),
        fs_multi([("wahid_m36", 1), ("wahid_m38", 1), ("wahid_m40", 1)], "waistcoat", "vest",
                 "waistcoat_three_sizes", "B", "suiting", notes=[sa_note]),
        fs_single("waralee_f34", "wrap_pants", "pants", "wrap_pants_huge_panels_long_ties", "S", "woven",
                  [sa_note]),
        fs_single("hortensia_s100", "handbag", "bag", "handbag_panels_straps", "Z", "canvas", [sa_note],
                  size_label="size100"),
    ]
    return cs


# ------------------------------------------------------------------------------------------------


def slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


def main() -> int:
    cases = rg_cases() + fs_cases() + up_cases()
    for old in C.DATA_DIR.glob("rg2_*.json"):
        old.unlink()
    rows = []
    for i, case in enumerate(cases, 1):
        W, L = choose_sheet(case.pieces, case.fabric)
        data = case_json(case, L, W)
        sizes = "_".join(case.sizes) if len(case.sizes) <= 4 else f"{len(case.sizes)}sizes"
        tag = f"r{case.ratio.replace(':', '')}" if case.ratio else sizes
        cid = f"rg2_{i:03d}_{case.family}_{slug(case.garment)}_{slug(tag)}_rot{case.rotation}"
        path = C.DATA_DIR / f"{cid}.json"
        text = json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        path.write_text(text + "\n", encoding="utf-8")
        feat = C.case_features(data)
        rows.append({
            "id": cid, "file": path.relative_to(C.ROOT).as_posix(), "sha256": C.sha256_file(path),
            "family": case.family, "garment": case.garment, "category": case.category,
            "archetype": case.archetype, "sizes": case.sizes, "ratio": case.ratio or None,
            "rotation": case.rotation, "fabric": case.fabric, "L": L, "W": W, "ub": feat["ub"],
            "features": feat, "source": case.source, "notes": case.notes,
        })
        print(f"{cid:62s} {L:5d}x{W:4d} ub={feat['ub']:2d} types={feat['types']:2d} "
              f"pcs={feat['pieces_per_kit']:2d} kit={feat['kit_pct']:5.2f}%")
    manifest = {
        "dataset": "RealGarment v2",
        "version": "2.0.0",
        "count": len(rows),
        "format": "BTC JSON {L, W, rotation, pieces}; rotation Z = free, B = 0/180 deg, S = 0 deg "
                  "(grain along sheet X, as in experiments/bolt_z300/orientation.py)",
        "builder": "bench/data/realgarment_v2/tools/rg2_build.py",
        "checker_sha256": C.CHECKER_SHA,
        "rows": rows,
    }
    C.MANIFEST.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("cases:", len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
