"""Small, reproducible diagnostics. No benchmark or submissions. No fixture solver calls."""
from bands import REPO,REF,SIZES,np,subprocess,json,csv,ROOT,readcase
from math import gcd
from collections import defaultdict,Counter
FG="e9de5272958568d9b235f4090742974e0d2a37cb"
GEO="dfee529c88a310d747807e82e027b55379110f13"
MODES=("one_way","bundle_one_way","free_180")
def blob(rev,path):
    return json.loads(subprocess.check_output(["git","-C",str(REPO),"show",rev+":"+path]).decode("utf-8-sig"))
def writecsv(path,rows):
    with (ROOT/path).open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def cohorts():
    a=blob(FG,"FinalGarment-100/manifest.json")
    assert len(a)==100 and len(set(x["sha256_16"] for x in a))==100
    assert len({x["source_img_idx"] for x in a})==28
    # Chosen by garment family and panel count only. Keep all siblings on the same side.
    hold={2,5,7,10,12,15,19,21,24,27}
    rows=[]
    for r in a:
        assert gcd(*r["order"].values())%5==0
        x=r["source_img_idx"]
        rows.append({"split":"confirm" if x in hold else "dev","family":x,"id":r["filename"],
           "pieces_per_set":r["pieces_per_set"],"W":r["W"],"gcd":r["gcd"],"type":r["archetype"]})
    for tag in ("dev","confirm"):
        g=[x for x in rows if x["split"]==tag]
        print(tag,len(g),len(set(x["family"] for x in g)),sum(x["pieces_per_set"]>=14 for x in g),
              Counter(x["W"] for x in g),Counter(x["type"] for x in g))
    print("under14",sum(x["pieces_per_set"]<14 for x in rows))
    writecsv("cohorts.csv",rows)
    # Orders for a stress fixture, source geometry and W unchanged. Never included in the official 10.
    extra=[]
    for name,r in readcase():
        d=[r["order"][s] for s in SIZES]
        for quantity in range(1,60):
            u=[d[0]+quantity,d[1]-quantity,d[2],d[3]]
            if min(u)>0 and gcd(*u)==1:break
        assert min(u)>0 and gcd(*u)==1 and sum(u)==sum(d)
        extra.append({"case":name,"original_gcd":gcd(*d),"new_gcd":1,**dict(zip(SIZES,u)),"W":r["W"]})
    writecsv("odd_orders.csv",extra)
def score(rows):
    return sum(x["order_area"] for x in rows)*100/sum(x["W"]*x["fabric_m"]*1000 for x in rows)
def bench():
    a=blob(GEO,"finals_core/results/bench_max_gha_10x3x2.json")
    assert len(a)==len({(r["case"],r["mode"],r["seed"],r["arm"]) for r in a})==120
    assert all(r["cpus"]==4 and r["valid"] and r["official_ok"] and r["code"]==0 for r in a)
    base=[x for x in a if x["arm"]=="theta0"]
    assert len(base)==60 and all(x["theta"]==0 for x in base)
    if (ROOT.parent/"max_rows.json").exists():
        assert a==json.loads((ROOT.parent/"max_rows.json").read_text(encoding="utf-8-sig"))
    area=sum(r["order_area"] for r in base)*.5e-6
    fabric=sum(r["W"]*r["fabric_m"] for r in base)*.5e-3
    g=score(base)
    print("base",g,area,fabric,"seeds",[score([r for r in base if r["seed"]==s]) for s in (0,1)])
    table=[]
    for name,src in readcase():
        rows=[r for r in base if r["case"]==name]
        used=sum(r["W"]*r["fabric_m"] for r in rows)*.5e-3
        waste=used-sum(r["order_area"] for r in rows)*.5e-6
        counts={sum(a["quantity"] for a in src["pieces"] if a["size"]==s) for s in SIZES}
        assert len(counts)==1
        table.append(dict(case=name,W=src["W"],pieces=counts.pop(),qty=sum(src["order"].values()),
           **{m:round(score([r for r in rows if r["mode"]==m]),5) for m in MODES},eta=round(score(rows),5),
           used_m2=round(used,4),waste_m2=round(waste,4),share=round(100*used/fabric,3),
           waste_share=round(100*waste/(fabric-area),3)))
    writecsv("ten.csv",sorted(table,key=lambda x:x["eta"]))
    print("targets",[(target,round((1-g/target)*100,5),round(fabric-area*100/target,3)) for target in (85.5,86,87,88,89)])
    print("figures",[[m,score([r for r in base if r["mode"]==m])] for m in MODES])
def assess():
    src=list(csv.DictReader((ROOT/"blind.csv").open(encoding="utf-8-sig")))
    for config in ("same","compatible"):
        rows=[x for x in src if x["mode_set"]==config]
        agg=defaultdict(dict)
        for x in rows:agg[(x["case"],x["mode"])][x["kind"]]=float(x["gain_m2"])
        names=sorted({x["case"] for x in rows})
        z=np.array([sum(agg[n,m]["pair"]-agg[n,m]["solo"] for m in MODES) for n in names])
        rng=np.random.default_rng(42)
        res=rng.choice(z,(10000,10),replace=True).sum(axis=1)
        print(config,"delta m2",z.sum(),"LOO min,max",(z.sum()-z).min(),(z.sum()-z).max(),
              "CI95",np.percentile(res,[2.5,97.5]),"no44720",z.sum()-z[names.index("44720")])
if __name__=="__main__":cohorts();bench();assess()
