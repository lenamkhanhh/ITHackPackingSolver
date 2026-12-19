"""Run the V3 NFP-BLF branch on several cases and validate: python bench/xp/try_blf.py seconds case_id..."""
import csv
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "experiments/hybrid_v3/src"), str(REPO / "experiments/hybrid_v1/frozen/checker"),
                str(REPO / "experiments/hybrid_v1/frozen/solver")]
import nfpblf  # noqa: E402
from checker import check  # noqa: E402
from safety import margin_audit  # noqa: E402

rows = {r["case_id"]: r for r in csv.DictReader(open(REPO / "results/landscape/cases.csv", encoding="utf-8"))}
sec = float(sys.argv[1])
for cid in sys.argv[2:]:
    r = rows[cid]
    data = json.loads((REPO / r["path"]).read_text(encoding="utf-8-sig"))
    best = {}
    t0 = time.perf_counter()

    def keep(lay, n):
        best.update(lay=lay, n=n, t=round(time.perf_counter() - t0, 1))

    ft = nfpblf.frame_type(data)
    n = nfpblf.solve(data, sec, keep, log=lambda *a: None) if ft is not None else 0
    ok = None
    if best:
        v = check(data, best["lay"])
        a = margin_audit(data, best["lay"], required=1.0001)
        ok = (v["valid"], v["n"], a["margin_ok"])
        out = REPO / "bench/work/img" / f"blf_{cid}.json"
        out.write_text(json.dumps(best["lay"]))
    print(f"{cid:28s} frame={ft} blf={n} at {best.get('t')}s check={ok} | V1={r['H']} best_other={r['best_other']} ({r['best_other_src']})", flush=True)
