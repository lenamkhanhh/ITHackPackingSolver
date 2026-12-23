"""Big-Jump #3 (Direct Fixed-Box 6000mm Feasibility) & Big-Jump #4 (180-deg Alternating Periodic-X p2).

Uses the exact `spyrrow v0.10.0` + `tile_v2` API (`_strip_instance_counts`, `PlacedItem(id, (x,y), deg)`,
`StripPackingSolution(w, items)`, `instance.solve(config, initial_solution=..., overrides=...)`).
Zero modifications to `checker/checker.py` or `solver/safety.py`.
"""
from __future__ import annotations

from collections import Counter
import math
from pathlib import Path
import sys
import time
from typing import Any

from shapely.strtree import STRtree

_THIS_DIR = Path(__file__).resolve().parent
_BOLT_DIR = _THIS_DIR.parent / "bolt_z300"
_PER_DIR = _THIS_DIR.parent / "periodic_x"
for _d in (_BOLT_DIR, _PER_DIR):
    if _d.is_dir() and str(_d) not in sys.path:
        sys.path.insert(0, str(_d))

from orientation import OrientationPolicy  # noqa: E402
import tile_v2 as tv2  # noqa: E402
import unroll_periodic as up  # noqa: E402


# ======================================================================
# Big-Jump #3: Direct Fixed-Box `[0, target_width] x [0, W]` Feasibility
# ======================================================================

