from common import *
import numpy as np, statistics as st
offs=[]; areas=[]; rows=[]
for f in dev_files():
    fid, data, L, W, pieces = load(f)
    aabb=mbr=0
    for k,p in pieces.items():
        if p.radius: 
            a=(2*p.radius)**2; m=a
            continue
        poly=Polygon(p.vertices); minx,miny,maxx,maxy=poly.bounds
        a=(maxx-minx)*(maxy-miny); m=poly.minimum_rotated_rectangle.area
        o=mbr_offset(p.vertices); offs += [o]*p.quantity; areas += [p.area*p.quantity]*0 + [p.area]*p.quantity
        aabb+=a*p.quantity; mbr+=m*p.quantity
    rows.append((fid, aabb/mbr))
offs=np.array(offs); areas=np.array(areas)
bins=np.arange(-45,46,5)
h,_=np.histogram(offs,bins); ha,_=np.histogram(offs,bins,weights=areas)
near=np.abs(offs)<1; 
res=dict(n_pieces=len(offs), frac_abs_lt1=float(near.mean()), frac_abs_lt1_area=float(areas[near].sum()/areas.sum()),
 frac_abs_lt5=float((np.abs(offs)<5).mean()), hist_bins=bins.tolist(), hist=h.tolist(), hist_area=(ha/ha.sum()).tolist(),
 penalty={r[0]:r[1] for r in rows})
pv=[r[1] for r in rows]
res['penalty_stats']=dict(mean=st.mean(pv),median=st.median(pv),min=min(pv),max=max(pv))
json.dump(res,open(os.path.join(OUT,"G3.json"),"w"),indent=1)
with open(os.path.join(OUT,"G3.md"),"w") as o:
    o.write("# G3 BTC piece orientation (non-circle pieces, counted by quantity)\n\n")
    o.write(f"pieces: {len(offs)}; |offset|<1deg: {res['frac_abs_lt1']:.3f} (area-weighted {res['frac_abs_lt1_area']:.3f}); |offset|<5deg: {res['frac_abs_lt5']:.3f}\n\n| offset bin | count | area share |\n|---|---|---|\n")
    for i in range(len(h)): o.write(f"| [{bins[i]},{bins[i+1]}) | {h[i]} | {ha[i]/ha.sum():.3f} |\n")
    o.write(f"\nPenalty proxy sum(AABB@0)/sum(MBR) per family: mean {res['penalty_stats']['mean']:.3f}, median {res['penalty_stats']['median']:.3f}, min {res['penalty_stats']['min']:.3f}, max {res['penalty_stats']['max']:.3f}\n\n| family | proxy |\n|---|---|\n")
    for r in rows: o.write(f"| {r[0]} | {r[1]:.3f} |\n")
print(open(os.path.join(OUT,"G3.md")).read()[:1800])
