"""Make the probe inputs: run the unchanged `wp22_final_z` pipeline as a 60 s smoke (Mode Z) on a few DEV30
cases and save its best N+1 strip (`WP23_DUMP_NEXT`, read-only hook) as JSON. NOT a benchmark.

    python experiments/wp23_opus_rust/probes/gen_strips.py --spyrrow <dir> --seed 20261224 \
        --out experiments/wp23_opus_rust/probes/strips set_000384 set_000650 ...

Red Rules: budget 15-60 s, at most 8 cases, DEV30 (`bench/data/dev/set_*`) or Mini Garment v2 only,
checker/checker.py SHA-256 checked before and after.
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

ROOT = Path(__file__).resolve().parents[3]
TRIAL = ROOT / "experiments" / "wallpaper_router" / "trial_wallpaper.py"
CHECKER_SHA256 = "532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def case_path(name: str) -> Path:
    if name.startswith("mg_"):
        p = ROOT / "bench" / "data" / "mini_garment" / f"{name}.json"
    else:
        p = ROOT / "bench" / "data" / "dev" / f"{name}.json"
    parts = p.resolve().parts
    if any(x in ("test_locked", "locked", "val") for x in parts) or p.name.startswith("lt_") or not p.is_file():
        raise SystemExit(f"Forbidden or missing input: {p}")
    return p


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spyrrow", required=True)
    ap.add_argument("--seed", type=int, default=20261224)
    ap.add_argument("--budget", type=int, default=60)
    ap.add_argument("--variant", default="wp22_final_z")
    ap.add_argument("--out", required=True)
    ap.add_argument("cases", nargs="+")
    args = ap.parse_args()
    if not 15 <= args.budget <= 60:
        raise SystemExit("Red Rule 4: smoke budget must be 15-60 s")
    if len(args.cases) > 8:
        raise SystemExit("Red Rule 4: at most 8 cases")
    if sha(ROOT / "checker" / "checker.py") != CHECKER_SHA256:
        raise SystemExit("checker/checker.py SHA-256 mismatch")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    work = ROOT / "bench" / "work" / "wp23_gen"
    work.mkdir(parents=True, exist_ok=True)
    summary = out / "gen_strips.jsonl"
    for name in args.cases:
        case = case_path(name)
        strip = out / f"{case.stem}_s{args.seed}.json"
        sol = work / f"{case.stem}_s{args.seed}_solution.json"
        ev = work / f"{case.stem}_s{args.seed}_events.jsonl"
        for p in (strip, sol, ev):
            if p.exists():
                p.unlink()
        env = dict(os.environ)
        env["PYTHONPATH"] = args.spyrrow + os.pathsep + env.get("PYTHONPATH", "")
        env["BOLT_PER_VARIANT"] = args.variant
        env["BOLT_ORIENTATION_MODE"] = "Z"
        env["WP23_DUMP_NEXT"] = str(strip)
        t0 = time.monotonic()
        proc = subprocess.run(
            [sys.executable, "-B", str(TRIAL), str(case), str(sol), str(ev), str(args.budget), str(args.seed)],
            cwd=str(ROOT), env=env, capture_output=True, timeout=args.budget + 60,
        )
        wall = time.monotonic() - t0
        done = {}
        if ev.is_file():
            for line in ev.read_text(encoding="utf-8").splitlines():
                try:
                    e = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if e.get("event") == "done":
                    done = e
        row = {
            "case": case.stem, "seed": args.seed, "budget": args.budget, "variant": args.variant, "rc": proc.returncode,
            "wall_s": round(wall, 2), "best_n": done.get("best_n"), "best_source": done.get("best_source"),
            "best_next_len": done.get("best_next_len"), "strip": strip.name if strip.is_file() else None,
        }
        if proc.returncode != 0:
            row["stderr_tail"] = proc.stderr.decode("utf-8", "replace")[-400:]
        if strip.is_file():
            d = json.loads(strip.read_text(encoding="utf-8"))
            row.update(target_n=d["target_n"], extent=round(d["extent"], 3), src=d["src"], n_placed=len(d["placed"]))
        with summary.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        print(json.dumps(row), flush=True)
    if sha(ROOT / "checker" / "checker.py") != CHECKER_SHA256:
        raise SystemExit("checker drift after runs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