def fixed_box_solve_spyrrow(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    tiles: list[tv2.Tile],
    offsets: list[float],
    variants: list[int],
    *,
    target_n: int,
    target_width: float,
    seconds: int,
    seed: int,
    workers: int,
    policy: OrientationPolicy,
    validate_fn: Any,
    tag: str = "fixed_box",
) -> tuple[tv2.Tile | None, float, dict[str, Any]]:
    """Run Rust `optimize_fixed_box` directly at locked `[0, target_width] x [0, W]`.

    Returns `(valid_tile, actual_extent, info)` if collision-free feasibility at `<= target_width`
    passes unchanged `checker.py` + `margin_audit >= 1.0001 mm`, else `(None, inf, info)`.
    """
    t0 = time.monotonic()
    if seconds < 2:
        return None, math.inf, {"ok": False, "reason": "budget_too_small"}

    width = float(problem["W"])
    length = float(problem["L"])

    combined: list[tuple[str, float, float, float]] = []
    for tile, off, var in zip(tiles, offsets, variants):
        for pid, ang, tx, ty in tile.placed[var]:
            combined.append((pid, float(ang), float(tx + off), float(ty)))

    if not combined:
        return None, math.inf, {"ok": False, "reason": "empty_chain"}

    bbs = [up._piece_geom(pid, ang, tx, ty, pieces)[2] for pid, ang, tx, ty in combined]
    min_x = min(b[0] for b in bbs)
    max_x = max(b[2] for b in bbs)
    min_y = min(b[1] for b in bbs)
    max_y = max(b[3] for b in bbs)
    init_extent = max_x - min_x

    # Normalize cleanly to [0, init_extent] x [0, max_y - min_y]
    norm_in = [(pid, ang, tx - min_x, ty - min_y) for pid, ang, tx, ty in combined]
    counts = dict(Counter(pid for pid, _, _, _ in norm_in))

    options = {k: v for k, v in tv2.SPARROW_OPTIONS.items() if k != "narrow_concavity_cutoff"}
    orientations = policy.spyrrow_squeeze_orientations(pieces)
    start_relief = max((float(t.relief) for t in tiles), default=0.0)
    relief = min(tv2.SQUEEZE_RELIEF_MAX, max(0.0, start_relief))

    result = None
    used_margin = 0.0
    last_err = "infeasible"

    while relief <= tv2.SQUEEZE_RELIEF_MAX + 1e-9:
        sep = tv2.SQUEEZE_SEPARATION - relief
        margin = sep + tv2.SQUEEZE_RELIEF + relief
        used_margin = margin
        init_w_in = float(init_extent + 2.0 * margin)
        target_w_in = float(target_width + 2.0 * margin)

        state = spyrrow_mod.StripPackingSolution(
            init_w_in,
            [
                spyrrow_mod.PlacedItem(pid, (tx + margin, ty + margin), ang)
                for pid, ang, tx, ty in norm_in
            ],
        )
        instance = tv2._strip_instance_counts(
            spyrrow_mod,
            pieces,
            counts,
            width - tv2.HEIGHT_TRIM + 2.0 * margin,
            orientations,
        )
        config = spyrrow_mod.StripPackingConfig(
            total_computation_time=None,
            exploration_time=0,
            compression_time=max(2, int(seconds)),
            min_items_separation=sep,
            num_workers=max(1, int(workers)),
            seed=int(seed),
            early_termination=False,
            poly_simpl_tolerance=None,
            **options,
        )
        overrides = {
            "fixed_box_target": target_w_in,
            "cmpr_strikes": 4.0,
            "cmpr_iters": 140.0,
        }
        try:
            result = instance.solve(config, initial_solution=state, overrides=overrides)
            break
        except (ValueError, RuntimeError) as exc:
            last_err = str(exc)
            # Only retry with higher relief if initial_solution itself was rejected as infeasible!
            if "fixed_box_infeasible" in last_err:
                break
            relief += tv2.SQUEEZE_RELIEF

    if result is None:
        return None, math.inf, {
            "ok": False,
            "reason": last_err[:180],
            "init_len": round(init_extent, 2),
            "target_w": round(target_width, 2),
            "wall_s": round(time.monotonic() - t0, 2),
        }

    out_tuples: list[tuple[str, float, float, float]] = []
    for pi in result.placed_items:
        if getattr(pi, "reflected", False):
            return None, math.inf, {"ok": False, "reason": "reflected_item"}
        out_tuples.append(
            (
                str(pi.id),
                float(pi.rotation),
                float(pi.translation[0]) - used_margin,
                float(pi.translation[1]) - used_margin,
            )
        )

    layout, norm_out, actual_ext, out_max_y = tv2._layout_from_placed_tuples(out_tuples, pieces)
    val_res = validate_fn({**problem, "L": int(max(math.ceil(length), math.ceil(actual_ext) + 2))}, layout)
    valid = (out_max_y <= width + tv2.EPSILON) and bool(val_res["valid"])
    if not valid:
        return None, math.inf, {
            "ok": False,
            "reason": "checker_failed",
            "errors": [str(e) for e in val_res.get("errors", [])[:2]],
            "actual_ext": round(actual_ext, 3),
            "wall_s": round(time.monotonic() - t0, 2),
        }

    out_tile = tv2.Tile(
        sets=target_n,
        extent=actual_ext,
        layout=layout,
        pieces=pieces,
        width=width,
        placed_tuples=norm_out,
        allow_180_flip=policy.allow_180_flip,
        tag=tag,
        relief=min(tv2.SQUEEZE_RELIEF_MAX, relief),
    )
    return out_tile, actual_ext, {
        "ok": True,
        "init_len": round(init_extent, 2),
        "target_w": round(target_width, 2),
        "actual_ext": round(actual_ext, 3),
        "fits_L": bool(actual_ext <= length - tv2.EPSILON),
        "wall_s": round(time.monotonic() - t0, 2),
    }


# ======================================================================
# Big-Jump #4: Exact 180-deg Alternating Periodic-X (`p2`) Wallpaper
# ======================================================================

