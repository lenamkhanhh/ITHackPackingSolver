"""Cavity Ruin-and-Recreate (huong b, Vong 2) -- KHAC End-Cap.

End-Cap (`pinned_core_endcap_flatten_v2`) chi mo khoa cac copy o HAI DAU dai (<= 4 copy moi dau) va ghim
nguyen "core" giua dai. Mot khoang rong / cum de giua dai nam trong core nen khong bao gio duoc dong lai.

Module nay:
  1. find_cavity   : tim cua so rong nhat (dien tich trong lon nhat) co tam x nam GIUA dai, khong o dau phai.
  2. split_ruin    : chia manh thanh PINNED (hoan toan ben trai cua so, ghim 0 mm), RUINED (trong / quanh cua so),
                     RIGHT (moi manh ben phai cua so -- bi BO GHIM de truot sang trai).
  3. stage         : (tuy chon) RUIN that su: xep lai manh RUINED thanh cac cot o ben phai dai, theo thu tu
                     `area_desc` / `shuffle` / `keep`; sau do Rust `optimize_pinned_cap` (explore-enabled) RECREATE
                     (doi thu tu, doi goc trong luat orientation cua bai) va nen toan bo phan khong ghim.
  4. Chi nhan ket qua khi checker (validate_fn) hop le VA extent < extent cu.

Do dai dai = x lon nhat. Cavity giua dai chi lam dai ngan di khi phan RIGHT truot duoc sang trai; vi vay RIGHT luon
nam trong tap khong ghim.

Primitive Rust la `wallpaper_lib._run_one_pinned_cap_v2` (dung chung voi End-Cap -- khong co primitive moi, chi
khac cach CHON tap ghim / tap tu do). Phan thuan Python (find_cavity, split_ruin, stage_columns) test khong can solver.
"""
from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from shapely.geometry import Point, Polygon, box

Placed = tuple  # (piece_id, angle_deg, x, y)

ROOT = Path(__file__).resolve().parents[3]
_EXP = ROOT / "experiments"
SOLVER_PATHS = [
    _EXP / "wallpaper_router", _EXP / "bigjump_v3", _EXP / "periodic_x", _EXP / "bolt_z300",
    _EXP / "hybrid_v1" / "frozen" / "checker", _EXP / "hybrid_v1" / "frozen" / "solver",
    _EXP / "hybrid_v1" / "frozen" / "vinh",
]


def ensure_paths() -> None:
    for p in SOLVER_PATHS:
        s = str(p)
        if s not in sys.path:
            sys.path.insert(0, s)


@dataclass
class CavityConfig:
    seconds: int = 20            # Rust explore+compress budget cho 1 lan Recreate
    seed: int = 42
    workers: int = 1
    win_w_mm: float | None = None  # None -> 1.0 x duong kinh lon nhat cua manh
    x_lo_frac: float = 0.10      # tam cua so >= 10% extent (khong o dau trai)
    x_hi_frac: float = 0.85      # tam cua so <= 85% extent (khong o dau phai: do la viec cua End-Cap)
    slab_mm: float = 25.0
    ruin_margin_mm: float = 0.0  # mo rong cua so hai ben khi chon manh RUINED
    stage: bool = True           # True = ruin that su (xep lai cot o phai dai); False = giu cho cu nhung bo ghim
    order: str = "area_desc"     # area_desc | shuffle | keep
    min_gain_mm: float = 0.05
    expl_pin: bool = True
    events: list = field(default_factory=list)


# ---------- hinh hoc thuan Python ----------

def piece_geom(pid: str, ang: float, x: float, y: float, pieces: dict[str, Any]):
    p = pieces[pid]
    if getattr(p, "radius", 0):
        r = float(p.radius)
        return Point(x, y).buffer(r, 32), (x - r, y - r, x + r, y + r)
    t = math.radians(ang)
    c, s = math.cos(t), math.sin(t)
    g = Polygon([(x + vx * c - vy * s, y + vx * s + vy * c) for vx, vy in p.vertices])
    return g, tuple(float(v) for v in g.bounds)


def extent_of(placed: list[Placed], pieces: dict[str, Any]) -> float:
    bbs = [piece_geom(*t, pieces)[1] for t in placed]
    return max(b[2] for b in bbs) - min(b[0] for b in bbs)


