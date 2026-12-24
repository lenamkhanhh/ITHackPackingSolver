"""wp23 Round 3 helpers: call the Rust warm-start compactor (`cc_mode`) through the patched spyrrow.

The compactor is reached through the SAME squeeze wrapper the pipeline already uses for whole-strip
squeezes (`wallpaper_lib.squeeze_placed_spyrrow_tight_y`): same instance, same separation / relief ladder,
same export and `validate_layout` check. Only the `overrides` dict differs: `cc_mode > 0` makes the patched
`solve()` run `sparrow::optimizer::continuous_compact` instead of sparrow's explore + compress.
"""
from __future__ import annotations

import math
from pathlib import Path
import sys
from typing import Any

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
for _sub in ("wallpaper_router", "bigjump_v3", "periodic_x", "bolt_z300"):
    _p = EXP / _sub
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import tile_v2 as tv2  # noqa: E402
import wallpaper_lib as wl  # noqa: E402

# Separator settings shared by every compactor arm: the razor strike/iteration limits of Phase 3.3.
CC_SEPARATOR = dict(cmpr_strikes=2, cmpr_iters=16)

# Arms of the local Go/No-Go probe (cc_mode: 1 smart cut + sparrow sampler, 2 smart cut + local sampler,
# 3 random cut + local sampler, 4 random cut + sparrow sampler).
CC_ARMS: dict[str, dict[str, float]] = {
    "cc1_smart_sparrow": {"cc_mode": 1.0},
    "cc2_smart_local": {"cc_mode": 2.0},
    "cc3_random_local": {"cc_mode": 3.0},
    "cc4_random_sparrow": {"cc_mode": 4.0},
}


def cc_overrides(arm: str, extra: dict[str, float] | None = None) -> dict[str, float]:
    ov: dict[str, float] = dict(CC_SEPARATOR)
    ov.update(CC_ARMS[arm])
    if extra:
        ov.update(extra)
    return ov


def whole_kit_counts(pieces: dict[str, Any], n: int) -> dict[str, int]:
    return {pid: int(p.quantity) * int(n) for pid, p in pieces.items()}


def tuples_extent(placed: list[tuple[str, float, float, float]], pieces: dict[str, Any]) -> float:
    layout, _, ext, _ = tv2._layout_from_placed_tuples(placed, pieces)
    return float(ext)


def tile_from_tuples(
    placed: list[tuple[str, float, float, float]],
    pieces: dict[str, Any],
    *,
    sets: int,
    width: float,
    allow_180_flip: bool,
    relief: float,
    tag: str,
) -> tv2.Tile:
    layout, norm, ext, _ = tv2._layout_from_placed_tuples(placed, pieces)
    return tv2.Tile(
        sets=sets, extent=ext, layout=layout, pieces=pieces, width=width, placed_tuples=norm,
        allow_180_flip=allow_180_flip, counts=whole_kit_counts(pieces, sets), tag=tag, relief=relief,
    )


def cc_compact(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    placed: list[tuple[str, float, float, float]],
    *,
    target_n: int,
    seconds: int,
    seed: int,
    workers: int,
    policy: Any,
    validate_fn: Any,
    start_relief: float,
    overrides: dict[str, float],
    tag: str = "wp23_cc",
) -> tv2.Tile | None:
    """Run the Rust compactor on a feasible strip given as placed tuples. Returns a validated Tile or None."""
    if seconds < 2 or not placed:
        return None
    ext = tuples_extent(placed, pieces)
    _, norm, _, _ = tv2._layout_from_placed_tuples(placed, pieces)
    return wl.squeeze_placed_spyrrow_tight_y(
        spyrrow_mod,
        problem,
        pieces,
        norm,
        ext,
        whole_kit_counts(pieces, target_n),
        sets=target_n,
        seconds=int(seconds),
        seed=int(seed),
        workers=int(workers),
        policy=policy,
        validate_fn=validate_fn,
        start_relief=min(float(start_relief), tv2.SQUEEZE_RELIEF_MAX),
        exploration_s=1,
        custom_overrides=dict(overrides),
        tag=tag,
    )


def razor_squeeze(
    spyrrow_mod: Any,
    problem: dict[str, Any],
    pieces: dict[str, Any],
    placed: list[tuple[str, float, float, float]],
    *,
    target_n: int,
    seconds: int,
    seed: int,
    workers: int,
    policy: Any,
    validate_fn: Any,
    start_relief: float,
    length: float,
    force_razor: bool = False,
) -> tv2.Tile | None:
    """Control arm: the Phase 3.3 deep rescue call of `trial_wallpaper` (forward, tight-Y).

    Same rule as the pipeline (razor overrides within L + 18 mm, explore overrides beyond) unless
    `force_razor`, which always uses the razor overrides.
    """
    import trial_wallpaper as tw  # local import: heavy module

    tile = tile_from_tuples(
        placed, pieces, sets=target_n, width=float(problem["W"]), allow_180_flip=policy.allow_180_flip,
        relief=start_relief, tag="probe_in",
    )
    near = tile.extent <= length + 18.0
    ov = tw.SQUEEZE_OVERRIDES_RAZOR if (near or force_razor) else tv2.SQUEEZE_OVERRIDES_EXPLORE
    sq, _ = wl.whole_strip_spyrrow_squeeze_tight_y(
        spyrrow_mod, problem, pieces, [tile], [0.0], [0], target_n=target_n, workers=workers,
        seconds=int(seconds), seed=int(seed), policy=policy, validate_fn=validate_fn, exploration_s=3,
        custom_overrides=ov, reverse_strip=False,
    )
    return sq


def finite_or_none(x: float | None, nd: int = 3) -> float | None:
    if x is None or not math.isfinite(float(x)):
        return None
    return round(float(x), nd)
