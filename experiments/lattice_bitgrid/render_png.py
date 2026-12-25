#!/usr/bin/env python
"""Render a solution to PNG for visual diagnosis (Stage 3), colored by piece type.

    python experiments/lattice_bitgrid/render_png.py INPUT.json OUTPUT.json PNG [--by set|piece]

The title shows n complete sets, used length (max x), utilization of the used length and of the sheet.
Read-only on its inputs; writes only the PNG.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def piece_area(p: dict) -> float:
    if p.get("radius"):
        import math
        return math.pi * float(p["radius"]) ** 2
    v = p["vertices"]
    s = 0.0
    for i in range(len(v)):
        x0, y0 = v[i]
        x1, y1 = v[(i + 1) % len(v)]
        s += x0 * y1 - x1 * y0
    return abs(s) / 2.0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("png", type=Path)
    ap.add_argument("--by", choices=["piece", "set"], default="piece")
    ap.add_argument("--title", default="")
    ap.add_argument("--x0", type=float, default=None, help="crop: left x (mm)")
    ap.add_argument("--x1", type=float, default=None, help="crop: right x (mm)")
    ap.add_argument("--dpi", type=int, default=70)
    a = ap.parse_args()

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon, Rectangle

    inp = json.loads(a.input.read_text(encoding="utf-8"))
    sol = json.loads(a.output.read_text(encoding="utf-8"))
    L, W = float(inp["L"]), float(inp["W"])
    pieces = {p["id"]: p for p in inp["pieces"]}
    ids = sorted(pieces, key=lambda k: -piece_area(pieces[k]))
    rank = {k: i for i, k in enumerate(ids)}
    pl = sol.get("placements", [])
    counts: dict[int, dict[str, int]] = {}
    for q in pl:
        counts.setdefault(int(q["set_id"]), {}).setdefault(q["piece_id"], 0)
        counts[int(q["set_id"])][q["piece_id"]] += 1
    need = {k: int(p.get("quantity", 1)) for k, p in pieces.items()}
    n = sum(1 for c in counts.values() if all(c.get(k, 0) >= need[k] for k in need))
    maxx = 0.0
    area = 0.0
    for q in pl:
        p = pieces[q["piece_id"]]
        area += piece_area(p)
        if "center" in q:
            maxx = max(maxx, float(q["center"][0]) + float(p["radius"]))
        else:
            maxx = max(maxx, max(float(v[0]) for v in q["vertices"]))
    x0 = a.x0 if a.x0 is not None else -0.01 * L
    x1 = a.x1 if a.x1 is not None else 1.01 * L
    span = max(x1 - x0, 1.0)
    long_side = 18.0
    fw, fh = (long_side, long_side * W / span) if span >= W else (long_side * span / W, long_side)
    fig, ax = plt.subplots(figsize=(max(fw, 6.0), fh + 1.0))
    ax.add_patch(Rectangle((0, 0), L, W, fill=False, edgecolor="black", linewidth=1.5))
    cmap = plt.get_cmap("tab20")
    for q in pl:
        key = rank[q["piece_id"]] if a.by == "piece" else int(q["set_id"])
        color = cmap(key % 20)
        if "center" in q:
            ax.add_patch(Circle(tuple(q["center"]), float(pieces[q["piece_id"]]["radius"]), facecolor=color,
                                edgecolor="black", linewidth=0.3, alpha=0.85))
        else:
            ax.add_patch(Polygon(q["vertices"], closed=True, facecolor=color, edgecolor="black", linewidth=0.3,
                                 alpha=0.85))
    ax.axvline(maxx, color="red", linewidth=0.8)
    ax.set_xlim(x0, x1)
    ax.set_ylim(-0.02 * W, 1.02 * W)
    ax.set_aspect("equal")
    u_used = area / (maxx * W) if maxx > 0 else 0.0
    u_sheet = area / (L * W)
    ax.set_title(f"{a.title or a.input.stem}  n={n}  max_x={maxx:.0f}/{L:.0f}  "
                 f"density(used)={u_used:.3f}  util(sheet)={u_sheet:.3f}", fontsize=9)
    a.png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.png, dpi=a.dpi, bbox_inches="tight")
    plt.close(fig)
    print(f"{a.png} n={n} max_x={maxx:.1f} density_used={u_used:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
