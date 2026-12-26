"""Reference targeted remove/reinsert. Geometry-only, translations in mm.
An empty search result never changes the accepted layout. Finite y choices are heuristic.
"""
import time
from slices import edges,forbidden,merge
from compact import step,verify,length,np,Polygon
from critical import analyze
from bands import ROOT,csv,json

def freepoints(intervals,hi):
    if hi<0:return []
    x=0.;points=[]
    for a,b in merge(intervals):
        if b<=0:continue
        if a>hi:break
        if x<=a:points.extend((x,a))
        x=max(x,b)
        if x>hi:break
    if x<=hi:points.extend((x,hi))
    return sorted(set(points))

def offsets(p,fixed,W):
    h=np.ptp(p[:,1]);y0=p[:,1].min();top=W-h
    important=[y0,0.,top,top/2]
    for f in fixed:
        a=f[:,1].min()
        b=f[:,1].max()
        important.extend([b+.01,a-h-.01,b-h,a])
    important.extend(y0+v for dy in (2.,10.,28.,72.,150.) for v in (dy,-dy))
    return list(dict.fromkeys(max(0.,min(top,float(y))) for y in important))

def repair(pts,W,L,k=2,locked=frozenset(),steps=450,deadline=float("inf"),width=3):
    pts=[np.asarray(p,dtype=float) for p in pts]
    assert verify(pts,pts,W,locked)
    if length(pts)<=L:return pts,"already fits",0
    if len(pts)>32:raise ValueError("Python reference intended for a local window up to 32 pieces")
    ans=analyze(pts,L,locked,max_removed=k,node_cap=256)
    if not ans["choices"]:return pts,"move limit" if ans["complete"] else "node cap",0
    probes=0
    def full(fixed):
        r=[fixed[i] for i in range(len(pts))]
        if length(r)<=L+1e-7 and verify(pts,r,W,locked):return r
    def visit(fixed,todo):
        nonlocal probes
        if not todo:return full(fixed)
        if probes>=steps or time.monotonic()>=deadline:return
        i=todo[0];p=pts[i]
        raw=p-p.min(axis=0)
        hi=L-raw[:,0].max()
        if hi<0:return
        es=[edges(t) for t in fixed.values()]
        candidates=[]
        # Try original location first, then fabric edges and contact levels.
        for y in offsets(p,list(fixed.values()),W):
            if probes>=steps or time.monotonic()>=deadline:break
            probes+=1
            b=edges(raw+[0,y]);spans=[]
            for a in es:
                spans+=forbidden(a,b,.002)
                if any(x<0 and z>hi for x,z in spans[-6:]):break
            xs=freepoints(spans,hi)
            for x in xs:
                val=raw+[x,y]
                if not todo[1:]:
                    out=full({**fixed,i:val})
                    if out is not None:return out
                else:
                    candidates.append((x,y,val))
            if len(candidates)>=2*width:break
        if not candidates:return
        largest=max(candidates,key=lambda t:t[0])
        smallest=min(candidates,key=lambda t:t[0])
        used=set()
        for x,y,u in [smallest,largest,*candidates]:
            if (x,y) in used:continue
            used.add((x,y))
            out=visit({**fixed,i:u},todo[1:])
            if out is not None:return out
            if len(used)>=width:return
    for removed in ans["choices"]:
        if probes>=steps or time.monotonic()>=deadline:break
        keep=[i for i in range(len(pts)) if i not in removed]
        base=[pts[i] for i in keep]
        locks={j for j,i in enumerate(keep) if i in locked}
        try:
            if base:
                left,_,_=step(base,W,locked=locks,pad=.001)
                if length(left)>L+1e-7:continue
            else:left=[]
        except ValueError:continue
        fixed=dict(zip(keep,left))
        priority=sorted(removed,key=lambda i:-Polygon(pts[i]).area)
        for order in [priority,priority[::-1]] if len(removed)>1 else [priority]:
            r=visit(fixed,order)
            if r is not None:return r,"checked",probes
    return pts,"limited" if probes>=steps or time.monotonic()>=deadline else "no sampled fit",probes

def replay():
    out=[];results=[]
    for rec in json.loads((ROOT/"layouts.json").read_text(encoding="utf8")):
        z=rec["audit"];p=[np.asarray(x) for x in rec["compact"]]
        targets=[("5mm",length(p)-5)]
        if z["room"]<0:targets+=[("match_reference",z["target"])]
        for name,L in targets:
            r,state,n=repair(p,z["W"],L)
            assert verify(p,r,z["W"])
            assert length(r)<=length(p)+1e-7
            x=dict(case=z["case"],pair=z["pair"],goal=name,target_mm=round(L,5),
                     y_probes=n,status=state,saved_mm=round(length(p)-length(r),5))
            print(x["case"],x["pair"],name,state,n,x["saved_mm"])
            out.append(x)
            if state=="checked":results.append({"audit":x,"points":[a.tolist() for a in r]})
    with (ROOT/"repair.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=out[0]);w.writeheader();w.writerows(out)
    (ROOT/"repairs.json").write_text(json.dumps(results),encoding="utf-8")
if __name__=="__main__":replay()
