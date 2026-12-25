"""Generate the synthetic W > L Stage-1 case `w_gt_l_1450x6000.json`.

Source: RealGarment v2 case `rg2_017_rg_shirt_short_sleeve_XS_rotZ` (L=6000, W=1450), the `w_gt_l_rot` job of the
`finals_smoke` suite (`experiments/wallpaper_router/build_wp21_configs.py`). The transform is a copy of
`finals_smoke_runner.make_w_gt_l_problem`: swap L/W and map vertices (x, y) -> (-y, x), which is the exact inverse
of `rotate_instance_w_gt_l` (so the wrapper has to rotate it back to L=6000 x W=1450 before solving).

Run: python experiments/lattice_bitgrid/cases/make_cases.py
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
SOURCE = REPO_ROOT / "bench" / "data" / "realgarment_v2" / "rg2_017_rg_shirt_short_sleeve_XS_rotZ.json"
TARGET = HERE / "w_gt_l_1450x6000.json"


def make_w_gt_l_problem(orig: dict[str, Any]) -> dict[str, Any]:
    """Copy of finals_smoke_runner.make_w_gt_l_problem."""
    out = copy.deepcopy(orig)
    out["L"], out["W"] = orig["W"], orig["L"]
    for p in out.get("pieces", []):
        if "vertices" in p:
            p["vertices"] = [[-float(y), float(x)] for x, y in p["vertices"]]
    return out


def main() -> int:
    orig = json.loads(SOURCE.read_text(encoding="utf-8-sig"))
    out = make_w_gt_l_problem(orig)
    assert (out["L"], out["W"]) == (1450, 6000), (out["L"], out["W"])
    TARGET.write_text(json.dumps(out, allow_nan=False), encoding="utf-8")
    print(f"wrote {TARGET} (L={out['L']}, W={out['W']}, rotation={out.get('rotation')})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
