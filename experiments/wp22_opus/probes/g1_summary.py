from common import *
import statistics as st
J=json.load(open(os.path.join(OUT,"G1.json")))
rows=[]
for fid,prs in J.items():
    best=max(prs.items(), key=lambda kv: kv[1]['gain_pp_mrr'])
    bestd=max(prs.items(), key=lambda kv: kv[1]['cont']['mrr'])
    ba=max(prs.items(), key=lambda kv: kv[1]['gain_pp_approx'])
    rows.append(dict(fid=fid,pair=best[0],gain=best[1]['gain_pp_mrr'],gain_a=ba[1]['gain_pp_approx'],bg=best[1]['grid']['mrr'],bc=best[1]['cont']['mrr'],d=best[1]['cont']['d'],hull=best[1]['cont']['hull'],
        top_pair=bestd[0],top_grid=max(v['grid']['mrr'] for v in prs.values()),top_cont=bestd[1]['cont']['mrr'],top_hull=max(v['cont']['hull'] for v in prs.values())))
def cnt(key,x): return sum(1 for r in rows if r[key]>=x)
g=[r['gain'] for r in rows]; ga=[r['gain_a'] for r in rows]
allp=[v['gain_pp_mrr'] for prs in J.values() for v in prs.values()]
allpa=[v['gain_pp_approx'] for prs in J.values() for v in prs.values()]
summ=dict(n_fam=len(rows),ge4=cnt('gain',4),ge2=cnt('gain',2),ge1=cnt('gain',1),median_best_pair_gain=st.median(g),mean=st.mean(g),max=max(g),
  ge4_a=cnt('gain_a',4),ge2_a=cnt('gain_a',2),ge1_a=cnt('gain_a',1),median_a=st.median(ga),
  median_all_pairs=st.median(allp),median_all_pairs_a=st.median(allpa),
  median_best_grid_density=st.median(r['top_grid'] for r in rows),median_best_cont_density=st.median(r['top_cont'] for r in rows),median_best_hull=st.median(r['top_hull'] for r in rows))
json.dump(dict(summary=summ,rows=rows),open(os.path.join(OUT,"G1_summary.json"),"w"),indent=1)
with open(os.path.join(OUT,"G1.md"),"w") as o:
    o.write("# G1 pair super-piece potential (MRR density = (areaA+areaB)/area(min rotated rect of A u B))\n\n")
    o.write("Approximations: pieces simplified (shapely tol 0.5 mm) for the NFP only (pyclipper, scale 100); candidate MRR area is found from support functions with 1-degree bbox orientation steps for candidate screening (underestimates density by ~0.3-0.5pp), the winners are then re-measured EXACTLY (shapely) on original polygons. gain_pp_mrr = exact(best continuous) - exact(best grid); noise ~0.3pp (may be slightly negative). gain_pp_approx = same on the screening metric (consistent bias for both). No min-separation gap used. Candidates t = outer-ring vertices + edge midpoints of NFP; holes ignored. Angles: coarse 2 deg, refine +-2 deg step 0.25 around top 3, plus Mode-Z grid relative angles.\n\n")
    o.write("Summary (per family, best of 6 pairs):\n\n```\n"+json.dumps(summ,indent=1)+"\n```\n\n")
    o.write("| family | best-gain pair | grid dens | cont dens | gain pp (exact) | gain pp (screen) | best d | hull dens at cont | best pair dens (cont) |\n|---|---|---|---|---|---|---|---|---|\n")
    for r in rows: o.write(f"| {r['fid']} | {r['pair']} | {r['bg']:.4f} | {r['bc']:.4f} | {r['gain']:.2f} | {r['gain_a']:.2f} | {r['d']} | {r['hull']:.3f} | {r['top_cont']:.4f} |\n")
print(json.dumps(summ,indent=1))
