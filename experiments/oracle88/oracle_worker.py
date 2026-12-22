"""Oracle 88% Existence Probe worker (v2 — tuned shrink_step, fast compress, fast void-fill).

Tests whether valid, margin-safe (>= 1.0001 mm), checker-verified layouts at
`target_n = n_v1_1800 + 1` (and `+2` when `+1` solves early) physically exist
using four distinct, non-tile-wall-handicapped attack arms powered by the
frozen native `sparrow_i1` engine (4 vCPUs):

  1. direct_jump_cont  : Full-sheet continuous 360° with SPARROW_SHRINK_STEP=1.0
                         (jumps straight to L=6000 mm to hammer GLS feasibility)
                         + progressive fallback to measure exact strip width.
  2. direct_prog_cont  : Full-sheet continuous 360° progressive shrink (0.004)
                         + fast warm-start continuous compress (sep=1.005).
  3. coarse_absorb     : Direct-at-target_n large skeleton + fast pruned void
                         guest fill + overflow append + warm-start absorption.
  4. comp_block_squeeze: Complementary-inventory clustered sub-blocks (2 halves
                         or 3 thirds so each block stays ~100-340 pcs, clustering
                         copies of largest pieces) + exact 0°/180° contour seam
                         slide + full-sheet warm-start continuous squeeze.

Every accepted layout passes the UNCHANGED `checker/checker.py` AND
`solver/safety.py` `margin_audit(required=1.0001)`.
"""

from __future__ import annotations

from collections import Counter
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import tempfile
import time
from typing import Any

import numpy as np
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.strtree import STRtree

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT / "checker"), str(ROOT / "solver")]
from checker import check as checker_check, parse_instance  # noqa: E402
import safety  # noqa: E402

SPARROW_EXE = ROOT / "bin" / "sparrow_i1"
EXPECTED_CHECKER_SHA = "532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b"

# Exact STEP3 tuned parameters (from frozen parity_i1.py)
STEP3_TUNE_PARAMS: dict[str, int | float] = {
    "expl_patience": 200,
    "expl_strikes": 3,
    "expl_samples": 50,
    "expl_focused": 45,
    "expl_descents": 3,
    "cmpr_patience": 45,
    "cmpr_strikes": 5,
    "cmpr_samples": 50,
    "cmpr_focused": 25,
    "cmpr_descents": 3,
    "shrink_step": 0.004,
    "cmpr_shrink_max": 0.0025,
    "cmpr_shrink_min": 1e-05,
    "pool_stddev": 0.25,
    "large_cutoff": 0.75,
    "poles0": 64,
    "poles1": 16,
    "poles2": 8,
    "pole_area": 0.5,
    "proxy_epsilon": 0.005,
    "gls_max_inc": 1.60227785,
    "gls_min_inc": 1.1149717,
    "gls_decay": 0.95,
}

SEP_EXPLORE = 1.007
SEP_COMPRESS = 1.005
SEP_BLOCK = 1.009
SEAM_GAP = 1.016
GUEST_GAP = 1.014
APPEND_GAP = 3.0


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_cpu_model() -> str:
    p = Path("/proc/cpuinfo")
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def read_mem_total() -> str:
    p = Path("/proc/meminfo")
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("MemTotal:"):
                return line.split(":", 1)[1].strip()
    return "unknown"


def shape_polygon(piece: dict[str, Any]) -> list[list[float]]:
    if "vertices" in piece:
        return [[float(x), float(y)] for x, y in piece["vertices"]]
    sides = 64
    r = float(piece["radius"]) / math.cos(math.pi / sides)
    return [
        [
            r * math.cos(2.0 * math.pi * k / sides + math.pi / sides),
            r * math.sin(2.0 * math.pi * k / sides + math.pi / sides),
        ]
        for k in range(sides)
    ]


def piece_area(piece: dict[str, Any]) -> float:
    if "radius" in piece:
        return math.pi * float(piece["radius"]) ** 2
    return float(Polygon(piece["vertices"]).area)


def kit_area(data: dict[str, Any]) -> float:
    return sum(int(p["quantity"]) * piece_area(p) for p in data["pieces"])


def rigid_transform(vertices: Any, degrees: float, translation: Any) -> np.ndarray:
    a = np.asarray(vertices, dtype=float)
    angle = degrees % 360.0
    if angle == 0.0:
        rot = np.array([[1.0, 0.0], [0.0, 1.0]])
    elif angle == 90.0:
        rot = np.array([[0.0, -1.0], [1.0, 0.0]])
    elif angle == 180.0:
        rot = np.array([[-1.0, 0.0], [0.0, -1.0]])
    elif angle == 270.0:
        rot = np.array([[0.0, 1.0], [-1.0, 0.0]])
    else:
        t = math.radians(degrees)
        c, s = math.cos(t), math.sin(t)
        rot = np.array([[c, -s], [s, c]])
    return a @ rot.T + np.asarray(translation, dtype=float)


def build_sparrow_doc(
    data: dict[str, Any],
    demands: dict[int, int],
    *,
    sep: float,
    rotation_mode: str = "continuous",
    step_deg: float = 45.0,
    discrete_angles: list[float] | None = None,
) -> dict[str, Any]:
    items = []
    for idx, p in enumerate(data["pieces"]):
        qty = int(demands.get(idx, 0))
        if qty <= 0:
            continue
        if "radius" in p:
            rot: dict[str, Any] = {"mode": "discrete", "angles": [0.0]}
        elif rotation_mode == "continuous":
            rot = {"mode": "continuous"}
        elif rotation_mode == "stepped":
            rot = {"mode": "stepped", "step": float(step_deg)}
        elif rotation_mode == "discrete":
            rot = {"mode": "discrete", "angles": list(discrete_angles or [0.0, 180.0])}
        else:
            raise ValueError(f"Unknown rotation_mode: {rotation_mode}")
        items.append(
            {
                "id": idx,
                "orientation": {"rotation": rot},
                "shape": {"type": "simple_polygon", "data": shape_polygon(p)},
                "min_quality": None,
                "demand": qty,
            }
        )
    return {
        "name": "kit",
        "min_item_separation": float(sep),
        "items": items,
        "strip_height": float(data["W"]),
    }


def placed_extents(
    data: dict[str, Any], placed_items: list[dict[str, Any]]
) -> tuple[float, float, float, float]:
    min_x = min_y = math.inf
    max_x = max_y = -math.inf
    pieces = data["pieces"]
    for it in placed_items:
        p = pieces[int(it["item_id"])]
        tr = it["transformation"]
        if "radius" in p:
            cx, cy = float(tr["translation"][0]), float(tr["translation"][1])
            r = float(p["radius"])
            min_x, max_x = min(min_x, cx - r), max(max_x, cx + r)
            min_y, max_y = min(min_y, cy - r), max(max_y, cy + r)
        else:
            pts = rigid_transform(p["vertices"], float(tr["rotation"]), tr["translation"])
            min_x = min(min_x, float(np.min(pts[:, 0])))
            max_x = max(max_x, float(np.max(pts[:, 0])))
            min_y = min(min_y, float(np.min(pts[:, 1])))
            max_y = max(max_y, float(np.max(pts[:, 1])))
    return min_x, min_y, max_x, max_y


