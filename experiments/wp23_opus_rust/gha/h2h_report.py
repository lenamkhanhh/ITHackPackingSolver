"""Report one collected GHA wave: each variant vs V1-300s, head-to-head between two variants, compactor telemetry.

Reads `<state_dir>/<run_tag>/batches/*/pair.json` (+ `trial/events.jsonl`) written by
`tools.gha_orchestrator collect/watch`, i.e. the sweep_pair_runner rows. Writes one JSON report.

    python experiments/wp23_opus_rust/gha/h2h_report.py --run-dir bench/work/wallpaper_router/wp23-cc-p33-v1 \
        --base wp22_final_z --new wp23_cc_p33 --out results/wallpaper_router/report_wp23_cc_p33_v1.json

`--extra-base-run-dir` adds base-variant rows from another collected wave (same case/seed keys win over none),
for confirmation waves that only re-run the new variant.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "experiments" / "bolt_z300"))
from report_pairs import CHECKER_SHA256, compute_metrics, family_bootstrap_ci  # noqa: E402


def load_rows(run_dir: Path) -> list[dict[str, Any]]:
    """`collect` extracts each artifact's `out/` into `batches/<batch>/`; an `out/` level is accepted too."""
    rows = []
    found = sorted(run_dir.glob("batches/*/pair.json")) + sorted(run_dir.glob("batches/*/out/pair.json"))
    for p in found:
        r = json.loads(p.read_text(encoding="utf-8"))
        if r.get("checker") != CHECKER_SHA256:
            raise SystemExit(f"checker SHA mismatch in {p}")
        r["_out_dir"] = str(p.parent)
        rows.append(r)
    return rows


def trial_events(out_dir: Path) -> list[dict[str, Any]]:
    f = out_dir / "trial" / "events.jsonl"
    if not f.is_file():
        return []
    evs = []
    for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
        if ln.strip():
            try:
                evs.append(json.loads(ln))
            except json.JSONDecodeError:
                pass
    return evs


def cc_telemetry(rows: list[dict[str, Any]]) -> dict[str, Any]:
    calls, gains, direct, stages = 0, [], [], Counter()
    per_case = []
    for r in rows:
        evs = trial_events(Path(r["_out_dir"]))
        cc = [e for e in evs if e.get("event") == "wp23_cc"]
        done = next((e for e in reversed(evs) if e.get("event") == "done"), {})
        for e in cc:
            calls += 1
            stages[str(e.get("stage", "step300"))] += 1
            if e.get("after") is not None and e.get("before") is not None:
                gains.append(round(float(e["before"]) - float(e["after"]), 2))
        src = str(done.get("best_source") or "")
        if src.startswith("p3_cc"):
            direct.append({"case": r["spec"]["case"], "seed": r["spec"]["seed"], "n": r["trial"]["n"], "source": src})
        per_case.append({
            "case": r["spec"]["case"], "seed": r["spec"]["seed"], "cc_calls": len(cc),
            "cc_gains_mm": [round(float(e["before"]) - float(e["after"]), 2) for e in cc if e.get("after") is not None],
            "best_source": src or None, "next_len": done.get("best_next_len"),
        })
    return {
        "total_calls": calls,
        "stages": dict(stages),
        "improved_gt_0_5mm": sum(1 for g in gains if g > 0.5),
        "mean_gain_mm": round(sum(gains) / len(gains), 2) if gains else None,
        "max_gain_mm": max(gains) if gains else None,
        "direct_p3_cc_wins": direct,
        "per_case": per_case,
    }


def h2h(base: dict[tuple, dict], new: dict[tuple, dict]) -> dict[str, Any]:
    keys = sorted(set(base) & set(new))
    w = t = lo = heavy = 0
    dn = 0
    per = []
    for k in keys:
        nb, nn = int(base[k]["trial"]["n"]), int(new[k]["trial"]["n"])
        d = nn - nb
        dn += d
        w += d > 0
        t += d == 0
        lo += d < 0
        heavy += d <= -2
        per.append({"case": k[0], "seed": k[1], "base_n": nb, "new_n": nn, "dn": d,
                    "base_valid": base[k]["trial"]["valid"], "new_valid": new[k]["trial"]["valid"]})
    return {"n": len(keys), "wins": w, "ties": t, "losses": lo, "heavy_losses_le_-2": heavy, "dn": dn, "per_case": per}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--extra-base-run-dir", default="")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    rows = load_rows(Path(args.run_dir))
    extra = load_rows(Path(args.extra_base_run_dir)) if args.extra_base_run_dir else []
    by_var: dict[str, dict[tuple, dict]] = defaultdict(dict)
    for r in extra + rows:  # rows of this wave override the extra ones
        by_var[r["variant"]][(r["spec"]["case"], int(r["spec"]["seed"]))] = r
    if args.base not in by_var or args.new not in by_var:
        raise SystemExit(f"variants found: {sorted(by_var)}")

    report: dict[str, Any] = {
        "run_dir": str(args.run_dir),
        "checker_sha256": CHECKER_SHA256,
        "pairs_collected": len(rows),
        "variants": {v: len(m) for v, m in by_var.items()},
    }
    for v in (args.base, args.new):
        vrows = list(by_var[v].values())
        report[f"{v}_vs_v1"] = {**compute_metrics(vrows), "bootstrap": family_bootstrap_ci(vrows)}
    report[f"h2h_{args.new}_vs_{args.base}"] = h2h(by_var[args.base], by_var[args.new])
    report["cc_telemetry"] = cc_telemetry(list(by_var[args.new].values()))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    hh = report[f"h2h_{args.new}_vs_{args.base}"]
    print(json.dumps({"h2h": {k: hh[k] for k in ("n", "wins", "ties", "losses", "dn")},
                      "base_vs_v1_dp": report[f"{args.base}_vs_v1"].get("delta_coverage_pp"),
                      "new_vs_v1_dp": report[f"{args.new}_vs_v1"].get("delta_coverage_pp"),
                      "cc_calls": report["cc_telemetry"]["total_calls"],
                      "cc_mean_gain": report["cc_telemetry"]["mean_gain_mm"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
