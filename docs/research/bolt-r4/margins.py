"""Fixed-pool integer diagnostics on old saved winning ratios. No new nest or geometry solver.
Use FINALS_REPO to change location. Historical lengths are rounded to six decimals in metres.
"""
from bands import csv, json, np, subprocess, SIZES, REF, REPO, ROOT, combinations
from scipy.optimize import milp, Bounds, LinearConstraint
import re, warnings
# HiGHS receives these directly even when scipy only whitelists common flags.
warnings.filterwarnings("ignore",message="Unrecognized options detected.*threads.*",category=RuntimeWarning)
MODES=["one_way","bundle_one_way","free_180"]
def read(path):
    return json.loads(subprocess.check_output(["git","-C",str(REPO),"show",REF+":"+path]))
def data(suffix):
    rows=read("finals_core/results/bench_demo_fast"+suffix+".json")["rows"]
    assert len(rows)==33 and all(x["valid"] and x["strict_ok"] and x["seed"]==0 for x in rows)
    return {(r["case"],r["mode"]):r for r in rows if r["case"]!="dev3-105-pcs"}
def vec(m):
    v=dict(re.findall("([A-Z]+)([0-9]+)",m["ratio"]))
    return tuple(int(v.get(s,0)) for s in SIZES)
def name(q):
    return ".".join(str(v) for v in q)
def feasible(r,source,cross=True):
    pool={}; cap=r["effective_limits"]
    for src in source:
        for mode in (MODES[:MODES.index(r["mode"])+1] if cross else [r["mode"]]):
            for m in src[r["case"],mode]["markers"]:
                x=vec(m)
                if sum(x)<=cap["max_sets"] and m["length_m"]*1000<=cap["max_table_len"]:
                    pool[x]=min(m["length_m"],pool.get(x,1e10))
    return pool
def value(demand,base,extra,limit=None,required=None):
    # Keep original lengths as well when a version using the same ratio is shorter.
    items=[*base.items(),*extra.items()]
    a=np.array([k for k,l in items],int).T
    c=np.array([l for k,l in items])
    u=np.array([min(d//z for d,z in zip(demand,key) if z) for key,_ in items])
    n=len(c); m=len(extra) if limit is not None else 0
    cap=np.r_[u,np.ones(m)]
    low=np.zeros_like(cap)
    if required is not None:low[len(base)+list(extra).index(required)]=1.
    con=[LinearConstraint(np.c_[a,np.zeros((4,m))],demand,demand)]
    if m:
        con+=[LinearConstraint(np.c_[np.zeros((m,n-m)),np.eye(m),-np.diag(u[-m:])],-np.inf,0),
              LinearConstraint(np.r_[np.zeros(n),np.ones(m)],-np.inf,limit)]
    res=milp(np.r_[c,np.zeros(m)],integrality=1,bounds=Bounds(low,cap),constraints=con,
          options={"threads":1,"mip_rel_gap":0.0,"time_limit":1.5})
    if required is not None and res.status==2:return None,None
    assert res.success,res.message
    h=np.rint(res.x[:n]).astype(int)
    assert np.array_equal(a@h,demand)
    assert limit is None or (h[len(base):]>0).sum()<=limit
    assert (h>=0).all()
    return c@h,[(i>=len(base),key,int(h[i]),float(l)) for i,(key,l) in enumerate(items) if h[i]]
def break_even(demand,base,candidate,F):
    # Dinkelbach for a single additional ratio r. All feasible k>=1 compete.
    # At the maximum (F-C(k))/k, the best plan containing r costs exactly F.
    tau=0.
    for _ in range(50):
        ans,path=value(demand,base,{candidate:tau},required=candidate)
        if ans is None:return None
        k=next(h for new,x,h,l in path if new)
        nxt=(F-sum(h*l for new,x,h,l in path if not new))/k
        if abs(nxt-tau)<1e-8:return float(nxt),k
        tau=nxt
    raise AssertionError("did not terminate")

def label(plan):
    return " + ".join(("*" if new else "")+name(key)+"×"+str(q)+"@"+format(l,".6f") for new,key,q,l in plan)
def exp():
    R3=data("_r3")
    old=[data(x) for x in ["","__stress","_v2"]]+[R3]
    orders={n:read("finals_data/"+n+".json")["order"] for n in sorted({n for n,z in R3})}
    rows=[]; examples=[]
    for cross in [False,True]:
        for key,r in sorted(R3.items()):
            n,mode=key
            demand=np.array([orders[n].get(s,0) for s in SIZES],int)
            b=feasible(r,[R3],False)
            add={k:l for k,l in feasible(r,old,cross).items() if l<b.get(k,1e10)-1e-8}
            F,base=value(demand,b,{})
            assert abs(F-r["fabric_m"])<0.001
            a1,p1=value(demand,b,add,1)
            a2,p2=value(demand,b,add,2)
            allc,pt=value(demand,b,add)
            assert all(x+1e-5>=y for x,y in zip([F,a1,a2],[a1,a2,allc]))
            rec=dict(mode_set="compatible" if cross else "same",case=n,mode=mode,W=r["W"],
                old_columns=len(b),new_candidates=len(add),order_mm2=r["order_area_mm2"],before_m=round(F,6),
                gain1_m=round(F-a1,6),gain2_m=round(F-a2,6),gain_all_m=round(F-allc,6),
                starting=label(base),best1=label(p1),best2=label(p2),best_all=label(pt))
            rows.append(rec)
            if cross and a1-a2>.01:
                for new,q,h,l in p2:
                    if not new:continue
                    th=break_even(demand,b,q,F)
                    trials,one=value(demand,b,{q:l})
                    assert th is None or ((l<th[0]-1e-6)==(trials<F-1e-6) or abs(l-th[0])<1e-6)
                    examples.append(dict(case=n,mode=mode,candidate=name(q),L_m=l,
                        threshold_m=round(th[0],6) if th else "NO_COMPLETION",solo_save_m=round(F-trials,6),
                        used_layers=h,both_save_m=round(F-a2,6),base=label(base),after=label(p2)))
        z=[r for r in rows if r["mode_set"]==rec["mode_set"]]
        print(rec["mode_set"],"candidate options",sum(x["new_candidates"] for x in z))
        for cost in ("gain1_m","gain2_m","gain_all_m"):
            print(cost,sum(x[cost]>.01 for x in z),round(sum(x[cost] for x in z),4),
                  round(100*sum(x["order_mm2"] for x in z)/sum((x["before_m"]-x[cost])*1000*x["W"] for x in z),5))
        print("only pairs help",sum(x["gain1_m"]<=.01 and x["gain2_m"]>.01 for x in z))
        print("second helps",sum(x["gain2_m"]-x["gain1_m"]>.01 for x in z))
    for nameout,rs in [("replay.csv",rows),("pairs.csv",examples)]:
        if not rs:continue
        with (ROOT/nameout).open("w",encoding="utf-8-sig",newline="") as f:
            w=csv.DictWriter(f,fieldnames=rs[0]);w.writeheader();w.writerows(rs)
if __name__=="__main__":exp()
