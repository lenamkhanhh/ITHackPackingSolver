"""Phan bien bang so tren 4 log GHA that (docs/wp21_gha_diagnostics/).

Chi DOC log, khong chay solver. Ghi ra experiments/wp22_opus_r2/analysis/out/*.json va in bang.
Dung: python experiments/wp22_opus_r2/analysis/log_audit.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DIAG = ROOT / "docs" / "wp21_gha_diagnostics"
OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)

GATE_PP = 0.0065
FLAT_GUARD = 20.0
L = 6000.0
WORK_DEADLINE = 294.5  # T0 + budget - 5.5
SQUEEZE_DEADLINE = 289.5  # work_deadline - slp_reserve(5)

DEV30_HINT = {"set_000153", "set_000650", "set_000836", "set_000384", "set_000850", "set_000347"}


def load(name):
    return json.loads((DIAG / name).read_text(encoding="utf-8"))


def ev(events, name):
    return [e for e in events if e.get("event") == name]


def summarize_run(r, tag):
    E = r["trial_events"]
    start = ev(E, "start")[0]
    done = ev(E, "done")[-1]
    p1b = ev(E, "dp_eval")
    p1b = [e for e in p1b if e.get("stage") == "p1b"]
    p1b = p1b[0] if p1b else None
    p2d = ev(E, "phase2_done")
    p2d = p2d[0] if p2d else None
    p1bd = ev(E, "phase1b_done")
    p1bd = p1bd[0] if p1bd else None
    row = {
        "tag": tag,
        "case": r["case_id"],
        "seed": r["seed"],
        "suite": r.get("suite"),
        "v1_n": r.get("v1_n"),
        "trial_n": r.get("trial_n"),
        "ub": start.get("ub"),
        "per_set": start.get("per_set"),
        "guess": start.get("guess"),
        "k_p1": start.get("k_p1"),
        "k_p2": start.get("k_p2"),
    }
    if p1bd:
        flat = p1bd["flat_rho"]
        best_w = max(p1bd["p1_rho"] or 0, p1bd["p2_rho"] or 0)
        row["rho_flat_1b"] = flat
        row["rho_p1_1b"] = p1bd["p1_rho"]
        row["rho_p2_1b"] = p1bd["p2_rho"]
        row["gap_pp_1b"] = round((best_w - flat) * 100, 2)
        row["gate_ok_1b"] = (best_w - flat) >= GATE_PP
    if p1b:
        row["p1b_next_len"] = p1b["next_len"]
        row["p1b_next_src"] = p1b["next_src"]
        row["guard_ok_1b"] = (p1b["next_len"] is None) or (p1b["next_len"] > L + FLAT_GUARD)
        row["next_src_is_wall_unroll"] = bool(p1b["next_src"] and "unr_" in p1b["next_src"])
    row["phase2_mode"] = p2d["mode"] if p2d else None
    tw = ev(E, "phase3_track_wall")
    row["track_w_ran"] = [
        {"t": e["t"], "sym": e["sym"], "k": e["k"], "unroll": e["unroll_len"], "pincap": e["pincap_len"], "pincap2": e.get("pincap2_len")}
        for e in tw
    ]
    p3 = []
    for e in E:
        n = e["event"]
        if n.startswith("phase3") or n.startswith("phase4"):
            p3.append(
                {
                    "t": e["t"],
                    "ev": n.replace("phase", "p"),
                    "src": e.get("src"),
                    "before": e.get("before"),
                    "after": e.get("after"),
                    "sec": e.get("sec"),
                }
            )
    row["p3"] = p3
    row["t_done"] = done["t"]
    row["idle_to_work_deadline_s"] = round(WORK_DEADLINE - done["t"], 2)
    row["best_next_len"] = done.get("best_next_len")
    row["excess_mm"] = round(done["best_next_len"] - L, 2) if done.get("best_next_len") else None
    row["best_source"] = done.get("best_source")
    # last non-SLP phase3 stop vs squeeze_deadline
    p3_noslp = [x for x in p3 if x["ev"] != "p4_slp_compact"]
    row["t_last_p3"] = p3_noslp[-1]["t"] if p3_noslp else None
    slp = [x for x in p3 if x["ev"] == "p4_slp_compact"]
    row["slp_gain_mm"] = round(slp[0]["before"] - slp[0]["after"], 3) if slp and slp[0]["after"] is not None else None
    return row


def main():
    d7 = load("btc60_7losses_events.json")
    dn = load("btc60_top_nearmiss_events.json")
    rows = []
    for r in d7["losses"]:
        rows.append(summarize_run(r, "loss"))
    for r in d7["same_family_contrasts"]:
        rows.append(summarize_run(r, "contrast"))
    for r in dn:
        rows.append(summarize_run(r, "nearmiss9"))
    (OUT / "audit_runs.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    cols = ["tag", "case", "seed", "trial_n", "v1_n", "phase2_mode", "gap_pp_1b", "gate_ok_1b", "p1b_next_len", "p1b_next_src", "guard_ok_1b", "t_done", "idle_to_work_deadline_s", "excess_mm", "slp_gain_mm"]
    print("\t".join(cols))
    for x in rows:
        print("\t".join(str(x.get(c)) for c in cols))
    print()
    for x in rows:
        tw = x["track_w_ran"]
        print(x["tag"], x["case"], x["seed"], "TrackW:", [(w["sym"], w["unroll"], w["pincap"], w["pincap2"]) for w in tw])
        for p in x["p3"]:
            print("    ", p["t"], p["ev"], p["src"], p["before"], "->", p["after"], p["sec"])


if __name__ == "__main__":
    sys.exit(main())
