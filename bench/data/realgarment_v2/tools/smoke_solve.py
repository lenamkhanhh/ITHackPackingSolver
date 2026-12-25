#!/usr/bin/env python
"""5-second smoke solver for Gate 4, built only from the team's own solver blocks (no new heuristics).

    python smoke_solve.py <case.json> <out.json> <mode Z|B|S> [budget_s=5] [seed=42]

The BOLT runner (experiments/wallpaper_router/trial_wallpaper.py) keeps 5.5 s of reserve and starts its
first tile only when more than 10 s remain, so a 5 s budget gives it an empty layout. This script runs the
same flat path at 5 s: Sparrow (spyrrow 0.10.0) builds a 1-kit and a 2-kit tile under the case's
OrientationPolicy (experiments/bolt_z300/orientation.py: Z free, B 0/180 deg, S 0 deg), and
tile_v2.ChainEngine.dp_global chains copies of them along the roll (seam 1.010 mm, build separation
1.014 mm). The result is written in contest format; scoring is done by the caller with checker/checker.py
and solver/safety.margin_audit. Needs spyrrow on PYTHONPATH.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EXP = ROOT / "experiments"
FROZEN = EXP / "hybrid_v1" / "frozen"
for _p in (EXP / "wallpaper_router", EXP / "bigjump_v3", EXP / "periodic_x", EXP / "bolt_z300",
           FROZEN / "checker", FROZEN / "solver", FROZEN / "vinh"):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import tile_v2 as tv2  # noqa: E402
from orientation import OrientationPolicy  # noqa: E402
from validate_layout import read_problem, validate_layout  # noqa: E402


def smoke_solve(problem: dict, mode: str, budget_s: float = 5.0, seed: int = 42) -> tuple[dict, dict]:
    t0 = time.monotonic()
    length, width, pieces = read_problem(problem)
    set_area = sum(p.area * p.quantity for p in pieces.values())
    ub = math.floor(length * width / set_area + tv2.EPSILON)
    spyrrow_mod, _ = tv2.init_spyrrow()
    policy = OrientationPolicy(mode=mode, tilt_deg=0.0)
    chain = tv2.ChainEngine(seam=tv2.SEAM)
    lib = tv2.TileLibrary(chain, set_area, width, max_per_sets=4)
    info = {"ub": ub, "tiles": []}
    secs = max(1, int(budget_s * 0.4))       # 2 s + 2 s of Sparrow time for a 5 s budget
    for k in (1, 2):
        if k > ub or time.monotonic() - t0 + secs > budget_s:
            break
        tile = tv2.build_tile_spyrrow(
            spyrrow_mod, problem, pieces, {pid: int(p.quantity) * k for pid, p in pieces.items()},
            sets=k, seconds=secs, seed=seed + k, workers=2, policy=policy, validate_fn=validate_layout,
            separation=tv2.SEPARATION_BUILD, tag=f"smoke{k}")
        if tile is not None:
            lib.add(tile)
            info["tiles"].append({"sets": k, "extent_mm": round(tile.extent, 2)})
    best = {"placements": []}
    dp = chain.dp_global(lib.active_pool(max_total=8), ub)
    for m in sorted(dp, reverse=True):
        used, seq_t, seq_o, seq_v = dp[m]
        if used <= length - tv2.EPSILON:
            best = tv2.combine_chain_to_contest(seq_t, seq_o, seq_v, pieces)
            info.update(n_chain=m, used_mm=round(used, 2))
            break
    info["solve_s"] = round(time.monotonic() - t0, 3)
    return best, info


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    case = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    budget = float(sys.argv[4]) if len(sys.argv) > 4 else 5.0
    seed = int(sys.argv[5]) if len(sys.argv) > 5 else 42
    sol, info = smoke_solve(case, sys.argv[3], budget, seed)
    Path(sys.argv[2]).write_text(json.dumps(sol), encoding="utf-8")
    print(json.dumps(info))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
