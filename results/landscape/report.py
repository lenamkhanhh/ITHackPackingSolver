"""Figures and an HTML page for the cross-solver landscape (reads cases.csv, families.csv).

    python results/landscape/report.py [--runs bench/work/runs/<run> ...]

--runs adds layouts from local runs (rows.jsonl + layouts/<case>.json) to the worst-case gallery.
"""
from __future__ import annotations

import argparse
import base64
import csv
import html
import io
import json
import math
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Polygon as MPoly  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SOURCES = ["G2", "VinhTg", "Minh", "Thanh96", "Thanh8", "dpvinh", "Vinh_HV72"]


def rows():
    return list(csv.DictReader(open(HERE / "cases.csv", encoding="utf-8")))


def fams():
    return list(csv.DictReader(open(HERE / "families.csv", encoding="utf-8")))


def png(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def save(fig, name):
    fig.savefig(HERE / name, dpi=110, bbox_inches="tight")


def fig_families(fr):
    fr = sorted(fr, key=lambda r: float(r["H_cov"]))
    labels = [r["group"] for r in fr]
    h = [float(r["H_cov"]) for r in fr]
    b = [float(r["best_cov"]) if r["best_cov"] else float("nan") for r in fr]
    l2 = [int(r["loss2"]) for r in fr]
    l1 = [int(r["loss1"]) - int(r["loss2"]) for r in fr]
    w1 = [int(r["win1"]) for r in fr]
    n = [int(r["cases"]) for r in fr]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 11), sharey=True, gridspec_kw={"width_ratios": [1.2, 1]})
    y = range(len(fr))
    a1.barh([i + 0.2 for i in y], h, height=0.4, color="#2f6db5", label="V1 (ours)")
    a1.barh([i - 0.2 for i in y], b, height=0.4, color="#e08a2c", label="best other, per case")
    a1.set_yticks(list(y))
    a1.set_yticklabels([f"{lab} ({k})" for lab, k in zip(labels, n)], fontsize=8)
    a1.set_xlabel("mean coverage per case (%)")
    a1.legend(loc="lower right", fontsize=8)
    a1.set_title("Coverage by family")
    a2.barh(y, [100 * x / k for x, k in zip(l2, n)], color="#c0392b", label="V1 loses >= 2 kits")
    a2.barh(y, [100 * x / k for x, k in zip(l1, n)], left=[100 * x / k for x, k in zip(l2, n)], color="#f1a9a0", label="V1 loses 1 kit")
    a2.barh(y, [-100 * x / k for x, k in zip(w1, n)], color="#6fbf73", label="V1 wins >= 1 kit")
    a2.axvline(0, color="k", lw=0.6)
    a2.set_xlabel("% of cases with a comparison (wins left, losses right)")
    a2.legend(loc="lower right", fontsize=8)
    a2.set_title("Per-case result against the best other source")
    fig.tight_layout()
    save(fig, "fig_families.png")
    return png(fig)


def fig_scatter(rs):
    fig, ax = plt.subplots(figsize=(9, 6))
    col = {"BTC1000": "#333333", "BoundStress-1000": "#c0392b", "Syn-Morph-1000": "#2f6db5", "Syn-Adv-2000": "#e08a2c", "Syn-Disk-100": "#6fbf73"}
    for part, c in col.items():
        sub = [r for r in rs if r["part"] == part and r["best_other"] != ""]
        xs = [int(r["best_other"]) for r in sub]
        ys = [float(r["rel_deficit"]) * 100 for r in sub]
        ax.scatter(xs, ys, s=8, alpha=0.5, color=c, label=part)
    ax.axhline(0, color="k", lw=0.6)
    ax.set_xscale("log")
    ax.set_xlabel("best other n (kits, log)")
    ax.set_ylabel("relative deficit of V1 (%)  [> 0 means V1 worse]")
    ax.set_ylim(-40, 40)
    ax.legend(fontsize=8)
    ax.set_title("Where V1 loses: small-n cases lose the most per kit")
    save(fig, "fig_scatter.png")
    return png(fig)


def draw_pieces(ax, data, title):
    """One kit, each piece type once, laid out in a row (shape thumbnails)."""
    x = 0.0
    gap = 20.0
    hmax = 0.0
    for p in data["pieces"]:
        if "radius" in p:
            r = float(p["radius"])
            ax.add_patch(Circle((x + r, r), r, fc="#9ecae1", ec="#08519c", lw=0.6))
            w, h = 2 * r, 2 * r
        else:
            v = p["vertices"]
            xs = [q[0] for q in v]
            ys = [q[1] for q in v]
            mx, my = min(xs), min(ys)
            pts = [(q[0] - mx + x, q[1] - my) for q in v]
            ax.add_patch(MPoly(pts, closed=True, fc="#fdd0a2", ec="#a63603", lw=0.6))
            w, h = max(xs) - mx, max(ys) - my
        ax.text(x + w / 2, -0.08 * max(h, 50), f"x{p['quantity']}", ha="center", va="top", fontsize=6)
        x += w + gap
        hmax = max(hmax, h)
    ax.set_xlim(-gap, x)
    ax.set_ylim(-0.25 * hmax, hmax * 1.05)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(title, fontsize=8)


