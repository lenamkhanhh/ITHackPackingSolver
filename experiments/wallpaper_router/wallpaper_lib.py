"""Wallpaper Symmetry Router helpers:
  1. `unroll_p2_optimal_cut`: Exact O(N log N) minimax-overhang optimal cut `phi* in [0, 2P)` for `p2`!
  2. `pinned_core_endcap_flatten_v2`: Explore-Enabled Pinned-Core End-Cap Flattener (0.000 mm core drift).
  3. `direct_full_n_solve`: Direct Full-n From-Scratch Discrete + Continuous-360 solver (breaks whole-kit tiling).

Zero modifications to `checker/checker.py`, `solver/safety.py`, or any tracked file.
"""
from __future__ import annotations

from collections import Counter
import math
from pathlib import Path
import sys
import time
from typing import Any

from shapely.geometry import Polygon

_THIS_DIR = Path(__file__).resolve().parent
_BOLT_DIR = _THIS_DIR.parent / "bolt_z300"
_PER_DIR = _THIS_DIR.parent / "periodic_x"
_BJ_DIR = _THIS_DIR.parent / "bigjump_v3"
for _d in (_BOLT_DIR, _PER_DIR, _BJ_DIR):
    if _d.is_dir() and str(_d) not in sys.path:
        sys.path.insert(0, str(_d))

import bigjump_lib as bj  # noqa: E402
from orientation import OrientationPolicy  # noqa: E402
import tile_v2 as tv2  # noqa: E402
import unroll_periodic as up  # noqa: E402


def unroll_p2_optimal_cut(
    tile: up.PeriodicTile,
    q: int,
    pieces: dict[str, Any],
) -> tuple[list[list[tuple[str, float, float, float]]], float, float]:
    """Unroll `q` half-period copies of a `p2` tile using the shortest of:
      (a) Standard parity unroll (`start_m = 0` or `1`, per-copy slice width `P`)
      (b) Exact `O(N log N)` minimax-overhang cut `phi* in [0, 2P)` on the `2P`-periodic super-cell!

    Returns `(copies_shifted_to_x0, total_extent_mm, slice_period_mm)`.
    """
    std_copies, std_ext = bj.unroll_p2_copies(tile, q, pieces)
    best_copies = std_copies
    best_ext = std_ext
    best_slice_period = float(tile.period)

    # Exact 2P super-cell minimax-overhang optimal cut for even q >= 2!
    if q >= 2 and q % 2 == 0:
        y_mirror = float(getattr(tile, "y_mirror", tile.width))
        period = float(tile.period)
        period_2p = 2.0 * period
        super_cell: list[tuple[str, float, float, float]] = []
        for pid, ang, tx, ty in tile.placed_tuples:
            super_cell.append(bj._p2_transform_tuple(pid, ang, tx, ty, 0, period, y_mirror))
            super_cell.append(bj._p2_transform_tuple(pid, ang, tx, ty, 1, period, y_mirror))
        q_pairs = q // 2
        _, info = up.optimal_cut_unroll(super_cell, period_2p, pieces, tile.width, q_pairs)
        opt_ext = float(info["unrolled_len_mm"])
        opt_copies = info["copies"]
        if opt_ext < best_ext - 1e-3:
            best_copies = opt_copies
            best_ext = opt_ext
            best_slice_period = period_2p

    return best_copies, float(best_ext), float(best_slice_period)


def unroll_p2_optcut_to_target_tile(
    per_tile: up.PeriodicTile,
    pieces: dict[str, Any],
    *,
    target_n: int,
    policy: OrientationPolicy,
    rem_tile: tv2.Tile | None = None,
    use_optcut: bool = True,
) -> tuple[tv2.Tile, dict[str, Any]]:
    """Unroll `p2` tile (+ optional `rem_tile`) using optimal `2P` minimax cut when enabled."""
    q = target_n // per_tile.sets
    rem = target_n % per_tile.sets
    width = per_tile.width
    if use_optcut:
        copies, _, slice_period = unroll_p2_optimal_cut(per_tile, q, pieces)
    else:
        copies, _ = bj.unroll_p2_copies(per_tile, q, pieces)
        slice_period = float(per_tile.period)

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
        tag=f"p2opt_q{q}",
        relief=per_tile.relief,
    )
    if rem == 0 or rem_tile is None:
        return base_tile, {
            "q": q,
            "rem": 0,
            "copies": copies,
            "slice_period": slice_period,
            "extent": actual_ext,
        }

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
        tag=f"p2opt_q{q}_r{rem}",
        relief=max(per_tile.relief, rem_tile.relief),
    )
    return m_tile, {
        "q": q,
        "rem": rem,
        "copies": copies,
        "slice_period": slice_period,
        "extent": m_ext,
    }