def normalize_placed_items(
    data: dict[str, Any], placed_items: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], float, float, float]:
    items = copy.deepcopy(placed_items)
    if not items:
        return items, math.inf, math.inf, -math.inf
    min_x, min_y, max_x, max_y = placed_extents(data, items)
    dx = -min_x
    W = float(data["W"])
    dy = 0.0
    if (max_y - min_y) <= W + 1e-6:
        if min_y < 0.0:
            dy = -min_y
        elif max_y > W:
            dy = W - max_y
    if dx != 0.0 or dy != 0.0:
        for it in items:
            tr = it["transformation"]["translation"]
            tr[0] = float(tr[0]) + dx
            tr[1] = float(tr[1]) + dy
        min_x += dx
        max_x += dx
        min_y += dy
        max_y += dy
    return items, float(max_x - min_x), float(min_y), float(max_y)


def pad_doc(doc: dict[str, Any], sep: float) -> dict[str, Any]:
    out = copy.deepcopy(doc)
    s = float(sep)
    out["strip_height"] = float(out["strip_height"]) + 2.0 * s
    sol = out.get("solution")
    if isinstance(sol, dict):
        if "strip_width" in sol:
            sol["strip_width"] = float(sol["strip_width"]) + 2.0 * s
        layout = sol.get("layout")
        if isinstance(layout, dict) and isinstance(layout.get("placed_items"), list):
            for it in layout["placed_items"]:
                tr = it["transformation"]["translation"]
                tr[0] = float(tr[0]) + s
                tr[1] = float(tr[1]) + s
    return out


def unpad_items(placed_items: list[dict[str, Any]], sep: float) -> list[dict[str, Any]]:
    s = float(sep)
    out = copy.deepcopy(placed_items)
    for it in out:
        tr = it["transformation"]["translation"]
        tr[0] = float(tr[0]) - s
        tr[1] = float(tr[1]) - s
    return out


def build_warm_doc(
    data: dict[str, Any],
    placed_items: list[dict[str, Any]],
    demands: dict[int, int],
    *,
    sep: float,
    rotation_mode: str = "continuous",
) -> dict[str, Any]:
    norm_items, width, _, _ = normalize_placed_items(data, placed_items)
    doc = build_sparrow_doc(data, demands, sep=sep, rotation_mode=rotation_mode)
    doc["solution"] = {
        "strip_width": float(width),
        "layout": {"container_id": 0, "placed_items": norm_items, "density": 0.0},
        "density": 0.0,
        "run_time_sec": 0,
    }
    return doc


def placed_to_contest_output(
    data: dict[str, Any], placed_items: list[dict[str, Any]]
) -> dict[str, Any]:
    pieces = data["pieces"]
    counts: Counter[str] = Counter()
    placements = []
    for it in placed_items:
        p = pieces[int(it["item_id"])]
        pid = p["id"]
        set_id = counts[pid] // int(p["quantity"]) + 1
        counts[pid] += 1
        tr = it["transformation"]
        if "radius" in p:
            placements.append(
                {
                    "piece_id": pid,
                    "set_id": set_id,
                    "center": [float(tr["translation"][0]), float(tr["translation"][1])],
                }
            )
        else:
            pts = rigid_transform(p["vertices"], float(tr["rotation"]), tr["translation"])
            placements.append(
                {
                    "piece_id": pid,
                    "set_id": set_id,
                    "vertices": pts.tolist(),
                }
            )
    return {"placements": placements}


def run_sparrow(
    doc: dict[str, Any],
    workdir: Path,
    *,
    explore_s: int,
    compress_s: int,
    seed: int,
    workers: int,
    target_width: float | None = None,
    shrink_step: float | None = None,
    exact_geom: bool = False,
    tune_params: dict[str, Any] | None = None,
    hard_limit_s: float | None = None,
) -> tuple[list[dict[str, Any]] | None, float | None, dict[str, Any]]:
    workdir.mkdir(parents=True, exist_ok=True)
    (workdir / "input.json").write_text(json.dumps(doc), encoding="utf-8")

    env = {k: v for k, v in os.environ.items() if not k.startswith("SPARROW_")}
    if workers >= 2 and (explore_s == 0 or target_width is not None):
        env["ULT_WINDOWS"] = "1"
    if target_width is not None:
        env["SPARROW_TARGET_WIDTH"] = repr(float(target_width))
    if shrink_step is not None:
        env["SPARROW_SHRINK_STEP"] = repr(float(shrink_step))
    if exact_geom:
        env["SPARROW_EXACT_GEOM"] = "1"

    cmd = [
        str(SPARROW_EXE),
        "-i",
        "input.json",
        "-e",
        str(max(0, int(explore_s))),
        "-c",
        str(max(0, int(compress_s))),
        "-s",
        str(int(seed)),
        "--workers",
        str(max(1, int(workers))),
    ]
    if tune_params is not None:
        tune_path = workdir / "tune.json"
        tune_path.write_text(json.dumps(tune_params, sort_keys=True), encoding="utf-8")
        cmd.extend(["--tune-file", str(tune_path.resolve())])

    total_budget = float(hard_limit_s if hard_limit_s is not None else (explore_s + compress_s + 12))
    t0 = time.perf_counter()
    rc: int | str = -1
    timed_out = False
    hard_killed = False
    with (workdir / "sparrow.log").open("w", encoding="utf-8") as logf:
        proc = subprocess.Popen(cmd, cwd=workdir, env=env, stdout=logf, stderr=subprocess.STDOUT)
        try:
            proc.wait(timeout=max(2.0, total_budget))
            rc = int(proc.returncode)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                proc.send_signal(signal.SIGINT)
            except (OSError, ValueError):
                proc.terminate()
            try:
                proc.wait(timeout=4.0)
                rc = int(proc.returncode)
            except subprocess.TimeoutExpired:
                hard_killed = True
                proc.kill()
                proc.wait(timeout=2.0)
                rc = "timeout"

    elapsed = round(time.perf_counter() - t0, 3)
    out_file = workdir / "output" / f"final_{doc.get('name', 'kit')}.json"
    placed = None
    strip_w = None
    if out_file.is_file() and not hard_killed:
        try:
            raw = json.loads(out_file.read_text(encoding="utf-8"))
            if "instance" in raw:
                raw = dict(raw["instance"], solution=raw["solution"])
            sol = raw.get("solution") or {}
            lay = sol.get("layout") or {}
            placed = lay.get("placed_items")
            strip_w = float(sol.get("strip_width")) if sol.get("strip_width") is not None else None
        except Exception:
            placed = None
            strip_w = None

    info = {
        "explore_s": explore_s,
        "compress_s": compress_s,
        "shrink_step": shrink_step,
        "exact_geom": exact_geom,
        "tuned": tune_params is not None,
        "elapsed_s": elapsed,
        "rc": rc,
        "timed_out": timed_out,
        "hard_killed": hard_killed,
        "has_output": placed is not None,
    }
    return placed, strip_w, info


