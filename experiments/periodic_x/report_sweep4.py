"""Compare all 4 BOLT-Z-PER v2 variants across DEV30 + count Oracle breaches."""
from __future__ import annotations

import json
from pathlib import Path
import random
import statistics
import sys


def bootstrap_ci(deltas: list[float], iters: int = 10000, seed: int = 12345) -> tuple[float, float, float]:
    rng = random.Random(seed)
    n = len(deltas)
    means = []
    pos = 0
    for _ in range(iters):
        m = sum(deltas[rng.randrange(n)] for _ in range(n)) / n
        means.append(m)
        if m > 0:
            pos += 1
    means.sort()
    return round(means[int(0.025 * iters)], 4), round(means[int(0.975 * iters)], 4), round(pos / iters, 4)


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: python report_sweep4.py <plan_sweep4.json> <batches_dir> [--out report.json]", file=sys.stderr)
        return 2
    plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    batches_dir = Path(sys.argv[2])
    out_path = Path(sys.argv[4]) if (len(sys.argv) >= 5 and sys.argv[3] == "--out") else None

    # Load 660-run all-time Oracle from DEV30 3-seed confirmation
    oracle_path = Path(__file__).resolve().parent.parent.parent / "bench/work/bolt_z300/bolt-z300-final-dev30-3seed/report_dev30_3seed.json"
    oracle_n: dict[str, int] = {}
    if oracle_path.is_file():
        old = json.loads(oracle_path.read_text(encoding="utf-8"))
        for p in old["pairs"]:
            c = p["spec"]["case"]
            oracle_n[c] = max(oracle_n.get(c, 0), int(p["v1"]["n"]), int(p["trial"]["n"]))

    by_var: dict[str, list[dict]] = {v: [] for v in plan["variants"]}
    missing = []
    for j in plan["jobs"]:
        p = batches_dir / j["job"] / "pair.json"
        if not p.is_file():
            missing.append(j["job"])
            continue
        by_var[j["variant"]].append(json.loads(p.read_text(encoding="utf-8")))

    print(f"Collected {sum(len(v) for v in by_var.values())}/{len(plan['jobs'])} pairs (missing={len(missing)})\n")
    summary_out: dict[str, dict] = {}
    all_breaches: list[tuple[str, str, int, int, float]] = []

    for v in plan["variants"]:
        rows = by_var[v]
        if not rows:
            continue
        wins = sum(1 for r in rows if r["dn"] > 0)
        ties = sum(1 for r in rows if r["dn"] == 0)
        losses = sum(1 for r in rows if r["dn"] < 0)
        heavy = sum(1 for r in rows if r["dn"] <= -2)
        dn = sum(r["dn"] for r in rows)
        v1_cov = statistics.mean(r["v1"]["u"] * 100.0 for r in rows)
        tr_cov = statistics.mean(r["trial"]["u"] * 100.0 for r in rows)
        dp_list = [r["dp"] for r in rows]
        dp_mean = statistics.mean(dp_list)
        ci_lo, ci_hi, p_pos = bootstrap_ci(dp_list)
        inv_v1 = sum(1 for r in rows if not r["v1"]["valid"])
        inv_tr = sum(1 for r in rows if not r["trial"]["valid"])
        to_tr = sum(1 for r in rows if r["trial"]["timeout"])
        gap_min = min((r["trial"]["min_gap_lb_mm"] for r in rows if r["trial"]["min_gap_lb_mm"] is not None), default=None)
        breaches = [
            (r["spec"]["case"], oracle_n.get(r["spec"]["case"], 0), r["trial"]["n"], r["dp"])
            for r in rows
            if r["trial"]["n"] > oracle_n.get(r["spec"]["case"], 999)
        ]
        for c, on, tn, dp in breaches:
            all_breaches.append((v, c, on, tn, dp))

        print(
            f"=== {v:18s} ({len(rows)}/30) === "
            f"W/T/L={wins}/{ties}/{losses} (heavy={heavy}) dN={dn:+d} | "
            f"V1={v1_cov:.4f}% -> Tr={tr_cov:.4f}% (dp={dp_mean:+.4f} pp, 95%CI=[{ci_lo:+.3f}, {ci_hi:+.3f}], P>0={p_pos:.3f}) | "
            f"inv={inv_v1}/{inv_tr} to={to_tr} gap_min={gap_min} | OracleBreaches={len(breaches)}"
        )
        for r in sorted(rows, key=lambda x: (x["dn"], x["dp"])):
            if r["dn"] != 0 or r["trial"]["n"] > oracle_n.get(r["spec"]["case"], 999):
                tag = " *ORACLE*" if r["trial"]["n"] > oracle_n.get(r["spec"]["case"], 999) else ""
                print(
                    f"    {r['spec']['case']} G{r['spec']['group']}: V1={r['v1']['n']:2d} Tr={r['trial']['n']:2d} "
                    f"(dn={r['dn']:+d}, dp={r['dp']:+6.3f}pp, oracle={oracle_n.get(r['spec']['case'],0)}){tag}"
                )
        summary_out[v] = {
            "pairs": len(rows),
            "wins": wins,
            "ties": ties,
            "losses": losses,
            "heavy_losses": heavy,
            "delta_kits": dn,
            "v1_cov_pct": round(v1_cov, 4),
            "trial_cov_pct": round(tr_cov, 4),
            "delta_cov_pp": round(dp_mean, 4),
            "ci95_pp": [ci_lo, ci_hi],
            "p_positive": p_pos,
            "invalid": {"v1": inv_v1, "trial": inv_tr},
            "timeouts": to_tr,
            "gap_min_mm": gap_min,
            "oracle_breaches": breaches,
        }

    # Check union of ALL 4 variants vs 660-run Oracle!
    best_across_4: dict[str, tuple[int, str]] = {}
    for v, rows in by_var.items():
        for r in rows:
            c = r["spec"]["case"]
            tn = int(r["trial"]["n"])
            if c not in best_across_4 or tn > best_across_4[c][0]:
                best_across_4[c] = (tn, v)
    unique_breaches = [
        (c, oracle_n[c], tn, v)
        for c, (tn, v) in sorted(best_across_4.items())
        if c in oracle_n and tn > oracle_n[c]
    ]
    print(f"\nUNIQUE FAMILIES BREACHING 660-RUN ORACLE ACROSS 4 VARIANTS: {len(unique_breaches)}")
    for x in unique_breaches:
        print("  ", x)

    if out_path is not None:
        out_path.write_text(
            json.dumps({"missing": missing, "variants": summary_out, "unique_oracle_breaches": unique_breaches}, indent=2) + "\n",
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
