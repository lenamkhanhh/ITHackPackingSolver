"""Construct a paired warm-start Sparrow solution JSON (E2-pair)."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from scipy.signal import fftconvolve
import shapely
from shapely.affinity import rotate, translate
from shapely.geometry import Polygon

try:
    from experiments.microbench.make_instance import (
        MIN_ITEM_SEPARATION,
        build_sparrow_instance,
        circle_to_polygon_coords,
        compute_kit_area,
    )
except ImportError:
    from make_instance import (  # type: ignore[no-redef]
        MIN_ITEM_SEPARATION,
        build_sparrow_instance,
        circle_to_polygon_coords,
        compute_kit_area,
    )

COARSE_STEP_MM = 2.0
FINE_STEP_MM = 0.25
WALL_MARGIN_MM = 0.52


@dataclass(frozen=True)
class PairResult:
    """Relative placements of a 2-piece pair shifted so combined bbox starts at (0, 0)."""

    theta_deg: float
    width: float
    height: float
    bbox_area: float
    gap_mm: float
    rot_a_deg: float
    trans_a: tuple[float, float]
    rot_b_deg: float
    trans_b: tuple[float, float]


def _make_base_polygon(piece: dict[str, Any]) -> tuple[Polygon, bool]:
    """Return (base_polygon, is_circle) in original item coordinates."""
    if "radius" in piece:
        return Polygon(circle_to_polygon_coords(float(piece["radius"]))), True
    return Polygon(piece["vertices"]), False


def _find_best_for_angle(
    base: Polygon,
    theta_deg: float,
    gap: float,
    coarse_step: float,
    current_best_area: float,
    strip_height: float | None,
) -> tuple[float, float, float, float, tuple[float, float], tuple[float, float], Polygon, Polygon] | None:
    """Exact coarse grid search for a single angle theta_deg using FFT overlap pruning."""
    a_rot = rotate(base, theta_deg, origin=(0.0, 0.0))
    ax0, ay0, ax1, ay1 = a_rot.bounds
    w = ax1 - ax0
    h = ay1 - ay0
    a = translate(a_rot, -ax0, -ay0)

    b_rot = rotate(base, theta_deg + 180.0, origin=(0.0, 0.0))
    bx0, by0, bx1, by1 = b_rot.bounds
    b0 = translate(b_rot, -bx0, -by0)

    max_h_allowed = (strip_height - 2.0 * WALL_MARGIN_MM) if strip_height is not None else math.inf

    shapely.prepare(a)
    best_area = current_best_area
    best_dx: float | None = None
    best_dy: float | None = None
    best_gap = -1.0

    # Check exact side-by-side placements first (guaranteed feasible & tight upper bound)
    sbs_gap = gap + 1e-7
    for tdx, tdy in ((w + sbs_gap, 0.0), (0.0, h + sbs_gap)):
        ph = h + abs(tdy)
        if ph > max_h_allowed:
            continue
        area = (w + abs(tdx)) * ph
        if area < best_area:
            b_cand = translate(b0, tdx, tdy)
            d = float(a.distance(b_cand))
            if d >= gap:
                best_area = area
                best_dx = tdx
                best_dy = tdy
                best_gap = d

    # Exact FFT overlap filter on the coarse_step grid:
    # Any offset (di*step, dj*step) where an interior grid point of A hits an interior grid point
    # of B + (dx, dy) has distance == 0 < gap with 100% certainty (zero false negatives).
    nx = max(1, int(math.floor(w / coarse_step)) + 1)
    ny = max(1, int(math.floor(h / coarse_step)) + 1)
    gx = np.arange(nx, dtype=np.float64) * coarse_step
    gy = np.arange(ny, dtype=np.float64) * coarse_step
    xx, yy = np.meshgrid(gx, gy, indexing="ij")
    shapely.prepare(b0)
    mask_a = shapely.contains_xy(a, xx, yy).astype(np.float64)
    mask_b = shapely.contains_xy(b0, xx, yy).astype(np.float64)

    corr = fftconvolve(mask_a, mask_b[::-1, ::-1], mode="full")

    mx = int(math.ceil((w + gap) / coarse_step))
    my = int(math.ceil((h + gap) / coarse_step))
    di_vals = np.arange(-mx, mx + 1)
    dj_vals = np.arange(-my, my + 1)
    di_grid, dj_grid = np.meshgrid(di_vals, dj_vals, indexing="ij")
    dx_grid = di_grid * coarse_step
    dy_grid = dj_grid * coarse_step
    ph_grid = h + np.abs(dy_grid)
    areas = (w + np.abs(dx_grid)) * ph_grid

    ci = di_grid + (nx - 1)
    cj = dj_grid + (ny - 1)
    in_corr = (ci >= 0) & (ci < corr.shape[0]) & (cj >= 0) & (cj < corr.shape[1])
    definitely_overlap = np.zeros_like(di_grid, dtype=bool)
    definitely_overlap[in_corr] = corr[ci[in_corr], cj[in_corr]] > 0.5

    cand_mask = (areas < best_area) & (ph_grid <= max_h_allowed) & (~definitely_overlap)
    if np.any(cand_mask):
        cand_x = dx_grid[cand_mask]
        cand_y = dy_grid[cand_mask]
        cand_a = areas[cand_mask]
        order = np.argsort(cand_a)
        b_coords = np.asarray(b0.exterior.coords, dtype=np.float64)
        for idx in order:
            area_val = float(cand_a[idx])
            if area_val >= best_area:
                break
            dx = float(cand_x[idx])
            dy = float(cand_y[idx])
            b_cand = Polygon(b_coords + np.array([dx, dy]))
            if not shapely.dwithin(a, b_cand, gap - 1e-6):
                d = float(a.distance(b_cand))
                if d >= gap:
                    best_area = area_val
                    best_dx = dx
                    best_dy = dy
                    best_gap = d
                    break

    if best_dx is None or best_dy is None:
        return None
    return (best_area, best_dx, best_dy, best_gap, (-ax0, -ay0), (-bx0, -by0), a, b0)


def _refine_pair(
    a: Polygon,
    b0: Polygon,
    w: float,
    h: float,
    center_dx: float,
    center_dy: float,
    gap: float,
    fine_step: float,
    radius_mm: float,
    current_best_area: float,
    strip_height: float | None,
) -> tuple[float, float, float, float] | None:
    """Fine grid refinement at fine_step around (center_dx, center_dy)."""
    max_h_allowed = (strip_height - 2.0 * WALL_MARGIN_MM) if strip_height is not None else math.inf
    steps = int(round(radius_mm / fine_step))
    offs = np.arange(-steps, steps + 1, dtype=np.float64) * fine_step
    dx_vals = center_dx + offs
    dy_vals = center_dy + offs
    dx_grid, dy_grid = np.meshgrid(dx_vals, dy_vals, indexing="ij")
    ph_grid = h + np.abs(dy_grid)
    areas = (w + np.abs(dx_grid)) * ph_grid

    cand_mask = (areas < current_best_area) & (ph_grid <= max_h_allowed)
    if not np.any(cand_mask):
        return None

    cand_x = dx_grid[cand_mask]
    cand_y = dy_grid[cand_mask]
    cand_a = areas[cand_mask]
    order = np.argsort(cand_a)
    b_coords = np.asarray(b0.exterior.coords, dtype=np.float64)
    shapely.prepare(a)

    for idx in order:
        area_val = float(cand_a[idx])
        if area_val >= current_best_area:
            break
        dx = float(cand_x[idx])
        dy = float(cand_y[idx])
        b_cand = Polygon(b_coords + np.array([dx, dy]))
        if not shapely.dwithin(a, b_cand, gap - 1e-6):
            d = float(a.distance(b_cand))
            if d >= gap:
                return (area_val, dx, dy, d)
    return None


def find_best_pair(
    piece: dict[str, Any],
    gap: float = MIN_ITEM_SEPARATION,
    strip_height: float | None = None,
    coarse_step: float = COARSE_STEP_MM,
    fine_step: float = FINE_STEP_MM,
) -> PairResult:
    """Find the minimum-bbox-area pair of (piece @ theta, piece @ theta+180) separated by >= gap."""
    base, is_circle = _make_base_polygon(piece)

    if is_circle:
        ax0, ay0, ax1, ay1 = base.bounds
        w = ax1 - ax0
        h = ay1 - ay0
        # Discrete [0] orientation for circles: place two identical circles side-by-side at 0 deg.
        a = translate(base, -ax0, -ay0)
        dx = w + gap
        b = translate(a, dx, 0.0)
        d = float(a.distance(b))
        pw = w + dx
        ph = h
        return PairResult(
            theta_deg=0.0,
            width=pw,
            height=ph,
            bbox_area=pw * ph,
            gap_mm=d,
            rot_a_deg=0.0,
            trans_a=(-ax0, -ay0),
            rot_b_deg=0.0,
            trans_b=(-ax0 + dx, -ay0),
        )

    # Try constrained to strip_height first; if impossible (giant piece), fall back to unconstrained.
    for h_limit in (strip_height, None):
        coarse_candidates: list[
            tuple[float, float, float, float, float, tuple[float, float], tuple[float, float], Polygon, Polygon]
        ] = []
        running_best = math.inf
        # Allow a small slack above running_best during coarse scan so an angle that improves
        # after 0.25mm refinement isn't prematurely missed.
        for deg in range(0, 180, 10):
            search_cap = running_best * 1.05 if math.isfinite(running_best) else math.inf
            res = _find_best_for_angle(base, float(deg), gap, coarse_step, search_cap, h_limit)
            if res is not None:
                area, dx, dy, d, ta, tb, a_poly, b0_poly = res
                coarse_candidates.append((area, float(deg), dx, dy, d, ta, tb, a_poly, b0_poly))
                if area < running_best:
                    running_best = area

        if not coarse_candidates:
            continue

        coarse_candidates.sort(key=lambda item: item[0])
        best_overall: tuple[float, float, float, float, float, tuple[float, float], tuple[float, float], float, float] | None = None
        best_area = math.inf

        for area_c, deg, dx_c, dy_c, d_c, ta, tb, a_poly, b0_poly in coarse_candidates:
            if area_c > running_best * 1.05:
                break
            ax0, ay0, ax1, ay1 = a_poly.bounds
            w = ax1 - ax0
            h = ay1 - ay0
            cur_area, cur_dx, cur_dy, cur_d = area_c, dx_c, dy_c, d_c

            refined = _refine_pair(
                a_poly,
                b0_poly,
                w,
                h,
                dx_c,
                dy_c,
                gap,
                fine_step,
                coarse_step,
                min(cur_area, best_area),
                h_limit,
            )
            if refined is not None:
                cur_area, cur_dx, cur_dy, cur_d = refined

            if cur_area < best_area:
                best_area = cur_area
                best_overall = (cur_area, deg, cur_dx, cur_dy, cur_d, ta, tb, w, h)

        if best_overall is not None:
            area_f, deg, dx, dy, d_f, (tax, tay), (tbx, tby), w, h = best_overall
            shift_x = -min(0.0, dx)
            shift_y = -min(0.0, dy)
            pw = w + abs(dx)
            ph = h + abs(dy)
            return PairResult(
                theta_deg=deg,
                width=pw,
                height=ph,
                bbox_area=area_f,
                gap_mm=d_f,
                rot_a_deg=deg,
                trans_a=(tax + shift_x, tay + shift_y),
                rot_b_deg=(deg + 180.0) % 360.0,
                trans_b=(tbx + dx + shift_x, tby + dy + shift_y),
            )

    raise RuntimeError("Failed to construct any feasible pair")


def build_pair_init_solution(
    case_data: dict[str, Any],
    k: int,
    name: str,
    min_item_separation: float = MIN_ITEM_SEPARATION,
) -> dict[str, Any]:
    """Build a Sparrow ExtSPOutput warm-start JSON by pairing pieces and shelf-packing left-to-right."""
    instance = build_sparrow_instance(case_data, k, name, min_item_separation=min_item_separation)
    strip_height = float(case_data["W"])
    kit_area = compute_kit_area(case_data)

    # Each unit: (width, height, sort_key, list of (item_id, rot_deg, (rx, ry)))
    units: list[tuple[float, float, int, list[tuple[int, float, tuple[float, float]]]]] = []

    for item_id, piece in enumerate(case_data["pieces"]):
        demand = int(k) * int(piece["quantity"])
        n_pairs = demand // 2
        n_singles = demand % 2

        if n_pairs > 0:
            pair = find_best_pair(piece, gap=min_item_separation, strip_height=strip_height)
            rel_pair = [
                (item_id, pair.rot_a_deg, pair.trans_a),
                (item_id, pair.rot_b_deg, pair.trans_b),
            ]
            for _ in range(n_pairs):
                units.append((pair.width, pair.height, item_id, rel_pair))

        if n_singles > 0:
            base, _ = _make_base_polygon(piece)
            bx0, by0, bx1, by1 = base.bounds
            sw = bx1 - bx0
            sh = by1 - by0
            rel_single = [(item_id, 0.0, (-bx0, -by0))]
            units.append((sw, sh, item_id, rel_single))

    # Vertical shelf packing from left to right (tallest/widest columns first for compact shelves)
    units.sort(key=lambda u: (-u[0], -u[1], u[2]))

    cur_x = WALL_MARGIN_MM
    cur_y = WALL_MARGIN_MM
    col_w = 0.0
    placed_items: list[dict[str, Any]] = []

    for uw, uh, _iid, rels in units:
        if cur_y > WALL_MARGIN_MM and cur_y + uh > strip_height - WALL_MARGIN_MM:
            cur_x += col_w + min_item_separation
            cur_y = WALL_MARGIN_MM
            col_w = 0.0

        if cur_y + uh > strip_height - WALL_MARGIN_MM:
            place_y = max(0.0, (strip_height - uh) * 0.5)
        else:
            place_y = cur_y

        for item_id, rot_deg, (rx, ry) in rels:
            placed_items.append(
                {
                    "item_id": int(item_id),
                    "transformation": {
                        "rotation": float(rot_deg),
                        "translation": [float(cur_x + rx), float(place_y + ry)],
                    },
                }
            )

        cur_y += uh + min_item_separation
        col_w = max(col_w, uw)

    strip_width = float(cur_x + col_w + WALL_MARGIN_MM)
    density = float((int(k) * kit_area) / (strip_width * strip_height)) if strip_width > 0.0 else 0.0

    output = dict(instance)
    output["solution"] = {
        "strip_width": strip_width,
        "layout": {
            "container_id": 0,
            "placed_items": placed_items,
            "density": density,
        },
        "density": density,
        "run_time_sec": 0,
    }
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Path to contest input JSON")
    parser.add_argument("--k", type=int, default=4, help="Number of kits in block")
    parser.add_argument("--out", required=True, help="Path to write Sparrow warm-start solution JSON")
    parser.add_argument("--name", default=None, help="Instance name")
    parser.add_argument("--sep", type=float, default=MIN_ITEM_SEPARATION, help="min_item_separation (mm)")
    args = parser.parse_args()

    in_path = Path(args.input)
    case_data = json.loads(in_path.read_text(encoding="utf-8-sig"))
    inst_name = args.name or f"{in_path.stem}_pair_k{args.k}"
    sol = build_pair_init_solution(case_data, args.k, inst_name, min_item_separation=args.sep)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(sol), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
