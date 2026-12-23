"""Summarize 7-case Periodic-X vs Flat-Wall paired POC results."""
from __future__ import annotations

import json
from pathlib import Path
import statistics
import sys


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: python report_poc.py <plan_poc7.json> <batches_dir> [--out report.json]", file=sys.stderr)
        return 2
    plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    batches_dir = Path(sys.argv[2])
    out_path = Path(sys.argv[4]) if (len(sys.argv) >= 5 and sys.argv[3] == "--out") else None

    rows = []
    missing = []
    for j in plan["jobs"]:
        p = batches_dir / j["job"] / "poc.json"
        if not p.is_file():
            missing.append(j["job"])
            continue
        rows.append(json.loads(p.read_text(encoding="utf-8")))

    print(f"Collected {len(rows)}/{len(plan['jobs'])} jobs (missing={missing})\n")
    hdr = (
        f"{'Case':10s} {'n->n+1':7s} {'k(q,r)':9s} "
        f"{'FlatDisc%':9s} {'PerDisc%':9s} {'dDisc':7s} | "
        f"{'FlatSq%':8s} {'PerSq%':8s} {'dSq':7s} | "
        f"{'Ovh':6s} {'FlatL':7s} {'PerL':7s} {'dL(mm)':8s} | {'Fit6k(F/P)':10s}"
    )
    print(hdr)
    print("-" * len(hdr))

    d_disc_list, d_sq_list, d_len_list = [], [], []
    flat_fits, per_fits = 0, 0
    for r in rows:
        s = r["spec"]
        f = r["flat"]
        p = r["periodic"]
        if not (f.get("ok") and p.get("ok")):
            print(f"{s['case']:10s} ERROR flat={f.get('ok')} per={p.get('ok')}")
            continue
        dd = p["disc_rho_pct"] - f["disc_rho_pct"]
        ds = p["sq_rho_pct"] - f["sq_rho_pct"]
        dl = p["final_strip_len_mm"] - f["final_strip_len_mm"]
        d_disc_list.append(dd)
        d_sq_list.append(ds)
        d_len_list.append(dl)
        ff = bool(f["grade"]["fits_6000"])
        pf = bool(p["grade"]["fits_6000"])
        flat_fits += int(ff)
        per_fits += int(pf)
        ovh = p["unroll_info"]["overhang_mm"]
        kq_str = f"{s['k']}({s['q']},{s['rem']})"
        print(
            f"{s['case']:10s} {s['best_n']:2d}->{s['target_n']:<2d}  "
            f"{kq_str:9s} "
            f"{f['disc_rho_pct']:8.3f}% {p['disc_rho_pct']:8.3f}% {dd:+6.3f} | "
            f"{f['sq_rho_pct']:7.3f}% {p['sq_rho_pct']:7.3f}% {ds:+6.3f} | "
            f"{ovh:6.1f} {f['final_strip_len_mm']:7.1f} {p['final_strip_len_mm']:7.1f} {dl:+8.1f} | "
            f"{'YES' if ff else 'no ':3s} / {'YES' if pf else 'no ':3s}"
        )

    if d_disc_list:
        print("-" * len(hdr))
        print(
            f"MEAN ({len(d_disc_list)} cases): "
            f"dDisc={statistics.mean(d_disc_list):+.4f} pp | "
            f"dSq={statistics.mean(d_sq_list):+.4f} pp | "
            f"dFinalL={statistics.mean(d_len_list):+.2f} mm | "
            f"Fits<=6000: Flat={flat_fits}/{len(d_disc_list)} vs Periodic={per_fits}/{len(d_disc_list)}"
        )

    summary = {
        "collected": len(rows),
        "missing": missing,
        "mean_delta_disc_pp": round(statistics.mean(d_disc_list), 4) if d_disc_list else None,
        "mean_delta_sq_pp": round(statistics.mean(d_sq_list), 4) if d_sq_list else None,
        "mean_delta_final_len_mm": round(statistics.mean(d_len_list), 3) if d_len_list else None,
        "flat_fits_6000": flat_fits,
        "periodic_fits_6000": per_fits,
        "rows": rows,
    }
    if out_path is not None:
        out_path.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
