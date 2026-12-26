"""Fixed-order fibre-direction band bound, diagnostic only. No nesting runs.
Public four-size examples. Arrays are in mm. Pass --input-folder to reuse on another set.
"""
import os
for e in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[e]="1"
import argparse, csv, json, subprocess
from collections import defaultdict
from pathlib import Path
from itertools import combinations, product, permutations
from functools import lru_cache
import numpy as np
from shapely.geometry import Polygon
from shapely.affinity import translate
ROOT=Path(__file__).resolve().parent
REPO=Path(os.environ.get("FINALS_REPO",ROOT.parents[1]/"finals_hub"))
REF="da390e2d0f1179cd0600b2529a1c2b1f37df2e53"
EPS=0.03
SIZES=("S","M","L","XL")
ORDERS=np.array(list(permutations(range(4))),int)
# orientation 0 throughout. Conservative upper/lower edge per x slab.
def band(p,step=1.0):
    x,y=np.array(p).T
    start=np.floor(np.minimum(x,np.roll(x,-1))/step).astype(int)
    stop=np.floor(np.maximum(x,np.roll(x,-1))/step).astype(int)
    hi=np.full(int(stop.max())+1,-np.inf)
    lo=-hi
    for a,b,c,d,i,j in zip(x,y,np.roll(x,-1),np.roll(y,-1),start,stop):
        if i==j:
            hi[i]=max(hi[i],b,d)
            lo[i]=min(lo[i],b,d)
            continue
        z=np.arange(i,j+2,dtype=float)*step
        z=np.clip(z,min(a,c),max(a,c))
        h=b+(z-a)*(d-b)/(c-a)
        hi[i:j+1]=np.maximum(hi[i:j+1],np.maximum(h[:-1],h[1:]))
        lo[i:j+1]=np.minimum(lo[i:j+1],np.minimum(h[:-1],h[1:]))
    assert np.all(np.isfinite(hi)) and np.all(hi>=lo-1e-9)
    return lo,hi

def solve_layer(case,inst,step=1,capture=None):
    pts={}; bins={}; areas={}; widths={}; heights={}; by={}
    for s in SIZES:
        raw=[p for p in inst["pieces"] if p["size"]==s]
        if inst["order"].get(s,0)<1 or len(raw)<2:continue
        for p in raw:
            key=(s,p["id"])
            a=np.array(p["vertices"],float)
            a-=a.min(axis=0)
            areas[key]=Polygon(a).area
            pts[key]=a
        by[s]=sorted([k for k in pts if k[0]==s],key=lambda k:(-areas[k],k[1]))[:4]
        for k in by[s]:
            bins[k]=band(pts[k],step)
            widths[k],heights[k]=pts[k].max(axis=0)
    @lru_cache(None)
    def rise(a,b,delta):
        top=bins[a][1]; base=bins[b][0]
        i=max(0,delta); j=min(len(top),delta+len(base))
        if j<=i:return -np.inf
        return float(np.max(top[i:j]-base[i-delta:j-delta]))+EPS
    W=inst["W"]
    rows=[]; chosen=None
    for s,t in combinations(by,2):
        for left,right in product(combinations(by[s],2),combinations(by[t],2)):
            keys=left+right
            h=np.array([heights[k] for k in keys])
            w=np.array([widths[k] for k in keys])
            span=float(w.max()); box=float(h.sum())
            delta=[sorted({0,int((span-x)/step/2),int((span-x)/step)}) for x in w]
            anchor=np.array(list(product(*delta)))
            m=len(anchor)
            # All predecessor inequalities, even between non-adjacent pieces.
            prof=np.zeros((4,4,m))
            for i,j in permutations(range(4),2):
                prof[i,j,:]=[rise(keys[i],keys[j],int(d)) for d in anchor[:,j]-anchor[:,i]]
            ys=np.zeros((24,4,m))
            for z in range(1,4):
                for a in range(z):
                    ys[:,z,:]=np.maximum(ys[:,z,:],ys[:,a,:]+prof[ORDERS[:,a],ORDERS[:,z],:])
            tot=np.max(ys+h[ORDERS][:,:,None],axis=1)
            idx,off=np.unravel_index(np.argmin(tot),tot.shape)
            orig=np.argsort(ORDERS[idx])
            vec_y=ys[idx,orig,off]; vec_x=anchor[off]*step
            best=float(tot[idx,off]); left_y=float(tot[:,0].min())
            flag=box>W+1e-6 and best<=W-1e-6
            rec=dict(case=case,s=s,t=t,parts=" / ".join(a+"."+b for a,b in keys),
                W=W,L=round(span,5),box_h=round(box,5),aligned_h=round(left_y,5),
                band_h=round(best,5),box_exceeds=int(box>W+1e-6),new_fit=int(flag), 
                free_width_mm=round(W-best,4),area_share=round(sum(areas[k] for k in keys)/(W*span),6))
            rows.append(rec)
            if capture is not None and best<=W-1e-6:
                capture[keys]=[pts[k]+[x,y] for k,x,y in zip(keys,vec_x,vec_y)]
            if not flag:continue
            polys=[Polygon(pts[k]+[x,y]) for k,x,y in zip(keys,vec_x,vec_y)]
            assert all(p.is_valid and p.bounds[0]>=-1e-8 and p.bounds[1]>=-1e-8
                       and p.bounds[2]<=span+1e-8 and p.bounds[3]<=W+1e-8 for p in polys)
            gap=min(a.distance(b) for a,b in combinations(polys,2))
            assert gap>1e-8 and all(a.disjoint(b) for a,b in combinations(polys,2))
            # Illustrate highest actual local area fraction; this is not an order score.
            if chosen is None or rec["area_share"]>chosen["row"]["area_share"]:
                xy=np.c_[vec_x,vec_y]
                chosen=dict(row=rec,gap=float(gap),items=[dict(size=k[0],id=k[1],x=float(x),
                    y=float(y),points=pts[k].tolist(),index=int(j)) for k,(x,y),j in zip(keys,xy,orig)])
    return rows,chosen

def readcase(folder=None):
    if folder:
        for p in sorted(Path(folder).glob("*.json")):
            yield p.stem,json.loads(p.read_text(encoding="utf-8-sig"))
    else:
        def get(p):return subprocess.check_output(["git","-C",str(REPO),"show",REF+":"+p])
        cases=sorted({z["case"] for z in json.loads(get("finals_core/results/bench_demo_fast_r3.json"))["rows"]} - {"dev3-105-pcs"})
        for n in cases:
            yield n,json.loads(get("finals_data/"+n+".json"))
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--input-folder")
    ap.add_argument("--output",type=Path,default=ROOT)
    args=ap.parse_args()
    rows=[]; images={}
    for name,case in readcase(args.input_folder):
        rs,image=solve_layer(name,case)
        print(name,len(rs),sum(a["box_exceeds"] for a in rs),sum(a["new_fit"] for a in rs),
             sum(a["box_exceeds"] and a["aligned_h"]<=case["W"] for a in rs),image and image["row"]["parts"])
        rows+=rs
        if image:images[name]=image
    if rows:
        args.output.mkdir(exist_ok=True,parents=True)
        with (args.output/"bands.csv").open("w",encoding="utf-8-sig",newline="") as f:
            w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
        (args.output/"bands_examples.json").write_text(json.dumps(images,ensure_ascii=False,indent=1),encoding="utf-8")
        print("total",len(rows),sum(a["box_exceeds"] for a in rows),sum(a["new_fit"] for a in rows))
