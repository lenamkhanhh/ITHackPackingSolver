"""Run the V3 NFP-BLF branch alone on every frame-triggered case: python bench/xp/blf_sweep.py seconds out.jsonl"""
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

sec = float(sys.argv[1])
out = Path(sys.argv[2])
done = set()
if out.exists():
    done = {json.loads(l)["case_id"] for l in out.read_text().splitlines() if l.strip()}
rows = list(csv.DictReader(open(REPO / "results/landscape/cases.csv", encoding="utf-8")))
lay_dir = out.parent / (out.stem + "_layouts")
lay_dir.mkdir(parents=True, exist_ok=True)
for r in rows:
    if r["case_id"] in done:
        continue
    data = json.loads((REPO / r["path"]).read_text(encoding="utf-8-sig"))
    if nfpblf.frame_type(data) is None:
        continue
    best = {}
    t0 = time.perf_counter()

    def keep(lay, n):
        best.update(lay=lay, n=n, t=round(time.perf_counter() - t0, 1))

    n = nfpblf.solve(data, sec, keep, log=lambda *a: None)
    rec = dict(case_id=r["case_id"], group=r["group"], blf=n, t_best=best.get("t"), H=int(r["H"]),
               best_other=r["best_other"], best_src=r["best_other_src"])
    if best:
        v = check(data, best["lay"])
        a = margin_audit(data, best["lay"], required=1.0001)
        rec.update(valid=v["valid"], n_checked=v["n"], margin=a["margin_ok"], gap=a.get("minimum_gap_lower_bound_mm"))
        (lay_dir / f"{r['case_id']}.json").write_text(json.dumps(best["lay"]))
    with out.open("a") as fh:
        fh.write(json.dumps(rec) + "\n")
    print(json.dumps(rec), flush=True)
