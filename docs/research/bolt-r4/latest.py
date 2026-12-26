"""Frozen 26 Dec afternoon update. Same selection rules, later baseline, no new solver run."""
from margins import *
from bands import Polygon
from blind import select,features
from orbits import canon,diverse_prefix,prefix4
from evidence import writecsv,blob
REV="aca6687b31fbf327af6643283bc50a27e69b669f"
def bench(tag):
    r=blob(REV,"finals_core/results/bench_demo_fast_"+tag+".json")["rows"]
    assert all(x["valid"] and x["strict_ok"] and x["official_ok"] for x in r)
    e=lambda g:100*sum(x["order_area_mm2"] for x in g)/sum(x["fabric_area_mm2"] for x in g)
    a=[x for x in r if x["case"]!="dev3-105-pcs"]
    print(tag,len(r),round(e(r),5),len(a),round(e(a),5),"bundle",round(e([x for x in a if x["mode"]=="bundle_one_way"]),5))
    return {(x["case"],x["mode"]):x for x in a}
def main():
    ref=bench("r31")
    for tag in ["r32_bw","r32_dual","r32_k6","r32_proj"]:bench(tag)
    old=[data(x) for x in ("","__stress","_v2")]+[ref]
    inst={n:read("finals_data/"+n+".json") for n in sorted({n for n,m in ref})}
    ph=[];res=[]
    for key,r in sorted(ref.items()):
        n,mode=key
        if mode=="bundle_one_way":
            for z in r["markers"]:
                q=vec(z)
                ph.append([len(prefix4(q)),len({canon(q,v) for v in prefix4(q)}),len(diverse_prefix(q))])
        d=np.array([inst[n]["order"].get(s,0) for s in SIZES])
        base=feasible(r,[ref],False)
        F,_=value(d,base,{})
        assert abs(F-r["fabric_m"])<.001
        for cross in [False,True]:
            prior=feasible(r,old,cross)
            pool={q:v for q,v in prior.items() if q not in base}
            phi,_=features(inst[n])
            sel=select(d,base,sorted(pool),mode,phi)
            oracle,_=value(d,base,pool,2)
            out=dict(case=n,mode=mode,policy="compatible" if cross else "same",width=r["W"],available=len(pool),oracle=round(F-oracle,6))
            for kind in ["solo","pair"]:
                final,_=value(d,base,{q:pool[q] for q in sel[kind]})
                out[kind]=round(F-final,6)
                out[kind+"_keys"]=" + ".join(map(name,sel[kind]))
            res.append(out)
    print("rotations",len(ph),np.sum(ph,axis=0))
    writecsv("later.csv",res)
    for pol in ["same","compatible"]:
        z=[x for x in res if x["policy"]==pol]
        for kind in ["solo","pair","oracle"]:
            print(pol,kind,round(sum(x[kind] for x in z),5),sum(x[kind]>.01 for x in z))
        ds={n:sum((x["pair"]-x["solo"])*x["width"]/1000 for x in z if x["case"]==n) for n in inst}
        print({n:round(v,3) for n,v in ds.items()})
        print(sum(ds.values()),np.percentile(np.random.default_rng(42).choice(list(ds.values()),(10000,10),replace=True).sum(axis=1),[2.5,97.5]))
if __name__=="__main__":main()
