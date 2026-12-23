"""Phan 2: 90 dong sat mep (summary) + Mode B (13 thua / 7 thang) + lib Flat o phase2_done."""
from __future__ import annotations

import collections
import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DIAG = ROOT / "docs" / "wp21_gha_diagnostics"


def load(n):
    return json.loads((DIAG / n).read_text(encoding="utf-8"))


s = load("btc60_nearmiss_summary.json")
rows = s["rows"]
print("== 90 rows by suite", collections.Counter(r["suite"] for r in rows))
print("== phase2_mode (all 90)", collections.Counter(r["phase2_mode"] for r in rows))
print("== done_reason", collections.Counter(r["done_reason"] for r in rows))
for lim in (5, 10, 20, 50, 100):
    sel = [r for r in rows if r["excess_mm"] <= lim]
    print(f"<= {lim} mm: n={len(sel)} modes={dict(collections.Counter(r['phase2_mode'] for r in sel))} suites={dict(collections.Counter(r['suite'] for r in sel))} dn<0={sum(1 for r in sel if r['dn']<0)}")
sel = [r for r in rows if r["excess_mm"] <= 20]
print("== 16 rows <=20 mm")
for r in sorted(sel, key=lambda r: r["excess_mm"]):
    gap = (max(r["p1_rho"] or 0, r["p2_rho"] or 0) - r["flat_rho"]) * 100
    print(r["suite"][:8], r["case_id"].split("__")[-1], r["seed"], "n", r["trial_n"], "v1", r["v1_n"], "ex", r["excess_mm"], r["phase2_mode"], "gap_pp_final", round(gap, 2), "last_adopt", r["last_adopt"])
print("== dn (trial_n - v1_n) over the 90 near-miss rows:", collections.Counter(r["dn"] for r in rows))
# how many of 90 would be +1 n if excess<=X converted (n+1 on those with dn==0 => wins that add nothing vs V1 but gain pp)
print("== distinct families in <=20 mm:", sorted({r['case_id'].split('__')[-1].rsplit('_',1)[0] for r in sel}))
fam = collections.defaultdict(list)
for r in rows:
    fam[r["case_id"].split("__")[-1].rsplit("_", 1)[0]].append(r["excess_mm"])
print("== families w/ any near-miss in 90 rows:", len(fam))

m = load("modeB_diagnostics.json")
print("\n== MODE B")
for grp in ("modeB_wins", "modeB_losses"):
    print("--", grp)
    for r in m[grp]:
        gap = (max(r["p1_rho"] or 0, r["p2_rho"] or 0) - r["flat_rho"]) * 100
        print(r["case_id"].replace("modeB_wp21_cleanfix__", ""), "base", r["base_n"], "trial", r["trial_n"], "dp", round(r["dp"], 2), r["phase2_mode"], "flat", r["flat_rho"], "p1", r["p1_rho"], "p2", r["p2_rho"], "gap_pp", round(gap, 2), "next", r["best_next_len"], "trackW", len(r["track_w_events"]))
        for e in r["track_w_events"]:
            print("      TW", e.get("sym"), e.get("target_n"), e.get("k"), "unroll", e.get("unroll_len"), "pin", e.get("pincap_len"), e.get("pincap2_len"))
cnt = collections.Counter((grp, r["phase2_mode"]) for grp in ("modeB_wins", "modeB_losses") for r in m[grp])
print(cnt)
