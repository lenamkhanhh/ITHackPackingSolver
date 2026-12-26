import csv
import json
import os
from pathlib import Path
from statistics import mean

root = Path("results")
names = ("case", "valid", "eta_pct", "fabric_m", "wall_s", "timeout")
rows = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.glob("*/result.json"))]
with (root / "summary.csv").open("w", encoding="utf-8", newline="") as stream:
    writer = csv.DictWriter(stream, names, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
passed = [row for row in rows if row["valid"] and row["wall_s"] <= 290]
with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
    print(f"## Smooth10 · {len(passed)}/10 valid within 290 s", file=stream)
    efficiencies = [row["eta_pct"] for row in passed if row["eta_pct"] is not None]
    if efficiencies:
        print(f"Mean efficiency for valid runs: {mean(efficiencies):.3f}%", file=stream)
    print("| " + " | ".join(names) + " |", file=stream)
    print("|" + " --- |" * len(names), file=stream)
    for row in rows:
        print("| " + " | ".join(str(row[name]) for name in names) + " |", file=stream)
if len(passed) != 10:
    raise SystemExit(1)
