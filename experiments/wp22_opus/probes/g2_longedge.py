from common import *
import statistics as st
from orientation import OrientationPolicy
pol = OrientationPolicy("Z")
res = {}; rows=[]
for f in dev_files():
    fid, data, L, W, pieces = load(f)
    ps = [(k,p) for k,p in pieces.items() if not p.radius]
    tot = sum(p.area*p.quantity for p in pieces.values())
    aff_t = aff_a = 0; per=[]
    for k,p in sorted(pieces.items(), key=lambda kv:-kv[1].area):
        if p.radius:
            per.append(dict(id=k,circle=True,area=p.area)); continue
        off = mbr_offset(p.vertices); ll, eo = longedge(p.vertices)
        a0 = pol.discrete_angles_for_polygon(p.vertices); a1 = pol.discrete_angles_for_polygon(p.vertices, include_long_edge=True)
        new = len(a1) > len(a0)
        per.append(dict(id=k, area=p.area, qty=p.quantity, mbr_off=off, le_off=eo, le_len=ll, perim=Polygon(p.vertices).length, adds=new, n0=len(a0), n1=len(a1)))
        if new: aff_t += 1; aff_a += p.area*p.quantity
    n_nc = sum(1 for p in pieces.values() if not p.radius)
    res[fid] = dict(types=len(pieces), circles=sum(1 for p in pieces.values() if p.radius), frac_types=aff_t/len(pieces), frac_area=aff_a/tot, top3=per[:3])
    rows.append((fid, len(pieces), aff_t/len(pieces), aff_a/tot, [(int(x.get('adds',False)), round(x.get('le_len',0)/x.get('perim',1),3), round(x.get('le_len',0),1)) for x in per[:3]]))
json.dump(res, open(os.path.join(OUT,"G2.json"),"w"), indent=1)
fa=[r[2] for r in rows]; aa=[r[3] for r in rows]
with open(os.path.join(OUT,"G2.md"),"w") as o:
    o.write("# G2 long-edge angle\n\n| family | types | frac types affected | frac kit area affected | top3 (adds, longest/perim, longest mm) |\n|---|---|---|---|---|\n")
    for r in rows: o.write(f"| {r[0]} | {r[1]} | {r[2]:.2f} | {r[3]:.2f} | {r[4]} |\n")
    o.write(f"\nmean frac types {st.mean(fa):.3f}, median {st.median(fa):.3f}; mean frac area {st.mean(aa):.3f}, median {st.median(aa):.3f}; families with any affected type: {sum(1 for x in fa if x>0)}/60; families with >=50% area affected: {sum(1 for x in aa if x>=.5)}\n")
print(open(os.path.join(OUT,"G2.md")).read()[-400:])