def draw_layout(ax, data, out, title):
    types = {p["id"]: p for p in data["pieces"]}
    ax.add_patch(plt.Rectangle((0, 0), data["L"], data["W"], fc="#f7f7f7", ec="k", lw=0.8))
    cmap = plt.get_cmap("tab20")
    for pl in out.get("placements", []):
        p = types[pl["piece_id"]]
        c = cmap(hash(pl["piece_id"]) % 20)
        if "radius" in p:
            cx, cy = pl.get("center") or pl.get("vertices", [[0, 0]])[0]
            ax.add_patch(Circle((cx, cy), float(p["radius"]), fc=c, ec="k", lw=0.15))
        else:
            ax.add_patch(MPoly(pl["vertices"], closed=True, fc=c, ec="k", lw=0.15))
    ax.set_xlim(-20, data["L"] + 20)
    ax.set_ylim(-20, data["W"] + 20)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(title, fontsize=8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", nargs="*", default=[])
    ap.add_argument("--top", type=int, default=40)
    args = ap.parse_args()
    rs = rows()
    fr = fams()
    img_f = fig_families(fr)
    img_s = fig_scatter(rs)
    local = {}
    for run in args.runs:
        run = Path(run)
        for line in (run / "rows.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            lay = run / "layouts" / f"{r['case_id']}.json"
            if lay.exists():
                local.setdefault(r["case_id"], []).append((run.name, r, lay))
    worst = [r for r in rs if r["deficit"] != "" and not (r["part"] == "BTC1000" and r["split"] == "locked")]
    worst.sort(key=lambda r: (-float(r["rel_deficit"]), -int(r["deficit"])))
    cards = []
    for r in worst[: args.top]:
        data = json.loads((ROOT / r["path"]).read_text(encoding="utf-8-sig"))
        panels = 1 + min(2, len(local.get(r["case_id"], [])))
        fig, axes = plt.subplots(1, panels, figsize=(4 + 5 * (panels - 1), 2.6), squeeze=False)
        draw_pieces(axes[0][0], data, f"{r['case_id']}: one kit ({r['npk']} pieces, {r['types']} types)")
        for i, (name, lr, lay) in enumerate(local.get(r["case_id"], [])[:2]):
            draw_layout(axes[0][i + 1], data, json.loads(lay.read_text(encoding="utf-8")), f"{name}: n={lr.get('n')} ({lr.get('status')})")
        img = png(fig)
        others = ", ".join(f"{s}={r[s]}" for s in SOURCES if r[s] != "")
        cards.append(f"""<div class=card><h3>{html.escape(r['case_id'])} <small>{html.escape(r['group'])}</small></h3>
<p>V1 <b>{r['H']}</b> · best other <b>{r['best_other']}</b> ({html.escape(r['best_other_src'])}) · deficit {r['deficit']} ({100*float(r['rel_deficit']):.1f}%) ·
area bound {r['ub']}, gap bound {r['ub_gap']} · V1 winner {r['H_winner']} (block {r['H_block']} with {r['H_block_cpu']} CPU, tile {r['H_tile']})</p>
<p class=small>{html.escape(others)} · max vertices {r['max_vertices']}, hull fill {r['hull_fill']}, max aspect {r['max_aspect']}, area ratio {r['area_ratio']}</p>
<img src="data:image/png;base64,{img}"></div>""")
    ftab = "".join(
        f"<tr><td>{html.escape(f['group'])}</td><td>{f['cases']}</td><td>{f['H_cov']}</td><td>{f['best_cov']}</td>"
        f"<td>{f['loss1']}</td><td>{f['loss2']}</td><td>{f['win1']}</td><td>{f['kits_lost']}</td><td>{f['kits_won']}</td>"
        f"<td>{100*float(f['worst_rel']):.1f}%</td><td>{f['ext_loss2']}</td><td>{html.escape(f['sources'])}</td></tr>"
        for f in sorted(fr, key=lambda f: -int(f["loss2"]) * 1000 - int(f["kits_lost"])))
    page = f"""<!doctype html><meta charset=utf-8><title>BOLT landscape</title>
<style>body{{font-family:system-ui,sans-serif;margin:24px;max-width:1500px}} table{{border-collapse:collapse;font-size:12px}}
td,th{{border:1px solid #ccc;padding:3px 6px;text-align:right}} td:first-child{{text-align:left}} .card{{border:1px solid #ddd;margin:10px 0;padding:8px}}
.small{{color:#555;font-size:12px}} img{{max-width:100%}}</style>
<h1>V1 against every stored result, 5,010 cases</h1>
<p>Best other = highest valid n per case among G2 (ours, older), VinhTg TileSqueeze 18/12, Minh v16 (MIN31, REF33, 100 practice),
Thanh Nest9.6 and v8, dpvinh, Vinh HV72. Syn-* families only have G2 and a few Minh/Vinh runs, so they are under-covered.</p>
<img src="data:image/png;base64,{img_f}"><img src="data:image/png;base64,{img_s}">
<h2>Families</h2><table><tr><th>family</th><th>cases</th><th>V1 %</th><th>best %</th><th>lose ≥1</th><th>lose ≥2</th><th>win ≥1</th>
<th>kits lost</th><th>kits won</th><th>worst rel.</th><th>lose ≥2 vs other teams</th><th>sources</th></tr>{ftab}</table>
<h2>Worst {args.top} cases by relative deficit</h2>{''.join(cards)}"""
    (HERE / "report.html").write_text(page, encoding="utf-8")
    print("wrote", HERE / "report.html")


if __name__ == "__main__":
    main()
