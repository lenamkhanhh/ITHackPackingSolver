"""Summarize probe JSONL rows: per (strip, arm) mean gain over seeds, validity, and the Go/No-Go counters.

    python experiments/wp23_opus_rust/probes/summarize.py <rows.jsonl> [<rows.jsonl> ...] [--tag TAG]
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--tag", action="append", default=None)
    ap.add_argument("--json", default="", help="also write the summary as JSON here")
    ap.add_argument("--md", default="", help="also write a markdown table here")
    args = ap.parse_args()
    rows = []
    for f in args.files:
        for line in Path(f).read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if args.tag is None or r.get("tag") in args.tag:
                    rows.append(r)
    by: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in rows:
        by[(r["strip"], r["arm"])].append(r)
    strips = sorted({r["strip"] for r in rows})
    arms = list(dict.fromkeys(r["arm"] for r in rows))
    summary: dict[str, dict] = {}
    print(f"{'strip':<28}{'ext_in':>10}{'excess':>9}  " + "".join(f"{a[:18]:>20}" for a in arms))
    for s in strips:
        any_r = next(r for r in rows if r["strip"] == s)
        excess = any_r["extent_in"] - any_r["L"]
        cells = []
        for a in arms:
            rs = by.get((s, a), [])
            if not rs:
                cells.append(f"{'-':>20}")
                continue
            g = [r["gain_mm"] for r in rs]
            ok = all(r.get("valid", True) and r.get("margin_ok", True) and r.get("never_longer", True) for r in rs if r.get("returned", True) is not False)
            fits = sum(1 for r in rs if r.get("fits_L"))
            cells.append(f"{mean(g):>9.2f} [{min(g):.1f},{max(g):.1f}]{'' if ok else '!'}{('*' * fits)}".rjust(20))
            summary.setdefault(a, {}).setdefault(s, {"gains": g, "ok": ok, "fits": fits, "excess": excess})
        print(f"{s:<28}{any_r['extent_in']:>10.2f}{excess:>9.2f}  " + "".join(cells))
    print("\n(mean gain mm over seeds [min,max]; '!' = a graded output failed checker/margin/never-longer; '*' = fits L)")
    print(f"\n{'arm':<22}{'mean':>8}{'>=10mm':>8}{'>=25mm':>8}{'fits':>6}{'all_ok':>8}{'n':>5}")
    for a in arms:
        per = summary.get(a, {})
        g_all = [x for v in per.values() for x in v["gains"]]
        n_strips = len(per)
        ge10 = sum(1 for v in per.values() if mean(v["gains"]) >= 10.0)
        ge25 = sum(1 for v in per.values() if mean(v["gains"]) >= 25.0)
        fits = sum(v["fits"] for v in per.values())
        all_ok = all(v["ok"] for v in per.values())
        print(f"{a:<22}{mean(g_all) if g_all else 0:>8.2f}{f'{ge10}/{n_strips}':>8}{f'{ge25}/{n_strips}':>8}{fits:>6}{str(all_ok):>8}{len(g_all):>5}")
    if args.json:
        Path(args.json).write_text(json.dumps(summary, indent=1), encoding="utf-8")
    if args.md:
        lines = ["| Strip (N+1) | In (mm) | Over L | " + " | ".join(f"`{a}`" for a in arms) + " |",
                 "|---|---:|---:|" + "---:|" * len(arms)]
        for s in strips:
            any_r = next(r for r in rows if r["strip"] == s)
            cells = []
            for a in arms:
                v = summary.get(a, {}).get(s)
                if v is None:
                    cells.append("–")
                    continue
                n = len(v["gains"])
                cells.append(f"{mean(v['gains']):.1f}" + (f" ✅{v['fits']}/{n}" if v["fits"] else "") + ("" if v["ok"] else " ⚠"))
            lines.append(f"| `{s.split('_s')[0]}` ({any_r['target_n']}) | {any_r['extent_in']:.1f} | +{any_r['extent_in'] - any_r['L']:.1f} | " + " | ".join(cells) + " |")
        tot = []
        for a in arms:
            per = summary.get(a, {})
            g_all = [x for v in per.values() for x in v["gains"]]
            ge10 = sum(1 for v in per.values() if mean(v["gains"]) >= 10.0)
            tot.append(f"**{mean(g_all):.1f}** ({ge10}/{len(per)} ≥10)")
        lines.append("| **Mean** | | | " + " | ".join(tot) + " |")
        Path(args.md).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
