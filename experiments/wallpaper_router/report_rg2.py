"""Aggregate RealGarment v2 paired GHA results (`wp21_flat_only` vs `wp22_final_z`).

Produces overall summary plus breakdowns by rotation mode (`Z/B/S`), source group (`rg/fs/up`),
and circle (`radius`) cases, along with top wins and all losses (including `done` source tags).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
from typing import Any


def bootstrap_ci(values: list[float], *, n_boot: int = 10000, seed: int = 42) -> tuple[list[float], float]:
    if not values:
        return [0.0, 0.0], 0.0
    rng = random.Random(seed)
    n = len(values)
    means = []
    pos = 0
    for _ in range(n_boot):
        s = sum(values[rng.randrange(n)] for _ in range(n)) / n
        means.append(s)
        if s > 0:
            pos += 1
    means.sort()
    lo = means[int(0.025 * (n_boot - 1))]
    hi = means[int(0.975 * (n_boot - 1))]
    return [round(lo, 4), round(hi, 4)], round(pos / n_boot, 4)


def last_done_info(events_path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {}
    if not events_path.is_file():
        return info
    for line in events_path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("event") == "done":
            info = ev
        elif ev.get("event") == "router":
            info.setdefault("router", ev)
    return info


def summarize_subset(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    wins = sum(1 for r in rows if r["dn"] > 0)
    ties = sum(1 for r in rows if r["dn"] == 0)
    losses = sum(1 for r in rows if r["dn"] < 0)
    heavy = sum(1 for r in rows if r["dn"] <= -2)
    dn = sum(int(r["dn"]) for r in rows)
    base_cov = 100.0 * sum(r["v1"]["u"] for r in rows) / n
    new_cov = 100.0 * sum(r["trial"]["u"] for r in rows) / n
    dps = [100.0 * (r["trial"]["u"] - r["v1"]["u"]) for r in rows]
    ci95, p_pos = bootstrap_ci(dps)
    tied_dlen = [r["d_next_len_mm"] for r in rows if r["dn"] == 0 and r.get("d_next_len_mm") is not None]
    gaps_b = [r["v1"]["min_gap_lb_mm"] for r in rows if r["v1"].get("min_gap_lb_mm") is not None]
    gaps_n = [r["trial"]["min_gap_lb_mm"] for r in rows if r["trial"].get("min_gap_lb_mm") is not None]
    return {
        "n": n,
        "wins": wins,
        "ties": ties,
        "losses": losses,
        "heavy_losses_le_-2": heavy,
        "dn": dn,
        "base_cov": round(base_cov, 4),
        "new_cov": round(new_cov, 4),
        "delta_cov_pp": round(new_cov - base_cov, 4),
        "ci95_pp": ci95,
        "p_pos": p_pos,
        "tied_n_with_next_len": len(tied_dlen),
        "tied_mean_d_next_len_mm": round(sum(tied_dlen) / len(tied_dlen), 3) if tied_dlen else None,
        "invalid": {
            "base": sum(1 for r in rows if not r["v1"]["valid"]),
            "new": sum(1 for r in rows if not r["trial"]["valid"]),
        },
        "timeouts": {
            "base": sum(1 for r in rows if r["v1"].get("timeout")),
            "new": sum(1 for r in rows if r["trial"].get("timeout")),
        },
        "ori_ok": {
            "base": sum(1 for r in rows if r["v1"].get("orientation_ok")),
            "new": sum(1 for r in rows if r["trial"].get("orientation_ok")),
        },
        "max_wall_s": {
            "base": round(max(r["v1"]["wall"] for r in rows), 4),
            "new": round(max(r["trial"]["wall"] for r in rows), 4),
        },
        "min_gap_lb_mm": {
            "base": min(gaps_b) if gaps_b else None,
            "new": min(gaps_n) if gaps_n else None,
        },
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

    pair_files = sorted(run_dir.glob("batches/*/pair.json"))
    if not pair_files:
        pair_files = sorted(run_dir.glob("batches/*/out/pair.json"))

    rows = []
    for pf in pair_files:
        r = json.loads(pf.read_text(encoding="utf-8"))
        cid = r["spec"]["case"]
        m = meta.get(cid, {})
        b_dir = pf.parent
        b_ev = last_done_info(b_dir / "v1" / "events.jsonl")
        t_ev = last_done_info(b_dir / "trial" / "events.jsonl")
        r["_group"] = m.get("family", r["spec"].get("group"))
        r["_circles"] = int(m.get("features", {}).get("circles", 0))
        r["_garment"] = m.get("garment", r["spec"].get("family"))
        r["_ub"] = m.get("ub")
        r["_base_src"] = b_ev.get("best_source") or b_ev.get("source")
        r["_trial_src"] = t_ev.get("best_source") or t_ev.get("source")
        r["_trial_branch"] = (t_ev.get("router") or {}).get("winner") or t_ev.get("branch")
        rows.append(r)

    rows.sort(key=lambda x: x["spec"]["case"])
    def slim(r: dict[str, Any]) -> dict[str, Any]:
        return {
            "case": r["spec"]["case"],
            "mode": r["mode"],
            "group": r["_group"],
            "garment": r["_garment"],
            "circles": r["_circles"],
            "ub": r["_ub"],
            "base_n": r["v1"]["n"],
            "new_n": r["trial"]["n"],
            "dn": r["dn"],
            "base_cov": round(100.0 * r["v1"]["u"], 4),
            "new_cov": round(100.0 * r["trial"]["u"], 4),
            "dp": r["dp"],
            "d_next_len_mm": r.get("d_next_len_mm"),
            "base_valid": r["v1"]["valid"],
            "new_valid": r["trial"]["valid"],
            "base_ori_ok": r["v1"]["orientation_ok"],
            "new_ori_ok": r["trial"]["orientation_ok"],
            "base_src": r["_base_src"],
            "new_src": r["_trial_src"],
            "new_branch": r["_trial_branch"],
            "base_wall": r["v1"]["wall"],
            "new_wall": r["trial"]["wall"],
            "base_gap": r["v1"].get("min_gap_lb_mm"),
            "new_gap": r["trial"].get("min_gap_lb_mm"),
        }

    wins = sorted([slim(r) for r in rows if r["dn"] > 0], key=lambda x: (-x["dn"], -x["dp"]))
    losses = sorted([slim(r) for r in rows if r["dn"] < 0], key=lambda x: (x["dn"], x["dp"]))
    invalid_rows = [slim(r) for r in rows if not r["v1"]["valid"] or not r["trial"]["valid"]]

    report = {
        "description": "RealGarment v2 (93 industrial CAD cases: 31 Z / 31 B / 31 S, 62 rg + 25 fs + 6 up, 7 with BTC radius circles), seed=42, 300s x 3 CPU, paired wp21_flat_only (base) vs wp22_final_z (trial).",
        "run_tag": run_dir.name,
        "checker_sha256": rows[0]["checker"] if rows else None,
        "pairs_collected": len(rows),
        "overall": summarize_subset(rows),
        "by_mode": {m: summarize_subset([r for r in rows if r["mode"] == m]) for m in ("Z", "B", "S")},
        "by_group": {g: summarize_subset([r for r in rows if r["_group"] == g]) for g in ("rg", "fs", "up")},
        "circle_cases": summarize_subset([r for r in rows if r["_circles"] > 0]),
        "top_wins": wins[:15],
        "losses": losses,
        "invalid_rows": invalid_rows,
        "rows": [slim(r) for r in rows],
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({len(rows)} pairs)")
    print("OVERALL:", json.dumps(report["overall"]))
    for m in ("Z", "B", "S"):
        print(f"MODE {m}:", json.dumps(report["by_mode"][m]))
    for g in ("rg", "fs", "up"):
        print(f"GROUP {g}:", json.dumps(report["by_group"][g]))
    print("CIRCLES:", json.dumps(report["circle_cases"]))
    print(f"WINS={len(wins)} LOSSES={len(losses)} INVALID={len(invalid_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
