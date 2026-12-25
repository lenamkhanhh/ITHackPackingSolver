"""Write a copy of a case with a longer strip (L * scale), for N+1 warm-start probes. Read-only on the input.

    python experiments/lattice_bitgrid/probe/make_ext_case.py INPUT.json OUT.json --scale 1.1
"""
import argparse
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("input", type=Path)
ap.add_argument("out", type=Path)
ap.add_argument("--scale", type=float, default=1.1)
ap.add_argument("--w-trim", type=float, default=0.0, help="mm removed from W (slack for a sparrow squeeze)")
a = ap.parse_args()
d = json.loads(a.input.read_text(encoding="utf-8"))
d["L"] = round(float(d["L"]) * a.scale, 3)
d["W"] = round(float(d["W"]) - a.w_trim, 3)
a.out.parent.mkdir(parents=True, exist_ok=True)
a.out.write_text(json.dumps(d), encoding="utf-8")
print(a.out, d["L"])
