from common import *
import statistics as st
R=[r for r in json.load(open(os.path.join(OUT,"E1.json")))]
fams=sorted({r['family'] for r in R})
def m(v): v=[x for x in v if x is not None]; return (st.mean(v),max(v)) if v else (None,None)
with open(os.path.join(OUT,"E1.md"),"w") as o:
    o.write("# E1 flat-build convergence (k=guess kits, workers=1, 3 seeds in parallel threads)\n\ndens_extent = k*set_area/(extent*W); dens_pitch = k*set_area/(self_pitch*W).\n\n")
    o.write("| family | k | mode | secs | mean dens_extent | best dens_extent | mean dens_pitch | best dens_pitch | per-seed dens_extent |\n|---|---|---|---|---|---|---|---|---|\n")
    for f in fams:
      for mode in "SBZ":
        for s in (10,20,40):
            rr=[r for r in R if r['family']==f and r['mode']==mode and r['secs']==s]
            de=[r.get('dens_extent') for r in rr]; dp=[r.get('dens_pitch') for r in rr]
            o.write(f"| {f} | {rr[0]['k']} | {mode} | {s} | {m(de)[0]:.4f} | {m(de)[1]:.4f} | {m(dp)[0]:.4f} | {m(dp)[1]:.4f} | {[round(x,4) if x else None for x in de]} |\n")
    o.write("\n## Per mode, averaged over 3 families (density as mean of per-family seed-mean / best-of-3)\n\n| mode | metric | 10s mean | 20s mean | 40s mean | 20->40 gain (pp) | 10s best3 | 20s best3 | 40s best3 | best3@10 - mean@40 (pp) | best3@20 - mean@40 (pp) |\n|---|---|---|---|---|---|---|---|---|---|---|\n")
    for key in ("dens_extent","dens_pitch"):
      for mode in "SBZ":
        mean={};best={}
        for s in (10,20,40):
            ms=[];bs=[]
            for f in fams:
                v=[r.get(key) for r in R if r['family']==f and r['mode']==mode and r['secs']==s]
                a,b=m(v); ms.append(a); bs.append(b)
            mean[s]=st.mean(ms); best[s]=st.mean(bs)
        o.write(f"| {mode} | {key} | {mean[10]:.4f} | {mean[20]:.4f} | {mean[40]:.4f} | {100*(mean[40]-mean[20]):.2f} | {best[10]:.4f} | {best[20]:.4f} | {best[40]:.4f} | {100*(best[10]-mean[40]):.2f} | {100*(best[20]-mean[40]):.2f} |\n")
    o.write("\nSeed std of dens_extent at 10s (mean over families): "+", ".join(f"{mode}={st.mean(st.pstdev([r['dens_extent'] for r in R if r['family']==f and r['mode']==mode and r['secs']==10]) for f in fams):.4f}" for mode in "SBZ")+"\n")
print(open(os.path.join(OUT,"E1.md")).read())