def _run_one_pinned_cap_v2(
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
    start_relief: float,
    flip_180: bool,
    top_y: float | None,
    core_barrier_x: float | None,
    expl_pin: bool,
    tag: str,
) -> tuple[list[tuple[str, float, float, float]] | None, dict[str, Any]]:
    """Run Rust `optimize_pinned_cap` with optional Explore-Enabled bold end-cap rearrangement."""
    if seconds < 3 or not pinned_tuples or not free_tuples:
        return None, {"ok": False, "reason": "bad_args"}
    width = float(problem["W"])
    all_in = pinned_tuples + free_tuples
    bbs = [up._piece_geom(pid, ang, tx, ty, pieces)[2] for pid, ang, tx, ty in all_in]
    x0_sub = min(b[0] for b in bbs)
    x1_sub = max(b[2] for b in bbs)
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

    ov = dict(tv2.SQUEEZE_OVERRIDES)
    if expl_pin:
        expl = max(4, min(9, int(round(seconds * 0.30))))
        cmpr = max(2, seconds - expl)
        ov["expl_step"] = 0.010
        ov["cmpr_step0"] = 0.008
        ov["cmpr_strikes"] = 3
        ov["cmpr_iters"] = 18
    else:
        expl = max(1, min(3, seconds // 5))
        cmpr = max(1, seconds - expl)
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

    free_sub = up._strip_pinned_from_result(result.placed_items, used_pinned_in)
    if free_sub is None or len(free_sub) != len(free_tuples):
        return None, {"ok": False, "tag": tag, "reason": "pinned_core_verification_failed"}

    free_global = _from_sub(free_sub, used_margin)
    new_all = pinned_tuples + free_global
    new_bbs = [up._piece_geom(pid, ang, tx, ty, pieces)[2] for pid, ang, tx, ty in new_all]
    new_span = max(b[2] for b in new_bbs) - min(b[0] for b in new_bbs)
    return free_global, {
        "ok": True,
        "tag": tag,
        "old_span_mm": round(old_span, 2),
        "new_span_mm": round(new_span, 2),
        "gain_mm": round(old_span - new_span, 2),
        "relief": round(relief, 5),
        "expl_pin": expl_pin,
    }


def pinned_core_endcap_flatten_v2(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    per_tile: up.PeriodicTile,
    copies: list[list[tuple[str, float, float, float]]],
    *,
    slice_period: float,
    target_n: int,
    seconds: int,
    workers: int,
    seed: int,
    policy: OrientationPolicy,
    validate_fn: Any,
    rem_tile: tv2.Tile | None = None,
    cap_bump: int = 0,
    expl_pin: bool = False,
) -> tuple[tv2.Tile | None, dict[str, Any]]:
    """Parallel Left+Right Pinned-Core End-Cap Flattener supporting arbitrary slice period (`P` or `2P`) and `expl_pin`."""
    q = len(copies)
    width = float(problem["W"])
    max_diam = max(
        (2.0 * p.radius if p.radius else Polygon(p.vertices).minimum_rotated_rectangle.length * 0.5)
        for p in pieces.values()
    )
    pin_copies = max(1, min(2, math.ceil((max_diam + 20.0) / max(1.0, slice_period))))
    pcs_per_copy = len(copies[0])
    desired_cap = max(1, min(4, round(75.0 / max(1, pcs_per_copy)) + int(cap_bump)))
    cap_L = min(desired_cap, max(1, (q - pin_copies) // 2))
    cap_R = min(desired_cap, max(1, q - cap_L - pin_copies))
    if q < cap_L + cap_R + pin_copies:
        return None, {"ok": False, "reason": f"q={q} too small for cap_L={cap_L}, cap_R={cap_R}, pin={pin_copies}"}

    all_base = [t for c in copies for t in c]
    top_y = max(
        max(up._piece_geom(pid, ang, tx, ty, pieces)[2][3] for pid, ang, tx, ty in all_base),
        width - tv2.HEIGHT_TRIM,
    )

    left_free = [t for c in copies[:cap_L] for t in c]
    left_pinned = [t for c in copies[cap_L : cap_L + pin_copies] for t in c]
    core_untouched = [t for c in copies[cap_L : q - cap_R] for t in c]

    right_pinned = [t for c in copies[q - cap_R - pin_copies : q - cap_R] for t in c]
    right_free = [t for c in copies[q - cap_R :] for t in c]

    left_core_beyond = [t for c in copies[cap_L + pin_copies :] for t in c]
    right_core_beyond = [t for c in copies[: q - cap_R - pin_copies] for t in c]
    left_barrier_x = (
        min(up._piece_geom(pid, ang, tx, ty, pieces)[2][0] for pid, ang, tx, ty in left_core_beyond)
        if left_core_beyond
        else None
    )
    right_barrier_x = (
        max(up._piece_geom(pid, ang, tx, ty, pieces)[2][2] for pid, ang, tx, ty in right_core_beyond)
        if right_core_beyond
        else None
    )
    if left_barrier_x is not None:
        max_lf = max(up._piece_geom(pid, ang, tx, ty, pieces)[2][2] for pid, ang, tx, ty in left_free)
        if left_barrier_x <= max_lf + 2.0:
            left_barrier_x = max_lf + 2.0
    if right_barrier_x is not None:
        min_rf = min(up._piece_geom(pid, ang, tx, ty, pieces)[2][0] for pid, ang, tx, ty in right_free)
        if right_barrier_x >= min_rf - 2.0:
            right_barrier_x = min_rf - 2.0

    if rem_tile is not None and rem_tile.sets > 0:
        base_layout, base_norm, base_ext, _ = tv2._layout_from_placed_tuples(all_base, pieces)
        base_tile = tv2.Tile(
            sets=target_n - rem_tile.sets,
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
        for pid, ang, rx, ry in rem_tile.placed[vr_rem]:
            right_free.append((pid, ang, rx + sh_rem, ry))

    w_left = 1
    w_right = max(1, workers - w_left)

    def _job_left():
        if not policy.allow_180_flip:
            return None, {"ok": False, "reason": "no_180_flip"}
        return _run_one_pinned_cap_v2(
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
            expl_pin=expl_pin,
            tag=f"pin2_L_c{cap_L}_p{pin_copies}",
        )

    def _job_right():
        return _run_one_pinned_cap_v2(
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
            expl_pin=expl_pin,
            tag=f"pin2_R_c{cap_R}_p{pin_copies}",
        )

    res_list = tv2.run_parallel_jobs([_job_left, _job_right])
    l_free_new, l_info = res_list[0] if (res_list and res_list[0] is not None) else (None, {"ok": False})
    r_free_new, r_info = res_list[1] if (res_list and len(res_list) > 1 and res_list[1] is not None) else (None, {"ok": False})

    use_left = l_free_new if (l_free_new is not None and l_info.get("gain_mm", 0.0) > 0.05) else left_free
    use_right = r_free_new if (r_free_new is not None and r_info.get("gain_mm", 0.0) > 0.05) else right_free

    assembled = use_left + core_untouched + use_right
    layout, norm_tuples, new_ext, max_y = tv2._layout_from_placed_tuples(assembled, pieces)
    val_res = validate_fn({**problem, "L": int(math.ceil(new_ext) + 2)}, layout)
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
        "expl_pin": expl_pin,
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
        tag="wp_pinned_caps",
        relief=min(tv2.SQUEEZE_RELIEF_MAX, max_relief),
    )
    return out_tile, info


def direct_full_n_solve(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    *,
    target_n: int,
    seconds: int,
    seed: int,
    workers: int,
    policy: OrientationPolicy,
    validate_fn: Any,
    tag: str = "direct_full_n",
) -> tuple[tv2.Tile | None, dict[str, Any]]:
    """Direct Full-n From-Scratch Discrete + Continuous-360 solver (ZERO whole-kit tiling!).

    Designed for small-n, large-piece instances (`target_n <= 12`, total pieces <= 250) where
    every whole-kit tile suffers heavy seam tax or insufficient repetition `q`.
    """
    t0 = time.monotonic()
    if seconds < 12:
        return None, {"ok": False, "reason": "budget_too_small"}
    counts = {pid: int(p.quantity) * int(target_n) for pid, p in pieces.items()}
    disc_s = int(round(seconds * 0.62))
    sq_s = max(4, int(seconds) - disc_s - 1)

    td = tv2.build_tile_spyrrow(
        spyrrow_mod,
        problem,
        pieces,
        counts,
        sets=target_n,
        seconds=disc_s,
        seed=seed,
        workers=workers,
        policy=policy,
        validate_fn=validate_fn,
        separation=tv2.SEPARATION_BUILD,
        tag=f"{tag}_d_n{target_n}",
    )
    if td is None:
        return None, {"ok": False, "reason": "disc_failed", "wall_s": round(time.monotonic() - t0, 2)}

    best_t = td
    tsq = tv2.squeeze_placed_spyrrow(
        spyrrow_mod,
        problem,
        pieces,
        td.placed[0],
        td.extent,
        td.counts,
        sets=target_n,
        seconds=sq_s,
        seed=seed + 101,
        workers=workers,
        policy=policy,
        validate_fn=validate_fn,
        start_relief=td.relief,
        exploration_s=3,
        tag=f"{tag}_sq_n{target_n}",
    )
    if tsq is not None and tsq.extent < best_t.extent - 0.02:
        best_t = tsq

    return best_t, {
        "ok": True,
        "disc_len": round(td.extent, 2),
        "final_len": round(best_t.extent, 2),
        "wall_s": round(time.monotonic() - t0, 2),
    }


def squeeze_placed_spyrrow_tight_y(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    placed_tuples: list[tuple[str, float, float, float]],
    extent: float,
    counts: dict[str, int],
    *,
    sets: int,
    seconds: int,
    seed: int,
    workers: int,
    policy: OrientationPolicy,
    validate_fn: Any,
    start_relief: float = 0.0,
    exploration_s: int = 2,
    fine_overrides: bool = False,
    custom_overrides: dict[str, Any] | None = None,
    tag: str = "squeeze_ty",
) -> tv2.Tile | None:
    """Continuous-360 micro-squeeze supporting tight-Y `p2` (`y_mirror = W`) strips up to `W`.

    Fixes the `30/30` silent failure of `tv2.squeeze_placed_spyrrow` on `p3_tw_p2_*` strips where
    `span_y` reaches `1499.996 mm > W - HEIGHT_TRIM (1499.980 mm)`.
    """
    if seconds < 2 or not placed_tuples:
        return None
    width = float(problem["W"])
    bbs = [up._piece_geom(pid, ang, x, y, pieces)[2] for pid, ang, x, y in placed_tuples]
    in_min_y = min(b[1] for b in bbs)
    in_max_y = max(b[3] for b in bbs)
    span_y = in_max_y - in_min_y
    if span_y <= width - tv2.HEIGHT_TRIM - 1e-4:
        return tv2.squeeze_placed_spyrrow(
            spyrrow_mod,
            problem,
            pieces,
            placed_tuples,
            extent,
            counts,
            sets=sets,
            seconds=seconds,
            seed=seed,
            workers=workers,
            policy=policy,
            validate_fn=validate_fn,
            start_relief=start_relief,
            exploration_s=exploration_s,
            fine_overrides=fine_overrides,
            custom_overrides=custom_overrides,
            tag=tag,
        )

    options = {k: v for k, v in tv2.SPARROW_OPTIONS.items() if k != "narrow_concavity_cutoff"}
    orientations = policy.spyrrow_squeeze_orientations(pieces)
    expl = max(1, min(int(exploration_s), int(seconds) - 1))
    cmpr = max(1, int(seconds) - expl)
    relief = float(start_relief)
    ov = custom_overrides if custom_overrides is not None else (
        tv2.SQUEEZE_OVERRIDES_FINE if fine_overrides else tv2.SQUEEZE_OVERRIDES
    )

    pad_y = 0.0003
    eff_h = max(width - tv2.HEIGHT_TRIM, span_y + 2.0 * pad_y)
    if span_y <= width - 2.0 * pad_y:
        eff_h = min(width, eff_h)

    result = None
    while relief <= tv2.SQUEEZE_RELIEF_MAX + 1e-9:
        sep = tv2.SQUEEZE_SEPARATION - relief
        x_margin = sep + tv2.SQUEEZE_RELIEF + relief
        y_shift = sep + pad_y - in_min_y
        strip_height = eff_h + 2.0 * sep
        state = spyrrow_mod.StripPackingSolution(
            extent + 2.0 * x_margin + 0.02,
            [
                spyrrow_mod.PlacedItem(pid, (x + x_margin, y + y_shift), angle)
                for pid, angle, x, y in placed_tuples
            ],
        )
        instance = tv2._strip_instance_counts(
            spyrrow_mod,
            pieces,
            counts,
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
            result = instance.solve(config, initial_solution=state, overrides=ov)
            break
        except (ValueError, RuntimeError):
            relief += tv2.SQUEEZE_RELIEF

    if result is None:
        return None
    layout = tv2.export_sparrow_custom(result.placed_items, pieces)
    if layout is None:
        return None
    new_ext = max(tv2.right_edge(pl, pieces) for pl in layout["placements"])
    if sets > 0:
        if not validate_fn({**problem, "L": math.ceil(new_ext) + 2}, layout)["valid"]:
            return None
    else:
        tops = [y for pl in layout["placements"] for y in tv2._ys(pl, pieces)]
        if min(tops) < -tv2.EPSILON or max(tops) > width + tv2.EPSILON:
            return None
    new_placed = tv2._placed_in_layout(result.placed_items, layout, pieces)
    return tv2.Tile(
        sets=sets,
        extent=new_ext,
        layout=layout,
        pieces=pieces,
        width=width,
        placed_tuples=new_placed,
        allow_180_flip=policy.allow_180_flip,
        counts=counts,
        tag=tag,
        relief=min(tv2.SQUEEZE_RELIEF_MAX, relief),
    )


def whole_strip_spyrrow_squeeze_tight_y(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    tiles: list[tv2.Tile],
    offsets: list[float],
    variants: list[int],
    *,
    target_n: int,
    workers: int,
    seconds: int,
    seed: int,
    policy: OrientationPolicy,
    validate_fn: Any,
    exploration_s: int = 2,
    fine_overrides: bool = False,
    custom_overrides: dict[str, Any] | None = None,
    reverse_strip: bool = False,
    min_start_relief: float = 0.0,
) -> tuple[tv2.Tile | None, float]:
    """Tight-Y-safe replacement for `tv2.whole_strip_spyrrow_squeeze`."""
    if seconds < 5 or not tiles:
        return None, math.inf
    if reverse_strip and policy.allow_180_flip:
        tiles, offsets, variants = tv2.reverse_chain_180(tiles, offsets, variants)
    flat, ext = tv2.chain_to_placed_tuples(tiles, offsets, variants, pieces, add_circle_slack=True)
    counts: Counter[str] = Counter()
    for t in tiles:
        counts.update(t.counts)
    init_relief = min(max(max(t.relief for t in tiles), float(min_start_relief)), tv2.SQUEEZE_RELIEF_MAX)
    sq = squeeze_placed_spyrrow_tight_y(
        spyrrow_mod,
        problem,
        pieces,
        flat,
        ext,
        dict(counts),
        sets=target_n,
        seconds=seconds,
        seed=seed,
        workers=workers,
        policy=policy,
        validate_fn=validate_fn,
        start_relief=init_relief,
        exploration_s=exploration_s,
        fine_overrides=fine_overrides,
        custom_overrides=custom_overrides,
        tag=f"whole_ty_{'rev' if reverse_strip else 'fwd'}_n{target_n}",
    )
    if sq is None:
        return None, math.inf
    return sq, sq.extent


# wp23 (Round 3, Spearhead 1): warm-start continuous-angle Rust compactor, mode 2 (cheapest cut + local
# (dx, dy, dθ) sampler), with the razor separator limits of the Phase 3.3 rescue. Needs the wp23 spyrrow build.
WP23_CC_OVERRIDES: dict[str, float] = dict(cmpr_strikes=2, cmpr_iters=16, cc_mode=2.0)


def whole_strip_cc_squeeze(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    tiles: list[tv2.Tile],
    offsets: list[float],
    variants: list[int],
    *,
    target_n: int,
    workers: int,
    seconds: int,
    seed: int,
    policy: OrientationPolicy,
    validate_fn: Any,
    cc_overrides: dict[str, float] | None = None,
    min_start_relief: float = 0.0,
) -> tuple[tv2.Tile | None, float]:
    """wp23: flatten a tile chain and run the Rust warm-start compactor on it (never longer, feasible only).

    Same instance, separation/relief ladder, export and `validate_fn` check as
    `whole_strip_spyrrow_squeeze_tight_y`; only the `overrides` (cc_mode > 0) select the compactor.
    `min_start_relief` (wp23_cc_tight_relief) starts the relief ladder at least that high, i.e. a separation of
    `SQUEEZE_SEPARATION - relief` (0.0048 -> ~1.0042 mm, the ladder already reaches 1.0018 mm).
    Returns `(None, inf)` when the build has no compactor (the solve rejects the override) or on failure.
    """
    if seconds < 5 or not tiles:
        return None, math.inf
    flat, ext = tv2.chain_to_placed_tuples(tiles, offsets, variants, pieces, add_circle_slack=True)
    counts: Counter[str] = Counter()
    for t in tiles:
        counts.update(t.counts)
    init_relief = min(max(max(t.relief for t in tiles), float(min_start_relief)), tv2.SQUEEZE_RELIEF_MAX)
    try:
        sq = squeeze_placed_spyrrow_tight_y(
            spyrrow_mod,
            problem,
            pieces,
            flat,
            ext,
            dict(counts),
            sets=target_n,
            seconds=seconds,
            seed=seed,
            workers=workers,
            policy=policy,
            validate_fn=validate_fn,
            start_relief=init_relief,
            exploration_s=1,
            custom_overrides=dict(cc_overrides or WP23_CC_OVERRIDES),
            tag=f"wp23_cc_n{target_n}",
        )
    except BaseException as exc:  # noqa: BLE001 - a compactor failure (even a Rust panic) must never break a run
        if isinstance(exc, (KeyboardInterrupt, SystemExit)):
            raise
        return None, math.inf
    if sq is None or sq.extent > ext + 1e-6:
        return None, math.inf
    return sq, sq.extent


def track_b_single_tile_tight_y(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    tiles: list[tv2.Tile],
    offsets: list[float],
    variants: list[int],
    *,
    target_n: int,
    workers: int,
    deadline: float,
    policy: OrientationPolicy,
    validate_fn: Any,
    seed_iter: Any,
) -> tuple[float, list[tv2.Tile], list[float], list[int], list[dict[str, Any]]]:
    """Tight-Y-safe Track B (`whole_fwd` + `180-deg whole_rev`) for single-tile Track-W strips."""
    L = float(problem["L"])
    cur_tiles, cur_offs, cur_vars = list(tiles), list(offsets), list(variants)
    cur_len = cur_offs[-1] + cur_tiles[-1].extent
    trace: list[dict[str, Any]] = []

    rem = deadline - time.perf_counter()
    if cur_len > L - tv2.EPSILON and rem >= 10.0:
        sec2 = int(min(20, max(8, rem * 0.56)))
        use_fine = cur_len <= L + 18.0
        sq_w, out_w = whole_strip_spyrrow_squeeze_tight_y(
            spyrrow_mod,
            problem,
            pieces,
            cur_tiles,
            cur_offs,
            cur_vars,
            target_n=target_n,
            workers=workers,
            seconds=sec2,
            seed=next(seed_iter),
            policy=policy,
            validate_fn=validate_fn,
            exploration_s=1 if use_fine else 2,
            fine_overrides=use_fine,
        )
        trace.append(
            {
                "mode": f"tb_ty_whole_fwd{'_fine' if use_fine else ''}",
                "n_tiles": 1,
                "before": round(cur_len, 2),
                "after": round(out_w, 2) if math.isfinite(out_w) else None,
                "gain_mm": round(cur_len - out_w, 2) if math.isfinite(out_w) else None,
                "sec": sec2,
            }
        )
        if sq_w is not None and out_w < cur_len - 0.02:
            cur_tiles, cur_offs, cur_vars, cur_len = [sq_w], [0.0], [0], out_w

    rem = deadline - time.perf_counter()
    if policy.allow_180_flip and cur_len > L - tv2.EPSILON and cur_len <= L + 45.0 and rem >= 9.0:
        sec3 = int(min(16, max(7, rem - 1.5)))
        use_fine_r = cur_len <= L + 16.0
        sq_r, out_r = whole_strip_spyrrow_squeeze_tight_y(
            spyrrow_mod,
            problem,
            pieces,
            cur_tiles,
            cur_offs,
            cur_vars,
            target_n=target_n,
            workers=workers,
            seconds=sec3,
            seed=next(seed_iter),
            policy=policy,
            validate_fn=validate_fn,
            exploration_s=2 if not use_fine_r else 1,
            fine_overrides=use_fine_r,
            reverse_strip=True,
        )
        trace.append(
            {
                "mode": f"tb_ty_whole_rev180{'_fine' if use_fine_r else ''}",
                "n_tiles": 1,
                "before": round(cur_len, 2),
                "after": round(out_r, 2) if math.isfinite(out_r) else None,
                "gain_mm": round(cur_len - out_r, 2) if math.isfinite(out_r) else None,
                "sec": sec3,
            }
        )
        if sq_r is not None and out_r < cur_len - 0.02:
            cur_tiles, cur_offs, cur_vars, cur_len = [sq_r], [0.0], [0], out_r

    return cur_len, cur_tiles, cur_offs, cur_vars, trace


def big_first_split(pieces: dict[str, Any], big_frac: float = 0.80) -> tuple[set[str], list[str]]:
    """Split piece types into `big` (largest areas, until >= `big_frac` of one kit's area) and `small` (the rest)."""
    total = sum(p.area * p.quantity for p in pieces.values())
    big: set[str] = set()
    acc = 0.0
    for pid, p in sorted(pieces.items(), key=lambda kv: (-kv[1].area, kv[0])):
        if acc >= big_frac * total:
            break
        big.add(pid)
        acc += p.area * p.quantity
    return big, [pid for pid in pieces if pid not in big]


def big_first_eligible(pieces: dict[str, Any], target_n: int, *, min_ratio: float, max_pieces: int) -> bool:
    """Two-stage only pays off on kits with a wide area spread (many small trims) and a bounded piece count."""
    areas = [p.area for p in pieces.values() if p.area > 0]
    if len(areas) < 2 or target_n < 1:
        return False
    if max(areas) / min(areas) < float(min_ratio):
        return False
    return target_n * sum(p.quantity for p in pieces.values()) <= int(max_pieces)


def two_stage_big_first(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    *,
    target_n: int,
    seconds: int,
    seed: int,
    workers: int,
    policy: OrientationPolicy,
    validate_fn: Any,
    big_frac: float = 0.80,
    tag: str = "bigfirst",
) -> tuple[tv2.Tile | None, dict[str, Any]]:
    """Two-Stage Big-First + Small-Pocket-Filler for `target_n` whole kits (strip, not a tile chain).

    Stage 1 (60 %): build + squeeze only the big piece types (custom inventory). Stage 2 (40 %): pin every big
    piece, line the small pieces up right of the strip (feasible start, angle 0 = legal in Z/B/S), then let the
    explore-enabled `optimize_pinned_cap` pull them into the pockets. Result validated as `target_n` kits.
    """
    t0 = time.monotonic()
    info: dict[str, Any] = {"ok": False, "target_n": int(target_n)}
    big, small = big_first_split(pieces, big_frac)
    info.update(big_types=len(big), small_types=len(small))
    if not small or seconds < 8:
        info["reason"] = "no_small_types" if not small else "budget_too_small"
        return None, info
    s1 = max(4, int(round(0.6 * seconds)))
    d_s = max(2, int(round(s1 * 0.62)))
    cnt_big = {pid: int(pieces[pid].quantity) * int(target_n) for pid in big}
    tb = tv2.build_tile_spyrrow(
        spyrrow_mod, problem, pieces, cnt_big, sets=0, seconds=d_s, seed=seed, workers=workers, policy=policy,
        validate_fn=validate_fn, separation=tv2.SEPARATION_BUILD, tag=f"{tag}_big_d",
    )
    if tb is None:
        info["reason"] = "stage1_failed"
        return None, info
    tbs = tv2.squeeze_placed_spyrrow(
        spyrrow_mod, problem, pieces, tb.placed[0], tb.extent, tb.counts, sets=0, seconds=max(3, s1 - d_s), seed=seed + 101,
        workers=workers, policy=policy, validate_fn=validate_fn, start_relief=tb.relief, exploration_s=2, tag=f"{tag}_big_sq",
    )
    if tbs is not None and tbs.extent < tb.extent:
        tb = tbs
    info["stage1_len"] = round(tb.extent, 2)
    info["stage1_s"] = round(time.monotonic() - t0, 2)

    pinned = list(tb.placed[0])
    xcur = tb.extent + 5.0
    free: list[tuple[str, float, float, float]] = []
    for pid in sorted(small, key=lambda q: (-pieces[q].area, q)):
        for _ in range(int(pieces[pid].quantity) * int(target_n)):
            bb = up._piece_geom(pid, 0.0, 0.0, 0.0, pieces)[2]
            free.append((pid, 0.0, xcur - bb[0], 2.0 - bb[1]))
            xcur += (bb[2] - bb[0]) + 2.5
    s2 = max(4, int(seconds) - int(round(time.monotonic() - t0)))
    new_free, pinfo = _run_one_pinned_cap_v2(
        spyrrow_mod, problem, pieces, pinned, free, seconds=s2, seed=seed + 7, workers=workers, policy=policy,
        start_relief=tb.relief, flip_180=False, top_y=None, core_barrier_x=None, expl_pin=True, tag=f"{tag}_fill",
    )
    info["stage2_s"] = round(time.monotonic() - t0 - info["stage1_s"], 2)
    if new_free is None:
        info["reason"] = f"stage2_failed: {str(pinfo.get('reason'))[:80]}"
        return None, info
    layout, norm, ext, max_y = tv2._layout_from_placed_tuples(pinned + new_free, pieces)
    if max_y > float(problem["W"]) + tv2.EPSILON or not validate_fn({**problem, "L": int(math.ceil(ext) + 2)}, layout)["valid"]:
        info["reason"] = "invalid_layout"
        return None, info
    out = tv2.Tile(
        sets=int(target_n), extent=ext, layout=layout, pieces=pieces, width=float(problem["W"]), placed_tuples=norm,
        allow_180_flip=policy.allow_180_flip, tag=f"{tag}_n{target_n}", relief=min(tv2.SQUEEZE_RELIEF_MAX, tb.relief),
    )
    info.update(ok=True, final_len=round(ext, 2), wall_s=round(time.monotonic() - t0, 2))
    return out, info


def geonest_select_blocker_window(
    placed_tuples: list[tuple[str, float, float, float]],
    pieces: dict[str, Any],
    length: float,
    width: float,
    *,
    max_free: int = 32,
    min_free: int = 12,
) -> tuple[
    list[tuple[str, float, float, float]],
    list[tuple[str, float, float, float]],
    list[tuple[str, float, float, float]],
    float | None,
    dict[str, Any],
]:
    """GeoNest-style Failure-Aware Blocker-Only Local Unpin partition.

    Partitions `placed_tuples` into `(core_untouched, pinned_local, free_tuples)` where:
      - Every overflow piece (`x1 > cut_x = L - max(25, excess + 15)`) is free so pinned pieces
        never block shrinking below `L`.
      - Top interior blocker pieces along the corridor from the sparsest nearby pocket to `cut_x`
        are added to `free_tuples` up to `max_free` (never exceeding `max_free` unless `overflow` alone does).
      - `core_untouched` holds pieces strictly left of `core_barrier_x = max(0, free_min_x - 2.0)`.
    """
    n_total = len(placed_tuples)
    if n_total == 0:
        return [], [], [], None, {"ok": False, "reason": "empty"}
    L = float(length)
    W = float(width)
    bbs = [up._piece_geom(pid, ang, tx, ty, pieces)[2] for pid, ang, tx, ty in placed_tuples]
    max_x = max(b[2] for b in bbs)
    excess = max(0.0, max_x - L)
    cut_x = L - max(25.0, excess + 15.0)
    overflow_idx = {i for i, b in enumerate(bbs) if b[2] > cut_x}
    if not overflow_idx:
        return [], [], [], None, {"ok": False, "reason": "no_overflow", "cut_x": round(cut_x, 2)}

    # 24 x 10 grid occupancy scan for the sparsest interior pocket closest to cut_x
    win_x0 = max(0.0, L - max(900.0, 0.22 * L))
    if cut_x > win_x0 + 20.0:
        nx, ny = 24, 10
        cw = (cut_x - win_x0) / nx
        ch = W / ny
        cell_area = max(1e-6, cw * ch)
        best_score: tuple[float, float] | None = None
        px, py = max(0.0, cut_x - 200.0), 0.5 * W
        for ix in range(nx):
            cx0 = win_x0 + ix * cw
            cx1 = cx0 + cw
            cxm = 0.5 * (cx0 + cx1)
            for iy in range(ny):
                cy0 = iy * ch
                cy1 = cy0 + ch
                occ = 0.0
                for bx0, by0, bx1, by1 in bbs:
                    ox = min(cx1, bx1) - max(cx0, bx0)
                    if ox <= 0.0:
                        continue
                    oy = min(cy1, by1) - max(cy0, by0)
                    if oy <= 0.0:
                        continue
                    occ += (ox * oy) / cell_area
                score = (occ, -cxm)
                if best_score is None or score < best_score:
                    best_score = score
                    px, py = cxm, 0.5 * (cy0 + cy1)
    else:
        px, py = max(0.0, cut_x - 200.0), 0.5 * W

    free_idx = set(overflow_idx)
    target_free = min(max_free, max(min_free, len(overflow_idx) + 10))
    if len(free_idx) < target_free:
        min_blocker_x1 = max(0.0, px - 450.0)
        cands = []
        for i, (bx0, by0, bx1, by1) in enumerate(bbs):
            if i in free_idx or bx1 < min_blocker_x1:
                continue
            bcx = 0.5 * (bx0 + bx1)
            bcy = 0.5 * (by0 + by1)
            qx = min(cut_x, max(px, bcx))
            dist = math.hypot(bcx - qx, bcy - py)
            cands.append((dist, -bx1, i))
        cands.sort()
        for _, _, idx in cands:
            if len(free_idx) >= target_free:
                break
            free_idx.add(idx)

    free_min_x = min(bbs[i][0] for i in free_idx)
    core_barrier_x = max(0.0, free_min_x - 2.0) if free_min_x > 2.0 else None

    core_untouched: list[tuple[str, float, float, float]] = []
    pinned_local: list[tuple[str, float, float, float]] = []
    free_tuples: list[tuple[str, float, float, float]] = []
    for i, tup in enumerate(placed_tuples):
        if i in free_idx:
            free_tuples.append(tup)
        elif core_barrier_x is not None and bbs[i][2] <= core_barrier_x:
            core_untouched.append(tup)
        else:
            pinned_local.append(tup)

    meta = {
        "ok": bool(pinned_local and free_tuples),
        "n_total": n_total,
        "n_overflow": len(overflow_idx),
        "n_free": len(free_tuples),
        "n_pinned_local": len(pinned_local),
        "n_core_untouched": len(core_untouched),
        "cut_x": round(cut_x, 2),
        "pocket": [round(px, 1), round(py, 1)],
        "core_barrier_x": round(core_barrier_x, 2) if core_barrier_x is not None else None,
        "pinned_max_x": round(max((bbs[i][2] for i in range(n_total) if i not in free_idx), default=0.0), 2),
    }
    if not pinned_local:
        return [], [], [], None, {**meta, "ok": False, "reason": "no_pinned_local"}
    return core_untouched, pinned_local, free_tuples, core_barrier_x, meta


def geonest_blocker_unpin_squeeze(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    tiles: list[tv2.Tile],
    offsets: list[float],
    variants: list[int],
    *,
    target_n: int,
    workers: int,
    seconds: int,
    seed: int,
    policy: OrientationPolicy,
    validate_fn: Any,
    reverse_strip: bool = False,
    max_free: int = 32,
) -> tuple[tv2.Tile | None, float, dict[str, Any]]:
    """Run Rust `optimize_pinned_cap` ONLY on overflow + pocket-blocking pieces, keeping the rest pinned."""
    if seconds < 6 or not tiles:
        return None, math.inf, {"ok": False, "reason": "bad_args"}
    if reverse_strip and policy.allow_180_flip:
        tiles, offsets, variants = tv2.reverse_chain_180(tiles, offsets, variants)
    flat, ext = tv2.chain_to_placed_tuples(tiles, offsets, variants, pieces, add_circle_slack=True)
    if not flat:
        return None, math.inf, {"ok": False, "reason": "empty_chain"}
    # Normalize to x_min = 0 in work space
    bbs_in = [up._piece_geom(pid, ang, tx, ty, pieces)[2] for pid, ang, tx, ty in flat]
    min_x = min(b[0] for b in bbs_in)
    if abs(min_x) > 1e-6:
        flat = [(pid, ang, tx - min_x, ty) for pid, ang, tx, ty in flat]
        bbs_in = [(b[0] - min_x, b[1], b[2] - min_x, b[3]) for b in bbs_in]
    ext = max(b[2] for b in bbs_in)
    width = float(problem["W"])
    length = float(problem["L"])
    top_y = max(max(b[3] for b in bbs_in), width - tv2.HEIGHT_TRIM)

    core_untouched, pinned_local, free_tuples, core_barrier_x, meta = geonest_select_blocker_window(
        flat, pieces, length, width, max_free=max_free
    )
    if not meta.get("ok") or not pinned_local or not free_tuples:
        return None, math.inf, meta

    start_relief = min(max(t.relief for t in tiles), tv2.SQUEEZE_RELIEF_MAX)
    new_free, pinfo = _run_one_pinned_cap_v2(
        spyrrow_mod,
        problem,
        pieces,
        pinned_local,
        free_tuples,
        seconds=int(seconds),
        seed=int(seed),
        workers=max(1, int(workers)),
        policy=policy,
        start_relief=start_relief,
        flip_180=False,
        top_y=top_y,
        core_barrier_x=core_barrier_x,
        expl_pin=True,
        tag=f"geonest_n{target_n}",
    )
    info = {**meta, **pinfo}
    if new_free is None:
        return None, math.inf, info

    merged = core_untouched + pinned_local + new_free
    layout, norm, new_ext, max_y = tv2._layout_from_placed_tuples(merged, pieces)
    if max_y > width + tv2.EPSILON:
        info.update(ok=False, reason="y_bounds")
        return None, math.inf, info
    if not validate_fn({**problem, "L": int(math.ceil(new_ext)) + 2}, layout)["valid"]:
        info.update(ok=False, reason="invalid_layout")
        return None, math.inf, info
    info["extent_in"] = round(ext, 2)
    info["extent_out"] = round(new_ext, 2)
    info["gain_mm"] = round(ext - new_ext, 2)
    if new_ext < ext - 0.02:
        tile = tv2.Tile(
            sets=int(target_n),
            extent=new_ext,
            layout=layout,
            pieces=pieces,
            width=width,
            placed_tuples=norm,
            allow_180_flip=policy.allow_180_flip,
            tag=f"geonest_n{target_n}",
            relief=min(tv2.SQUEEZE_RELIEF_MAX, float(pinfo.get("relief", start_relief))),
        )
        return tile, new_ext, info
    return None, math.inf, info


# ======================================================================
# wp26 Direction A: Phase-1B-Guided Adaptive Fine Angles (Mode Z ONLY)
# ======================================================================

def _circ_dist_deg(a: float, b: float) -> float:
    d = abs((float(a) - float(b)) % 360.0)
    return min(d, 360.0 - d)


def _circ_mean_deg(angles: list[float]) -> float:
    sx = sum(math.cos(math.radians(a)) for a in angles)
    sy = sum(math.sin(math.radians(a)) for a in angles)
    if abs(sx) < 1e-12 and abs(sy) < 1e-12:
        return float(angles[0] % 360.0)
    return float(math.degrees(math.atan2(sy, sx)) % 360.0)


def extract_learned_build_orientations(
    placed_tuples: list[tuple[str, float, float, float]],
    pieces: dict[str, Any],
    base_policy: OrientationPolicy,
    *,
    fine_deltas: tuple[float, ...] = (-2.0, 2.0),
    max_angles: int = 12,
    cluster_deg: float = 2.5,
    min_sep_deg: float = 1.2,
) -> dict[str, list[float] | None]:
    """Extract per-piece-type discrete build angles centered on Phase-1B continuous optima."""
    if not base_policy.continuous_allowed:
        return base_policy.spyrrow_build_orientations(pieces, include_long_edge=False)

    by_pid: dict[str, list[float]] = {}
    for pid, ang, _, _ in placed_tuples:
        by_pid.setdefault(str(pid), []).append(float(ang) % 360.0)

    out: dict[str, list[float] | None] = {}
    for pid, piece in pieces.items():
        if getattr(piece, "radius", 0):
            out[pid] = [0.0]
            continue
        base_angles = base_policy.discrete_angles_for_polygon(piece.vertices, include_long_edge=False)
        observed = by_pid.get(pid)
        if not observed:
            out[pid] = list(base_angles)
            continue

        # Greedy circular clustering within cluster_deg
        clusters: list[list[float]] = []
        for ang in observed:
            placed_in = False
            for cl in clusters:
                if _circ_dist_deg(ang, _circ_mean_deg(cl)) <= cluster_deg:
                    cl.append(ang)
                    placed_in = True
                    break
            if not placed_in:
                clusters.append([ang])
        clusters.sort(key=lambda cl: (-len(cl), _circ_mean_deg(cl)))
        means = [_circ_mean_deg(cl) for cl in clusters]

        cands: list[float] = []
        # 1. Top 2 cluster means and their 180-deg opposites
        for m in means[:2]:
            cands.append(m)
            cands.append((m + 180.0) % 360.0)
        # 2. Fine neighbors around top-1 mean and its 180-deg opposite
        m0 = means[0]
        for d in fine_deltas:
            cands.append((m0 + float(d)) % 360.0)
            cands.append((m0 + 180.0 + float(d)) % 360.0)
        # 3. Canonical orthogonal angles
        cands.extend([0.0, 90.0, 180.0, 270.0])
        # 4. 3rd cluster mean (+180 deg) and base discrete angles as fill
        if len(means) >= 3:
            cands.append(means[2])
            cands.append((means[2] + 180.0) % 360.0)
        cands.extend(base_angles)

        picked: list[float] = []
        for a in cands:
            norm_a = round(float(a) % 360.0, 4)
            if norm_a >= 360.0:
                norm_a = 0.0
            if all(_circ_dist_deg(norm_a, p) >= min_sep_deg for p in picked):
                picked.append(norm_a)
                if len(picked) >= int(max_angles):
                    break
        out[pid] = sorted(picked) if picked else list(base_angles)
    return out


class LearnedAnglePolicy:
    """Thin OrientationPolicy wrapper overriding only spyrrow_build_orientations (Mode Z)."""

    def __init__(
        self,
        base_policy: OrientationPolicy,
        learned_orientations: dict[str, list[float] | None],
    ) -> None:
        self.base_policy = base_policy
        self.learned_orientations = {
            k: (None if v is None else list(v)) for k, v in learned_orientations.items()
        }

    @property
    def mode(self) -> str:
        return self.base_policy.mode

    @property
    def tilt_deg(self) -> float:
        return self.base_policy.tilt_deg

    @property
    def allow_180_flip(self) -> bool:
        return self.base_policy.allow_180_flip

    @property
    def continuous_allowed(self) -> bool:
        return self.base_policy.continuous_allowed

    def discrete_angles_for_polygon(
        self, vertices: list[list[float]] | list[tuple[float, float]], *, include_long_edge: bool = False
    ) -> list[float]:
        return self.base_policy.discrete_angles_for_polygon(vertices, include_long_edge=include_long_edge)

    def spyrrow_build_orientations(
        self, pieces: dict[str, Any], *, include_long_edge: bool = False
    ) -> dict[str, list[float] | None]:
        if not self.continuous_allowed:
            return self.base_policy.spyrrow_build_orientations(pieces, include_long_edge=include_long_edge)
        out: dict[str, list[float] | None] = {}
        for pid, piece in pieces.items():
            if getattr(piece, "radius", 0):
                out[pid] = [0.0]
            elif pid in self.learned_orientations and self.learned_orientations[pid]:
                out[pid] = list(self.learned_orientations[pid])  # type: ignore[arg-type]
            else:
                out[pid] = self.base_policy.discrete_angles_for_polygon(piece.vertices, include_long_edge=include_long_edge)
        return out

    def spyrrow_squeeze_orientations(self, pieces: dict[str, Any]) -> dict[str, list[float] | None]:
        return self.base_policy.spyrrow_squeeze_orientations(pieces)

    def sparrow_i1_rotation_spec(self, piece: dict[str, Any], *, phase: str = "continuous") -> dict[str, Any]:
        return self.base_policy.sparrow_i1_rotation_spec(piece, phase=phase)


def make_learned_policy(
    base_policy: OrientationPolicy,
    source_placed_tuples: list[tuple[str, float, float, float]] | None,
    pieces: dict[str, Any],
    *,
    max_angles: int = 12,
) -> Any:
    """Return a LearnedAnglePolicy in Mode Z when source placements exist, else base_policy."""
    if not base_policy.continuous_allowed or not source_placed_tuples:
        return base_policy
    learned = extract_learned_build_orientations(
        source_placed_tuples, pieces, base_policy, max_angles=max_angles
    )
    return LearnedAnglePolicy(base_policy, learned)


# ======================================================================
# wp26 Direction B: Mode S (0 deg) & Mode B (0/180 deg) Direct + Slates
# ======================================================================

def choose_bs_direct_target(
    target_n: int,
    ub: int,
    per_set: int,
    guess: int,
    *,
    max_direct_pieces: int = 320,
    max_macro_pieces: int = 220,
) -> tuple[str, int]:
    """Choose either a direct full-n strip build or a larger macro-tile for locked Mode B/S."""
    tn = max(1, min(int(ub), int(target_n)))
    ps = max(1, int(per_set))
    if tn * ps <= int(max_direct_pieces):
        return ("direct", tn)
    k_macro = max(int(guess) + 1, min(int(ub), max(1, int(max_macro_pieces) // ps)))
    if k_macro >= tn:
        k_macro = max(1, tn // 2)
    return ("macro", int(k_macro))


def discover_bs_slates(
    pieces: dict[str, Any],
    width: float,
    policy: OrientationPolicy,
    *,
    max_slates: int = 3,
    min_mbr_gain: float = 1.025,
) -> list[Any]:
    """Discover legal fixed-angle concave-interlocking pair slates for locked Mode S (0) or B (0/180)."""
    import super_piece as sp
    from shapely.affinity import translate as shp_translate
    from shapely.ops import unary_union

    if policy.mode not in ("B", "S") or policy.tilt_deg > 1e-9:
        return []
    legal_pairs = [(0.0, 0.0)] if policy.mode == "S" else [(0.0, 0.0), (0.0, 180.0)]

    poly_items = sorted(
        [(pid, p) for pid, p in pieces.items() if not getattr(p, "radius", 0)],
        key=lambda kv: (-float(kv[1].area), kv[0]),
    )[:6]
    if not poly_items:
        return []

    max_y_allowed = float(width) - 2.0 * tv2.SEPARATION_BUILD - 1.0
    fracs = (-0.45, -0.30, -0.15, 0.0, 0.15, 0.30, 0.45)
    cands: list[Any] = []

    for i in range(len(poly_items)):
        pid_a, piece_a = poly_items[i]
        va = list(piece_a.vertices)
        mrr_a = float(Polygon(va).minimum_rotated_rectangle.area)
        for j in range(i, len(poly_items)):
            pid_b, piece_b = poly_items[j]
            if pid_a == pid_b and int(piece_a.quantity) < 2:
                continue
            vb = list(piece_b.vertices)
            mrr_b = float(Polygon(vb).minimum_rotated_rectangle.area)
            area_sum = float(piece_a.area + piece_b.area)
            base_fill = area_sum / max(1e-9, mrr_a + mrr_b)

            best_local: tuple[float, float, float, float, float, float, float, Polygon, Polygon] | None = None
            for rot_a, rot_b in legal_pairs:
                pts_a = sp._rot_pts(va, rot_a)
                ax0 = min(x for x, _ in pts_a)
                ay0 = min(y for _, y in pts_a)
                pa = Polygon([(x - ax0, y - ay0) for x, y in pts_a])
                ah = pa.bounds[3] - pa.bounds[1]

                pts_b = sp._rot_pts(vb, rot_b)
                bx0 = min(x for x, _ in pts_b)
                by0 = min(y for _, y in pts_b)
                pb = Polygon([(x - bx0, y - by0) for x, y in pts_b])

                for frac in fracs:
                    dy = frac * ah
                    dx = sp._slide_x_pair(pa, pb, dy, sp.PAIR_GAP)
                    pb_pos = shp_translate(pb, xoff=dx, yoff=dy)
                    ux0 = min(pa.bounds[0], pb_pos.bounds[0])
                    uy0 = min(pa.bounds[1], pb_pos.bounds[1])
                    uy1 = max(pa.bounds[3], pb_pos.bounds[3])
                    ph = uy1 - uy0
                    if ph > max_y_allowed:
                        continue
                    union_ab = unary_union([pa, pb_pos])
                    fill = sp._mbr_fill(union_ab, area_sum)
                    if best_local is None or fill > best_local[0]:
                        pa_n = shp_translate(pa, xoff=-ux0, yoff=-uy0)
                        pb_n = shp_translate(pb_pos, xoff=-ux0, yoff=-uy0)
                        best_local = (
                            fill,
                            rot_a,
                            -ax0 - ux0,
                            -ay0 - uy0,
                            rot_b,
                            -bx0 + dx - ux0,
                            -by0 + dy - uy0,
                            pa_n,
                            pb_n,
                        )
            if best_local is None:
                continue
            fill, rot_a, dax, day, rot_b, dbx, dby, pa_n, pb_n = best_local
            gain_ratio = fill / max(1e-9, base_fill)
            if gain_ratio < float(min_mbr_gain):
                continue
            bridged = sp._bridge_two_polygons(pa_n, pb_n)
            if not bridged:
                continue
            cands.append(
                sp.SuperPieceSpec(
                    super_id=f"slate_{policy.mode}_{pid_a}_{pid_b}",
                    vertices=bridged,
                    members=(
                        sp.SuperMember(pid_a, rot_a, dax, day),
                        sp.SuperMember(pid_b, rot_b, dbx, dby),
                    ),
                    area=area_sum,
                    mbr_fill_ratio=fill,
                    gain_ratio=gain_ratio,
                )
            )

    cands.sort(key=lambda s: (-s.gain_ratio, s.super_id))
    used_ids: set[str] = set()
    picked: list[Any] = []
    for spec in cands:
        m_ids = {spec.members[0].piece_id, spec.members[1].piece_id}
        if m_ids & used_ids:
            continue
        picked.append(spec)
        used_ids.update(m_ids)
        if len(picked) >= int(max_slates):
            break
    return picked


def build_bs_slate_tile(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    counts: dict[str, int],
    slates: list[Any],
    *,
    sets: int,
    seconds: int,
    seed: int,
    workers: int,
    policy: OrientationPolicy,
    validate_fn: Any,
    tag: str = "bs_slate",
) -> tv2.Tile | None:
    """Pack with locked-angle pair slates, dissolve algebraically, then squeeze real pieces."""
    if not slates or seconds < 4:
        return None
    b_sec = max(2, int(round(seconds * 0.72)))
    sq_sec = max(0, int(seconds) - b_sec - 1)
    td = tv2.build_tile_super_piece_spyrrow(
        spyrrow_mod,
        problem,
        pieces,
        counts,
        slates,
        sets=sets,
        seconds=b_sec,
        seed=seed,
        workers=workers,
        policy=policy,
        validate_fn=validate_fn,
        separation=tv2.SEPARATION_BUILD,
        tag=f"{tag}_d",
    )
    if td is None:
        return None
    if sq_sec < 3:
        return td
    tsq = tv2.squeeze_placed_spyrrow(
        spyrrow_mod,
        problem,
        pieces,
        td.placed[0],
        td.extent,
        td.counts,
        sets=sets,
        seconds=sq_sec,
        seed=seed + 101,
        workers=workers,
        policy=policy,
        validate_fn=validate_fn,
        start_relief=td.relief,
        exploration_s=min(2, sq_sec - 1),
        tag=f"{tag}_sq",
    )
    if tsq is not None and tsq.extent < td.extent - 0.02:
        return tsq
    return td


def direct_bs_solve(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    *,
    target_n: int,
    seconds: int,
    seed: int,
    workers: int,
    policy: OrientationPolicy,
    validate_fn: Any,
    bold_squeeze: bool = True,
    tag: str = "bs_direct",
) -> tuple[tv2.Tile | None, dict[str, Any]]:
    """Direct full-n / macro-tile discrete build + squeeze for locked Mode B/S."""
    t0 = time.monotonic()
    if seconds < 6:
        return None, {"ok": False, "reason": "budget_too_small"}
    counts = {pid: int(p.quantity) * int(target_n) for pid, p in pieces.items()}
    disc_s = max(3, int(round(seconds * 0.72)))
    sq_s = max(0, int(seconds) - disc_s - 1)
    td = tv2.build_tile_spyrrow(
        spyrrow_mod,
        problem,
        pieces,
        counts,
        sets=target_n,
        seconds=disc_s,
        seed=seed,
        workers=workers,
        policy=policy,
        validate_fn=validate_fn,
        separation=tv2.SEPARATION_BUILD,
        tag=f"{tag}_d_n{target_n}",
    )
    if td is None:
        return None, {"ok": False, "reason": "disc_failed", "wall_s": round(time.monotonic() - t0, 2)}
    best_t = td
    if sq_s >= 4:
        ov_bold = dict(
            expl_step=0.012,
            cmpr_strikes=3,
            cmpr_iters=18,
            cmpr_step0=0.008,
            cmpr_step1=0.00005,
            cmpr_decay=0.82,
            cmpr_recover=2,
        ) if bold_squeeze else None
        tsq = tv2.squeeze_placed_spyrrow(
            spyrrow_mod,
            problem,
            pieces,
            td.placed[0],
            td.extent,
            td.counts,
            sets=target_n,
            seconds=sq_s,
            seed=seed + 101,
            workers=workers,
            policy=policy,
            validate_fn=validate_fn,
            start_relief=td.relief,
            exploration_s=min(3, sq_s - 1),
            custom_overrides=ov_bold,
            tag=f"{tag}_sq_n{target_n}",
        )
        if tsq is not None and tsq.extent < best_t.extent - 0.02:
            best_t = tsq
    return best_t, {
        "ok": True,
        "disc_len": round(td.extent, 2),
        "final_len": round(best_t.extent, 2),
        "bold_squeeze": bool(bold_squeeze),
        "wall_s": round(time.monotonic() - t0, 2),
    }
