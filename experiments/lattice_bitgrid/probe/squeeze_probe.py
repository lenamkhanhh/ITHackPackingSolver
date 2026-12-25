#!/usr/bin/env python
"""Probe: squeeze a v3 solution with patched spyrrow (sparrow) from a warm start and report the new length.

    python experiments/lattice_bitgrid/probe/squeeze_probe.py INPUT.json SOLUTION.json --seconds 25 [--patched DIR]

Read-only on inputs. Converts every placement to a spyrrow (piece_id, angle, tx, ty) tuple (the rotation is
recovered from the world vertices and checked on every vertex), calls the frozen
`tile_v2.squeeze_placed_spyrrow` (exploration + compression, validated by `validate_layout`), and prints the old
and new used length. With --out, writes the squeezed layout (normalized to x = 0) as a solution file.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
LB = HERE.parent
EXP = LB.parent
DEFAULT_PATCHED = Path(r"D:\.Code\ITHackPackingSolver\bench\work\runtime\patched")


def setup_paths(patched: Path) -> None:
    frozen = EXP / "hybrid_v1" / "frozen"
    for p in (EXP / "wallpaper_router", EXP / "bigjump_v3", EXP / "periodic_x", EXP / "bolt_z300",
              frozen / "checker", frozen / "solver", frozen / "vinh", patched):
        if p.is_dir() and str(p) not in sys.path:
            sys.path.insert(0, str(p))


def placement_tuple(pl: dict, piece) -> tuple[str, float, float, float]:
    """(piece_id, angle_deg, tx, ty) with world = R(angle) * local + t (spyrrow / tile_v2 convention)."""
    pid = pl["piece_id"]
    if "center" in pl:
        return pid, 0.0, float(pl["center"][0]), float(pl["center"][1])
    w = [(float(x), float(y)) for x, y in pl["vertices"]]
    v = [(float(x), float(y)) for x, y in piece.vertices]
    if len(w) != len(v):
        raise ValueError(f"{pid}: {len(w)} world vs {len(v)} local vertices")
    for order in (v, v[::-1]):
        th = math.atan2(w[1][1] - w[0][1], w[1][0] - w[0][0]) - math.atan2(order[1][1] - order[0][1],
                                                                            order[1][0] - order[0][0])
        c, s = math.cos(th), math.sin(th)
        tx = w[0][0] - (order[0][0] * c - order[0][1] * s)
        ty = w[0][1] - (order[0][0] * s + order[0][1] * c)
        err = max(math.hypot(px * c - py * s + tx - qx, px * s + py * c + ty - qy)
                  for (px, py), (qx, qy) in zip(order, w))
        if err < 1e-5:
            if order is not v:
                raise ValueError(f"{pid}: vertex order reversed (reflection?)")
            return pid, math.degrees(th) % 360.0, tx, ty
    raise ValueError(f"{pid}: no rigid motion maps local to world vertices")


def used_length(sol: dict, pieces: dict) -> float:
    m = 0.0
    for pl in sol["placements"]:
        if "center" in pl:
            m = max(m, float(pl["center"][0]) + float(pieces[pl["piece_id"]].radius))
        else:
            m = max(m, max(float(x) for x, _ in pl["vertices"]))
    return m


def complete_sets(sol: dict, pieces: dict) -> int:
    per: dict[int, Counter] = {}
    for pl in sol["placements"]:
        per.setdefault(int(pl["set_id"]), Counter())[pl["piece_id"]] += 1
    need = {k: int(p.quantity) for k, p in pieces.items()}
    return sum(1 for c in per.values() if all(c.get(k, 0) >= q for k, q in need.items()))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", type=Path)
    ap.add_argument("solution", type=Path)
    ap.add_argument("--seconds", type=int, default=25)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--mode", default="Z")
    ap.add_argument("--expl", type=int, default=2, help="exploration seconds inside the squeeze")
    ap.add_argument("--patched", type=Path, default=DEFAULT_PATCHED)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--pin-top", type=int, default=0,
                    help="pin every copy of the K largest piece types (lattice blocks stay fixed; sparrow moves the rest)")
    a = ap.parse_args()
    if a.seconds > 30:
        ap.error("local runs are capped at 30 s")
    setup_paths(a.patched)
    from orientation import OrientationPolicy  # noqa: E402
    import tile_v2 as tv2  # noqa: E402
    from validate_layout import read_problem, validate_layout  # noqa: E402
    import wallpaper_lib as wl  # noqa: E402

    data = json.loads(a.input.read_text(encoding="utf-8"))
    sol = json.loads(a.solution.read_text(encoding="utf-8"))
    _length, _width, pieces = read_problem(data)
    tuples = [placement_tuple(pl, pieces[pl["piece_id"]]) for pl in sol["placements"]]
    overrides = None
    if a.pin_top > 0:
        big = sorted(pieces, key=lambda k: -float(pieces[k].area))[: a.pin_top]
        pinned = [t for t in tuples if t[0] in big]
        tuples = pinned + [t for t in tuples if t[0] not in big]
        overrides = dict(tv2.SQUEEZE_OVERRIDES, pin_first_n=float(len(pinned)))
        print(f"pinning {len(pinned)} copies of {big}")
    ext = used_length(sol, pieces)
    n = complete_sets(sol, pieces)
    counts = Counter(t[0] for t in tuples)
    spy, can = tv2.init_spyrrow()
    t0 = time.time()
    def validate_verbose(prob, layout):
        r = validate_layout(prob, layout)
        if not r.get("valid"):
            brief = {k: v for k, v in r.items() if k not in ("placements",)}
            print("debug: squeeze result rejected by validate_layout:", json.dumps(brief, default=str)[:600])
        return r

    # tight-y variant: v3 layouts may span the full width (y up to W), above tile_v2's W - HEIGHT_TRIM
    tile = wl.squeeze_placed_spyrrow_tight_y(spy, data, pieces, tuples, ext, dict(counts), sets=n, seconds=a.seconds,
                                      seed=a.seed, workers=a.workers,
                                      policy=OrientationPolicy(mode=a.mode, tilt_deg=0.0),
                                      validate_fn=validate_verbose, exploration_s=a.expl,
                                      custom_overrides=overrides)
    wall = time.time() - t0
    if tile is None and wall < 2.0:
        # replicate the first relief step of tile_v2.squeeze_placed_spyrrow to show why spyrrow refused the start
        sep = tv2.SQUEEZE_SEPARATION
        margin = sep + tv2.SQUEEZE_RELIEF
        state = spy.StripPackingSolution(ext + 2.0 * margin + 0.02,
                                         [spy.PlacedItem(pid, (x + margin, y + margin), ang) for pid, ang, x, y in tuples])
        pol = OrientationPolicy(mode=a.mode, tilt_deg=0.0)
        inst = tv2._strip_instance_counts(spy, pieces, dict(counts), float(data["W"]) - tv2.HEIGHT_TRIM + 2.0 * margin,
                                          pol.spyrrow_squeeze_orientations(pieces))
        opts = {k: v for k, v in tv2.SPARROW_OPTIONS.items() if k != "narrow_concavity_cutoff"}
        cfg = spy.StripPackingConfig(total_computation_time=None, exploration_time=1, compression_time=1,
                                     min_items_separation=sep, num_workers=1, seed=1, early_termination=False,
                                     poly_simpl_tolerance=None, **opts)
        try:
            inst.solve(cfg, initial_solution=state, overrides=tv2.SQUEEZE_OVERRIDES)
            print("debug: direct solve succeeded")
        except Exception as e:  # noqa: BLE001
            print(f"debug: spyrrow refused the start: {type(e).__name__}: {str(e)[:400]}")
    res = {"case": a.input.stem, "n": n, "pieces": len(tuples), "old_len": round(ext, 2), "can_squeeze": can,
           "seconds": a.seconds, "wall": round(wall, 1), "new_len": None, "gain_mm": None, "fits_L": None}
    if tile is not None:
        res["new_len"] = round(tile.extent, 2)
        res["gain_mm"] = round(ext - tile.extent, 2)
        res["fits_L"] = bool(tile.extent <= float(data["L"]) - 0.01)
        if a.out:
            a.out.write_text(json.dumps(tile.variants[0]), encoding="utf-8")
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
