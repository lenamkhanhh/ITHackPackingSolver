import csv
import json
import os
from pathlib import Path
from statistics import mean

root = Path("results")
root.mkdir(exist_ok=True)
names = ("case", "valid", "eta_pct", "fabric_m", "wall_s", "timeout")
rows = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.glob("*/result.json"))]
with (root / "summary.csv").open("w", encoding="utf-8", newline="") as stream:
    writer = csv.DictWriter(stream, names, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
passed = [row for row in rows if row["valid"] and not row["timeout"] and row["wall_s"] <= 300]
with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
    print(f"## Vinh5 · {len(passed)}/5 valid within 300 s", file=stream)
    efficiencies = [row["eta_pct"] for row in passed if row["eta_pct"] is not None]
    if efficiencies:
        eta_all = 100 * sum(r["order_area_mm2"] for r in passed) / sum(r["fabric_area_mm2"] for r in passed)
        print(f"Area-weighted efficiency: {eta_all:.4f}%", file=stream)

        print(f"Mean efficiency for valid runs: {mean(efficiencies):.3f}%", file=stream)
    print("| " + " | ".join(names) + " |", file=stream)
    print("|" + " --- |" * len(names), file=stream)
    for row in rows:
        print("| " + " | ".join(str(row[name]) for name in names) + " |", file=stream)
if len(passed) != 5:
    raise SystemExit(1)
