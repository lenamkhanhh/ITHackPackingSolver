"""Draw a layout: python bench/xp/draw.py input.json layout.json out.png [title]"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Polygon  # noqa: E402

data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
out = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8-sig"))
title = sys.argv[4] if len(sys.argv) > 4 else Path(sys.argv[2]).stem
types = {p["id"]: p for p in data["pieces"]}
fig, ax = plt.subplots(figsize=(16, 4.6))
ax.add_patch(plt.Rectangle((0, 0), data["L"], data["W"], fc="#fafafa", ec="k", lw=1))
cmap = plt.get_cmap("tab20")
ids = sorted({p["set_id"] for p in out["placements"]})
for pl in out["placements"]:
    p = types[pl["piece_id"]]
    c = cmap(ids.index(pl["set_id"]) % 20)
    if "radius" in p:
        ax.add_patch(Circle(pl["center"], float(p["radius"]), fc=c, ec="k", lw=0.2))
    else:
        ax.add_patch(Polygon(pl["vertices"], closed=True, fc=c, ec="k", lw=0.2, alpha=0.85))
ax.set_xlim(-30, data["L"] + 30)
ax.set_ylim(-30, data["W"] + 30)
ax.set_aspect("equal")
ax.set_title(f"{title}: n={len(ids)} kits")
ax.axis("off")
fig.savefig(sys.argv[3], dpi=100, bbox_inches="tight")
