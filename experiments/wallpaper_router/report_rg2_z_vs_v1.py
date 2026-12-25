"""Aggregate RealGarment v2 Mode Z vs frozen V1-300s paired results (`sweep_pair_runner.py`)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
from typing import Any


def family_bootstrap_ci(rows: list[dict[str, Any]], *, n_boot: int = 10000, seed: int = 42) -> tuple[list[float], float]:
    by_fam: dict[str, list[float]] = {}
    for r in rows:
        fam = str(r["spec"].get("family") or r["spec"]["case"])
        by_fam.setdefault(fam, []).append(100.0 * (r["trial"]["u"] - r["v1"]["u"]))
    fams = sorted(by_fam.keys())
    if not fams:
        return [0.0, 0.0], 0.0
    fam_means = [sum(by_fam[f]) / len(by_fam[f]) for f in fams]
    rng = random.Random(seed)
    n = len(fam_means)
    means = []
    pos = 0
    for _ in range(n_boot):
        s = sum(fam_means[rng.randrange(n)] for _ in range(n)) / n
        means.append(s)
        if s > 0:
            pos += 1
    means.sort()
    return [round(means[int(0.025 * (n_boot - 1))], 4), round(means[int(0.975 * (n_boot - 1))], 4)], round(pos / n_boot, 4)


def last_done_source(path: Path) -> str | None:
    if not path.is_file():
        return None
    src = None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if '"event": "done"' in line:
            try:
                src = json.loads(line).get("best_source")
            except json.JSONDecodeError:
                pass
    return src


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    wins = sum(1 for r in rows if r["dn"] > 0)
    ties = sum(1 for r in rows if r["dn"] == 0)
    losses = sum(1 for r in rows if r["dn"] < 0)
    heavy = sum(1 for r in rows if r["dn"] <= -2)
    dn = sum(int(r["dn"]) for r in rows)
    v1_sets = sum(int(r["v1"]["n"]) for r in rows)
    tr_sets = sum(int(r["trial"]["n"]) for r in rows)
    v1_cov = 100.0 * sum(r["v1"]["u"] for r in rows) / n
    tr_cov = 100.0 * sum(r["trial"]["u"] for r in rows) / n
    ci95, p_pos = family_bootstrap_ci(rows)
    gaps_tr = [r["trial"]["min_gap_lb_mm"] for r in rows if r["trial"].get("min_gap_lb_mm") is not None]
    return {
        "n": n,
        "wins": wins,
        "ties": ties,
        "losses": losses,
        "heavy_losses_le_-2": heavy,
        "v1_sets": v1_sets,
        "trial_sets": tr_sets,
        "dn": dn,
        "v1_cov": round(v1_cov, 4),
        "trial_cov": round(tr_cov, 4),
        "delta_cov_pp": round(tr_cov - v1_cov, 4),
        "fam_ci95_pp": ci95,
        "fam_p_pos": p_pos,
        "invalid": {
            "v1": sum(1 for r in rows if not r["v1"]["valid"]),
            "trial": sum(1 for r in rows if not r["trial"]["valid"]),
        },
        "timeouts": {
            "v1": sum(1 for r in rows if r["v1"].get("timeout")),
            "trial": sum(1 for r in rows if r["trial"].get("timeout")),
        },
        "max_wall_s": {
            "v1": round(max(r["v1"]["wall"] for r in rows), 4),
            "trial": round(max(r["trial"]["wall"] for r in rows), 4),
        },
        "trial_min_gap_lb_mm": min(gaps_tr) if gaps_tr else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--manifest", default="bench/data/realgarment_v2/manifest.json")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    run_dir = Path(args.run_dir)
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    meta = {r["id"]: r for r in manifest["rows"]}
    pair_files = sorted(run_dir.glob("batches/*/pair.json")) or sorted(run_dir.glob("batches/*/out/pair.json"))

    rows = []
    for pf in pair_files:
        r = json.loads(pf.read_text(encoding="utf-8"))
        cid = r["spec"]["case"]
        m = meta.get(cid, {})
        r["_group"] = m.get("family", r["spec"].get("group"))
        r["_circles"] = int(m.get("features", {}).get("circles", 0))
        r["_trial_src"] = last_done_source(pf.parent / "trial" / "events.jsonl")
        rows.append(r)

    rows.sort(key=lambda x: (x["spec"]["case"], int(x["spec"]["seed"])))
    diffs = [
        {
            "case": r["spec"]["case"],
            "seed": int(r["spec"]["seed"]),
            "group": r["_group"],
            "circles": r["_circles"],
            "v1_n": r["v1"]["n"],
            "trial_n": r["trial"]["n"],
            "dn": r["dn"],
            "dp": r["dp"],
            "trial_src": r["_trial_src"],
        }
        for r in rows
        if r["dn"] != 0
    ]
    report = {
        "description": "RealGarment v2 Mode Z (31 cases x seeds {42, 271828} = 62 pairs): wp22_final_z vs frozen HYBRID V1-300s on identical 3-CPU VMs.",
        "run_tag": run_dir.name,
        "checker_sha256": rows[0]["checker"] if rows else None,
        "variant": rows[0]["variant"] if rows else None,
        "pairs_collected": len(rows),
        "overall": summarize(rows),
        "by_group": {g: summarize([r for r in rows if r["_group"] == g]) for g in ("rg", "fs", "up")},
        "circle_cases": summarize([r for r in rows if r["_circles"] > 0]),
        "diffs": diffs,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({len(rows)} pairs)")
    print("OVERALL:", json.dumps(report["overall"]))
    for g in ("rg", "fs", "up"):
        print(f"GROUP {g}:", json.dumps(report["by_group"][g]))
    print("CIRCLES:", json.dumps(report["circle_cases"]))
    print(f"DIFFS={len(diffs)}")
    for d in diffs:
        print(" ", json.dumps(d))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
