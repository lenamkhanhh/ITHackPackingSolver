"""Exact-in-real-arithmetic horizontal collision intervals at a fixed y translation.
This reference uses floating point plus independent GEOS checks. No rotations, no vertex edits.
"""
from bands import np,Polygon,EPS,combinations
from dataclasses import dataclass

@dataclass(frozen=True)
class Edges:
    x:np.ndarray
    y:np.ndarray
    end:np.ndarray
    slope:np.ndarray
    low:float
    high:float

def edges(p):
    p=np.array(p,dtype=float)
    q=np.roll(p,1,axis=0)
    lo=np.where((p[:,1]<q[:,1])[:,None],p,q)
    # Set the upper endpoint directly to avoid a round-trip error when two levels are equal.
    hi=np.where((p[:,1]<q[:,1])[:,None],q,p)
    active=lo[:,1]<hi[:,1]
    a=lo[active];b=hi[active]
    return Edges(a[:,0],a[:,1],b[:,1],(b[:,0]-a[:,0])/(b[:,1]-a[:,1]),
                 float(p[:,1].min()),float(p[:,1].max()))

def sections(e,y):
    mid=(y[:-1]+y[1:])*.5
    rows,idx=np.nonzero((e.y[None,:]<=mid[:,None]) & (e.end[None,:]>mid[:,None]))
    xm=e.x[idx]+(mid[rows]-e.y[idx])*e.slope[idx]
    o=np.lexsort((xm,rows))
    rows=rows[o]; idx=idx[o]
    if len(rows)%2 or not np.array_equal(rows[::2],rows[1::2]):
        raise ValueError("Degenerate scanline. Keep the original checked layout.")
    vals=np.stack([e.x[idx]+(y[rows+k]-e.y[idx])*e.slope[idx] for k in (0,1)],axis=1)
    return rows[::2],vals[::2],vals[1::2]

def forbidden(a,b,pad=0.):
    # Keep A fixed, shift B by (dx,0). Each span is an OPEN interval of dx.
    low=max(a.low,b.low);high=min(a.high,b.high)
    if high<=low:return []
    levels=np.unique(np.r_[a.y,a.end,b.y,b.end])
    y=levels[(levels>=low)&(levels<=high)]
    ia,la,ra=sections(a,y);ib,lb,rb=sections(b,y)
    if len(ia)==len(ib)==len(y)-1 and np.array_equal(ia,ib):
        left=la-rb;right=ra-lb
    else:
        # Most slices have just one run. General simple polygons may have several.
        ai,bi=np.nonzero(ia[:,None]==ib[None,:])
        left=la[ai]-rb[bi];right=ra[ai]-lb[bi]
    los=np.minimum(left[:,0],left[:,1])-pad
    his=np.maximum(right[:,0],right[:,1])+pad
    return list(zip(los.tolist(),his.tolist()))

def merge(intervals):
    out=[]
    for x,y in sorted(intervals):
        if x>=y:continue
        if out and x<out[-1][1]:
            if y>out[-1][1]:out[-1]=(out[-1][0],y)
        else:out.append((x,y))
    return out

def leftmost(intervals,lo,hi):
    if hi<lo:return None
    x=lo
    for a,b in merge(intervals):
        if x<=a:break
        if x<b:x=b
        if x>hi:return None
    return x

def fit(A,B,left=0,right=float("inf"),pad=.03):
    """Both lists of Nx2 arrays must already be internally valid and in the y bounds."""
    intervals=[]
    ae=list(map(edges,A));be=list(map(edges,B))
    for a in ae:
        for b in be:intervals.extend(forbidden(a,b,pad))
    return leftmost(intervals,left,right)

