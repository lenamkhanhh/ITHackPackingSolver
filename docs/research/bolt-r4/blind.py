"""Small retrospective selection test. Candidate list from saved ratios, not the live search pool.
Rank without any candidate length before funding two columns. No solver/worker is launched.
"""
from margins import MODES, data, read, SIZES, feasible, name, value
from bands import np, Polygon, ROOT, csv
from collections import defaultdict

def features(inputs):
    W=inputs["W"]
    area=np.array([sum(Polygon(p["vertices"]).area*p["quantity"] for p in inputs["pieces"] if p["size"]==s) for s in SIZES])
    cnt=np.array([sum(p["quantity"] for p in inputs["pieces"] if p["size"]==s) for s in SIZES])
    def phi(q):
        z=np.asarray(q)*area
        metres=z.sum()/W/1000.
        return np.array([1.,1./(1.+metres),cnt@q/100.,*(z/z.sum())]),metres
    def cpu(q):
        return max(5.,min(26.,0.2*(cnt@q)))
    return phi,cpu

def estimate(base,mode,phi,choices):
    # Reconstruct dfee529 Search.LengthModel units, fitted only on the R3 winning markers here.
    mode_bias=dict(zip(MODES,[0.795,0.815,0.825]))
    prior=np.array([1./mode_bias[mode]-.03,.10,.02,0.,0.,0.,0.])
    reg=np.diag([.02]+[.20]*6)
    X=np.stack([phi(q)[0] for q in base])
    y=np.array([v/phi(q)[1] for q,v in base.items()])
    params=prior+np.linalg.solve(X.T@X+reg,X.T@(y-X@prior))
    rms=np.sqrt(np.mean((X@params-y)**2))
    err=max(.004,min(.03,(len(y)*rms+4*.012)/(len(y)+4)))
    return {q:float((phi(q)[0]@params)*phi(q)[1]*(1-.7*err)) for q in choices}
def select(demand,base,ks,mode,phi):
    # All arguments are visible before lengths of new ratios are disclosed.
    predict=estimate(base,mode,phi,ks)
    def nearest(q):
        return (sum(abs(np.array(q)/sum(q)-demand/demand.sum())),-sum(q),q)
    prop=sorted(ks,key=nearest)
    def exposure(q):
        return phi(q)[1]*min(d//v for d,v in zip(demand,q) if v)
    def solve(hat,b):
        _,p=value(demand,base,hat,b)
        return [q for ext,q,n,l in p if ext]
    def fill(o):
        return list(dict.fromkeys([*o,*prop]))[:2]
    first=solve(predict,1)
    second=solve({q:v for q,v in predict.items() if q not in first},1) if first else []
    return dict(ratio=prop[:2],mass=sorted(ks,key=lambda q:(-exposure(q),q))[:2],
                solo=fill(first+second),pair=fill(solve(predict,2)))
def main():
    r3=data("_r3")
    old=[data(x) for x in ("","__stress","_v2")]+[r3]
    inst={n:read("finals_data/"+n+".json") for n in sorted({n for n,m in r3})}
    out=[]
    for cross in [False,True]:
        for (n,mode),r in sorted(r3.items()):
            d=np.array([inst[n]["order"].get(s,0) for s in SIZES])
            base=feasible(r,[r3],False)
            allprior=feasible(r,old,cross)
            # Exclude all ratios already in the base. No success filter on candidate savings.
            pool={q:v for q,v in allprior.items() if q not in base}
            phi,cpu=features(inst[n])
            F,_=value(d,base,{})
            sel=select(d,base,sorted(pool),mode,phi)
            fbest,path=value(d,base,pool,2)
            sel["oracle"]=[q for new,q,_,_ in path if new]
            for kind,qs in sel.items():
                assert len(qs)<=2 and len(qs)==len(set(qs))
                if kind!="oracle":assert len(qs)==min(2,len(pool))
                final,_=value(d,base,{k:pool[k] for k in qs})
                assert fbest-1e-5<=final<=F+1e-5
                out.append(dict(case=n,mode=mode,mode_set="compatible" if cross else "same",
                        eligible=len(pool),kind=kind,count=len(qs),ratios=" + ".join(name(q) for q in qs),
                        est_slot_seconds=round(sum(cpu(q) for q in qs),4),
                        gain_m=round(F-final,6),gain_m2=round((F-final)*r["W"]/1000,6)))
        for kind in sel:
            g=[z for z in out if z["mode_set"]==out[-1]["mode_set"] and z["kind"]==kind]
            print(out[-1]["mode_set"],kind,len(g),sum(z["count"] for z in g),
                  sum(z["gain_m"]>.01 for z in g),*[round(sum(z[k] for z in g),4) for k in ["gain_m","gain_m2","est_slot_seconds"]])
    with (ROOT/"blind.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=out[0]);w.writeheader();w.writerows(out)
if __name__=="__main__":main()
