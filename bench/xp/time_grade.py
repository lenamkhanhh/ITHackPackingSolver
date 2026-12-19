"""Time the frozen checker + margin audit on stored layouts (how expensive is final grading?)."""
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FROZEN = REPO / "experiments" / "hybrid_v1" / "frozen"
sys.path[:0] = [str(FROZEN / "checker"), str(FROZEN / "solver")]
from checker import check_files  # noqa: E402
from safety import margin_audit  # noqa: E402

plan = {json.loads(l)["case_id"]: json.loads(l) for l in open(sys.argv[1], encoding="utf-8")}
for lay in sorted(Path(sys.argv[2]).glob("*.json")):
    case = plan.get(lay.stem)
    if not case:
        continue
    inp = Path(case["path"])
    data = json.loads(inp.read_text(encoding="utf-8-sig"))
    out = json.loads(lay.read_text(encoding="utf-8-sig"))
    t0 = time.perf_counter()
    v = check_files(inp, lay)
    t1 = time.perf_counter()
    a = margin_audit(data, out, required=1.0001)
    t2 = time.perf_counter()
    nv = sum(len(p.get("vertices", [])) * p["quantity"] for p in data["pieces"])
    print(f"{lay.stem:28s} n={v.get('n'):4d} placements={len(out['placements']):5d} kitverts={nv:6d} "
          f"check={t1-t0:6.2f}s margin={t2-t1:6.2f}s ok={v.get('valid')}/{a.get('margin_ok')}")
