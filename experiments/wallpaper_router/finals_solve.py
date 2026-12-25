"""Unified Finals entrypoint for ITHackPackingSolver.

Routes every contest problem to the proven champion variant for its orientation mode,
optional grainline tilt tolerance, and direct-piece upper bound:
  - Mode Z (`360°` free):     `wp22_final_z`
  - Mode B (`0° / 180°`):     `wp26_bs_direct` (exact lock, `ub*per_set <= 320`) |
                              `wp22_final_z` (exact lock, `ub*per_set > 320`) |
                              `wp22_flat_tilt1` / `wp22_flat_tilt2` (when `--tilt 1|2`)
  - Mode S (`0°` one-way):    `wp26_bs_direct` (exact lock, `ub*per_set <= 320`) |
                              `wp21_flat_only` (exact lock, `ub*per_set > 320`) |
                              `wp22_flat_tilt1` / `wp22_flat_tilt2` (when `--tilt 1|2`)

Grades the produced output with the unchanged official `checker/checker.py` and
`solver/safety.py` (`margin_audit >= 1.0001 mm`).

Usage:
    python experiments/wallpaper_router/finals_solve.py input.json output.json \
        --budget 300 --seed 42 --mode auto --tilt 0
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import sys
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
FROZEN_DIR = SCRIPT_DIR / "frozen"
if not FROZEN_DIR.is_dir():
    FROZEN_DIR = REPO_ROOT / "experiments" / "hybrid_v1" / "frozen"
for _p in (SCRIPT_DIR, FROZEN_DIR / "checker", FROZEN_DIR / "solver", FROZEN_DIR / "vinh"):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

CHECKER_SHA256 = "532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b"
BS_DIRECT_MAX_PIECES_UB = 320


def compute_max_pieces_ub(inp_data: dict[str, Any]) -> int | None:
    """Return `floor(L*W / set_area) * pieces_per_kit`, or None if dimensions/areas are invalid."""
    try:
        length = float(inp_data["L"])
        width = float(inp_data["W"])
    except (KeyError, TypeError, ValueError):
        return None
    if length <= 0.0 or width <= 0.0 or not math.isfinite(length) or not math.isfinite(width):
        return None
    set_area = 0.0
    per_set = 0
    for p in inp_data.get("pieces", []):
        qty = int(p.get("quantity", 1))
        if qty <= 0:
            continue
        if p.get("radius"):
            r = float(p["radius"])
            area = math.pi * r * r
        else:
            verts = p.get("vertices") or []
            if len(verts) < 3:
                return None
            acc = 0.0
            n = len(verts)
            for i in range(n):
                x0, y0 = float(verts[i][0]), float(verts[i][1])
                x1, y1 = float(verts[(i + 1) % n][0]), float(verts[(i + 1) % n][1])
                acc += x0 * y1 - x1 * y0
            area = 0.5 * abs(acc)
        if area <= 0.0 or not math.isfinite(area):
            return None
        set_area += area * qty
        per_set += qty
    if set_area <= 0.0 or per_set <= 0:
        return None
    ub = math.floor((length * width) / set_area + 1e-6)
    return int(ub * per_set)


def select_finals_variant(
    mode: str, tilt_deg: float = 0.0, *, max_pieces_ub: int | None = None
) -> str:
    """Select the proven finals variant for `(mode, tilt_deg, max_pieces_ub)`."""
    m = str(mode).upper()
    if m not in ("Z", "B", "S"):
        raise ValueError(f"Unsupported mode {mode!r}; expected Z, B, or S")
    tilt = float(tilt_deg)
    if not math.isfinite(tilt) or tilt < 0.0:
        raise ValueError(f"Invalid tilt_deg {tilt_deg!r}; must be finite and >= 0")
    if m == "Z":
        return "wp22_final_z"
    if tilt >= 2.0:
        return "wp22_flat_tilt2"
    if tilt >= 1.0:
        return "wp22_flat_tilt1"
    if max_pieces_ub is not None and int(max_pieces_ub) <= BS_DIRECT_MAX_PIECES_UB:
        return "wp26_bs_direct"
    return "wp22_final_z" if m == "B" else "wp21_flat_only"


def resolve_mode(inp_data: dict[str, Any], cli_mode: str = "auto") -> str:
    """Resolve orientation mode: explicit CLI > input JSON `rotation` > env `BOLT_ORIENTATION_MODE` > `Z`."""
    cm = str(cli_mode).strip()
    if cm.upper() in ("Z", "B", "S"):
        return cm.upper()
    if cm.lower() != "auto":
        raise ValueError(f"Unsupported --mode {cli_mode!r}; expected auto, Z, B, or S")
    raw_rot = inp_data.get("rotation")
    if isinstance(raw_rot, str) and raw_rot.strip().upper() in ("Z", "B", "S"):
        return raw_rot.strip().upper()
    env_m = os.environ.get("BOLT_ORIENTATION_MODE", "Z").strip().upper()
    if env_m in ("Z", "B", "S"):
        return env_m
    raise ValueError(f"Invalid BOLT_ORIENTATION_MODE={env_m!r}; expected Z, B, or S")


def main() -> int:
    ap = argparse.ArgumentParser(description="Unified Finals solver entrypoint")
    ap.add_argument("input", type=Path, help="Input BTC-format JSON file")
    ap.add_argument("output", type=Path, help="Output solution JSON path")
    ap.add_argument("--budget", type=float, default=300.0, help="Wall-clock budget in seconds (default: 300)")
    ap.add_argument("--seed", type=int, default=42, help="Random seed (default: 42)")
    ap.add_argument("--mode", default="auto", choices=["auto", "Z", "B", "S"], help="Orientation mode (default: auto)")
    ap.add_argument("--tilt", type=float, default=0.0, help="Allowed grainline tilt in degrees for B/S (0, 1, or 2)")
    ap.add_argument("--events", type=Path, default=None, help="Optional JSONL events log path")
    args = ap.parse_args()

    from checker import check as checker_check, load_json_text  # noqa: E402
    import safety  # noqa: E402
    import trial_wallpaper as tw  # noqa: E402

    inp_data = load_json_text(args.input.resolve().read_text(encoding="utf-8-sig"))
    mode = resolve_mode(inp_data, args.mode)
    max_pieces_ub = compute_max_pieces_ub(inp_data)
    variant = select_finals_variant(mode, args.tilt, max_pieces_ub=max_pieces_ub)
    events_path = args.events.resolve() if args.events else args.output.resolve().with_suffix(".events.jsonl")
    logger = tw.EventLogger(events_path)

    tw.solve_wallpaper_router(
        inp_data,
        args.output.resolve(),
        logger,
        budget_s=float(args.budget),
        seed=int(args.seed),
        mode=mode,
        variant=variant,
    )

    doc = json.loads(args.output.resolve().read_text(encoding="utf-8-sig"))
    verdict = checker_check(inp_data, doc)
    audit = safety.margin_audit(inp_data, doc, required=1.0001)
    summary = {
        "input": str(args.input),
        "output": str(args.output),
        "mode": mode,
        "tilt_deg": float(args.tilt),
        "max_pieces_ub": max_pieces_ub,
        "variant": variant,
        "budget_s": float(args.budget),
        "seed": int(args.seed),
        "valid": bool(verdict.get("valid")),
        "margin_ok": bool(audit.get("margin_ok")),
        "n": int(verdict.get("n", 0)),
        "utilization": round(float(verdict.get("utilization", 0.0)), 6),
        "min_gap_lb_mm": audit.get("minimum_gap_lower_bound_mm"),
        "checker_sha256": CHECKER_SHA256,
    }
    print(json.dumps(summary), flush=True)
    return 0 if (summary["valid"] and summary["margin_ok"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
