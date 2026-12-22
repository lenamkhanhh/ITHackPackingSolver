"""Poll sealed Actions runs and independently recheck smoke gate before full dispatch."""
from pathlib import Path
import sys,json,time
HERE=Path(__file__).resolve().parent
WORK=HERE.parents[3]
sys.path.insert(0,str(WORK/"HYBRID_V1_BTC300"))
import run as original
STORE=WORK/"PHASE0_25"
tag=sys.argv[1]
dest=STORE/tag
original.h.d=dest
records=[]
for owner in original.owners:
    f=dest/owner
    if not f.exists():continue
    meta=json.loads(f.read_bytes())
    runs=original.api(owner,"/actions/runs?head_sha="+meta["commit"])["workflow_runs"]
    if not runs:
        records.append(dict(owner=owner,status="awaiting"))
        continue
    run=next(r for r in runs if r["head_sha"]==meta["commit"])
    meta["run"]=run["id"];f.write_text(json.dumps(meta))
    original.h.collect(owner)
    records.append(dict(owner=owner,id=run["id"],status=run["status"],conclusion=run["conclusion"]))
rows=[json.loads(l) for f in dest.glob("p*/rows.jsonl") for l in f.read_text().splitlines() if l.strip()]
print(json.dumps(dict(status=records,rows=[{k:r[k] for k in ["method","n","valid","wall_s"]} for r in rows])),flush=True)
(dest/"STATUS.json").write_text(json.dumps(records,indent=2))
if tag.startswith("phase0-smoke") and len(rows)==5:
    assert all(r["valid"] and r["n"]>0 for r in rows),rows
    for r in rows:
        if r["method"]!="hybrid":
            path=dest/r["job"]/"events.jsonl"
            assert path.exists()
            ev=[json.loads(l) for l in path.read_text().splitlines()]
            required=dict(continuous_tile="tile",coarse_to_fine="skeleton",columns="column",periodic="periodic")
            assert any(x["stage"]==required[r["method"]] for x in ev),r["method"]
    (STORE/"SMOKE_PASSED.json").write_text(json.dumps(dict(tag=tag,rows=rows,
         methods_sha256=__import__("hashlib").sha256((HERE/"methods.py").read_bytes()).hexdigest()),indent=2))
    print("SMOKE PASSED",flush=True)