def join(A,B,W,pad=.03):
    # Sliding a rigid group, no reordering. Try three to five legal relative offsets.
    A=[a.copy() for a in A];B=[b.copy() for b in B]
    wA=max(p[:,0].max() for p in A); wB=max(p[:,0].max() for p in B)
    slackA=W-max(p[:,1].max() for p in A)
    slackB=W-max(p[:,1].max() for p in B)
    assert min(slackA,slackB)>=-1e-7
    best=None
    for shift in sorted(set([-slackA,-.5*slackA,0.,.5*slackB,slackB])):
        B2=[p+[0,shift] for p in B]
        dx=fit(A,B2,0.,wA+pad+1e-6,pad)
        if dx is None:continue
        L=max(wA,dx+wB)
        if best and L>=best[0]:continue
        result=[p+[0,max(0,-shift)] for p in A]+[p+[dx,max(0,shift)] for p in B]
        polygons=[Polygon(p) for p in result]
        if not all(p.is_valid and p.bounds[0]>=-1e-7 and p.bounds[1]>=-1e-7
                    and p.bounds[2]<=L+1e-7 and p.bounds[3]<=W+1e-7 for p in polygons):continue
        if any(p.intersection(q).area>1e-8 for p,q in combinations(polygons,2)):continue
        best=(L,result,dx,shift)
    return best

if __name__=="__main__":
    from bands import solve_layer,readcase,ROOT,csv,json,SIZES
    records=list(csv.DictReader((ROOT/"cover.csv").open(encoding="utf-8-sig")))
    from evidence import blob,GEO
    maxrows=blob(GEO,"finals_core/results/bench_max_gha_10x3x2.json")
    rows=[]; chosen=[]
    for case,inst in readcase():
        requested=[r for r in records if r["case"]==case and float(r["saving_mm"])>.01]
        if not requested:continue
        W=inst["W"]
        rs=[x for x in maxrows if x["case"]==case and x["mode"]=="one_way" and x["arm"]=="theta0"]
        assert len(rs)==2
        eta=sum(x["order_area"] for x in rs)/sum(x["fabric_m"]*1000*W for x in rs)
        ref={};solve_layer(case,inst,capture=ref)
        for r in requested:
            a,b=[[tuple(k.split(".",1)) for k in part.lstrip("*").split()] for part in r["new"].split(" | ")]
            if tuple(a) not in ref or tuple(b) not in ref:continue
            A=ref[tuple(a)];B=ref[tuple(b)]
            baseline=float(r["mixed_mm"])
            assert abs(sum(max(v[:,0].max() for v in g) for g in [A,B])-baseline)<.001
            results=[]
            for first,second,ids in [(A,B,a+b),(B,A,b+a)]:
                placed=join(first,second,W)
                if placed:results.append((*placed,ids,first,second))
            assert results
            L,result,dx,dy,ids,u,v=min(results,key=lambda x:x[0])
            off=max(p[:,0].max() for p in u)
            original=u+[p+[off,0] for p in v]
            # Retain the checked incumbent on zero/negative improvement. Boundary contact is permitted.
            if L>=baseline-1e-6:
                L=max(p[:,0].max() for p in original)
                result=original
                assert all(Polygon(p).intersection(Polygon(q)).area<1e-8 for p,q in combinations(result,2))
            area=sum(Polygon(p["vertices"]).area*p["quantity"] for p in inst["pieces"] if p["size"] in (r["s"],r["t"]))
            target=area/W/eta
            rec=dict(case=case,pair=r["s"]+"+"+r["t"],W=W,box_mm=float(r["box_mm"]),band_mm=baseline,
                      seam_mm=round(L,5),local_gain_mm=round(baseline-L,5),reference_mm=round(target,5),
                      slack_mm=round(target-L,5),ref_eta=round(100*eta,5),
                      cap_eta=round(100*min(1.,area/W/L),5),items_in_full_marker=sum(p["quantity"] for p in inst["pieces"] if p["size"] in (r["s"],r["t"])))
            print(case,r["s"]+r["t"],round(L,2),round(baseline-L,2),round(target-L,2))
            rows.append(rec)
            chosen.append({"rec":rec,"parts":ids,"old":[x.tolist() for x in original],"new":[x.tolist() for x in result]})
    with (ROOT/"seams.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    (ROOT/"seams.json").write_text(json.dumps(chosen),encoding="utf-8")
