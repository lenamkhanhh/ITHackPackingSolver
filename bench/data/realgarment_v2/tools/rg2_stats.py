#!/usr/bin/env python
"""Numbers for the README comparison table: RealGarment-100 vs Mini Garment v2 vs RealGarment v2.

    python bench/data/realgarment_v2/tools/rg2_stats.py      # prints markdown, writes validation/suite_comparison.json

Read-only on RealGarment-100/ and bench/data/mini_garment/.
"""
from __future__ import annotations

import json
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rg2_common as C  # noqa: E402

sys.path.insert(0, str(C.ROOT / "checker"))
import checker  # noqa: E402


def suite_stats(cases: list[tuple[str, dict]], rotations: Counter | None) -> dict:
    ok, ubs, types, ppk, circles, sheets, vmax = 0, [], [], [], 0, Counter(), 0
    for _, d in cases:
        try:
            checker.parse_instance(d)
            ok += 1
        except checker.InputError:
            pass
        ubs.append(C.compute_ub(d))
        types.append(len(d["pieces"]))
        ppk.append(sum(p["quantity"] for p in d["pieces"]))
        circles += any("radius" in p for p in d["pieces"])
        sheets[(d["L"], d["W"])] += 1
        vmax = max([vmax] + [len(p["vertices"]) for p in d["pieces"] if "vertices" in p])
    return {
        "cases": len(cases), "checker_pass": ok,
        "ub_min": min(ubs), "ub_median": statistics.median(ubs), "ub_max": max(ubs),
        "ub_le_3": sum(u <= 3 for u in ubs), "ub_in_5_35": sum(5 <= u <= 35 for u in ubs),
        "types_max": max(types), "pieces_per_kit": [min(ppk), max(ppk)], "circle_cases": circles,
        "sheets": {f"{L}x{W}": n for (L, W), n in sorted(sheets.items())},
        "widths": sorted({W for (_, W) in sheets}), "lengths": sorted({L for (L, _) in sheets}),
        "rotation": dict(rotations) if rotations is not None else None, "vertices_max": vmax,
    }


def main() -> int:
    rg100 = [(f.name, json.loads(f.read_text(encoding="utf-8"))) for f in sorted((C.ROOT / "RealGarment-100").glob("real_*.json"))]
    mg_rows = [json.loads(x) for x in (C.ROOT / "bench" / "splits" / "mini_garment_manifest.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    mg = [(r["id"], json.loads((C.ROOT / r["file"]).read_text(encoding="utf-8"))) for r in mg_rows]
    man = C.load_manifest()
    v2 = [(r["id"], C.load_case(r)) for r in man["rows"]]
    out = {
        "RealGarment-100": suite_stats(rg100, Counter(d.get("rotation") for _, d in rg100)),
        "Mini Garment v2": suite_stats(mg, None),
        "RealGarment v2": suite_stats(v2, Counter(r["rotation"] for r in man["rows"])),
        "RealGarment v2 families": dict(Counter(r["family"] for r in man["rows"])),
        "RealGarment v2 ratio markers": sum(1 for r in man["rows"] if r.get("ratio")),
        "RealGarment v2 area_ratio_max": max(r["features"]["area_ratio"] for r in man["rows"]),
    }
    (C.DATA_DIR / "validation").mkdir(exist_ok=True)
    (C.DATA_DIR / "validation" / "suite_comparison.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    for k, v in out.items():
        print(k, json.dumps(v))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