def validate_candidate(
    data: dict[str, Any],
    inst: Any,
    placed_items: list[dict[str, Any]],
    target_n: int,
    seed: int,
    deadline: float,
) -> tuple[bool, dict[str, Any] | None, dict[str, Any]]:
    norm, width, min_y, max_y = normalize_placed_items(data, placed_items)
    L, W = float(data["L"]), float(data["W"])
    diag: dict[str, Any] = {
        "width_mm": round(width, 4),
        "min_y": round(min_y, 4),
        "max_y": round(max_y, 4),
    }
    if not math.isfinite(width) or width > L + 1e-6 or min_y < -1e-6 or max_y > W + 1e-6:
        diag["fit"] = False
        return False, None, diag

    out = placed_to_contest_output(data, norm)
    verdict = checker_check(inst, out)
    diag["fit"] = True
    diag["checker_valid"] = bool(verdict.get("valid"))
    diag["checker_n"] = int(verdict.get("n", 0))
    if not verdict.get("valid") or int(verdict.get("n", 0)) < target_n:
        diag["checker_errors"] = (verdict.get("errors") or [])[:3]
        return False, None, diag

    audit = safety.margin_audit(data, out, required=1.0001)
    diag["margin_ok"] = bool(audit.get("margin_ok"))
    diag["min_gap_lb"] = audit.get("minimum_gap_lower_bound_mm")
    if audit.get("checker_valid") and audit.get("margin_ok"):
        return True, out, diag

    if time.perf_counter() < deadline - 2.0:
        try:
            cand_j, jmeta = safety.micro_jitter(data, out, seed=seed, deadline=deadline - 1.0)
            vj = checker_check(inst, cand_j)
            aj = safety.margin_audit(data, cand_j, required=1.0001)
            if vj.get("valid") and int(vj.get("n", 0)) >= target_n and aj.get("margin_ok"):
                diag["jitter_rescued"] = bool(jmeta.get("applied", True))
                diag["margin_ok"] = True
                diag["min_gap_lb"] = aj.get("minimum_gap_lower_bound_mm")
                return True, cand_j, diag
        except Exception as exc:
            diag["jitter_error"] = str(exc)

    return False, None, diag


# ---------------------------------------------------------------------------
# Fast void-fill & complementary block helpers
# ---------------------------------------------------------------------------


def _item_to_geometry(data: dict[str, Any], it: dict[str, Any]) -> tuple[Any, float]:
    p = data["pieces"][int(it["item_id"])]
    tr = it["transformation"]
    if "radius" in p:
        return Point(float(tr["translation"][0]), float(tr["translation"][1])), float(p["radius"])
    pts = rigid_transform(p["vertices"], float(tr["rotation"]), tr["translation"])
    return Polygon(pts), 0.0


