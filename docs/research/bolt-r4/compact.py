"""Prototype translation-only compaction on contact intervals. Operates on mm vertices.
Optional LP cross-check for tiny subproblems. Dijkstra is exact for the fixed-axis
collision component with the selected edge slack, not a global 2-D optimum.
All coordinate reflections below only change the axis of computation.
"""
from slices import edges,forbidden,Polygon,np,combinations
from heapq import heapify,heappush,heappop
from bands import ROOT,csv,json

def constraints(polys, pad=0.002):
    if pad<0:raise ValueError("negative safety reserve")
    e=[edges(p) for p in polys]
    graph=[[] for _ in polys]
    for i,j in combinations(range(len(e)),2):
        if min(e[i].high,e[j].high)<=max(e[i].low,e[j].low):continue
        neg=pos=float("inf")
        for x,y in forbidden(e[i],e[j]):
            if y<=0:neg=min(neg,-y)
            elif x>=0:pos=min(pos,x)
            elif min(-x,y)<1e-7:
                # Round-off around an existing contact. Freeze relative motion.
                neg=pos=0.
            else:raise ValueError(f"invalid or numerically ambiguous input pair {i},{j}")
        if np.isfinite(neg):graph[i].append((j,max(0.,neg-pad)))
        if np.isfinite(pos):graph[j].append((i,max(0.,pos-pad)))
    return graph

def distances(cap,graph):
    d=list(map(float,cap))
    heap=[(v,i) for i,v in enumerate(d)]
    heapify(heap)
    parent=[None]*len(d)
    while heap:
        v,i=heappop(heap)
        if v>d[i]:continue
        for j,c in graph[i]:
            if v+c<d[j]:
                d[j]=v+c
                parent[j]=i
                heappush(heap,(d[j],j))
    return np.array(d),parent

def check_lp(cap,graph,d):
    from scipy.optimize import linprog
    n=len(d); A=[];b=[]
    for i,row in enumerate(graph):
        for j,c in row:
            r=np.zeros(n);r[i]=-1.;r[j]=1.
            A.append(r);b.append(c)
    sol=linprog(-np.ones(n),A_ub=A or None,b_ub=b or None,bounds=[(0,x) for x in cap],method="highs")
    assert sol.success and np.allclose(sol.x,d,rtol=1e-9,atol=1e-7)
def length(p):return max(a[:,0].max() for a in p)
def verify(original,trial,W,locked=frozenset()):
    if len(original)!=len(trial):return False
    polys=[]
    for i,(a,b) in enumerate(zip(original,trial)):
        if len(a)!=len(b) or not np.isfinite(b).all():return False
        if np.max(np.abs(b-a-(b[0]-a[0])))>1e-7:return False
        if i in locked and not np.array_equal(a,b):return False
        geo=Polygon(b)
        if not geo.is_valid or geo.bounds[0]<-1e-7 or geo.bounds[1]<-1e-7 or geo.bounds[3]>W+1e-7:return False
        polys.append(geo)
    return all(a.intersection(b).area<=1e-8 for a,b in combinations(polys,2))
def step(pts,W,axis=0,positive=False,locked=frozenset(),pad=.002,lp=False):
    # x to left, or y to bottom/top. All movement is a world-space translation.
    assert axis in (0,1)
    a=[p[:,[axis,1-axis]].copy() for p in pts]
    if positive:
        end=W if axis==1 else length(pts)
        for p in a:p[:,0]=end-p[:,0]
    cap=[max(0.,float(p[:,0].min())) if i not in locked else 0. for i,p in enumerate(a)]
    g=constraints(a,pad)
    d,pred=distances(cap,g)
    if lp:check_lp(cap,g,d)
    result=[p.copy() for p in pts]
    for p,dist in zip(result,d):p[:,axis]+=dist if positive else -dist
    if not verify(pts,result,W,locked):raise ValueError("invalid reconstruction")
    return result,d,pred

def compact(pts,W,locked=frozenset(),lp=False,pad=.002,passes=2):
    """Input must already be valid. Return the unchanged input if no checked improvement."""
    pts=[np.asarray(x,dtype=float) for x in pts]
    if not pts or not verify(pts,pts,W,locked):raise ValueError("need a valid starting layout")
    refs=pts; best=pts
    front=[]
    for method in [()] + [(False,True)*passes,(True,False)*passes]:
        current=refs
        for sign in (None,*method):
            try:
                if sign is not None:current,_,_=step(current,W,1,sign,locked,pad,lp)
                current,d,parent=step(current,W,0,False,locked,pad,lp)
            except ValueError:break
            front.append(length(current))
            if length(current)+1e-7<length(best):best=current
    if not verify(pts,best,W,locked):return pts,length(pts)
    return best,front[0] if front else length(pts)

def replay():
    from time import perf_counter
    rows=[];layouts=[]
    for r in json.loads((ROOT/"seams.json").read_text(encoding="utf8")):
        z=r["rec"];W=z["W"]
        p=[np.asarray(a) for a in r["new"]]
        result,first=compact(p,W,lp=True)
        L=length(result)
        assert L<=length(p)+1e-7 and verify(p,result,W)
        x=dict(case=z["case"],pair=z["pair"],W=W,start_mm=round(length(p),5),
               x_only=round(first,5),xy=round(L,5),save_mm=round(length(p)-L,5),
               target=round(z["reference_mm"],5),room=round(z["reference_mm"]-L,5))
        print(x["case"],x["pair"],x["start_mm"],x["x_only"],x["xy"],x["save_mm"],x["room"])
        rows.append(x)
        layouts.append(dict(r,compact=[a.tolist() for a in result],audit=x))
    with (ROOT/"compact.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    (ROOT/"layouts.json").write_text(json.dumps(layouts),encoding="utf-8")
if __name__=="__main__":replay()
