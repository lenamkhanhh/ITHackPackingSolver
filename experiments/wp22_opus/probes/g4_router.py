from common import *
import math
import trial_wallpaper as tw, bigjump_lib as bl, tile_v2 as tv2
print(tv2.ITEMS_PER_TILE, tv2.EPSILON)
MARK={"set_000153":"WIN-ex","set_000203":"LOSS","set_000138":"LOSS"}
rows=[]
for f in dev_files():
    fid,data,L,W,pieces=load(f)
    per_set=sum(p.quantity for p in pieces.values()); sa=sum(p.area*p.quantity for p in pieces.values())
    ub=math.floor(L*W/sa+tv2.EPSILON); guess=max(1,min(ub,round(tv2.ITEMS_PER_TILE/max(1,per_set))))
    p1=tw.choose_p1_k(pieces,W,sa,per_set,ub); p2=bl.choose_p2_k(pieces,W,L,ub)
    big=max((p for p in pieces.values() if not p.radius), key=lambda p:p.area, default=None)
    bl_len=max(mbr_dims(big.vertices)) if big else None
    circ=sum(1 for p in pieces.values() if p.radius)
    nonconv=min((p.area/Polygon(p.vertices).convex_hull.area for p in pieces.values() if not p.radius), default=1)
    rows.append(dict(id=fid,L=L,W=W,types=len(pieces),per_set=per_set,kit_pct=100*sa/(L*W),set_area=sa,ub=ub,guess=guess,p1=p1,p2=p2,big_mrr_len=bl_len,circles=circ,min_convexity=nonconv,mark=MARK.get(fid,"")))
# losses/wins
R=json.load(open(os.path.join(ROOT,"results/wallpaper_router/report_wp21_dev100_160pairs.json")))
M=json.load(open(os.path.join(ROOT,"results/wallpaper_router/report_wp21_mode_bs_180pairs.json")))
lw=[]
def add(src,key,kind):
    for r in (R if src=="dev100" else M)[key]:
        if str(r[0]).startswith("set_"): lw.append(dict(src=src,list=key,kind=kind,family=r[0],seed=r[1],base_n=r[2],trial_n=r[3],dpp=r[4]))
add("dev100","unseen_btc30_wins","win");add("dev100","unseen_btc30_losses","loss")
for k in ["mode_B_wins","mode_B_losses","mode_S_wins","mode_S_losses"]: add("mode_bs",k,"win" if "wins" in k else "loss")
json.dump(dict(families=rows,winloss=lw),open(os.path.join(OUT,"G4.json"),"w"),indent=1)
byid={r["id"]:r for r in rows}
with open(os.path.join(OUT,"G4.md"),"w") as o:
    o.write("# G4 router table (BTC60 dev)\n\nkit% = set_area/(L*W); ub=floor(L*W/set_area); guess=clamp(round(56/per_set),1,ub); p1=(k1,k2) from choose_p1_k; p2=(k,k_alt) from choose_p2_k; big_len = longest MRR side of the largest-area piece; minconv = min piece area/convex-hull area.\n\n")
    o.write("| family | types | per_set | kit% | ub | guess | p1 | p2 | big_len | circ | minconv | mark |\n|---|---|---|---|---|---|---|---|---|---|---|---|\n")
    for r in rows: o.write(f"| {r['id']} | {r['types']} | {r['per_set']} | {r['kit_pct']:.2f} | {r['ub']} | {r['guess']} | {r['p1']} | {r['p2']} | {r['big_mrr_len']:.0f} | {r['circles']} | {r['min_convexity']:.2f} | {r['mark']} |\n")
    o.write("\n## Win/loss records (set_* only; source results/wallpaper_router/report_wp21_dev100_160pairs.json and report_wp21_mode_bs_180pairs.json)\n\n| src | list | family | seed | base n | trial n | dpp | per_set | kit% | ub | guess | p1 | p2 |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|\n")
    for x in lw:
        r=byid.get(x['family'],{})
        o.write(f"| {x['src']} | {x['list']} | {x['family']} | {x['seed']} | {x['base_n']} | {x['trial_n']} | {x['dpp']:.2f} | {r.get('per_set')} | {r.get('kit_pct',0):.2f} | {r.get('ub')} | {r.get('guess')} | {r.get('p1')} | {r.get('p2')} |\n")
import statistics as st
def S(k,sel): 
    v=[r[k] for r in rows if sel(r)]; return f"{st.mean(v):.2f}" if v else "-"
print(open(os.path.join(OUT,"G4.md")).read()[-3500:])
for k in ["per_set","kit_pct","ub","guess","big_mrr_len","min_convexity","types"]:
    print(k,"all",S(k,lambda r:True),"loss",S(k,lambda r:r['mark']=="LOSS"))
print("p1 None",sum(1 for r in rows if r['p1'] is None),"p2 None",sum(1 for r in rows if r['p2'] is None))
