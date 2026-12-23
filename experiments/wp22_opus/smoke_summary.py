"""Summarise mini-smoke runs: adds L_used (strip length actually used) and pairs each run with wp21_flat_only.

When the kit count is capped by quantization (e.g. a 14%-of-sheet trousers kit), n cannot move in a
short run, so the paired signal is the strip length used for the same n (shorter = denser).
Usage: python experiments/wp22_opus/smoke_summary.py experiments/wp22_opus/smoke/<run> [...]
"""
from __future__ import annotations

import json
from pathlib import Path
import sys


def l_used(sol_path: Path) -> float | None:
    if not sol_path.is_file():
        return None
    sol = json.loads(sol_path.read_text(encoding="utf-8-sig"))
    xs = [x for pl in sol.get("placements", []) for x, _ in pl.get("vertices", [])]
    return max(xs) if xs else None


def main(dirs: list[str]) -> None:
    rows_all = []
    for d in dirs:
        root = Path(d)
        for r in json.loads((root / "rows.json").read_text(encoding="utf-8")):
            run_dir = root / f"{r['case']}_{r['mode']}_{r['variant']}"
            lu = l_used(run_dir / "solution.json")
            r["L_used"] = None if lu is None else round(lu, 2)
            r["done_reason"] = None
            ev = run_dir / "events.jsonl"
            if ev.is_file():
                for line in ev.read_text(encoding="utf-8").splitlines():
                    if '"event": "done"' in line:
                        r["done_reason"] = json.loads(line).get("reason")
            rows_all.append(r)
    base = {(r["case"], r["mode"]): r for r in rows_all if r["variant"] == "wp21_flat_only"}
    print("| case | mode | variant | ok | n | cov % | next-kit length mm | dn | d next-kit mm (same n) | exact 0-lock | gap_lb mm |")
    print("|---|---|---|---|---:|---:|---:|---:|---:|---|---:|")
    for r in rows_all:
        b = base.get((r["case"], r["mode"]))
        dn = dl = "-"
        nxt = r.get("best_next_len")
        if b is not None and r is not b:
            dn = f"{r['n'] - b['n']:+d}"
            if r["n"] == b["n"] and nxt is not None and b.get("best_next_len") is not None:
                dl = f"{float(nxt) - float(b['best_next_len']):+.1f}"
        gap = "-" if r.get("gap_lb") is None else f"{float(r['gap_lb']):.4f}"
        if nxt is not None:
            nxt_s = f"{float(nxt):.1f}"
        else:
            nxt_s = "n = ub" if str(r.get("done_reason", "")).startswith("reached_ub") else f"- ({r.get('done_reason')})"
        print(f"| {r['case']} | {r['mode']} | {r['variant']} | {r['ok']} | {r['n']} | {r['cov']:.2f} | {nxt_s} | {dn} | {dl} | {r.get('exact_lock_ok')} | {gap} |")
    out = Path(dirs[0]).parent / "summary_rows.json"
    out.write_text(json.dumps(rows_all, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
