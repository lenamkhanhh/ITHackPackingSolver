"""Local sealed transport. Never invokes a solver locally."""
from pathlib import Path
import sys,os,json,hashlib,ast,time
HERE=Path(__file__).resolve().parent
WORK=HERE.parents[3]
BASE=WORK/"HYBRID_V1_BTC300"
sys.path.insert(0,str(BASE))
import run as original
SHA=lambda b:hashlib.sha256(b).hexdigest()
SAVED=Path.cwd()
tag="phase0-smoke-v3" if sys.argv[1]=="smoke" else "phase0-full-v1"
full=sys.argv[1]!="smoke"
budget=1800 if full else 90
STORE=WORK/"PHASE0_25"
STORE.mkdir(exist_ok=True)
original.HERE=BASE
files,cases=original.package()
cases={r["case_id"]:r for r in cases}
source=files["compare.py"].decode()
for a,b in [("budget=300,","budget="+str(budget)+","),
            ("'--budget','300'","'--budget','"+str(budget)+"'"),
            ("290 if tile else 300",f"{budget*290/300} if tile else {budget}"),
            ("290 if tile else 297.0",f"{budget*290/300} if tile else {budget*297/300}"),
            ("t0+282.5",f"t0+{budget*282.5/300}"),
            ("t0+291.25",f"t0+{budget*291.25/300}"),
            ("if elapsed>300:",f"if elapsed>{budget}:")]:
    assert a in source,a
    source=source.replace(a,b)
files["compare.py"]=source.encode()
name="solver/parity_i1/parity_i1.py"
s=files[name].decode()
for a,b in [("257.5",str(budget*257.5/300)),("267.5",str(budget*267.5/300)),
            ("c1_cap = 150.0",f"c1_cap = {budget*.5}")]:
    assert a in s,a
    s=s.replace(a,b)
files[name]=s.encode()
for f in ["methods.py","worker.py","grade.py","events.py"]:
    files[f]=(HERE/f).read_bytes()
files["gf_free.py"]=(WORK/"wt_bolt_publish/experiments/m1/variants/gf_free.py").read_bytes()
files["analytic.py"]=files["solver/parity_i1/analytic.py"]
files["libfast.so"]=files["solver/parity_i1/libfast.so"]
tile="vinh/algorithms/tile_layout.py"
s=files[tile].decode("utf-8-sig")
s=s.replace("import math\n","import math\nimport json\n")
s=s.replace('    return [tile for tile in tiles if tile is not None]',
"""    for tile in tiles:
        if tile is not None:
            _debug(json.dumps(dict(event="tile_finished", elapsed=perf_counter(),
                                  sets=tile.sets, extent=tile.extent)))
    return [tile for tile in tiles if tile is not None]""")
s=s.replace('        return offsets[-1] + tiles[-1].extent, offsets, variants',
"""        used = offsets[-1] + tiles[-1].extent
        _debug(json.dumps(dict(event="chain", elapsed=perf_counter(), used=used,
                              sets=sum(t.sets for t in tiles),
                              extents=[t.extent for t in tiles], offsets=offsets,
                              variants=variants)))
        return used, offsets, variants""")
files[tile]=s.encode()
hashes={k:SHA(v) for k,v in files.items() if k!="hashes.json" and k!="hvmini_batch.py"}
files["hashes.json"]=json.dumps({k:SHA(v) for k,v in files.items()
                               if k in json.loads(files["hashes.json"])}).encode()
for k,v in files.items():
    if k.endswith(".py"):ast.parse(v.decode("utf-8-sig"),filename=k)
plan=json.loads((HERE/"plan.json").read_bytes())
jobs=plan["jobs"] if full else [j for j in plan["jobs"] if j["case_id"]==plan["cases"][0]["case_id"]]
spec={}
for j in jobs:
    row=dict(j,sha256=cases[j["case_id"]]["sha256"])
    row["budget_s"]=budget
    spec[j["job"]]=row
dest=STORE/tag
dest.mkdir(exist_ok=True)
(dest/"phase_plan.json").write_text(json.dumps(spec,indent=2))
files["payload_hashes.json"]=json.dumps({k:SHA(v) for k,v in files.items()}).encode()
original.h.d=dest
remote=original.remote
remote.D=STORE
sender=(original.OLD/"sender.txt").read_text().replace("branch='bench/multi17-'+tag","branch='codex/'+tag")
exec(sender,remote.__dict__)
if sys.argv[-1]=="--prepare":
    (dest/"MANIFEST.json").write_text(json.dumps(hashes,indent=2))
    print(dest,"PREPARED",len(spec),flush=True)
    raise SystemExit
if full:
    assert (STORE/"SMOKE_PASSED.json").exists(),"Smoke gate required"
    gate=json.loads((STORE/"SMOKE_PASSED.json").read_bytes())
    assert gate["methods_sha256"]==SHA((HERE/"methods.py").read_bytes()),"Changed methods after smoke"
def send(owner):
    selected=list(spec)[original.owners.index(owner)::6]
    if not selected:return
    if (dest/owner).exists():return
    payload=dict(files)
    payload["phase_plan.json"]=json.dumps({k:spec[k] for k in selected}).encode()
    for k in selected:
        cid=spec[k]["case_id"]
        payload["in/"+cid+".json"]=(remote.repo/"bench/data/btc"/(cid+".json")).read_bytes()
    remote.send(owner,tag,selected,payload,
                'python -m pip install --no-deps --target patched *.whl && python -u worker.py @{ matrix.batch }}')
original.par(send,original.owners)
(dest/"DISPATCHED").write_text(json.dumps({"jobs":len(spec),"budget":budget}))
print("DISPATCHED",len(spec),flush=True)
