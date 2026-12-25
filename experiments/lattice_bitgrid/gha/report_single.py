"""Summarise v3 single-job results (`single.json`, written by v3_gha_runner.py) from a collected run.

    python experiments/lattice_bitgrid/gha/report_single.py --run-dir <state_dir>/<run_tag> [--out report.json]

Prints valid / timeouts / ori_ok / mean utilisation / mean n / wall max and one line per job.
Pair suites use the existing report_h2h_btc60.py / report_rg2.py / report_pairs.py instead.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def load_rows(run_dir: Path) -> list[dict]:
    files = sorted(run_dir.glob("batches/*/single.json")) or sorted(run_dir.glob("batches/*/out/single.json"))
    return [json.loads(f.read_text(encoding="utf-8")) for f in files]


def summarize(rows: list[dict]) -> dict:
    n = len(rows)
    if n == 0:
        return {"jobs": 0}
    t = [r["trial"] for r in rows]
    return {
        "jobs": n,
        "valid": sum(1 for x in t if x["valid"]),
        "timeouts": sum(1 for x in t if x["timeout"]),
        "over_budget": sum(1 for x in t if not x.get("within_budget", True)),
        "ori_ok": sum(1 for x in t if x["orientation_ok"]),
        "mean_u_pct": round(100.0 * sum(x["u"] for x in t) / n, 4),
        "sum_n": sum(x["n"] for x in t),
        "wall_max_s": round(max(x["wall"] for x in t), 2),
        "build_s_max": round(max(r["build"]["build_s"] for r in rows), 1),
        "min_gap_lb_mm_min": min((x["min_gap_lb_mm"] for x in t if x.get("min_gap_lb_mm") is not None), default=None),
    }


def by_variant(rows: list[dict]) -> dict[str, dict]:
    """summarize() per solver variant (row "variant"; ablation waves hold several variants per case)."""
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(str(r.get("variant") or "v3_lattice_bitgrid"), []).append(r)
    return {v: summarize(g) for v, g in sorted(groups.items())}


def per_case_table(rows: list[dict]) -> dict[str, dict[str, int]]:
    """case -> {variant: n}."""
    out: dict[str, dict[str, int]] = {}
    for r in rows:
        out.setdefault(str(r.get("case")), {})[str(r.get("variant") or "v3_lattice_bitgrid")] = int(r["trial"]["n"])
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    rows = load_rows(args.run_dir)
    summary = summarize(rows)
    print(json.dumps(summary, indent=2))
    variants = by_variant(rows)
    if len(variants) > 1:
        print(json.dumps({"by_variant": variants}, indent=2))
        summary = {**summary, "by_variant": variants, "per_case_n": per_case_table(rows)}
    for r in sorted(rows, key=lambda r: r["job"]):
        t = r["trial"]
        print(f"{r['job']:<40} valid={t['valid']!s:<5} n={t['n']:>3} u={100 * t['u']:7.3f}% "
              f"wall={t['wall']:7.2f}s to={t['timeout']} ori={t['orientation_ok']}")
    if args.out:
        args.out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
