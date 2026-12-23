"""Local mini-smoke runner (Windows or Linux) for short paired checks, NOT a benchmark.

Runs `experiments/wallpaper_router/trial_wallpaper.py` for each (case, mode, variant) with a short
budget, then grades every output with the unchanged `checker/checker.py` (SHA-256 checked),
`solver/safety.py::margin_audit(required=1.0001)` and the independent orientation-lock check of
`bs_pair_runner.check_orientation_compliance`. Also reports mechanism markers found in the event log.

Usage (from the repo root):
    python experiments/wp22_opus/mini_smoke.py --spyrrow <patched_spyrrow_dir> --budget 60 --seed 42 \
        --case bench/data/dev/set_000153.json --modes Z --variants wp21_cleanfix wp22_yield \
        --out experiments/wp22_opus/smoke/run1

Red Rule 4: keep budgets at 15-60 s and 3-5 cases. Runs are sequential (one solver at a time).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CHECKER_SHA256 = "532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b"
TRIAL = ROOT / "experiments" / "wallpaper_router" / "trial_wallpaper.py"
MARKERS = ("wp22_", "yield", "phase1a_done", "phase2_done", "phase3_track_wall")

sys.path.insert(0, str(ROOT / "checker"))
sys.path.insert(0, str(ROOT / "solver"))
sys.path.insert(0, str(ROOT / "experiments" / "wallpaper_router"))
import checker as checker_mod  # noqa: E402
import safety  # noqa: E402
from bs_pair_runner import check_orientation_compliance  # noqa: E402
from trial_wallpaper import VARIANT_PROFILES, variant_tilt_deg  # noqa: E402


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_one(case: Path, mode: str, variant: str, budget: int, seed: int, spyrrow: str, out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    sol = out_dir / "solution.json"
    ev = out_dir / "events.jsonl"
    for p in (sol, ev):
        if p.exists():
            p.unlink()
    env = dict(os.environ)
    env["PYTHONPATH"] = spyrrow + os.pathsep + env.get("PYTHONPATH", "")
    env["BOLT_PER_VARIANT"] = variant
    env["BOLT_ORIENTATION_MODE"] = mode
    cmd = [sys.executable, "-B", str(TRIAL), str(case), str(sol), str(ev), str(budget), str(seed)]
    t0 = time.monotonic()
    proc = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, timeout=budget + 30)
    wall = time.monotonic() - t0
    (out_dir / "stdout.log").write_bytes(proc.stdout + b"\n" + proc.stderr)
    problem = json.loads(case.read_text(encoding="utf-8-sig"))
    row: dict[str, Any] = {
        "case": case.stem, "mode": mode, "variant": variant, "budget": budget, "seed": seed,
        "rc": proc.returncode, "wall_s": round(wall, 2), "timeout": wall > budget,
    }
    events = []
    if ev.is_file():
        for line in ev.read_text(encoding="utf-8").splitlines():
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    done = next((e for e in reversed(events) if e.get("event") == "done"), {})
    row["best_n_logged"] = done.get("best_n")
    row["best_source"] = done.get("best_source")
    row["best_next_len"] = done.get("best_next_len")
    row["markers"] = sorted({e.get("event") for e in events if any(m in str(e.get("event")) for m in MARKERS)})
    row["wp22_events"] = [e for e in events if str(e.get("event", "")).startswith("wp22_")][:6]
    if sol.is_file():
        output = json.loads(sol.read_text(encoding="utf-8-sig"))
        verdict = checker_mod.check(problem, output)
        audit = safety.margin_audit(problem, output, required=1.0001)
        tilt = variant_tilt_deg(variant, mode)
        ori = check_orientation_compliance(problem, output, mode, tilt_deg=tilt)
        # Exact-lock audit too, to show how many placements actually use the tolerance band.
        ori_exact = check_orientation_compliance(problem, output, mode, tilt_deg=0.0)
        row["tilt_deg"] = tilt
        row["exact_lock_ok"] = bool(ori_exact.get("ok"))
        row.update(
            valid=bool(verdict.get("valid")),
            n=int(verdict.get("n", 0)),
            cov=round(100.0 * float(verdict.get("utilization", 0.0)), 4),
            margin_ok=bool(audit.get("margin_ok")),
            gap_lb=audit.get("minimum_gap_lower_bound_mm"),
            ori_ok=bool(ori.get("ok")),
        )
    else:
        row.update(valid=False, n=0, cov=0.0, margin_ok=False, gap_lb=None, ori_ok=False)
    row["ok"] = bool(row["rc"] == 0 and row["valid"] and row["margin_ok"] and row["ori_ok"] and not row["timeout"])
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spyrrow", required=True, help="dir with the patched spyrrow (p1/p2/pinned_cap build)")
    ap.add_argument("--case", action="append", required=True)
    ap.add_argument("--modes", nargs="+", default=["Z"])
    ap.add_argument("--variants", nargs="+", default=["wp21_cleanfix"])
    ap.add_argument("--budget", type=int, default=60)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    for v in args.variants:
        if v not in VARIANT_PROFILES:
            raise SystemExit(f"Unknown variant {v!r}")
    if not 15 <= args.budget <= 60:
        raise SystemExit("Red Rule 4: mini-smoke budget must be 15-60 s")
    if len(args.case) > 6:
        raise SystemExit("Red Rule 4: at most 5-6 cases per mini-smoke")
    for c in args.case:
        parts = Path(c).resolve().parts
        if any(p in ("test_locked", "locked", "val") for p in parts) or Path(c).name.startswith("lt_"):
            raise SystemExit(f"Forbidden input for local runs: {c}")
    if sha256_file(ROOT / "checker" / "checker.py") != CHECKER_SHA256:
        raise SystemExit("checker/checker.py SHA-256 mismatch")
    out_root = Path(args.out)
    rows = []
    for c in args.case:
        case = Path(c).resolve()
        for mode in args.modes:
            for variant in args.variants:
                d = out_root / f"{case.stem}_{mode}_{variant}"
                r = run_one(case, mode, variant, args.budget, args.seed, args.spyrrow, d)
                rows.append(r)
                print(json.dumps({k: r[k] for k in ("case", "mode", "variant", "ok", "n", "cov", "gap_lb", "best_next_len", "wall_s", "markers")}), flush=True)
                (out_root / "rows.json").write_text(json.dumps(rows, indent=1, default=str), encoding="utf-8")
    if sha256_file(ROOT / "checker" / "checker.py") != CHECKER_SHA256:
        raise SystemExit("checker drift after runs")
    return 0 if all(r["ok"] for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
