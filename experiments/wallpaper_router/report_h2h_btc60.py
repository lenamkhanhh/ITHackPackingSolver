"""Aggregate direct same-runner BTC60 H2H results (`bs_pair_runner.py` output)."""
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


def parse_events(path: Path) -> dict[str, Any]:
    out: dict[str, Any] = {
        "best_source": None,
        "alt_calls": 0,
        "alt_improved": 0,
        "bold_escape_calls": 0,
        "alt_start_calls": 0,
        "razor_tight_calls": 0,
        "direct_alt_wins": 0,
        "geonest_calls": 0,
        "geonest_improved": 0,
        "geonest_gains_mm": [],
        "direct_geonest_wins": 0,
    }
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        et = ev.get("event")
        if et == "done":
            src = ev.get("best_source")
            out["best_source"] = src
            if src and "track_b_alt" in str(src):
                out["direct_alt_wins"] += 1
            if src and "geonest" in str(src):
                out["direct_geonest_wins"] += 1
        elif et == "phase3_geonest_unpin":
            out["geonest_calls"] += 1
            aft = ev.get("after")
            bef = ev.get("before")
            if aft is not None and bef is not None and float(aft) < float(bef) - 0.5:
                out["geonest_improved"] += 1
                out["geonest_gains_mm"].append(round(float(bef) - float(aft), 3))
        elif et == "phase3_track_b_alt":
            out["alt_calls"] += 1
            aft = ev.get("after")
            bef = ev.get("before")
            if aft is not None and bef is not None and float(aft) < float(bef) - 0.5:
                out["alt_improved"] += 1
        elif et == "phase3_deep_rescue":
            m = ev.get("mode")
            if m == "bold_escape":
                out["bold_escape_calls"] += 1
            elif m == "alt_start":
                out["alt_start_calls"] += 1
            elif m == "razor_tight":
                out["razor_tight_calls"] += 1
    return out


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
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
    ci95, p_pos = family_bootstrap_ci(rows)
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
        "fam_ci95_pp": ci95,
        "fam_p_pos": p_pos,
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
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    run_dir = Path(args.run_dir)
    pair_files = sorted(run_dir.glob("batches/*/pair.json")) or sorted(run_dir.glob("batches/*/out/pair.json"))
    rows = []
    tel = {
        "alt_calls": 0,
        "alt_improved": 0,
        "bold_escape_calls": 0,
        "alt_start_calls": 0,
        "razor_tight_calls": 0,
        "direct_alt_wins": 0,
        "geonest_calls": 0,
        "geonest_improved": 0,
        "direct_geonest_wins": 0,
    }
    geonest_gains: list[float] = []
    for pf in pair_files:
        r = json.loads(pf.read_text(encoding="utf-8"))
        b_ev = parse_events(pf.parent / "v1" / "events.jsonl")
        t_ev = parse_events(pf.parent / "trial" / "events.jsonl")
        r["_base_src"] = b_ev["best_source"]
        r["_new_src"] = t_ev["best_source"]
        r["_t_ev"] = t_ev
        for k in tel:
            tel[k] += int(t_ev[k])
        geonest_gains.extend(t_ev["geonest_gains_mm"])
        rows.append(r)
    tel["geonest_mean_gain_mm"] = round(sum(geonest_gains) / len(geonest_gains), 3) if geonest_gains else None
    tel["geonest_max_gain_mm"] = round(max(geonest_gains), 3) if geonest_gains else None

    rows.sort(key=lambda x: (x["spec"]["case"], int(x["spec"]["seed"])))
    dev30 = [r for r in rows if r["spec"].get("in_dev30")]
    unseen30 = [r for r in rows if not r["spec"].get("in_dev30")]
    diffs = [
        {
            "case": r["spec"]["case"],
            "seed": int(r["spec"]["seed"]),
            "in_dev30": bool(r["spec"].get("in_dev30")),
            "base_n": r["v1"]["n"],
            "new_n": r["trial"]["n"],
            "dn": r["dn"],
            "dp": r["dp"],
            "base_src": r["_base_src"],
            "new_src": r["_new_src"],
            "alt_calls": r["_t_ev"]["alt_calls"],
            "alt_start_calls": r["_t_ev"]["alt_start_calls"],
            "bold_escape_calls": r["_t_ev"]["bold_escape_calls"],
            "razor_tight_calls": r["_t_ev"]["razor_tight_calls"],
            "geonest_calls": r["_t_ev"]["geonest_calls"],
        }
        for r in rows
        if r["dn"] != 0
    ]
    report = {
        "description": f"Direct same-runner BTC60 H2H wave `{run_dir.name}` ({len(rows)} pairs).",
        "run_tag": run_dir.name,
        "checker_sha256": rows[0]["checker"] if rows else None,
        "base_variant": rows[0]["base_variant"] if rows else None,
        "new_variant": rows[0]["variant"] if rows else None,
        "pairs_collected": len(rows),
        "btc60": summarize(rows),
        "dev30": summarize(dev30),
        "unseen30": summarize(unseen30),
        "telemetry": tel,
        "diffs": diffs,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({len(rows)} pairs)")
    print("BTC60:", json.dumps(report["btc60"]))
    print("DEV30:", json.dumps(report["dev30"]))
    print("UNSEEN30:", json.dumps(report["unseen30"]))
    print("TELEMETRY:", json.dumps(tel))
    print(f"DIFFS={len(diffs)}")
    for d in diffs:
        print(" ", json.dumps(d))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
