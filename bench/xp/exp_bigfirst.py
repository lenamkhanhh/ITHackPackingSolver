"""Experiment: can Sparrow find a dense layout when tiny pieces are left out (placed later)?

    python bench/xp/exp_bigfirst.py <case.json> <n_kits> <explore_s> <compress_s> [tiny_frac]

Builds a strip instance (height W) with n kits of the pieces whose area is >= tiny_frac of the
kit area (default 0.002), runs the Windows Sparrow build with 1 worker and reports the strip length.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXE = REPO / "bench/work/runtime/sparrow_i1.exe"


def shape(p, k=32):
    if "radius" in p:
        r = float(p["radius"]) / math.cos(math.pi / k)
        return [[r * math.cos(2 * math.pi * (j + 0.5) / k), r * math.sin(2 * math.pi * (j + 0.5) / k)] for j in range(k)]
    return [list(map(float, v)) for v in p["vertices"]]


def area(p):
    if "radius" in p:
        return math.pi * float(p["radius"]) ** 2
    v = p["vertices"]
    return abs(sum(v[i][0] * v[(i + 1) % len(v)][1] - v[(i + 1) % len(v)][0] * v[i][1] for i in range(len(v)))) / 2


def main():
    case = Path(sys.argv[1])
    n = int(sys.argv[2])
    e, c = int(sys.argv[3]), int(sys.argv[4])
    frac = float(sys.argv[5]) if len(sys.argv) > 5 else 0.002
    data = json.loads(case.read_text(encoding="utf-8-sig"))
    kit = sum(area(p) * p["quantity"] for p in data["pieces"])
    items = []
    for i, p in enumerate(data["pieces"]):
        if area(p) * p["quantity"] < frac * kit:
            continue
        rot = {"mode": "discrete", "angles": [0.0]} if "radius" in p else {"mode": "continuous"}
        items.append(dict(id=i, orientation={"rotation": rot}, shape={"type": "simple_polygon", "data": shape(p)},
                          min_quality=None, demand=n * int(p["quantity"])))
    doc = dict(name="kit", min_item_separation=1.021, items=items, strip_height=float(data["W"]))
    folder = REPO / "bench/work/tmp" / f"bigfirst_{case.stem}_{n}"
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    (folder / "input.json").write_text(json.dumps(doc))
    t = time.perf_counter()
    with open(folder / "log.txt", "w") as log:
        subprocess.run([str(EXE), "-i", "input.json", "-e", str(e), "-c", str(c), "-s", "1", "--workers", "1"],
                       cwd=folder, stdout=log, stderr=subprocess.STDOUT)
    out = json.loads((folder / "output" / "final_kit.json").read_text())
    sol = out.get("solution", out)
    width = sol.get("strip_width") or sol.get("layout", {}).get("container", {}).get("width")
    print(json.dumps({"case": case.stem, "n": n, "items": [(it["id"], it["demand"]) for it in items], "strip_length": width,
                      "fits": width is not None and width <= data["L"], "seconds": round(time.perf_counter() - t, 1)}))


if __name__ == "__main__":
    main()
