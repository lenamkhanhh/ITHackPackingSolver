"""Summarise E3.json (angle-grid and tilt probes) into E3.md."""
from __future__ import annotations

import json
import os
from collections import defaultdict
from statistics import mean

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
rows = json.load(open(os.path.join(OUT, "E3.json")))
lines: list[str] = ["# E3 build-phase angle grid (Mode Z) and grain tilt (Modes B/S)", ""]

z = [r for r in rows if r.get("part") == "Z"]
if z:
    lines += [
        "## Part Z: discrete build density (40 s, 1 thread per build, seeds 1-2)",
        "",
        "Density = kits x kit area / (length x W); flat uses tile extent, p1/p2 use the period.",
        "",
        "| family | cfg | angles top-3 types | flat | p1 | p2 | best of 3 |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    agg: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in z:
        agg[(r["family"], r["cfg"])].append(r)
    deltas: dict[str, list[float]] = defaultdict(list)
    base_best: dict[str, float] = {}
    for (fam, cfg), rs in sorted(agg.items()):
        def m(key: str) -> float | None:
            v = [x[key] for x in rs if x.get(key) is not None]
            return round(mean(v), 4) if v else None
        flat, p1, p2 = m("flat"), m("p1"), m("p2")
        best = max(v for v in (flat, p1, p2) if v is not None)
        if cfg == "Z0_grid":
            base_best[fam] = best
        lines.append(f"| {fam} | {cfg} | {rs[0]['n_angles_top3']} | {flat} | {p1} | {p2} | {best} |")
    for (fam, cfg), rs in sorted(agg.items()):
        if cfg == "Z0_grid" or fam not in base_best:
            continue
        b = [x for x in z if x["family"] == fam and x["cfg"] == "Z0_grid"]
        for key in ("flat", "p1", "p2"):
            vb = [x[key] for x in b if x.get(key) is not None]
            vc = [x[key] for x in rs if x.get(key) is not None]
            if vb and vc:
                deltas[f"{cfg}:{key}"].append(100.0 * (mean(vc) - mean(vb)))
    lines += ["", "Mean change vs Z0_grid over families (pp of density):", ""]
    lines += ["| cfg:build | mean pp | per family pp |", "|---|---:|---|"]
    for k, v in sorted(deltas.items()):
        lines.append(f"| {k} | {mean(v):+.2f} | {', '.join(f'{x:+.2f}' for x in v)} |")

bs = [r for r in rows if r.get("part") == "BS"]
if bs:
    lines += [
        "",
        "## Part BS: flat build density with grain tilt tolerance (40 s, seeds 1-3)",
        "",
        "| family | mode | tilt deg | sampler x | angles per piece | mean density | best density |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    by_mode: dict[tuple[str, float, int], list[float]] = defaultdict(list)
    base: dict[tuple[str, str], float] = {}
    for r in bs:
        v = [x for x in r["dens"] if x is not None]
        if not v:
            continue
        mu = mean(v)
        sm = int(r.get("samples_mult", 1))
        lines.append(f"| {r['family']} | {r['mode']} | {r['tilt']:.0f} | {sm} | {r['n_angles']} | {mu:.4f} | {max(v):.4f} |")
        if r["tilt"] == 0.0 and sm == 1:
            base[(r["family"], r["mode"])] = mu
    for r in bs:
        v = [x for x in r["dens"] if x is not None]
        key = (r["family"], r["mode"])
        sm = int(r.get("samples_mult", 1))
        if v and key in base and (r["tilt"] > 0.0 or sm > 1):
            by_mode[(r["mode"], r["tilt"], sm)].append(100.0 * (mean(v) - base[key]))
    lines += ["", "| mode | tilt deg | sampler x | mean gain vs tilt 0, x1 (pp) | per family |", "|---|---:|---:|---:|---|"]
    for (mode, tilt, sm), v in sorted(by_mode.items()):
        lines.append(f"| {mode} | {tilt:.0f} | {sm} | {mean(v):+.2f} | {', '.join(f'{x:+.2f}' for x in v)} |")

open(os.path.join(OUT, "E3.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("\n".join(lines))