def insert_guests_with_overflow(
    data: dict[str, Any],
    skeleton_items: list[dict[str, Any]],
    guest_demands: dict[int, int],
    deadline: float,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Fast void-fill using occupancy-grid-pruned free cells + contact anchors.

    Pre-filters empty cells on a coarse 40 mm grid so each guest checks only true
    void regions (~50-200 candidates instead of 70,000), completing in ~1-5 seconds.
    Any remaining pieces are cleanly shelf-appended to the right for warm-start absorption.
    """
    L, W = float(data["L"]), float(data["W"])
    placed, skel_w, _, _ = normalize_placed_items(data, skeleton_items)
    search_x_limit = max(L, skel_w)

    objs: list[tuple[Any, float]] = [_item_to_geometry(data, it) for it in placed]
    proxies: list[Any] = [
        box(g.x - r, g.y - r, g.x + r, g.y + r) if r > 0 else g for g, r in objs
    ]

    # Pre-compute free coarse grid points (only points outside all skeleton polygons!)
    init_tree = STRtree(proxies) if proxies else None
    free_cells: list[tuple[float, float]] = []
    step_g = 45.0
    for x in np.arange(0.0, search_x_limit, step_g):
        for y in np.arange(0.0, W, step_g):
            pt = Point(float(x), float(y))
            blocked = False
            if init_tree is not None:
                for j in init_tree.query(box(x - 1.0, y - 1.0, x + 1.0, y + 1.0)):
                    og, orad = objs[int(j)]
                    if (pt.distance(og) - orad) < 0.5:
                        blocked = True
                        break
            if not blocked:
                free_cells.append((float(x), float(y)))

    # Add right-edge contact points of skeleton pieces
    contact_pts: list[tuple[float, float]] = []
    for pr in proxies:
        a, b, c, d = pr.bounds
        if c + GUEST_GAP < search_x_limit:
            contact_pts.append((float(c + GUEST_GAP), float(b)))
        if d + GUEST_GAP < W:
            contact_pts.append((float(a), float(d + GUEST_GAP)))
    all_anchors = free_cells + contact_pts
    # Cap anchor pool deterministically by spacing if huge
    if len(all_anchors) > 450:
        stride = max(1, len(all_anchors) // 450)
        all_anchors = all_anchors[::stride]

    guest_types = sorted(
        [(idx, qty) for idx, qty in guest_demands.items() if qty > 0],
        key=lambda kv: -piece_area(data["pieces"][kv[0]]),
    )
    total_guests = sum(q for _, q in guest_types)
    inserted_void = 0
    overflow_queue: list[int] = []

    # Maintain incremental STRtree rebuilt only every few insertions + small delta list
    tree = STRtree(proxies) if proxies else None
    recent_start = len(objs)

    for idx, qty in guest_types:
        p = data["pieces"][idx]
        is_circle = "radius" in p
        angles = (0.0,) if is_circle else (0.0, 180.0, 90.0, 270.0)
        pre_shapes = []
        if is_circle:
            r = float(p["radius"])
            pre_shapes.append((0.0, Point(0.0, 0.0), r, -r, -r, r, r))
        else:
            verts = np.asarray(p["vertices"], dtype=float)
            for ang in angles:
                rv = rigid_transform(verts, ang, (0.0, 0.0))
                poly = Polygon(rv)
                a, b, c, d = poly.bounds
                pre_shapes.append((ang, poly, 0.0, a, b, c, d))

        cursor = 0
        consecutive_miss = 0
        for _ in range(qty):
            if time.perf_counter() > deadline or consecutive_miss >= 2:
                overflow_queue.append(idx)
                continue

            if len(objs) - recent_start >= 16:
                tree = STRtree(proxies)
                recent_start = len(objs)

            found_item = None
            n_anc = len(all_anchors)
            for step_i in range(n_anc):
                if time.perf_counter() > deadline:
                    break
                ax, ay = all_anchors[(cursor + step_i) % n_anc]
                for ang, base_geom, rad, a, b, c, d in pre_shapes:
                    pw, ph = c - a, d - b
                    if ax + pw > search_x_limit or ay + ph > W:
                        continue
                    tx, ty = ax - a, ay - b
                    cand = (
                        Point(tx, ty)
                        if rad > 0
                        else affinity.translate(base_geom, xoff=tx, yoff=ty)
                    )
                    qbox = box(
                        ax - GUEST_GAP,
                        ay - GUEST_GAP,
                        ax + pw + GUEST_GAP,
                        ay + ph + GUEST_GAP,
                    )
                    hit = False
                    if tree is not None:
                        for j in tree.query(qbox):
                            og, orad = objs[int(j)]
                            if cand.distance(og) - rad - orad < GUEST_GAP:
                                hit = True
                                break
                    if not hit:
                        for j in range(recent_start, len(objs)):
                            og, orad = objs[j]
                            if cand.distance(og) - rad - orad < GUEST_GAP:
                                hit = True
                                break
                    if not hit:
                        found_item = (
                            {
                                "item_id": idx,
                                "transformation": {
                                    "rotation": float(ang),
                                    "translation": [float(tx), float(ty)],
                                },
                            },
                            cand,
                            rad,
                            box(ax, ay, ax + pw, ay + ph) if rad > 0 else cand,
                        )
                        cursor = (cursor + step_i + 1) % max(1, n_anc)
                        break
                if found_item is not None:
                    break

            if found_item is not None:
                it_dict, g_obj, rad_val, pr_box = found_item
                placed.append(it_dict)
                objs.append((g_obj, rad_val))
                proxies.append(pr_box)
                inserted_void += 1
                consecutive_miss = 0
            else:
                overflow_queue.append(idx)
                consecutive_miss += 1

    # Shelf-append overflow pieces strictly feasible past max_x + APPEND_GAP
    _, _, cur_max_x, _ = placed_extents(data, placed) if placed else (0.0, 0.0, 0.0, 0.0)
    col_x = cur_max_x + APPEND_GAP
    col_w = 0.0
    y = 0.0
    for idx in overflow_queue:
        p = data["pieces"][idx]
        if "radius" in p:
            r = float(p["radius"])
            ang, lo_x, lo_y, pw, ph = 0.0, -r, -r, 2.0 * r, 2.0 * r
        else:
            verts = np.asarray(p["vertices"], dtype=float)
            best_rot = None
            for ang in (0.0, 90.0):
                rv = rigid_transform(verts, ang, (0.0, 0.0))
                lo, hi = rv.min(axis=0), rv.max(axis=0)
                pw_, ph_ = float(hi[0] - lo[0]), float(hi[1] - lo[1])
                if ph_ <= W - 1e-6 and (best_rot is None or ph_ < best_rot[4]):
                    best_rot = (ang, float(lo[0]), float(lo[1]), pw_, ph_)
            assert best_rot is not None
            ang, lo_x, lo_y, pw, ph = best_rot
        if y + ph > W:
            col_x += col_w + APPEND_GAP
            col_w = 0.0
            y = 0.0
        placed.append(
            {
                "item_id": idx,
                "transformation": {
                    "rotation": float(ang),
                    "translation": [float(col_x - lo_x), float(y - lo_y)],
                },
            }
        )
        y += ph + APPEND_GAP
        col_w = max(col_w, pw)

    return placed, {
        "total_guests": total_guests,
        "free_anchors": len(all_anchors),
        "inserted_void": inserted_void,
        "overflow_appended": len(overflow_queue),
    }


def split_complementary_blocks(
    data: dict[str, Any], target_n: int, n_blocks: int
) -> list[dict[int, int]]:
    """Partition `target_n * q` into `n_blocks` complementary sub-inventories.

    Concentrates copies of each of the largest piece types into a favored block
    (breaking whole-kit symmetry so identical large shapes self-interlock) while
    keeping total area balanced across all blocks.
    """
    pieces = data["pieces"]
    total_demands = {i: int(p["quantity"]) * int(target_n) for i, p in enumerate(pieces)}
    ranked = sorted(range(len(pieces)), key=lambda i: -piece_area(pieces[i]))

    blocks: list[dict[int, int]] = [{i: 0 for i in total_demands} for _ in range(n_blocks)]
    areas = [0.0 for _ in range(n_blocks)]

    for rank_idx, pidx in enumerate(ranked):
        qty = total_demands[pidx]
        p_area = piece_area(pieces[pidx])
        if rank_idx < n_blocks and qty >= n_blocks * 2:
            # Concentrate ~65% of this large piece type into its favored block, rest evenly
            fav = rank_idx
            fav_q = max(1, min(qty - (n_blocks - 1), int(round(0.65 * qty))))
            rem_q = qty - fav_q
            blocks[fav][pidx] = fav_q
            areas[fav] += fav_q * p_area
            others = [b for b in range(n_blocks) if b != fav]
            for j, b in enumerate(others):
                q_part = rem_q // len(others) + (1 if j < rem_q % len(others) else 0)
                blocks[b][pidx] = q_part
                areas[b] += q_part * p_area
        else:
            # Distribute copies greedily to the lowest-area block
            for _ in range(qty):
                b = min(range(n_blocks), key=lambda k: (areas[k], k))
                blocks[b][pidx] += 1
                areas[b] += p_area

    for i, total in total_demands.items():
        assert sum(b[i] for b in blocks) == total
    return blocks


def flip_placed_180(
    data: dict[str, Any], placed_items: list[dict[str, Any]], extent: float, W: float
) -> list[dict[str, Any]]:
    flipped = []
    pieces = data["pieces"]
    for it in placed_items:
        p = pieces[int(it["item_id"])]
        tr = it["transformation"]
        tx, ty = float(tr["translation"][0]), float(tr["translation"][1])
        rot = float(tr["rotation"])
        new_rot = rot if "radius" in p else (rot + 180.0) % 360.0
        flipped.append(
            {
                "item_id": int(it["item_id"]),
                "transformation": {
                    "rotation": new_rot,
                    "translation": [extent - tx, W - ty],
                },
            }
        )
    norm, _, _, _ = normalize_placed_items(data, flipped)
    return norm


def seam_slide_join(
    data: dict[str, Any],
    left_items: list[dict[str, Any]],
    right_items: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], float, int]:
    W = float(data["W"])
    left_norm, left_w, _, _ = normalize_placed_items(data, left_items)
    right_norm, right_w, _, _ = normalize_placed_items(data, right_items)
    right_flip = flip_placed_180(data, right_norm, right_w, W)

    left_objs = [_item_to_geometry(data, it) for it in left_norm]
    window = min(left_w, right_w) * 0.65
    near_left = []
    for g, r in left_objs:
        x0, y0, x1, y1 = (g.x - r, g.y - r, g.x + r, g.y + r) if r > 0 else g.bounds
        if x1 >= left_w - window:
            near_left.append((g, r, x1, box(x0, y0, x1, y1)))
    left_tree = STRtree([x[3] for x in near_left]) if near_left else None

    best_total = math.inf
    best_joined = None
    best_variant = 0

    for variant_idx, cand_right in enumerate((right_norm, right_flip)):
        r_norm, rw, _, _ = normalize_placed_items(data, cand_right)
        r_objs = [_item_to_geometry(data, it) for it in r_norm]
        near_right = []
        for g, r in r_objs:
            x0, y0, x1, y1 = (g.x - r, g.y - r, g.x + r, g.y + r) if r > 0 else g.bounds
            if x0 <= window:
                near_right.append((g, r, x0, y0, x1, y1))

        def is_clear(shift: float) -> bool:
            if left_tree is None:
                return True
            for rg, rr, rx0, ry0, rx1, ry1 in near_right:
                qbox = box(
                    rx0 + shift - SEAM_GAP,
                    ry0 - SEAM_GAP,
                    rx1 + shift + SEAM_GAP,
                    ry1 + SEAM_GAP,
                )
                hit_indices = left_tree.query(qbox)
                if len(hit_indices) == 0:
                    continue
                shifted_rg = (
                    Point(rg.x + shift, rg.y)
                    if rr > 0
                    else affinity.translate(rg, xoff=shift, yoff=0.0)
                )
                for li in hit_indices:
                    lg, lr, _, _ = near_left[int(li)]
                    if shifted_rg.distance(lg) - rr - lr < SEAM_GAP:
                        return False
            return True

        good = left_w + SEAM_GAP
        step = 6.0
        min_shift = max(0.0, left_w - window)
        while good - step >= min_shift and is_clear(good - step):
            good -= step
        bad = good - step
        for _ in range(14):
            mid = 0.5 * (good + bad)
            if is_clear(mid):
                good = mid
            else:
                bad = mid

        total_w = max(left_w, good + rw)
        if total_w < best_total:
            best_total = total_w
            best_variant = variant_idx
            shifted_right = copy.deepcopy(r_norm)
            for it in shifted_right:
                it["transformation"]["translation"][0] = (
                    float(it["transformation"]["translation"][0]) + good
                )
            best_joined = left_norm + shifted_right

    assert best_joined is not None
    joined_norm, joined_w, _, _ = normalize_placed_items(data, best_joined)
    return joined_norm, joined_w, best_variant


# ---------------------------------------------------------------------------
# Fast warm compress + explore drivers (exact_geom=False by default like I1d)
# ---------------------------------------------------------------------------


def warm_compress_only(
    data: dict[str, Any],
    inst: Any,
    target_n: int,
    initial_placed: list[dict[str, Any]],
    *,
    seconds: int,
    seed: int,
    workers: int,
    workdir: Path,
    deadline: float,
    stage_name: str,
) -> tuple[bool, dict[str, Any] | None, list[dict[str, Any]], float, dict[str, Any]]:
    demands = {i: int(p["quantity"]) * int(target_n) for i, p in enumerate(data["pieces"])}
    norm0, w0, _, _ = normalize_placed_items(data, initial_placed)
    warm = build_warm_doc(data, norm0, demands, sep=SEP_COMPRESS, rotation_mode="continuous")
    padded = pad_doc(warm, SEP_COMPRESS)
    placed_pad, _, info = run_sparrow(
        padded,
        workdir,
        explore_s=0,
        compress_s=max(4, int(seconds)),
        seed=seed,
        workers=workers,
        target_width=None,
        shrink_step=None,
        exact_geom=False,
        tune_params=None,
        hard_limit_s=seconds + 10.0,
    )
    st: dict[str, Any] = {"stage": stage_name, "target_n": target_n, **info}
    if placed_pad:
        p_out = unpad_items(placed_pad, SEP_COMPRESS)
        _, w1, _, _ = normalize_placed_items(data, p_out)
        st["unpadded_width_mm"] = round(w1, 3)
        ok, valid_out, vdiag = validate_candidate(data, inst, p_out, target_n, seed, deadline)
        st["validate"] = vdiag
        if ok:
            return True, valid_out, p_out, w1, st
        if w1 < w0:
            return False, None, p_out, w1, st
    return False, None, norm0, w0, st


def warm_absorb_and_compress(
    data: dict[str, Any],
    inst: Any,
    target_n: int,
    initial_placed: list[dict[str, Any]],
    *,
    seed: int,
    workers: int,
    tmp_root: Path,
    deadline: float,
    stage_prefix: str,
) -> tuple[bool, dict[str, Any] | None, float | None, list[dict[str, Any]]]:
    L = float(data["L"])
    demands = {i: int(p["quantity"]) * int(target_n) for i, p in enumerate(data["pieces"])}
    stages: list[dict[str, Any]] = []
    norm0, w0, _, _ = normalize_placed_items(data, initial_placed)
    best_width: float = w0
    cur_placed = norm0

    ok0, out0, diag0 = validate_candidate(data, inst, norm0, target_n, seed, deadline)
    stages.append({"stage": f"{stage_prefix}_initial_check", "width_mm": round(w0, 3), "validate": diag0})
    if ok0:
        return True, out0, w0, stages

    rem = deadline - time.perf_counter() - 6.0
    if rem < 12.0:
        return False, None, best_width, stages

    # Warm explore with fine 0.0025 shrink_step (~45% of remaining) to absorb overflow/seams smoothly
    expl_s = max(8, int(rem * 0.45))
    warm1 = build_warm_doc(data, cur_placed, demands, sep=SEP_EXPLORE, rotation_mode="continuous")
    pad1 = pad_doc(warm1, SEP_EXPLORE)
    p1_pad, _, info1 = run_sparrow(
        pad1,
        tmp_root / f"{stage_prefix}_wexpl_n{target_n}",
        explore_s=expl_s,
        compress_s=0,
        seed=seed + 31,
        workers=workers,
        target_width=L + 2.0 * SEP_EXPLORE - 0.15,
        shrink_step=0.0025,
        exact_geom=False,
        tune_params=STEP3_TUNE_PARAMS,
        hard_limit_s=expl_s + 10.0,
    )
    st1: dict[str, Any] = {"stage": f"{stage_prefix}_warm_explore", "target_n": target_n, **info1}
    if p1_pad:
        p1 = unpad_items(p1_pad, SEP_EXPLORE)
        _, w1, _, _ = normalize_placed_items(data, p1)
        st1["unpadded_width_mm"] = round(w1, 3)
        if w1 < best_width:
            best_width = w1
            cur_placed = p1
        ok1, out1, diag1 = validate_candidate(data, inst, p1, target_n, seed + 31, deadline)
        st1["validate"] = diag1
        stages.append(st1)
        if ok1:
            return True, out1, w1, stages
    else:
        stages.append(st1)

    # Fast warm compress (exact_geom=False, sep=1.005)
    rem2 = deadline - time.perf_counter() - 6.0
    if rem2 >= 8.0:
        ok2, out2, cur_placed, w2, st2 = warm_compress_only(
            data,
            inst,
            target_n,
            cur_placed,
            seconds=int(rem2),
            seed=seed + 47,
            workers=workers,
            workdir=tmp_root / f"{stage_prefix}_wcmpr_n{target_n}",
            deadline=deadline,
            stage_name=f"{stage_prefix}_warm_compress",
        )
        stages.append(st2)
        if w2 < best_width:
            best_width = w2
        if ok2:
            return True, out2, w2, stages

    return False, None, best_width, stages


# ---------------------------------------------------------------------------
# The 4 Tuned Oracle Arms
# ---------------------------------------------------------------------------


def run_arm_direct_aligned_cont(
    data: dict[str, Any],
    inst: Any,
    start_target_n: int,
    *,
    budget_s: float,
    seed: int,
    workers: int,
    tmp_root: Path,
    deadline: float,
) -> dict[str, Any]:
    """2-phase full-sheet: fast 4-angle [0,90,180,270] explore -> continuous 360° relax & compress."""
    L = float(data["L"])
    stages: list[dict[str, Any]] = []
    best_n = 0
    best_out = None
    best_width_by_n: dict[int, float] = {}
    cur_n = start_target_n

    while time.perf_counter() < deadline - 20.0 and cur_n <= start_target_n + 2:
        rem = deadline - time.perf_counter() - 6.0
        demands = {i: int(p["quantity"]) * int(cur_n) for i, p in enumerate(data["pieces"])}

        # Stage 1 (58%): fast discrete 4-angle [0, 90, 180, 270] full-sheet exploration
        expl_s = max(10, int(rem * 0.58))
        doc1 = build_sparrow_doc(
            data,
            demands,
            sep=SEP_EXPLORE,
            rotation_mode="discrete",
            discrete_angles=[0.0, 90.0, 180.0, 270.0],
        )
        pad1 = pad_doc(doc1, SEP_EXPLORE)
        p1_pad, _, info1 = run_sparrow(
            pad1,
            tmp_root / f"aligned_expl_n{cur_n}",
            explore_s=expl_s,
            compress_s=0,
            seed=seed + (cur_n - start_target_n) * 100,
            workers=workers,
            target_width=L + 2.0 * SEP_EXPLORE - 0.15,
            shrink_step=0.003,
            exact_geom=False,
            tune_params=STEP3_TUNE_PARAMS,
            hard_limit_s=expl_s + 10.0,
        )
        st1: dict[str, Any] = {"stage": "direct_aligned_explore", "target_n": cur_n, **info1}
        if not p1_pad:
            stages.append(st1)
            break

        p1 = unpad_items(p1_pad, SEP_EXPLORE)
        _, w1, _, _ = normalize_placed_items(data, p1)
        st1["unpadded_width_mm"] = round(w1, 3)
        best_width_by_n[cur_n] = min(best_width_by_n.get(cur_n, math.inf), w1)
        ok1, out1, diag1 = validate_candidate(data, inst, p1, cur_n, seed, deadline)
        st1["validate"] = diag1
        stages.append(st1)
        if ok1 and out1 is not None:
            best_n = cur_n
            best_out = out1
            cur_n += 1
            continue

        # Stage 2 (remaining 42%): unlock continuous 360° warm-start explore + compress!
        ok2, out2, bw2, st2 = warm_absorb_and_compress(
            data,
            inst,
            cur_n,
            p1,
            seed=seed + 55 + cur_n,
            workers=workers,
            tmp_root=tmp_root,
            deadline=deadline,
            stage_prefix="direct_aligned_cont",
        )
        stages.extend(st2)
        if bw2 is not None:
            best_width_by_n[cur_n] = min(best_width_by_n.get(cur_n, math.inf), bw2)
        if ok2 and out2 is not None:
            best_n = cur_n
            best_out = out2
            cur_n += 1
            continue
        break

    return {
        "best_n": best_n,
        "best_out": best_out,
        "best_width_by_n": best_width_by_n,
        "stages": stages,
    }


def run_arm_direct_prog_cont(
    data: dict[str, Any],
    inst: Any,
    start_target_n: int,
    *,
    budget_s: float,
    seed: int,
    workers: int,
    tmp_root: Path,
    deadline: float,
) -> dict[str, Any]:
    """Progressive full-sheet continuous shrink (0.004) + fast warm compress (sep=1.005)."""
    L = float(data["L"])
    stages: list[dict[str, Any]] = []
    best_n = 0
    best_out = None
    best_width_by_n: dict[int, float] = {}
    cur_n = start_target_n

    while time.perf_counter() < deadline - 20.0 and cur_n <= start_target_n + 2:
        rem = deadline - time.perf_counter() - 6.0
        demands = {i: int(p["quantity"]) * int(cur_n) for i, p in enumerate(data["pieces"])}
        expl_s = max(10, int(rem * 0.62))

        doc1 = build_sparrow_doc(data, demands, sep=SEP_EXPLORE, rotation_mode="continuous")
        pad1 = pad_doc(doc1, SEP_EXPLORE)
        p1_pad, _, info1 = run_sparrow(
            pad1,
            tmp_root / f"prog_expl_n{cur_n}",
            explore_s=expl_s,
            compress_s=0,
            seed=seed + 200 + (cur_n - start_target_n) * 100,
            workers=workers,
            target_width=L + 2.0 * SEP_EXPLORE - 0.15,
            shrink_step=0.004,
            exact_geom=False,
            tune_params=STEP3_TUNE_PARAMS,
            hard_limit_s=expl_s + 10.0,
        )
        st1: dict[str, Any] = {"stage": "direct_prog_explore", "target_n": cur_n, **info1}
        if not p1_pad:
            stages.append(st1)
            break

        p1 = unpad_items(p1_pad, SEP_EXPLORE)
        _, w1, _, _ = normalize_placed_items(data, p1)
        st1["unpadded_width_mm"] = round(w1, 3)
        best_width_by_n[cur_n] = min(best_width_by_n.get(cur_n, math.inf), w1)
        ok1, out1, diag1 = validate_candidate(data, inst, p1, cur_n, seed + 200, deadline)
        st1["validate"] = diag1
        stages.append(st1)
        if ok1 and out1 is not None:
            best_n = cur_n
            best_out = out1
            cur_n += 1
            continue

        rem2 = deadline - time.perf_counter() - 6.0
        if rem2 >= 10.0:
            ok2, out2, _, w2, st2 = warm_compress_only(
                data,
                inst,
                cur_n,
                p1,
                seconds=int(rem2),
                seed=seed + 217 + cur_n,
                workers=workers,
                workdir=tmp_root / f"prog_cmpr_n{cur_n}",
                deadline=deadline,
                stage_name="direct_prog_compress",
            )
            stages.append(st2)
            best_width_by_n[cur_n] = min(best_width_by_n.get(cur_n, math.inf), w2)
            if ok2 and out2 is not None:
                best_n = cur_n
                best_out = out2
                cur_n += 1
                continue
        break

    return {
        "best_n": best_n,
        "best_out": best_out,
        "best_width_by_n": best_width_by_n,
        "stages": stages,
    }


def run_arm_coarse_absorb(
    data: dict[str, Any],
    inst: Any,
    start_target_n: int,
    *,
    budget_s: float,
    seed: int,
    workers: int,
    tmp_root: Path,
    deadline: float,
) -> dict[str, Any]:
    L, W = float(data["L"]), float(data["W"])
    k_area = kit_area(data)
    pieces = data["pieces"]

    def split_sg(area_frac: float) -> tuple[list[int], list[int]]:
        large_idx, small_idx = [], []
        for i, p in enumerate(pieces):
            pa = piece_area(p)
            max_dim = (
                2.0 * float(p["radius"])
                if "radius" in p
                else max(
                    Polygon(p["vertices"]).bounds[2] - Polygon(p["vertices"]).bounds[0],
                    Polygon(p["vertices"]).bounds[3] - Polygon(p["vertices"]).bounds[1],
                )
            )
            if pa < area_frac * k_area and max_dim < 0.35 * W:
                small_idx.append(i)
            else:
                large_idx.append(i)
        return large_idx, small_idx

    large_idx, small_idx = split_sg(0.025)
    if not small_idx:
        large_idx, small_idx = split_sg(0.05)

    stages: list[dict[str, Any]] = [
        {"stage": "coarse_split", "large_types": len(large_idx), "small_types": len(small_idx)}
    ]
    best_n = 0
    best_out = None
    best_width_by_n: dict[int, float] = {}

    if not small_idx:
        # Clean fallback when all piece types are large: stepped-45 explore -> continuous compress
        return run_arm_direct_prog_cont(
            data,
            inst,
            start_target_n,
            budget_s=budget_s,
            seed=seed + 777,
            workers=workers,
            tmp_root=tmp_root,
            deadline=deadline,
        )

    cur_n = start_target_n
    while time.perf_counter() < deadline - 25.0 and cur_n <= start_target_n + 1:
        rem = deadline - time.perf_counter() - 6.0
        skel_s = max(10, int(rem * 0.36))
        skel_demands = {i: int(pieces[i]["quantity"]) * cur_n for i in large_idx}
        guest_demands = {i: int(pieces[i]["quantity"]) * cur_n for i in small_idx}

        skel_doc = build_sparrow_doc(data, skel_demands, sep=SEP_EXPLORE, rotation_mode="continuous")
        skel_pad = pad_doc(skel_doc, SEP_EXPLORE)
        e_sk = max(6, int(skel_s * 0.78))
        c_sk = max(2, skel_s - e_sk)
        p_skel_pad, _, info_sk = run_sparrow(
            skel_pad,
            tmp_root / f"coarse_skel_n{cur_n}",
            explore_s=e_sk,
            compress_s=c_sk,
            seed=seed + 400 + cur_n,
            workers=workers,
            target_width=L - 30.0 + 2.0 * SEP_EXPLORE,
            shrink_step=0.005,
            exact_geom=False,
            tune_params=STEP3_TUNE_PARAMS,
            hard_limit_s=skel_s + 10.0,
        )
        st_sk: dict[str, Any] = {"stage": "coarse_skeleton", "target_n": cur_n, **info_sk}
        if not p_skel_pad:
            stages.append(st_sk)
            break
        p_skel = unpad_items(p_skel_pad, SEP_EXPLORE)
        _, sk_w, _, _ = normalize_placed_items(data, p_skel)
        st_sk["skeleton_width_mm"] = round(sk_w, 3)
        stages.append(st_sk)

        guest_deadline = min(time.perf_counter() + min(30.0, rem * 0.10), deadline - 20.0)
        full_placed, g_stats = insert_guests_with_overflow(data, p_skel, guest_demands, guest_deadline)
        _, joined_w, _, _ = normalize_placed_items(data, full_placed)
        stages.append(
            {
                "stage": "coarse_guest_fill",
                "target_n": cur_n,
                **g_stats,
                "post_fill_width_mm": round(joined_w, 3),
            }
        )

        ok, out, bw, st_abs = warm_absorb_and_compress(
            data,
            inst,
            cur_n,
            full_placed,
            seed=seed + 500 + cur_n,
            workers=workers,
            tmp_root=tmp_root,
            deadline=deadline,
            stage_prefix="coarse_absorb",
        )
        stages.extend(st_abs)
        if bw is not None:
            best_width_by_n[cur_n] = min(best_width_by_n.get(cur_n, math.inf), bw)
        if ok and out is not None:
            best_n = cur_n
            best_out = out
            cur_n += 1
        else:
            break

    return {
        "best_n": best_n,
        "best_out": best_out,
        "best_width_by_n": best_width_by_n,
        "stages": stages,
    }


def run_arm_comp_block_squeeze(
    data: dict[str, Any],
    inst: Any,
    start_target_n: int,
    *,
    budget_s: float,
    seed: int,
    workers: int,
    tmp_root: Path,
    deadline: float,
) -> dict[str, Any]:
    stages: list[dict[str, Any]] = []
    best_n = 0
    best_out = None
    best_width_by_n: dict[int, float] = {}

    cur_n = start_target_n
    while time.perf_counter() < deadline - 30.0 and cur_n <= start_target_n + 1:
        total_pcs = sum(int(p["quantity"]) * cur_n for p in data["pieces"])
        n_blocks = max(2, min(4, round(total_pcs / 160)))
        blocks = split_complementary_blocks(data, cur_n, n_blocks)
        rem = deadline - time.perf_counter() - 8.0
        block_s = max(10, int((rem * 0.56) / n_blocks))

        blocks_placed = []
        failed_block = False
        for b_idx, inv in enumerate(blocks):
            doc_b = build_sparrow_doc(
                data,
                inv,
                sep=SEP_BLOCK,
                rotation_mode="discrete",
                discrete_angles=[0.0, 90.0, 180.0, 270.0],
            )
            pad_b = pad_doc(doc_b, SEP_BLOCK)
            e_s = max(6, int(block_s * 0.72))
            c_s = max(3, block_s - e_s)
            p_pad, _, info_b = run_sparrow(
                pad_b,
                tmp_root / f"comp_blk_{b_idx}_n{cur_n}",
                explore_s=e_s,
                compress_s=c_s,
                seed=seed + 600 + cur_n * 10 + b_idx,
                workers=workers,
                target_width=None,
                shrink_step=0.003,
                exact_geom=False,
                tune_params=STEP3_TUNE_PARAMS,
                hard_limit_s=block_s + 10.0,
            )
            st_b: dict[str, Any] = {
                "stage": f"comp_block_{b_idx}",
                "target_n": cur_n,
                "n_blocks": n_blocks,
                "pieces": sum(inv.values()),
                **info_b,
            }
            if not p_pad:
                stages.append(st_b)
                failed_block = True
                break
            p_unpad = unpad_items(p_pad, SEP_BLOCK)
            _, bw_blk, _, _ = normalize_placed_items(data, p_unpad)
            st_b["width_mm"] = round(bw_blk, 3)
            stages.append(st_b)
            blocks_placed.append(p_unpad)

        if failed_block:
            break

        joined = blocks_placed[0]
        flips = []
        joined_w = 0.0
        for nxt in blocks_placed[1:]:
            joined, joined_w, fvar = seam_slide_join(data, joined, nxt)
            flips.append(bool(fvar == 1))
        stages.append(
            {
                "stage": "comp_seam_slide",
                "target_n": cur_n,
                "n_blocks": n_blocks,
                "joined_width_mm": round(joined_w, 3),
                "flips_180": flips,
            }
        )

        ok, out, bw, st_sq = warm_absorb_and_compress(
            data,
            inst,
            cur_n,
            joined,
            seed=seed + 800 + cur_n,
            workers=workers,
            tmp_root=tmp_root,
            deadline=deadline,
            stage_prefix="comp_squeeze",
        )
        stages.extend(st_sq)
        if bw is not None:
            best_width_by_n[cur_n] = min(best_width_by_n.get(cur_n, math.inf), bw)
        if ok and out is not None:
            best_n = cur_n
            best_out = out
            cur_n += 1
        else:
            break

    return {
        "best_n": best_n,
        "best_out": best_out,
        "best_width_by_n": best_width_by_n,
        "stages": stages,
    }


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python oracle_worker.py <batch_id>", file=sys.stderr)
        return 2

    started = time.monotonic()
    batch_id = sys.argv[1]
    out_dir = ROOT / "out"
    out_dir.mkdir(parents=True, exist_ok=True)

    ph_path = ROOT / "payload_hashes.json"
    if ph_path.is_file():
        expected_map = json.loads(ph_path.read_text(encoding="utf-8"))
        for rel_name, expected_sha in expected_map.items():
            actual_sha = sha256_bytes((ROOT / rel_name).read_bytes())
            if actual_sha != expected_sha:
                raise RuntimeError(f"Payload SHA-256 mismatch: {rel_name}")

    checker_sha = sha256_bytes((ROOT / "checker" / "checker.py").read_bytes())
    assert checker_sha == EXPECTED_CHECKER_SHA, f"Checker modified: {checker_sha}"

    os.chmod(SPARROW_EXE, 0o755)
    shard_plan = json.loads((ROOT / "shard_plan.json").read_text(encoding="utf-8"))
    job = shard_plan["jobs"][batch_id]
    params = job["params"]

    case_id = str(params["case_id"])
    arm = str(params["arm"])
    v1_300_n = int(params["v1_300_n"])
    v1_1800_n = int(params["v1_1800_n"])
    target_n = int(params["target_n"])
    seed = int(params.get("seed", 42))
    budget_s = float(job.get("solver_budget_s") or 600.0)

    inp_path = ROOT / "in" / f"{case_id}.json"
    data = json.loads(inp_path.read_text(encoding="utf-8"))
    inst = parse_instance(data)
    k_area = kit_area(data)
    sheet_area = float(data["L"]) * float(data["W"])

    avail_cpus = (
        len(os.sched_getaffinity(0))
        if hasattr(os, "sched_getaffinity")
        else (os.cpu_count() or 1)
    )
    req_cpus = job.get("cpus")
    workers = max(1, min(avail_cpus, int(req_cpus))) if req_cpus else avail_cpus
    deadline = time.perf_counter() + budget_s - 8.0

    arm_fn_map = {
        "direct_aligned_cont": run_arm_direct_aligned_cont,
        "direct_prog_cont": run_arm_direct_prog_cont,
        "coarse_absorb": run_arm_coarse_absorb,
        "comp_block_squeeze": run_arm_comp_block_squeeze,
    }
    if arm not in arm_fn_map:
        raise ValueError(f"Unknown oracle arm: {arm}")

    with tempfile.TemporaryDirectory(prefix="oracle88_") as tmp_str:
        arm_res = arm_fn_map[arm](
            data,
            inst,
            target_n,
            budget_s=budget_s,
            seed=seed,
            workers=workers,
            tmp_root=Path(tmp_str),
            deadline=deadline,
        )

    best_n = int(arm_res["best_n"])
    best_out = arm_res["best_out"]
    best_width_by_n: dict[int, float] = arm_res["best_width_by_n"]

    final_verdict: dict[str, Any] = {"valid": False, "margin_ok": False, "n": 0}
    if best_out is not None and best_n > 0:
        v = checker_check(inst, best_out)
        aud = safety.margin_audit(data, best_out, required=1.0001)
        final_verdict = {
            "valid": bool(v.get("valid")),
            "margin_ok": bool(aud.get("margin_ok")),
            "n": int(v.get("n", 0)),
            "utilization": float(v.get("utilization", 0.0)),
            "min_gap_lb": aud.get("minimum_gap_lower_bound_mm"),
        }
        if not (final_verdict["valid"] and final_verdict["margin_ok"] and final_verdict["n"] == best_n):
            best_n = 0
            best_out = None

    w_target = best_width_by_n.get(target_n)
    strip_density_target = (
        round((target_n * k_area) / (w_target * float(data["W"])) * 100.0, 4)
        if w_target and w_target > 0
        else None
    )
    next_unsolved_n = max(target_n, best_n + 1) if best_n >= target_n else target_n
    w_next = best_width_by_n.get(next_unsolved_n)
    strip_density_next = (
        round((next_unsolved_n * k_area) / (w_next * float(data["W"])) * 100.0, 4)
        if w_next and w_next > 0
        else None
    )

    result_obj = {
        "batch_id": batch_id,
        "run_tag": shard_plan.get("run_tag"),
        "owner": shard_plan.get("owner"),
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "case_id": case_id,
        "arm": arm,
        "v1_300_n": v1_300_n,
        "v1_1800_n": v1_1800_n,
        "target_n": target_n,
        "achieved_n": best_n,
        "solved_plus1": best_n >= target_n,
        "solved_plus2": best_n >= target_n + 1,
        "achieved_coverage_pct": round((best_n * k_area / sheet_area) * 100.0, 4) if best_n > 0 else 0.0,
        "kit_area_pct": round((k_area / sheet_area) * 100.0, 6),
        "best_target_width_mm": round(w_target, 3) if w_target is not None else None,
        "best_target_strip_density_pct": strip_density_target,
        "best_next_n": next_unsolved_n,
        "best_next_width_mm": round(w_next, 3) if w_next is not None else None,
        "best_next_strip_density_pct": strip_density_next,
        "best_width_by_n": {str(k): round(v, 3) for k, v in sorted(best_width_by_n.items())},
        "final_verdict": final_verdict,
        "workers_used": workers,
        "budget_s": budget_s,
        "wall_s": round(time.monotonic() - started, 3),
        "cpu_model": read_cpu_model(),
        "mem_total": read_mem_total(),
        "checker_sha256": checker_sha,
        "stages": arm_res["stages"],
    }

    result_bytes = (json.dumps(result_obj, indent=2, allow_nan=False) + "\n").encode("utf-8")
    (out_dir / "result.json").write_bytes(result_bytes)
    output_hashes = {"result.json": sha256_bytes(result_bytes)}

    if best_out is not None and best_n >= target_n:
        layout_bytes = json.dumps(best_out, allow_nan=False, separators=(",", ":")).encode("utf-8")
        (out_dir / "best_layout.json").write_bytes(layout_bytes)
        output_hashes["best_layout.json"] = sha256_bytes(layout_bytes)

    (out_dir / "output_hashes.json").write_text(
        json.dumps(output_hashes, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    print(
        json.dumps(
            {
                "batch": batch_id,
                "case": case_id,
                "arm": arm,
                "v1_1800": v1_1800_n,
                "achieved_n": best_n,
                "w_target": result_obj["best_target_width_mm"],
                "dens_target": strip_density_target,
                "wall_s": result_obj["wall_s"],
            }
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
