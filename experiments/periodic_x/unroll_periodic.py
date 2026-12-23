"""Periodic-X (Torus-X) tile verification, exact minimax-overhang unrolling, and End-Cap Flattening.

Designed to work with the patched `spyrrow` module exposing `overrides={"periodic": 1.0}`.
Zero modifications to `checker/checker.py` or `solver/safety.py`.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import math
from pathlib import Path
import sys
import time
from typing import Any

from shapely.affinity import translate
from shapely.geometry import Point, Polygon
from shapely.strtree import STRtree

# Ensure experiments/bolt_z300 helpers (tile_v2, orientation, slp_compact) are importable
_THIS_DIR = Path(__file__).resolve().parent
_BOLT_DIR = _THIS_DIR.parent / "bolt_z300"
if _BOLT_DIR.is_dir() and str(_BOLT_DIR) not in sys.path:
    sys.path.insert(0, str(_BOLT_DIR))

from orientation import OrientationPolicy  # noqa: E402
import slp_compact as slp  # noqa: E402
import tile_v2 as tv2  # noqa: E402


@dataclass
class PeriodicTile:
    sets: int
    period: float
    placed_tuples: list[tuple[str, float, float, float]]  # (pid, angle_deg, tx, ty), min_y == 0
    counts: dict[str, int]
    width: float
    tag: str = "periodic"
    relief: float = 0.0
    min_gap_3copy_mm: float = 0.0


def _piece_geom(pid: str, angle: float, tx: float, ty: float, pieces: dict[str, Any]) -> tuple[Any, float, tuple[float, float, float, float]]:
    """Return (shapely_geom, radius, (x0, y0, x1, y1)) for a placed piece."""
    piece = pieces[pid]
    if piece.radius:
        r = float(piece.radius)
        g = Point(tx, ty)
        return g, r, (tx - r, ty - r, tx + r, ty + r)
    t = math.radians(angle)
    c, s = math.cos(t), math.sin(t)
    pts = [(tx + vx * c - vy * s, ty + vx * s + vy * c) for vx, vy in piece.vertices]
    g = Polygon(pts)
    x0, y0, x1, y1 = g.bounds
    return g, 0.0, (float(x0), float(y0), float(x1), float(y1))


def normalize_periodic_placed(
    placed_items: list[Any],
    period: float,
    pieces: dict[str, Any],
) -> tuple[list[tuple[str, float, float, float]], float, float]:
    """Convert spyrrow PlacedItems to `(pid, angle, tx, ty)` with `min_y == 0` and bbox_center_x in `[0, period)`."""
    raw: list[tuple[str, float, float, float]] = []
    min_y = math.inf
    max_y = -math.inf
    for item in placed_items:
        if item.reflected:
            raise ValueError("Reflected placement not supported in periodic export")
        pid = str(item.id)
        angle = float(item.rotation)
        tx, ty = float(item.translation[0]), float(item.translation[1])
        _, _, (x0, y0, x1, y1) = _piece_geom(pid, angle, tx, ty, pieces)
        cx = 0.5 * (x0 + x1)
        wrapped_cx = cx % period
        tx += wrapped_cx - cx
        min_y = min(min_y, y0)
        max_y = max(max_y, y1)
        raw.append((pid, angle, tx, ty))
    norm = [(pid, angle, tx, ty - min_y) for pid, angle, tx, ty in raw]
    return norm, 0.0, float(max_y - min_y)


def verify_periodic_3copy(
    placed_tuples: list[tuple[str, float, float, float]],
    period: float,
    pieces: dict[str, Any],
    width: float,
    *,
    min_gap_required: float = 1.0001,
) -> dict[str, Any]:
    """Exact Shapely verification of 3 periodic copies (-P, 0, +P) and strip height bounds [0, W]."""
    if not placed_tuples or period <= 0.0:
        return {"valid": False, "reason": "empty_or_nonpositive_period", "min_gap_mm": -math.inf}

    base_geoms: list[tuple[Any, float, tuple[float, float, float, float]]] = []
    min_y = math.inf
    max_y = -math.inf
    max_r = 0.0
    for pid, angle, tx, ty in placed_tuples:
        g, r, bb = _piece_geom(pid, angle, tx, ty, pieces)
        base_geoms.append((g, r, bb))
        min_y = min(min_y, bb[1])
        max_y = max(max_y, bb[3])
        max_r = max(max_r, r)

    y_ok = (min_y >= -1e-6) and (max_y <= width + 1e-6)

    # Build copies m in -M..+M where M covers max item width (catches any |m| >= 2 wrap too!)
    max_w = max((bb[2] - bb[0]) for _, _, bb in base_geoms)
    max_m = max(1, int(math.ceil((max_w + min_gap_required + 2.0 * max_r) / period)))
    all_geoms: list[Any] = []
    all_meta: list[tuple[int, int, float]] = []  # (idx, m, radius)
    for m in range(-max_m, max_m + 1):
        dx = m * period
        for i, (g, r, _) in enumerate(base_geoms):
            gm = g if m == 0 else translate(g, xoff=dx)
            all_geoms.append(gm)
            all_meta.append((i, m, r))

    tree = STRtree(all_geoms)
    search_pad = min_gap_required + 2.0 * max_r + 2.0
    min_gap = math.inf
    for i, (gi, ri, (x0, y0, x1, y1)) in enumerate(base_geoms):
        query_box = Polygon([
            (x0 - search_pad, y0 - search_pad),
            (x1 + search_pad, y0 - search_pad),
            (x1 + search_pad, y1 + search_pad),
            (x0 - search_pad, y1 + search_pad),
        ])
        for cand_idx in tree.query(query_box):
            j, m, rj = all_meta[int(cand_idx)]
            if m == 0 and j <= i:
                continue  # avoid self and double-checking m=0 pairs
            if m < 0 and j == i:
                continue  # identical distance to (+|m|, j=i)
            gj = all_geoms[int(cand_idx)]
            d = float(gi.distance(gj)) - ri - rj
            if d < min_gap:
                min_gap = d
                if min_gap < 0.0:
                    return {
                        "valid": False,
                        "y_ok": y_ok,
                        "min_y": round(min_y, 6),
                        "max_y": round(max_y, 6),
                        "min_gap_mm": round(min_gap, 6),
                    }

    return {
        "valid": bool(y_ok and min_gap >= min_gap_required),
        "y_ok": y_ok,
        "min_y": round(min_y, 6),
        "max_y": round(max_y, 6),
        "min_gap_mm": round(min_gap, 6) if math.isfinite(min_gap) else math.inf,
    }


def optimal_cut_unroll(
    placed_tuples: list[tuple[str, float, float, float]],
    period: float,
    pieces: dict[str, Any],
    width: float,
    q_copies: int,
) -> tuple[list[tuple[str, float, float, float]], dict[str, Any]]:
    """Find the globally optimal cut phase `phi*` AND binary Left/Right minimax overhang
    partition of cut-straddling pieces, then unroll `q_copies` exact periodic copies.

    Theorem: Shifting any piece `i` by an arbitrary integer multiple `m_i * P` produces
    an identical infinite periodic lattice `{(i, m_i + m) : m in Z}`; restricting to
    `m in 0..q-1` is mathematically guaranteed collision-free with exact kit multiplicity `q`.
    """
    if q_copies < 1 or not placed_tuples:
        raise ValueError("q_copies must be >= 1 and placed_tuples non-empty")

    # Precompute base geometry bounding intervals (x0, x1) for each piece
    n = len(placed_tuples)
    item_bb: list[tuple[float, float]] = []
    for pid, angle, tx, ty in placed_tuples:
        _, _, (x0, _, x1, _) = _piece_geom(pid, angle, tx, ty, pieces)
        item_bb.append((x0, x1))

    # Candidate cut phases: all 2N edge breakpoints (x0 mod P, x1 mod P) + 64 uniform grid points
    cand_phis: list[float] = [period * (k / 64.0) for k in range(64)]
    for x0, x1 in item_bb:
        cand_phis.append(x0 % period)
        cand_phis.append(x1 % period)
    cand_phis.sort()

    # Deduplicate near-identical phases (< 0.05 mm)
    phis: list[float] = []
    for p in cand_phis:
        if not phis or p - phis[-1] > 0.05:
            phis.append(p)

    best_span = math.inf
    best_phi = 0.0
    best_shifts: list[int] = [0] * n

    for phi in phis:
        base_shifts = [0] * n
        straddlers: list[tuple[float, float, int]] = []  # (L_over, R_over, idx)
        # Wrap every piece so its x0 lies in [phi, phi + period)
        for i, (x0, x1) in enumerate(item_bb):
            w_i = x1 - x0
            # Target x0_new in [phi, phi + period):
            m = math.floor((phi - x0) / period)
            x0_new = x0 + m * period
            if x0_new < phi - 1e-9:
                m += 1
                x0_new += period
            x1_new = x0_new + w_i
            base_shifts[i] = m
            if x1_new > phi + period + 1e-9:
                # Straddles cut phi + P == phi:
                # Keeping at m -> right overhang R_i = x1_new - (phi + P)
                # Shifting to m - 1 -> left overhang L_i = phi - (x0_new - P) = (phi + P) - x0_new
                r_over = x1_new - (phi + period)
                l_over = (phi + period) - x0_new
                straddlers.append((l_over, r_over, i))

        # Exact O(|S| log |S|) Minimax Partition of straddlers into S_L (shift m-1) vs S_R (keep m)
        straddlers.sort(key=lambda t: -t[0])  # descending L_over
        best_local_over = math.inf
        best_p = 0
        max_r = 0.0
        n_s = len(straddlers)
        for p in range(n_s + 1):
            max_l = straddlers[p][0] if p < n_s else 0.0
            over = max_l + max_r
            if over < best_local_over:
                best_local_over = over
                best_p = p
            if p < n_s:
                if straddlers[p][1] > max_r:
                    max_r = straddlers[p][1]

        # Build exact shifts for this phase and compute exact single-period span (max_x - min_x)
        shifts = list(base_shifts)
        for k_idx in range(best_p, n_s):
            _, _, item_idx = straddlers[k_idx]
            shifts[item_idx] -= 1

        min_x = min(item_bb[i][0] + shifts[i] * period for i in range(n))
        max_x = max(item_bb[i][1] + shifts[i] * period for i in range(n))
        span = max_x - min_x
        if span < best_span:
            best_span = span
            best_phi = phi
            best_shifts = shifts

    # Unroll q_copies using best_shifts (also return per-copy slices for Pinned-Core End-Cap Flattening!)
    unrolled_raw: list[tuple[str, float, float, float]] = []
    copies_raw: list[list[tuple[str, float, float, float]]] = []
    global_min_x = math.inf
    global_max_x = -math.inf
    for copy_idx in range(q_copies):
        one_copy: list[tuple[str, float, float, float]] = []
        for i, (pid, angle, tx, ty) in enumerate(placed_tuples):
            dx = (best_shifts[i] + copy_idx) * period
            nx = tx + dx
            tup = (pid, angle, nx, ty)
            unrolled_raw.append(tup)
            one_copy.append(tup)
            x0, x1 = item_bb[i]
            global_min_x = min(global_min_x, x0 + dx)
            global_max_x = max(global_max_x, x1 + dx)
        copies_raw.append(one_copy)

    unrolled = [(pid, angle, tx - global_min_x, ty) for pid, angle, tx, ty in unrolled_raw]
    copies_norm = [
        [(pid, angle, tx - global_min_x, ty) for pid, angle, tx, ty in c]
        for c in copies_raw
    ]
    unrolled_len = float(global_max_x - global_min_x)
    overhang = float(best_span - period)
    info = {
        "phi_star": round(best_phi, 3),
        "single_period_span_mm": round(best_span, 3),
        "overhang_mm": round(overhang, 3),
        "period_mm": round(period, 3),
        "q_copies": int(q_copies),
        "unrolled_len_mm": round(unrolled_len, 3),
        "copies": copies_norm,
    }
    return unrolled, info


def build_periodic_tile_spyrrow(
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
    include_long_edge: bool = False,
    tag: str = "per_build",
) -> PeriodicTile | None:
    """Build a Periodic-X tile using patched spyrrow (`overrides={'periodic': 1.0}`)."""
    if seconds < 1:
        return None
    width = float(problem["W"])
    orientations = policy.spyrrow_build_orientations(pieces, include_long_edge=include_long_edge)
    instance = tv2._strip_instance_counts(
        spyrrow_mod, pieces, counts, width - tv2.HEIGHT_TRIM + 2.0 * separation, orientations
    )
    config = spyrrow_mod.StripPackingConfig(
        total_computation_time=int(seconds),
        min_items_separation=float(separation),
        num_workers=max(1, int(workers)),
        seed=int(seed),
        early_termination=False,
        **tv2.SPARROW_OPTIONS,
    )
    try:
        result = instance.solve(config, overrides={"periodic": 1.0})
    except (ValueError, RuntimeError) as exc:
        print(f"[build_periodic] solve failed ({tag}): {exc}", flush=True)
        return None

    period = float(result.width)
    placed_norm, _, max_y = normalize_periodic_placed(result.placed_items, period, pieces)
    if max_y > width + tv2.EPSILON:
        print(f"[build_periodic] max_y exceeded ({tag}): {max_y:.4f} > {width}", flush=True)
        return None
    ver = verify_periodic_3copy(placed_norm, period, pieces, width, min_gap_required=1.0001)
    if not ver["valid"]:
        print(f"[build_periodic] 3-copy verify failed ({tag}): P={period:.3f} ver={ver}", flush=True)
        return None
    return PeriodicTile(
        sets=sets,
        period=period,
        placed_tuples=placed_norm,
        counts=dict(counts),
        width=width,
        tag=tag,
        relief=0.0,
        min_gap_3copy_mm=float(ver["min_gap_mm"]),
    )


def squeeze_periodic_tile_spyrrow(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    tile: PeriodicTile,
    *,
    seconds: int,
    seed: int,
    workers: int,
    policy: OrientationPolicy,
    exploration_s: int = 2,
    fine_overrides: bool = False,
    tag: str = "per_squeeze",
) -> PeriodicTile | None:
    """Continuous 360-deg (Mode Z) Periodic-X micro-squeeze warm-started from a PeriodicTile."""
    if seconds < 2 or not tile.placed_tuples:
        return None
    width = float(problem["W"])
    options = {k: v for k, v in tv2.SPARROW_OPTIONS.items() if k != "narrow_concavity_cutoff"}
    orientations = policy.spyrrow_squeeze_orientations(pieces)
    expl = max(1, min(int(exploration_s), int(seconds) - 1))
    cmpr = max(1, int(seconds) - expl)
    base_ov = dict(tv2.SQUEEZE_OVERRIDES_FINE if fine_overrides else tv2.SQUEEZE_OVERRIDES)
    base_ov["periodic"] = 1.0

    relief = float(tile.relief)
    result = None
    while relief <= tv2.SQUEEZE_RELIEF_MAX + 1e-9:
        sep = tv2.SQUEEZE_SEPARATION - relief
        margin_y = sep + tv2.SQUEEZE_RELIEF + relief
        # Keep X strictly periodic with period_in (add tiny 2*relief slack only on retry)
        period_in = tile.period + (0.0 if relief == tile.relief else 2.0 * relief)
        state = spyrrow_mod.StripPackingSolution(
            period_in,
            [
                spyrrow_mod.PlacedItem(pid, (tx, ty + margin_y), angle)
                for pid, angle, tx, ty in tile.placed_tuples
            ],
        )
        instance = tv2._strip_instance_counts(
            spyrrow_mod,
            pieces,
            tile.counts,
            width - tv2.HEIGHT_TRIM + 2.0 * margin_y,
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
        print(f"[squeeze_periodic] failed ({tag}): {last_err if 'last_err' in locals() else 'unknown'}", flush=True)
        return None
    new_period = float(result.width)
    placed_norm, _, max_y = normalize_periodic_placed(result.placed_items, new_period, pieces)
    if max_y > width + tv2.EPSILON:
        print(f"[squeeze_periodic] max_y exceeded ({tag}): {max_y:.4f} > {width}", flush=True)
        return None
    ver = verify_periodic_3copy(placed_norm, new_period, pieces, width, min_gap_required=1.0001)
    if not ver["valid"]:
        print(f"[squeeze_periodic] 3-copy verify failed ({tag}): P={new_period:.3f} ver={ver}", flush=True)
        return None
    return PeriodicTile(
        sets=tile.sets,
        period=new_period,
        placed_tuples=placed_norm,
        counts=dict(tile.counts),
        width=width,
        tag=tag,
        relief=min(tv2.SQUEEZE_RELIEF_MAX, relief),
        min_gap_3copy_mm=float(ver["min_gap_mm"]),
    )


def unroll_to_target_tile(
    per_tile: PeriodicTile,
    pieces: dict[str, Any],
    target_n: int,
    policy: OrientationPolicy,
    *,
    rem_tile: tv2.Tile | None = None,
) -> tuple[tv2.Tile, dict[str, Any]]:
    """Unroll `per_tile` to `target_n` kits (attaching `rem_tile` on best end if `target_n % k != 0`)."""
    q = target_n // per_tile.sets
    rem = target_n % per_tile.sets
    if q < 1:
        raise ValueError(f"target_n={target_n} < per_tile.sets={per_tile.sets}")
    if rem > 0 and (rem_tile is None or rem_tile.sets != rem):
        raise ValueError(f"Remainder r={rem} requires matching rem_tile")

    unrolled_tuples, info = optimal_cut_unroll(
        per_tile.placed_tuples, per_tile.period, pieces, per_tile.width, q_copies=q
    )
    layout, norm_tuples, ext, _ = tv2._layout_from_placed_tuples(unrolled_tuples, pieces)
    main_tile = tv2.Tile(
        sets=q * per_tile.sets,
        extent=ext,
        layout=layout,
        pieces=pieces,
        width=per_tile.width,
        placed_tuples=norm_tuples,
        allow_180_flip=policy.allow_180_flip,
        tag=f"per_unroll_q{q}",
        relief=per_tile.relief,
    )
    if rem == 0:
        return main_tile, info

    assert rem_tile is not None
    joined = tv2.join_two_tiles_best(
        main_tile,
        rem_tile,
        pieces,
        per_tile.width,
        policy,
        total_sets=target_n,
        tag=f"per_unroll_q{q}_r{rem}",
    )
    info["rem_sets"] = rem
    info["rem_tile_extent_mm"] = round(rem_tile.extent, 3)
    info["joined_len_mm"] = round(joined.extent, 3)
    return joined, info


def flatten_endcaps_and_squeeze(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    init_tile: tv2.Tile,
    *,
    target_n: int,
    seconds: int,
    workers: int,
    seed: int,
    policy: OrientationPolicy,
    validate_fn: Any,
) -> tuple[tv2.Tile, list[dict[str, Any]]]:
    """Flatten the two overhanging end-caps + compact the whole unrolled strip:
      1. Forward whole-strip continuous 360-deg squeeze (flattens right jagged cap against right wall)
      2. 180-deg Reversed whole-strip continuous 360-deg squeeze (flattens left jagged cap against right wall)
      3. Deep Exploration-Boosted Rescue (if 6000 < L <= 6045 mm)
      4. HiGHS Coupled Rigid-Body (dx, dy, dtheta) SLP finisher (if 6000 < L <= 6018 mm)
    """
    L = float(problem["L"])
    cur = init_tile
    trace: list[dict[str, Any]] = []
    t_end = time.perf_counter() + float(seconds)
    s = int(seed)

    # Pass 1: Forward whole-strip squeeze (right end-cap flattening + interior relaxation)
    rem = t_end - time.perf_counter()
    if cur.extent > L - tv2.EPSILON and rem >= 8.0:
        sec1 = int(min(max(8, rem * 0.45), rem - 4.0))
        use_fine = cur.extent <= L + 16.0
        sq1, out1 = tv2.whole_strip_spyrrow_squeeze(
            spyrrow_mod,
            problem,
            pieces,
            [cur],
            [0.0],
            [0],
            target_n=target_n,
            workers=workers,
            seconds=sec1,
            seed=s + 11,
            policy=policy,
            validate_fn=validate_fn,
            exploration_s=1 if use_fine else 2,
            fine_overrides=use_fine,
            reverse_strip=False,
        )
        trace.append({
            "step": "endcap_fwd",
            "before": round(cur.extent, 2),
            "after": round(out1, 2) if math.isfinite(out1) else None,
            "gain_mm": round(cur.extent - out1, 2) if math.isfinite(out1) else 0.0,
            "sec": sec1,
        })
        if sq1 is not None and out1 < cur.extent - 0.02:
            cur = sq1

    # Pass 2: 180-deg Reversed whole-strip squeeze (flattens LEFT end-cap against right wall!)
    rem = t_end - time.perf_counter()
    if policy.allow_180_flip and cur.extent > L - tv2.EPSILON and rem >= 8.0:
        sec2 = int(min(max(8, rem * 0.65), rem - 3.0))
        use_fine = cur.extent <= L + 16.0
        sq2, out2 = tv2.whole_strip_spyrrow_squeeze(
            spyrrow_mod,
            problem,
            pieces,
            [cur],
            [0.0],
            [0],
            target_n=target_n,
            workers=workers,
            seconds=sec2,
            seed=s + 23,
            policy=policy,
            validate_fn=validate_fn,
            exploration_s=1 if use_fine else 2,
            fine_overrides=use_fine,
            reverse_strip=True,
        )
        trace.append({
            "step": "endcap_rev180",
            "before": round(cur.extent, 2),
            "after": round(out2, 2) if math.isfinite(out2) else None,
            "gain_mm": round(cur.extent - out2, 2) if math.isfinite(out2) else 0.0,
            "sec": sec2,
        })
        if sq2 is not None and out2 < cur.extent - 0.02:
            cur = sq2

    # Pass 3: Deep exploration-boosted rescue if close to 6000 mm
    rem = t_end - time.perf_counter()
    if cur.extent > L - tv2.EPSILON and cur.extent <= L + 60.0 and rem >= 8.0:
        sec3 = int(max(6, rem - 4.0))
        sq3, out3 = tv2.whole_strip_spyrrow_squeeze(
            spyrrow_mod,
            problem,
            pieces,
            [cur],
            [0.0],
            [0],
            target_n=target_n,
            workers=workers,
            seconds=sec3,
            seed=s + 37,
            policy=policy,
            validate_fn=validate_fn,
            exploration_s=3,
            custom_overrides=tv2.SQUEEZE_OVERRIDES_EXPLORE,
            reverse_strip=bool(policy.allow_180_flip),
        )
        trace.append({
            "step": "endcap_deep_rescue",
            "before": round(cur.extent, 2),
            "after": round(out3, 2) if math.isfinite(out3) else None,
            "gain_mm": round(cur.extent - out3, 2) if math.isfinite(out3) else 0.0,
            "sec": sec3,
        })
        if sq3 is not None and out3 < cur.extent - 0.02:
            cur = sq3

    # Pass 4: HiGHS Coupled Rigid-Body (dx, dy, dtheta) SLP finisher if within 18 mm of L
    rem = t_end - time.perf_counter()
    if cur.extent > L - tv2.EPSILON and cur.extent <= L + 18.0 and rem >= 2.0:
        slp_tuples, slp_ext, slp_info = slp.slp_compact_strip(
            cur.placed[0],
            pieces,
            width=float(problem["W"]),
            target_length=float(L),
            allow_rotation=policy.continuous_allowed,
            max_iters=10,
            time_budget_s=min(4.0, rem - 0.2),
            target_gap=1.0006,
            min_accept_gap=1.0003,
        )
        trace.append({
            "step": "slp_highs",
            "before": round(cur.extent, 2),
            "after": round(slp_ext, 2),
            "gain_mm": round(cur.extent - slp_ext, 2),
            "info": slp_info,
        })
        if slp_ext < cur.extent - 0.01:
            slp_layout, norm_slp, ext_slp, _ = tv2._layout_from_placed_tuples(slp_tuples, pieces)
            cur = tv2.Tile(
                sets=target_n,
                extent=ext_slp,
                layout=slp_layout,
                pieces=pieces,
                width=float(problem["W"]),
                placed_tuples=norm_slp,
                allow_180_flip=policy.allow_180_flip,
                tag="per_slp",
                relief=cur.relief,
            )

    return cur, trace


def _strip_pinned_from_result(
    returned_items: list[Any],
    expected_pinned: list[tuple[str, float, float, float]],
    tol_pos: float = 0.05,
    tol_ang: float = 0.05,
) -> list[tuple[str, float, float, float]] | None:
    """Verify every pinned item remained immovable and return ONLY the free items."""
    pool = [
        (str(it.id), float(it.rotation), float(it.translation[0]), float(it.translation[1]))
        for it in returned_items
    ]
    used = [False] * len(pool)
    for ep_id, ep_ang, ep_x, ep_y in expected_pinned:
        found = -1
        for idx, (pid, ang, tx, ty) in enumerate(pool):
            if used[idx] or pid != ep_id:
                continue
            da = abs((ang - ep_ang + 180.0) % 360.0 - 180.0)
            if abs(tx - ep_x) <= tol_pos and abs(ty - ep_y) <= tol_pos and da <= tol_ang:
                found = idx
                break
        if found < 0:
            return None
        used[found] = True
    return [pool[i] for i in range(len(pool)) if not used[i]]


def _run_one_pinned_cap(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    pinned_tuples: list[tuple[str, float, float, float]],
    free_tuples: list[tuple[str, float, float, float]],
    *,
    seconds: int,
    seed: int,
    workers: int,
    policy: OrientationPolicy,
    start_relief: float = 0.0,
    flip_180: bool = False,
    top_y: float | None = None,
    core_barrier_x: float | None = None,
    tag: str = "pin_cap",
) -> tuple[list[tuple[str, float, float, float]] | None, dict[str, Any]]:
    """Flatten `free_tuples` against the right wall while keeping `pinned_tuples` bit-for-bit fixed.

    If `flip_180=True`, mirrors the subproblem 180 deg before squeezing (putting a LEFT jagged
    end-cap on the right compression wall with pinned interior on the left), then un-mirrors!
    """
    if seconds < 3 or not pinned_tuples or not free_tuples:
        return None, {"ok": False, "reason": "bad_args"}
    width = float(problem["W"])
    all_in = pinned_tuples + free_tuples
    bbs = [_piece_geom(pid, ang, tx, ty, pieces)[2] for pid, ang, tx, ty in all_in]
    x0_sub = min(b[0] for b in bbs)
    x1_sub = max(b[2] for b in bbs)
    y0_sub = min(b[1] for b in bbs)
    y1_sub = max(b[3] for b in bbs)
    ref_top = float(top_y) if top_y is not None else max(y1_sub, width - tv2.HEIGHT_TRIM)

    def _to_sub(tups: list[tuple[str, float, float, float]], margin: float) -> list[tuple[str, float, float, float]]:
        out = []
        for pid, ang, tx, ty in tups:
            if flip_180:
                nx = (x1_sub - tx) + margin
                ny = (ref_top - ty) + margin
                na = ang if pieces[pid].radius else (ang + 180.0) % 360.0
            else:
                nx = (tx - x0_sub) + margin
                ny = ty + margin
                na = ang
            out.append((pid, na, nx, ny))
        return out

    def _from_sub(tups: list[tuple[str, float, float, float]], margin: float) -> list[tuple[str, float, float, float]]:
        out = []
        for pid, ang, tx, ty in tups:
            if flip_180:
                nx = x1_sub - (tx - margin)
                ny = ref_top - (ty - margin)
                na = ang if pieces[pid].radius else (ang + 180.0) % 360.0
            else:
                nx = (tx - margin) + x0_sub
                ny = ty - margin
                na = ang
            out.append((pid, na, nx, ny))
        return out

    counts: Counter[str] = Counter(pid for pid, _, _, _ in all_in)
    options = {k: v for k, v in tv2.SPARROW_OPTIONS.items() if k != "narrow_concavity_cutoff"}
    orientations = policy.spyrrow_squeeze_orientations(pieces)
    expl = max(1, min(3, seconds // 5))
    cmpr = max(1, seconds - expl)
    ov = dict(tv2.SQUEEZE_OVERRIDES)
    ov["cmpr_step0"] = 0.004
    ov["cmpr_strikes"] = 2
    ov["cmpr_iters"] = 14
    ov["pin_first_n"] = float(len(pinned_tuples))

    old_span = x1_sub - x0_sub
    relief = float(start_relief)
    result = None
    used_margin = 0.0
    used_pinned_in: list[tuple[str, float, float, float]] = []
    last_err = ""

    while relief <= tv2.SQUEEZE_RELIEF_MAX + 1e-9:
        sep = tv2.SQUEEZE_SEPARATION - relief
        margin = sep + tv2.SQUEEZE_RELIEF + relief
        p_in = _to_sub(pinned_tuples, margin)
        f_in = _to_sub(free_tuples, margin)
        init_w = old_span + 2.0 * margin + 0.02
        ov_run = dict(ov)
        if core_barrier_x is not None:
            # Exact hard X barrier preventing ANY free piece from entering untouched core!
            # Note: jagua-rs shape_cd() is inflated outward by sep/2, so placing barrier at
            # (core_edge_sub + sep) guarantees real clearance >= sep from the untouched core!
            if flip_180:
                barrier_sub = (x1_sub - core_barrier_x) + margin + sep
            else:
                barrier_sub = (core_barrier_x - x0_sub) + margin + sep
            if barrier_sub > 0.0:
                ov_run["free_x_min"] = float(barrier_sub)
        state = spyrrow_mod.StripPackingSolution(
            init_w,
            [spyrrow_mod.PlacedItem(pid, (tx, ty), ang) for pid, ang, tx, ty in (p_in + f_in)],
        )
        instance = tv2._strip_instance_counts(
            spyrrow_mod,
            pieces,
            dict(counts),
            max(width - tv2.HEIGHT_TRIM, ref_top) + 2.0 * margin,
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
            result = instance.solve(config, initial_solution=state, overrides=ov_run)
            used_margin = margin
            used_pinned_in = p_in
            break
        except (ValueError, RuntimeError) as exc:
            last_err = str(exc)
            relief += tv2.SQUEEZE_RELIEF

    if result is None:
        return None, {"ok": False, "tag": tag, "reason": last_err}

    free_sub = _strip_pinned_from_result(result.placed_items, used_pinned_in)
    if free_sub is None or len(free_sub) != len(free_tuples):
        return None, {"ok": False, "tag": tag, "reason": "pinned_core_verification_failed"}

    free_global = _from_sub(free_sub, used_margin)
    new_all = pinned_tuples + free_global
    new_bbs = [_piece_geom(pid, ang, tx, ty, pieces)[2] for pid, ang, tx, ty in new_all]
    new_span = max(b[2] for b in new_bbs) - min(b[0] for b in new_bbs)
    gain = old_span - new_span
    return free_global, {
        "ok": True,
        "tag": tag,
        "old_span_mm": round(old_span, 2),
        "new_span_mm": round(new_span, 2),
        "gain_mm": round(gain, 2),
        "relief": round(relief, 5),
    }


def pinned_core_endcap_flatten(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    per_tile: PeriodicTile,
    copies: list[list[tuple[str, float, float, float]]],
    *,
    target_n: int,
    seconds: int,
    workers: int,
    seed: int,
    policy: OrientationPolicy,
    validate_fn: Any,
    rem_tile: tv2.Tile | None = None,
    cap_bump: int = 0,
) -> tuple[tv2.Tile | None, dict[str, Any]]:
    """Flatten BOTH jagged overhangs in parallel while keeping the periodic interior BIT-FOR-BIT pinned!"""
    q = len(copies)
    width = float(problem["W"])
    max_diam = max(
        (2.0 * p.radius if p.radius else Polygon(p.vertices).minimum_rotated_rectangle.length * 0.5)
        for p in pieces.values()
    )
    # Pin enough interior copies so free cap pieces CANNOT reach across the barrier into the untouched core
    pin_copies = max(1, min(2, math.ceil((max_diam + 20.0) / max(1.0, per_tile.period))))
    pcs_per_copy = len(copies[0])
    # Target ~60-95 free pieces per cap (sweet spot for fast Sparrow compression!), plus optional `cap_bump`
    desired_cap = max(1, min(4, round(75.0 / max(1, pcs_per_copy)) + int(cap_bump)))
    # Ensure Left_free + pin_L and Right_free + pin_R have non-overlapping free regions
    # Note: the pinned slices themselves CAN share interior copies because pinned copies NEVER move!
    cap_L = min(desired_cap, max(1, (q - pin_copies) // 2))
    cap_R = min(desired_cap, max(1, q - cap_L - pin_copies))
    if q < cap_L + cap_R + pin_copies:
        return None, {"ok": False, "reason": f"q={q} too small for cap_L={cap_L}, cap_R={cap_R}, pin={pin_copies}"}

    all_base = [t for c in copies for t in c]
    top_y = max(
        max(_piece_geom(pid, ang, tx, ty, pieces)[2][3] for pid, ang, tx, ty in all_base),
        width - tv2.HEIGHT_TRIM,
    )

    left_free = [t for c in copies[:cap_L] for t in c]
    left_pinned = [t for c in copies[cap_L : cap_L + pin_copies] for t in c]
    core_untouched = [t for c in copies[cap_L : q - cap_R] for t in c]

    right_pinned = [t for c in copies[q - cap_R - pin_copies : q - cap_R] for t in c]
    right_free = [t for c in copies[q - cap_R :] for t in c]

    # Exact global X-barriers of untouched core outside each pinned buffer!
    # Left cap cannot cross into `copies[cap_L + pin_copies:]`; right cap cannot cross into `copies[:q - cap_R - pin_copies]`.
    left_core_beyond = [t for c in copies[cap_L + pin_copies :] for t in c]
    right_core_beyond = [t for c in copies[: q - cap_R - pin_copies] for t in c]
    left_barrier_x = (
        min(_piece_geom(pid, ang, tx, ty, pieces)[2][0] for pid, ang, tx, ty in left_core_beyond)
        if left_core_beyond
        else None
    )
    right_barrier_x = (
        max(_piece_geom(pid, ang, tx, ty, pieces)[2][2] for pid, ang, tx, ty in right_core_beyond)
        if right_core_beyond
        else None
    )
    # Also ensure left_free and right_free can never cross each other even if pin_copies overlap!
    if left_barrier_x is not None:
        max_lf = max(_piece_geom(pid, ang, tx, ty, pieces)[2][2] for pid, ang, tx, ty in left_free)
        if left_barrier_x <= max_lf + 2.0:
            left_barrier_x = max_lf + 2.0
    if right_barrier_x is not None:
        min_rf = min(_piece_geom(pid, ang, tx, ty, pieces)[2][0] for pid, ang, tx, ty in right_free)
        if right_barrier_x >= min_rf - 2.0:
            right_barrier_x = min_rf - 2.0

    # If a remainder tile exists, slide it cleanly onto the right end and flatten it TOGETHER with right_free!
    if rem_tile is not None and rem_tile.sets > 0:
        base_layout, base_norm, base_ext, _ = tv2._layout_from_placed_tuples(all_base, pieces)
        base_tile = tv2.Tile(
            sets=q * per_tile.sets,
            extent=base_ext,
            layout=base_layout,
            pieces=pieces,
            width=width,
            placed_tuples=base_norm,
            allow_180_flip=False,
            tag="base_for_rem",
            relief=per_tile.relief,
        )
        best_r = None
        for vr in range(len(rem_tile.variants)):
            sh = tv2.advance_pair(base_tile, 0, rem_tile, vr, seam=tv2.SEAM)
            if best_r is None or sh < best_r[0]:
                best_r = (sh, vr)
        assert best_r is not None
        sh_rem, vr_rem = best_r
        # Offset from all_base global x0 (already normalized to 0 by optimal_cut_unroll)
        for pid, ang, rx, ry in rem_tile.placed[vr_rem]:
            right_free.append((pid, ang, rx + sh_rem, ry))

    w_left = 1 if workers <= 2 else 1
    w_right = max(1, workers - w_left)

    def _job_left():
        if not policy.allow_180_flip:
            return None, {"ok": False, "reason": "no_180_flip"}
        return _run_one_pinned_cap(
            spyrrow_mod,
            problem,
            pieces,
            left_pinned,
            left_free,
            seconds=seconds,
            seed=seed + 501,
            workers=w_left,
            policy=policy,
            start_relief=per_tile.relief,
            flip_180=True,
            top_y=top_y,
            core_barrier_x=left_barrier_x,
            tag=f"pin_left_c{cap_L}_p{pin_copies}",
        )

    def _job_right():
        return _run_one_pinned_cap(
            spyrrow_mod,
            problem,
            pieces,
            right_pinned,
            right_free,
            seconds=seconds,
            seed=seed + 601,
            workers=w_right,
            policy=policy,
            start_relief=per_tile.relief,
            flip_180=False,
            top_y=top_y,
            core_barrier_x=right_barrier_x,
            tag=f"pin_right_c{cap_R}_p{pin_copies}",
        )

    res_list = tv2.run_parallel_jobs([_job_left, _job_right])
    l_free_new, l_info = res_list[0] if res_list[0] is not None else (None, {"ok": False})
    r_free_new, r_info = res_list[1] if res_list[1] is not None else (None, {"ok": False})

    use_left = l_free_new if (l_free_new is not None and l_info.get("gain_mm", 0.0) > 0.05) else left_free
    use_right = r_free_new if (r_free_new is not None and r_info.get("gain_mm", 0.0) > 0.05) else right_free

    assembled = use_left + core_untouched + use_right
    layout, norm_tuples, new_ext, max_y = tv2._layout_from_placed_tuples(assembled, pieces)
    val_res = validate_fn({**problem, "L": math.ceil(new_ext) + 2}, layout)
    valid = (max_y <= width + tv2.EPSILON) and bool(val_res["valid"])
    info = {
        "ok": valid,
        "val_errors": [str(e) for e in val_res.get("errors", [])[:3]] if not valid else [],
        "cap_L": cap_L,
        "cap_R": cap_R,
        "pin_copies": pin_copies,
        "left": l_info,
        "right": r_info,
        "assembled_len_mm": round(new_ext, 3),
        "max_y": round(max_y, 3),
    }
    if not valid:
        return None, info

    max_relief = max(
        per_tile.relief,
        float(l_info.get("relief", 0.0)) if use_left is l_free_new else 0.0,
        float(r_info.get("relief", 0.0)) if use_right is r_free_new else 0.0,
    )
    out_tile = tv2.Tile(
        sets=target_n,
        extent=new_ext,
        layout=layout,
        pieces=pieces,
        width=width,
        placed_tuples=norm_tuples,
        allow_180_flip=policy.allow_180_flip,
        tag="per_pinned_caps",
        relief=min(tv2.SQUEEZE_RELIEF_MAX, max_relief),
    )
    return out_tile, info

