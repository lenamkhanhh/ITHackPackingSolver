"""Helper cho probe P1 (khong phai variant): ban sao `tile_v2.squeeze_placed_spyrrow` voi hop chua cao
`max(W - HEIGHT_TRIM, dinh that cua dau vao)` thay vi `W - HEIGHT_TRIM` (tile_v2.py:875).

Dung de do doc lap loi `after: null` cua Track B / Deep-Rescue sau Track W p2: dai p2 (lat quanh y = W) va nap ExplPin
(hop `max(W - HEIGHT_TRIM, top_y)`, wallpaper_lib.py:248, :327) cham toi y = 1499.99 > 1499.98. sparrow doi khe >= sep
toi bien hop nen dinh vuot qua `SQUEEZE_RELIEF + relief` thi loi giai ban dau bi tu choi o moi muc relief.
Doi GHA da va cung loi nay (`tight_y` cho p2); ban nay chi giu lam bang chung P1, khong dang ky variant.
"""
from __future__ import annotations

import math
from typing import Any

import tile_v2 as tv2
import unroll_periodic as up


def placed_top(placed_tuples: list[tuple[str, float, float, float]], pieces: dict[str, Any]) -> float:
    """Dinh y that (bbox) cua mot tap PlacedItem tuples."""
    return max(up._piece_geom(pid, ang, x, y, pieces)[2][3] for pid, ang, x, y in placed_tuples)


def container_height(width: float, placed_tuples: list[tuple[str, float, float, float]], pieces: dict[str, Any]) -> float:
    """Chieu cao hop chua cho squeeze: `max(W - HEIGHT_TRIM, dinh that)`; khong bao gio vuot W."""
    base = float(width) - tv2.HEIGHT_TRIM
    if not placed_tuples:
        return base
    top = placed_top(placed_tuples, pieces)
    return min(float(width), max(base, top))


def squeeze_placed_headroom(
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
    policy: Any,
    validate_fn: Any,
    start_relief: float = 0.0,
    exploration_s: int = 2,
    fine_overrides: bool = False,
    custom_overrides: dict[str, Any] | None = None,
    tag: str = "squeeze",
) -> Any:
    """Ban sao cua `tile_v2.squeeze_placed_spyrrow`, chi khac chieu cao hop (`container_height`)."""
    if seconds < 2 or not placed_tuples:
        return None
    width = float(problem["W"])
    height = container_height(width, placed_tuples, pieces)
    options = {k: v for k, v in tv2.SPARROW_OPTIONS.items() if k != "narrow_concavity_cutoff"}
    orientations = policy.spyrrow_squeeze_orientations(pieces)
    expl = max(1, min(int(exploration_s), int(seconds) - 1))
    cmpr = max(1, int(seconds) - expl)
    relief = float(start_relief)
    ov = custom_overrides if custom_overrides is not None else (
        tv2.SQUEEZE_OVERRIDES_FINE if fine_overrides else tv2.SQUEEZE_OVERRIDES
    )

    result = None
    while relief <= tv2.SQUEEZE_RELIEF_MAX + 1e-9:
        sep = tv2.SQUEEZE_SEPARATION - relief
        margin = sep + tv2.SQUEEZE_RELIEF + relief
        state = spyrrow_mod.StripPackingSolution(
            extent + 2.0 * margin + 0.02,
            [spyrrow_mod.PlacedItem(pid, (x + margin, y + margin), angle) for pid, angle, x, y in placed_tuples],
        )
        instance = tv2._strip_instance_counts(spyrrow_mod, pieces, counts, height + 2.0 * margin, orientations)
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
    tops = [y for pl in layout["placements"] for y in tv2._ys(pl, pieces)]
    if min(tops) < -tv2.EPSILON or max(tops) > width + tv2.EPSILON:
        return None
    if sets > 0 and not validate_fn({**problem, "L": math.ceil(new_ext) + 2}, layout)["valid"]:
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