def find_cavity(placed: list[Placed], pieces: dict[str, Any], width: float, cfg: CavityConfig) -> dict[str, Any] | None:
    """Cua so [xa, xb] co dien tich trong lon nhat; tam nam trong [x_lo_frac, x_hi_frac] x extent."""
    geoms = [piece_geom(*t, pieces) for t in placed]
    x0 = min(b[0] for _, b in geoms)
    x1 = max(b[2] for _, b in geoms)
    ext = x1 - x0
    if ext <= 0:
        return None
    if cfg.win_w_mm is not None:
        win = float(cfg.win_w_mm)
    else:
        win = max(max(b[2] - b[0], b[3] - b[1]) for _, b in geoms)
    win = min(win, 0.5 * ext)
    ns = max(1, int(math.ceil(ext / cfg.slab_mm)))
    sw = ext / ns
    covered = [0.0] * ns
    for g, b in geoms:
        i0 = max(0, int((b[0] - x0) // sw))
        i1 = min(ns - 1, int((b[2] - x0) // sw))
        for i in range(i0, i1 + 1):
            sx0, sx1 = x0 + i * sw, x0 + (i + 1) * sw
            covered[i] += g.intersection(box(sx0, -1e9, sx1, 1e9)).area
    free = [max(0.0, sw * width - c) for c in covered]
    k = max(1, int(round(win / sw)))
    best = None
    for i in range(0, ns - k + 1):
        xa = x0 + i * sw
        xc = xa + 0.5 * k * sw
        fr = (xc - x0) / ext
        if fr < cfg.x_lo_frac or fr > cfg.x_hi_frac:
            continue
        fa = sum(free[i:i + k])
        if best is None or fa > best["free_area"]:
            best = {"xa": xa, "xb": xa + k * sw, "free_area": fa, "free_frac": fa / (k * sw * width),
                    "center_frac": fr, "extent": ext, "x0": x0}
    return best


def split_ruin(placed: list[Placed], pieces: dict[str, Any], cav: dict[str, Any], margin: float = 0.0):
    """-> (pinned, ruined, right). pinned: bbox.x1 <= xa-margin; right: bbox.x0 >= xb+margin; con lai = ruined."""
    xa, xb = cav["xa"] - margin, cav["xb"] + margin
    pinned, ruined, right = [], [], []
    for t in placed:
        b = piece_geom(*t, pieces)[1]
        if b[2] <= xa:
            pinned.append(t)
        elif b[0] >= xb:
            right.append(t)
        else:
            ruined.append(t)
    return pinned, ruined, right


def stage_columns(ruined: list[Placed], pieces: dict[str, Any], x_start: float, height: float,
                  order: str, seed: int, gap: float = 2.5) -> list[Placed]:
    """Xep manh RUINED thanh cac cot (shelf) bat dau o x_start, cao <= height. Khong chong nhau theo bbox."""
    items = list(ruined)
    if order == "area_desc":
        items.sort(key=lambda t: -piece_geom(*t, pieces)[0].area)
    elif order == "shuffle":
        random.Random(seed).shuffle(items)
    out: list[Placed] = []
    x, y, colw = x_start, 0.0, 0.0
    for pid, ang, tx, ty in items:
        b = piece_geom(pid, ang, tx, ty, pieces)[1]
        w, h = b[2] - b[0], b[3] - b[1]
        if y > 0.0 and y + h > height:
            x += colw + gap
            y, colw = 0.0, 0.0
        out.append((pid, ang, tx + (x - b[0]), ty + (y - b[1])))
        y += h + gap
        colw = max(colw, w)
    return out


# ---------- Ruin & Recreate ----------

def cavity_ruin_recreate(spyrrow_mod: Any, problem: dict[str, Any], pieces: dict[str, Any],
                         placed: list[Placed], *, cfg: CavityConfig, policy: Any, validate_fn: Any,
                         start_relief: float = 0.0) -> tuple[list[Placed] | None, dict[str, Any]]:
    """Vao: layout hop le `placed` (da chuan hoa). Ra: (layout moi hop le va ngan hon, info) hoac (None, info)."""
    ensure_paths()
    import tile_v2 as tv2  # noqa: E402
    import wallpaper_lib as wl  # noqa: E402

    width = float(problem["W"])
    ext0 = extent_of(placed, pieces)
    info: dict[str, Any] = {"ok": False, "extent_in": round(ext0, 3)}
    cav = find_cavity(placed, pieces, width, cfg)
    if cav is None:
        info["reason"] = "no_cavity"
        return None, info
    pinned, ruined, right = split_ruin(placed, pieces, cav, cfg.ruin_margin_mm)
    info.update(cavity={k: round(float(v), 3) for k, v in cav.items()},
                n_pinned=len(pinned), n_ruined=len(ruined), n_right=len(right))
    cfg.events.append({"event": "cavity_found", **info["cavity"], "n_ruined": len(ruined), "n_right": len(right)})
    free = ruined + right
    if not pinned or not free:
        info["reason"] = "empty_partition"
        return None, info
    if cfg.stage and ruined:
        x_start = max(piece_geom(*t, pieces)[1][2] for t in placed) + 5.0
        staged = stage_columns(ruined, pieces, x_start, width - tv2.HEIGHT_TRIM, cfg.order, cfg.seed)
        free = staged + right
    new_free, rinfo = wl._run_one_pinned_cap_v2(
        spyrrow_mod, problem, pieces, pinned, free, seconds=cfg.seconds, seed=cfg.seed,
        workers=cfg.workers, policy=policy, start_relief=start_relief, flip_180=False, top_y=None,
        core_barrier_x=None, expl_pin=cfg.expl_pin, tag="cavity_rr")
    info["solver"] = rinfo
    if new_free is None:
        info["reason"] = "solver_failed"
        return None, info
    new_all = pinned + new_free
    layout, norm, ext1, max_y = tv2._layout_from_placed_tuples(new_all, pieces)
    val = validate_fn({**problem, "L": int(math.ceil(ext1) + 2)}, layout)
    valid = bool(val["valid"]) and max_y <= width + tv2.EPSILON
    info.update(extent_out=round(ext1, 3), gain_mm=round(ext0 - ext1, 3), valid=valid)
    if valid and ext0 - ext1 >= cfg.min_gain_mm:
        info["ok"] = True
        cfg.events.append({"event": "cavity_repaired", "gain_mm": info["gain_mm"], "extent_in": info["extent_in"],
                           "extent_out": info["extent_out"], "n_ruined": len(ruined), "n_right": len(right)})
        return norm, info
    info["reason"] = "invalid" if not valid else "no_gain"
    return None, info
