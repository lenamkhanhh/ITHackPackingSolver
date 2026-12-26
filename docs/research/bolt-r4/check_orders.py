"""Coverage smoke, NOT an end-to-end solver benchmark.
Take the 8-body diagnostic + a fixed simple shelf for remaining pieces and sizes.
Read the repository's immutable checker and round-trip complete official-format orders in RAM.
"""
from pathlib import Path
import sys,tempfile
from copy import deepcopy
from itertools import product
from bands import np,ROOT,REPO,json,subprocess,csv,readcase,SIZES
from evidence import GEO,writecsv
from orbits import canon,diverse_prefix,prefix4,catalog

def modules(folder):
    package=Path(folder)/"reference_core"
    (package/"nesting").mkdir(parents=True)
    for f in ["schema.py","checker.py","nesting/bundle_split.py"]:
        sha=GEO+":finals_core/"+f
        raw=subprocess.check_output(["git","-C",str(REPO),"show",sha])
        (package/f).write_bytes(raw)
    (package/"__init__.py").touch()
    (package/"nesting"/"__init__.py").touch()
    sys.path.insert(0,str(folder))
    try:
        from reference_core import schema,checker
        from reference_core.nesting.bundle_split import phase_variants
    finally:sys.path.pop(0)
    return schema,checker,phase_variants
def check_orbits(model):
    count=0
    for k in product(range(9),repeat=4):
        if sum(k)==0 or sum(k)>8:continue
        kk={s:x for s,x in zip(SIZES,k) if x}
        got=[tuple(z.get(s,0) for s in SIZES) for z in model(kk,4)]
        assert got==prefix4(k)
        v=diverse_prefix(k)
        assert len({canon(k,r) for r in v})==len(v)==min(4,len(catalog(k)))
        assert canon(k,k) in v
        count+=1
    return count

def marker(roles,inst,W,mid,body=None,paths=None):
    placed=[]; x=.1; remaining=[]
    copied={} if not body else dict(zip(map(tuple,body),paths))
    for si,s in enumerate(roles,1):
        for p in inst["pieces"]:
            if p["size"]!=s:continue
            key=(s,p["id"]);local=np.asarray(p["vertices"],float)
            raw=local-local.min(axis=0)
            copies=p["quantity"]
            if key in copied:
                current=np.asarray(copied.pop(key),float)
                assert np.abs(current-raw-(current[0]-raw[0])).max()<1e-6
                placed.append((si,key,current));copies-=1
            remaining.extend([(si,key,raw) for _ in range(copies)])
    if copied:raise ValueError("missing piece")
    if placed:x+=max(p[:,0].max() for i,k,p in placed)
    y=.05;span=0.
    for si,key,p in sorted(remaining,key=lambda z:-z[2][:,0].max()):
        a,b=p.max(axis=0)
        if y+b>W-.05:x+=span+.1;y=.05;span=0.
        placed.append((si,key,p+[x,y]))
        span=max(span,a);y+=b+.1
    return [dict(marker_id=mid,set_id=si,piece_id=k[1],size=k[0],vertices=p.tolist()) for si,k,p in placed]
def doc(inst,rec,pts):
    sizes=rec["rec"]["pair"].split("+")
    demand=dict(inst["order"])
    n=min(demand[s] for s in sizes)
    for s in sizes:demand[s]-=n
    layouts=[(sizes,n)]+[([s],q) for s,q in demand.items() if q>0]
    doc=dict(markers=[],placements=[])
    for j,(roles,num) in enumerate(layouts,1):
        full,ex=divmod(num,50)
        doc["markers"].append(dict(marker_id=j,spreads=[50]*full+([ex] if ex else [])))
        doc["placements"].extend(marker(roles,inst,inst["W"],j,rec["parts"] if j==1 else None,pts if j==1 else None))
    return json.loads(json.dumps(doc,allow_nan=False))
def smoke():
    tmp=ROOT/"tmp"; tmp.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tmp) as td:
        schema,checker,variants=modules(td)
        print("variants",check_orbits(variants))
        cases=dict(readcase())
        layouts=json.loads((ROOT/"layouts.json").read_text(encoding="utf8"))
        repair=json.loads((ROOT/"repairs.json").read_text(encoding="utf8"))
        by={(z["audit"]["case"],z["audit"]["pair"]):z["points"] for z in repair}
        rows=[]
        for rec in layouts:
            name=rec["rec"]["case"];pair=rec["rec"]["pair"]
            inp=cases[name]
            problem=schema.load_instance(inp,name)
            cap=schema.Limits(50,6,8000)
            for phase,pts in [("band",rec["old"]),("seam",rec["new"]),("compact",rec["compact"]),("retained",by.get((name,pair),rec["compact"]))]:
                full=doc(inp,rec,pts)
                out=checker.check_solution(problem,full,"one_way",cap,strict=True)
                assert out.ok,(name,pair,phase,out.violations[:3])
                m=out.metrics
                assert all(checker.check_solution(problem,full,mode,cap,strict=True).ok for mode in ("bundle_one_way","free_180"))
                damaged=deepcopy(full)
                damaged["placements"].pop()
                bad=checker.check_solution(problem,damaged,"one_way",cap,strict=True)
                assert not bad.ok and all(e.code!="internal" for e in bad.violations)
                rows.append(dict(case=name,pair=pair,stage=phase,sets=sum(inp["order"].values()),pieces_in_marker=sum(p["marker_id"]==1 for p in full["placements"]),
                                 checked_layers=m["markers"][0]["plies"],valid=int(out.ok),reject_missing=int(not bad.ok),
                                 length_m=m["markers"][0]["length_m"],order_m=m["fabric_area_mm2"]/inp["W"]/1000.))
            score=[r["order_m"] for r in rows[-4:]]
            assert all(a>=b-1e-6 for a,b in zip(score,score[1:]))
            print(name,pair,round(score[0]-score[3],4))
        print("functional",len(rows),"one-way documents, incl. duplicate checkpoints. Other modes and missing-piece checks passed.")
        writecsv("sanity.csv",rows)
if __name__=="__main__":smoke()