def choose_p2_k(
    pieces: dict[str, Any],
    width: float,
    length: float,
    ub: int,
) -> tuple[int, int] | None:
    """Select primary & secondary half-period kit counts `(k_p2, k_p2_alt)` for `p2` wallpaper.

    Sweet spot: `10 <= k * per_set <= 56`, `q = ub // k >= 4`, `P_est >= 260 mm`.
    """
    per_set = sum(int(p.quantity) for p in pieces.values())
    set_area = sum(float(p.area) * int(p.quantity) for p in pieces.values())
    if per_set <= 0 or set_area <= 0.0 or ub < 4:
        return None

    def _p_est(k: int) -> float:
        return (k * set_area) / (width * 0.84)

    cands: list[tuple[float, int]] = []
    for k in range(1, max(2, ub // 3) + 1):
        pcs = k * per_set
        q = ub // k
        if q < 4:
            continue
        if pcs < 10 or pcs > 56:
            continue
        pe = _p_est(k)
        if pe < 260.0 or pe > 0.30 * length:
            continue
        target_pcs = 28.0
        score = abs(pcs - target_pcs) / target_pcs + (0.15 if q < 6 else 0.0)
        cands.append((score, k))

    if not cands:
        for k in range(1, max(2, ub // 4) + 1):
            if k * per_set <= 64 and (ub // k) >= 4:
                cands.append((float(k), k))
    if not cands:
        return None

    cands.sort()
    k1 = cands[0][1]
    k2 = cands[1][1] if len(cands) >= 2 else k1
    return k1, k2


def _p2_transform_tuple(
    pid: str,
    angle: float,
    tx: float,
    ty: float,
    m: int,
    period: float,
    y_mirror: float,
) -> tuple[str, float, float, float]:
    """Exact `p2` group image of a fundamental-domain item for copy index `m in Z`."""
    if m % 2 == 0:
        return (pid, float(angle % 360.0), float(tx + m * period), float(ty))
    return (pid, float((angle + 180.0) % 360.0), float((m + 1) * period - tx), float(y_mirror - ty))


def normalize_p2_placed(
    placed_items: list[Any],
    period: float,
    y_mirror: float,
    margin_y: float,
    pieces: dict[str, Any],
) -> list[tuple[str, float, float, float]]:
    """Convert spyrrow p2 PlacedItems to `(pid, angle, tx, ty)` with `bbox_center_x in [0, period)`.

    CRITICAL: Shifts `ty` by `-margin_y` (preserving EXACT symmetry around `y = y_mirror / 2`!).
    """
    out: list[tuple[str, float, float, float]] = []
    for item in placed_items:
        if getattr(item, "reflected", False):
            raise ValueError("Reflected placement not supported in p2 export")
        pid = str(item.id)
        ang = float(item.rotation)
        tx = float(item.translation[0])
        ty = float(item.translation[1]) - margin_y
        _, _, (x0, _, x1, _) = up._piece_geom(pid, ang, tx, ty, pieces)
        cx = 0.5 * (x0 + x1)
        u = int(math.floor(cx / period))
        if u != 0:
            if u % 2 == 0:
                tx -= u * period
            else:
                tx_s = tx - (u - 1) * period
                tx = 2.0 * period - tx_s
                ty = y_mirror - ty
                ang = (ang + 180.0) % 360.0
        out.append((pid, float(ang % 360.0), float(tx), float(ty)))
    return out


def verify_p2_tile(
    placed_tuples: list[tuple[str, float, float, float]],
    period: float,
    pieces: dict[str, Any],
    width: float,
    *,
    y_mirror: float | None = None,
    min_gap_required: float = 1.0001,
) -> dict[str, Any]:
    """Exact Shapely verification of `p2` copies `m in -M..+M` and strip bounds `[0, W]`."""
    if not placed_tuples or period <= 0.0:
        return {"valid": False, "reason": "empty_or_nonpositive_period", "min_gap_mm": -math.inf}

    ym_axis = float(width if y_mirror is None else y_mirror)
    base_bbs = [up._piece_geom(pid, ang, tx, ty, pieces)[2] for pid, ang, tx, ty in placed_tuples]
    min_y = min(b[1] for b in base_bbs)
    max_y = max(b[3] for b in base_bbs)
    max_w = max((b[2] - b[0]) for b in base_bbs)
    max_r = max((float(pieces[pid].radius) for pid, _, _, _ in placed_tuples), default=0.0)
    y_ok = (min_y >= -1e-4) and (max_y <= width + 1e-4)

    max_m = max(2, int(math.ceil((max_w + min_gap_required + 2.0 * max_r) / period)) + 1)
    all_geoms: list[Any] = []
    all_meta: list[tuple[int, int, float]] = []
    for m in range(-max_m, max_m + 1):
        for i, (pid, ang, tx, ty) in enumerate(placed_tuples):
            _, am, xm, ym = _p2_transform_tuple(pid, ang, tx, ty, m, period, ym_axis)
            g, r, bb = up._piece_geom(pid, am, xm, ym, pieces)
            if m in (-1, 1):
                if bb[1] < -1e-4 or bb[3] > width + 1e-4:
                    y_ok = False
            all_geoms.append(g)
            all_meta.append((i, m, r))

    tree = STRtree(all_geoms)
    min_gap = math.inf
    for idx_a, (ia, ma, ra) in enumerate(all_meta):
        if ma not in (0, 1):
            continue
        ga = all_geoms[idx_a]
        query_geom = ga.buffer(min_gap_required + ra + max_r + 0.5)
        for idx_b in tree.query(query_geom):
            ib, mb, rb = all_meta[int(idx_b)]
            if ia == ib and ma == mb:
                continue
            if mb in (0, 1) and (mb < ma or (mb == ma and ib <= ia)):
                continue
            gb = all_geoms[int(idx_b)]
            d = float(ga.distance(gb)) - ra - rb
            if d < min_gap:
                min_gap = d
                if min_gap < 0.0:
                    return {
                        "valid": False,
                        "reason": f"overlap_p2_m{ma}_{mb}_i{ia}_{ib}",
                        "min_gap_mm": min_gap,
                        "y_ok": y_ok,
                    }

    valid = bool(y_ok and min_gap >= min_gap_required - 1e-6)
    return {
        "valid": valid,
        "reason": "ok" if valid else ("y_bounds" if not y_ok else f"gap_{min_gap:.4f}"),
        "min_gap_mm": min_gap,
        "y_ok": y_ok,
        "max_m": max_m,
    }


def build_p2_tile_spyrrow(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    counts: dict[str, int],
    *,
    sets: int,
    seconds: int,
    seed: int,
    workers: int,
    policy: OrientationPolicy,
    separation: float = tv2.SEPARATION_BUILD,
    tag: str = "p2_disc",
) -> up.PeriodicTile | None:
    """Build a discrete-angle 180-deg alternating `p2` wallpaper tile.

    Centers the `jagua-rs` container symmetrically around `y = W / 2` (`y_mirror = W`):
      `strip_height = (W - HEIGHT_TRIM) + 2 * sep`, `y_offset = sep - HEIGHT_TRIM / 2`.
    Uninflated items in `[sep, strip_height - sep]` export to `[+HEIGHT_TRIM/2, W - HEIGHT_TRIM/2]`.
    """
    if seconds < 1:
        return None
    width = float(problem["W"])
    sep = float(separation)
    y_mirror = width
    strip_height = (width - tv2.HEIGHT_TRIM) + 2.0 * sep
    y_offset = sep - 0.5 * tv2.HEIGHT_TRIM
    orientations = policy.spyrrow_build_orientations(pieces, include_long_edge=False)
    instance = tv2._strip_instance_counts(
        spyrrow_mod,
        pieces,
        counts,
        strip_height,
        orientations,
    )
    config = spyrrow_mod.StripPackingConfig(
        total_computation_time=int(seconds),
        min_items_separation=sep,
        num_workers=max(1, int(workers)),
        seed=int(seed),
        early_termination=False,
        **tv2.SPARROW_OPTIONS,
    )
    try:
        res = instance.solve(config, overrides={"periodic": 2.0})
    except (ValueError, RuntimeError) as exc:
        print(f"[build_p2] solve failed ({tag}): {exc}", flush=True)
        return None

    period = float(res.width)
    norm = normalize_p2_placed(res.placed_items, period, y_mirror, y_offset, pieces)
    ver = verify_p2_tile(norm, period, pieces, width, y_mirror=y_mirror, min_gap_required=1.0001)
    if not ver["valid"]:
        print(f"[build_p2] verify failed ({tag}): P={period:.3f} ver={ver}", flush=True)
        return None
    pt = up.PeriodicTile(
        sets=sets,
        period=period,
        placed_tuples=norm,
        counts=dict(counts),
        width=width,
        tag=tag,
        relief=0.0,
        min_gap_3copy_mm=float(ver["min_gap_mm"]),
    )
    pt.y_mirror = y_mirror  # type: ignore[attr-defined]
    return pt


def squeeze_p2_tile_spyrrow(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    tile: up.PeriodicTile,
    *,
    seconds: int,
    seed: int,
    workers: int,
    policy: OrientationPolicy,
    exploration_s: int = 2,
    tag: str = "p2_sq",
) -> up.PeriodicTile | None:
    """Continuous-360 warm-start micro-squeeze on a `p2` wallpaper tile.

    Uses exact centered offset `y_offset = margin_y - HEIGHT_TRIM / 2` around `y_mirror = W`,
    so even at max `relief = SQUEEZE_RELIEF_MAX`, items touching `jagua-rs` floor/ceiling
    export strictly inside `[+0.002, W - 0.002]` with zero `y_bounds` discards!
    """
    if seconds < 2 or not tile.placed_tuples:
        return None
    width = float(problem["W"])
    prev_ym = float(getattr(tile, "y_mirror", width))
    y_mirror = width
    recenter_dy = 0.5 * (y_mirror - prev_ym)
    in_tuples = (
        [(pid, ang, tx, ty + recenter_dy) for pid, ang, tx, ty in tile.placed_tuples]
        if abs(recenter_dy) > 1e-6
        else tile.placed_tuples
    )

    options = {k: v for k, v in tv2.SPARROW_OPTIONS.items() if k != "narrow_concavity_cutoff"}
    orientations = policy.spyrrow_squeeze_orientations(pieces)
    expl = max(1, min(int(exploration_s), int(seconds) - 1))
    cmpr = max(1, int(seconds) - expl)
    base_ov = dict(tv2.SQUEEZE_OVERRIDES)
    base_ov["periodic"] = 2.0

    relief = float(tile.relief)
    result = None
    used_y_offset = 0.0
    last_err = "unknown"

    while relief <= tv2.SQUEEZE_RELIEF_MAX + 1e-9:
        sep = tv2.SQUEEZE_SEPARATION - relief
        margin_y = sep + tv2.SQUEEZE_RELIEF + relief
        strip_height = (width - tv2.HEIGHT_TRIM) + 2.0 * margin_y
        y_offset = margin_y - 0.5 * tv2.HEIGHT_TRIM
        used_y_offset = y_offset
        period_in = tile.period + (0.0 if relief == tile.relief else 2.0 * relief)
        state = spyrrow_mod.StripPackingSolution(
            period_in,
            [
                spyrrow_mod.PlacedItem(pid, (tx, ty + y_offset), ang)
                for pid, ang, tx, ty in in_tuples
            ],
        )
        instance = tv2._strip_instance_counts(
            spyrrow_mod,
            pieces,
            tile.counts,
            strip_height,
            orientations,
        )
        config = spyrrow_mod.StripPackingConfig(
            total_computation_time=None,
            exploration_time=expl,
            compression_time=cmpr,
            min_items_separation=sep,
            num_workers=max(1, int(workers)),
            seed=int(seed),
            early_termination=False,
            poly_simpl_tolerance=None,
            **options,
        )
        try:
            result = instance.solve(config, initial_solution=state, overrides=base_ov)
            break
        except (ValueError, RuntimeError) as exc:
            last_err = str(exc)
            relief += tv2.SQUEEZE_RELIEF

    if result is None:
        print(f"[squeeze_p2] failed ({tag}): {last_err}", flush=True)
        return None
    new_period = float(result.width)
    norm = normalize_p2_placed(result.placed_items, new_period, y_mirror, used_y_offset, pieces)
    ver = verify_p2_tile(norm, new_period, pieces, width, y_mirror=y_mirror, min_gap_required=1.0001)
    if not ver["valid"]:
        print(f"[squeeze_p2] verify failed ({tag}): P={new_period:.3f} ver={ver}", flush=True)
        return None
    if new_period > tile.period + 1e-4:
        return tile
    pt = up.PeriodicTile(
        sets=tile.sets,
        period=new_period,
        placed_tuples=norm,
        counts=dict(tile.counts),
        width=width,
        tag=tag,
        relief=min(tv2.SQUEEZE_RELIEF_MAX, relief),
        min_gap_3copy_mm=float(ver["min_gap_mm"]),
    )
    pt.y_mirror = y_mirror  # type: ignore[attr-defined]
    return pt


def unroll_p2_copies(
    tile: up.PeriodicTile,
    q: int,
    pieces: dict[str, Any],
) -> tuple[list[list[tuple[str, float, float, float]]], float]:
    """Unroll `q` alternating 180-deg copies of a `p2` tile, picking the tighter parity start (`m=0` vs `m=1`)."""
    best_copies: list[list[tuple[str, float, float, float]]] | None = None
    best_ext = math.inf
    y_mirror = float(getattr(tile, "y_mirror", tile.width))
    period = tile.period

    for start_m in (0, 1):
        raw_copies: list[list[tuple[str, float, float, float]]] = []
        min_x = math.inf
        max_x = -math.inf
        for j in range(q):
            m = start_m + j
            c_list: list[tuple[str, float, float, float]] = []
            for pid, ang, tx, ty in tile.placed_tuples:
                p2_t = _p2_transform_tuple(pid, ang, tx, ty, m, period, y_mirror)
                _, _, (x0, _, x1, _) = up._piece_geom(*p2_t, pieces)
                min_x = min(min_x, x0)
                max_x = max(max_x, x1)
                c_list.append(p2_t)
            raw_copies.append(c_list)
        ext = max_x - min_x
        if ext < best_ext:
            best_ext = ext
            best_copies = [
                [(pid, ang, tx - min_x, ty) for pid, ang, tx, ty in c]
                for c in raw_copies
            ]

    assert best_copies is not None
    return best_copies, float(best_ext)


def unroll_p2_to_target_tile(
    per_tile: up.PeriodicTile,
    pieces: dict[str, Any],
    *,
    target_n: int,
    policy: OrientationPolicy,
    rem_tile: tv2.Tile | None = None,
) -> tuple[tv2.Tile, dict[str, Any]]:
    """Unroll `p2` tile (+ optional `rem_tile`) into a single verified `tv2.Tile` of `target_n` kits."""
    q = target_n // per_tile.sets
    rem = target_n % per_tile.sets
    width = per_tile.width
    copies, _ = unroll_p2_copies(per_tile, q, pieces)
    all_t = [t for c in copies for t in c]
    base_layout, base_norm, actual_ext, _ = tv2._layout_from_placed_tuples(all_t, pieces)
    base_tile = tv2.Tile(
        sets=q * per_tile.sets,
        extent=actual_ext,
        layout=base_layout,
        pieces=pieces,
        width=width,
        placed_tuples=base_norm,
        allow_180_flip=policy.allow_180_flip,
        tag=f"p2_unr_q{q}",
        relief=per_tile.relief,
    )
    if rem == 0 or rem_tile is None:
        return base_tile, {"q": q, "rem": 0, "copies": copies, "extent": actual_ext}

    best_r = None
    for vr in range(len(rem_tile.variants)):
        sh = tv2.advance_pair(base_tile, 0, rem_tile, vr, seam=tv2.SEAM)
        if best_r is None or sh < best_r[0]:
            best_r = (sh, vr)
    assert best_r is not None
    sh_rem, vr_rem = best_r
    merged = list(base_norm)
    for pid, ang, rx, ry in rem_tile.placed[vr_rem]:
        merged.append((pid, ang, rx + sh_rem, ry))
    m_layout, m_norm, m_ext, _ = tv2._layout_from_placed_tuples(merged, pieces)
    m_tile = tv2.Tile(
        sets=target_n,
        extent=m_ext,
        layout=m_layout,
        pieces=pieces,
        width=width,
        placed_tuples=m_norm,
        allow_180_flip=policy.allow_180_flip,
        tag=f"p2_unr_q{q}_r{rem}",
        relief=max(per_tile.relief, rem_tile.relief),
    )
    return m_tile, {"q": q, "rem": rem, "copies": copies, "extent": m_ext}
