"""Exact partition on eight fixed body pieces only. Costs in millimetres.
Columns = all feasible boxed shelves + validated new four-piece bands. No final solver.
"""
from bands import readcase, ROOT, SIZES, Polygon, np, csv, combinations, defaultdict, lru_cache
from pathlib import Path
import argparse, json
def optimize(parts,boxes,add):
    prices=dict(boxes)
    prices.update(add)
    groups=[[q for q in prices if q & (1<<i)] for i in range(len(parts))]
    @lru_cache(None)
    def dp(mask):
        if not mask:return (0,())
        i=(mask&-mask).bit_length()-1
        return min((prices[q]+x,(q,)+path)
             for q in groups[i] if q&mask==q for x,path in [dp(mask^q)])
    total,path=dp((1<<len(parts))-1)
    assert sum(x.bit_count() for x in path)==len(parts)
    assert sum(path)==(1<<len(parts))-1
    return total,path

def solve(case,inst,records):
    by={}
    for a in SIZES:
        raw=[p for p in inst["pieces"] if p["size"]==a]
        by[a]=sorted(raw,key=lambda p:(-Polygon(p["vertices"]).area,p["id"]))[:4]
    W=inst["W"]
    for s,t in combinations(by,2):
        pp=by[s]+by[t]
        if len(pp)!=8 or min(inst["order"].get(x,0) for x in (s,t))<=0:continue
        keys=[p["size"]+"."+p["id"] for p in pp]
        assert len(set(keys))==8
        dims=np.array([np.ptp(p["vertices"],axis=0) for p in pp])
        boxes={}
        for mask in range(1,256):
            d=dims[[bool(mask & (1<<i)) for i in range(8)]]
            if d[:,1].sum()<=W+1e-8:boxes[mask]=float(d[:,0].max())
        def label(path):
            return " | ".join(("*" if mask not in boxes else "")+" ".join(keys[i] for i in range(8) if mask & (1<<i)) for mask in path)
        full={}; left={}
        for r in records:
            if (s,t)!=(r["s"],r["t"]) or int(r["new_fit"])!=1:continue
            ids=[keys.index(x) for x in r["parts"].split(" / ")]
            mask=sum(1<<i for i in ids)
            assert mask not in boxes
            full[mask]=float(dims[ids,0].max())
            if float(r["aligned_h"])<=W:left[mask]=full[mask]
        l0,p0=optimize(keys,boxes,{})
        l1,p1=optimize(keys,boxes,left)
        l2,p2=optimize(keys,boxes,full)
        assert l0+1e-8>=l1 and l1+1e-8>=l2
        yield dict(case=case,s=s,t=t,box_mm=round(l0,4),aligned_mm=round(l1,4),
            mixed_mm=round(l2,4),saving_mm=round(l0-l2,4),n_local=len(full),
            align_save=round(l1-l2,4),old=label(p0),new=label(p2))

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--input-folder")
    ap.add_argument("--output",type=Path,default=ROOT)
    args=ap.parse_args()
    by=defaultdict(list)
    for r in csv.DictReader((args.output/"bands.csv").open(encoding="utf-8-sig")):by[r["case"]].append(r)
    out=[]
    for name,inst in readcase(args.input_folder):
        rows=list(solve(name,inst,by[name]))
        out+=rows
        print(name,'positive',sum(x["saving_mm"]>.01 for x in rows),'additional shift',sum(x["align_save"]>.01 for x in rows),
              round(sum(x["saving_mm"] for x in rows),3),'local exists',sum(x["n_local"]>0 for x in rows))
    print("ALL",len(out),sum(x["n_local"]>0 for x in out),sum(x["saving_mm"]>.01 for x in out),sum(x["align_save"]>.01 for x in out))
    print("lengths",*[round(sum(x[k] for x in out),5) for k in ("box_mm","aligned_mm","mixed_mm")])
    with (args.output/"cover.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=out[0]);w.writeheader();w.writerows(out)
