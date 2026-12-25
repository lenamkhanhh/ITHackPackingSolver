#!/usr/bin/env python
"""Quick local ablation bench for BOLT v3 (<= 30 s per case, about 2 minutes in total).

    python experiments/lattice_bitgrid/quick_bench.py                       # default portfolio
    python experiments/lattice_bitgrid/quick_bench.py --strategies lattice_fill,grid_fill
    python experiments/lattice_bitgrid/quick_bench.py --strategies stack_fill --tag stack

Runs v3_wrapper.py (which grades every output with checker.py + margin_audit + orientation check) on a
fixed set of 8 DEV30 cases, 2 at a time, and prints n per case, the total, and the stored wp22_final_z
300 s reference. `--strategies` is passed to the Rust driver through the V3_STRATEGIES environment
variable (names from rust_core/src/solver.rs STRATEGIES). Results: results/quick_bench_<tag>.json.
This is a regression/ablation check only; 30 s local numbers are not the 300 s GHA benchmark.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEV = ROOT / "bench" / "data" / "dev"
ROWS = ROOT / "results" / "wallpaper_router" / "rows_wp22_final_z_btc1000_s42.jsonl"
# 5 Stage-1 picks (ub 8..35) + 3 more DEV30 cases with large lattice types
CASES = ["set_000598", "set_000673", "set_000771", "set_000532", "set_000432",
         "set_000836", "set_000153", "set_000056"]


def wp22_ref() -> dict[str, int]:
    out = {}
    if ROWS.exists():
        for line in ROWS.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                out[r["case_id"]] = int(r["n"])
    return out


def run_case(case: str, budget: float, strategies: str, work: Path) -> dict:
    inp = DEV / f"{case}.json"
    out = work / f"{case}.out.json"
    env = dict(os.environ)
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        env[k] = "1"
    env.pop("BOLT_ORIENTATION_MODE", None)
    if strategies:
        env["V3_STRATEGIES"] = strategies
    else:
        env.pop("V3_STRATEGIES", None)
    cmd = [sys.executable, str(HERE / "v3_wrapper.py"), str(inp), str(out), "--budget", str(budget),
           "--seed", "42", "--mode", "auto", "--tilt", "0"]
    t0 = time.time()
    p = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=budget + 60)
    row = {"case": case, "rc": p.returncode, "wall_s": round(time.time() - t0, 1)}
    try:
        s = json.loads(p.stdout.strip().splitlines()[-1])
        row.update(n=s.get("n"), ub=s.get("ub"), util=s.get("utilization"), valid=s.get("valid"),
                   margin_ok=s.get("margin_ok"), ori_ok=s.get("ori_ok"),
                   strategy=(s.get("solver_stats") or {}).get("best_strategy"))
    except (ValueError, IndexError):
        row.update(n=0, error=(p.stdout + p.stderr)[-400:])
    return row


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--budget", type=float, default=30.0)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--strategies", default="")
    ap.add_argument("--cases", nargs="*", default=CASES)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    if a.budget > 30:
        ap.error("local runs are capped at 30 s per case (sync/PROTOCOL.md)")
    tag = a.tag or (a.strategies.replace(",", "+") if a.strategies else "portfolio")
    work = ROOT / "bench" / "work" / "lattice_bitgrid" / f"quick_{tag}"
    work.mkdir(parents=True, exist_ok=True)
    ref = wp22_ref()
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        rows = list(ex.map(lambda c: run_case(c, a.budget, a.strategies, work), a.cases))
    tot = sum(int(r.get("n") or 0) for r in rows)
    tot_ref = sum(ref.get(r["case"], 0) for r in rows)
    ok = all(r.get("valid") and r.get("margin_ok") and r.get("ori_ok") for r in rows)
    print(f"{'case':12s} {'ub':>3s} {'n':>3s} {'wp22':>4s} {'util':>7s} valid strategy")
    for r in rows:
        print(f"{r['case']:12s} {r.get('ub') or 0:3d} {int(r.get('n') or 0):3d} {ref.get(r['case'], 0):4d} "
              f"{(r.get('util') or 0):7.4f} {bool(r.get('valid') and r.get('margin_ok') and r.get('ori_ok'))!s:5s} "
              f"{r.get('strategy')}")
    print(f"TOTAL n={tot} (wp22 300 s ref {tot_ref}), all valid={ok}, wall {time.time() - t0:.0f}s, "
          f"strategies={a.strategies or 'portfolio'}")
    res = {"tag": tag, "budget_s": a.budget, "strategies": a.strategies or "portfolio", "total_n": tot,
           "wp22_ref_total": tot_ref, "all_valid": ok, "rows": rows}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / f"quick_bench_{tag}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
