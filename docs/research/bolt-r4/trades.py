"""Count-preserving local swaps for a measured 4-size cutting plan, single-pass and exact arithmetic.
Also generates unseen proposals if caller supplies estimates. Never commit an unverified cost to a live plan.
"""
from collections import defaultdict
from itertools import combinations_with_replacement as multisets
from math import gcd
import csv
from pathlib import Path
UNITS=1000000 # micrometres per metre, based on six-decimal historical lengths
def ivec(key,n):return tuple(x*n for x in key)
def plus(u,v):return tuple(x+y for x,y in zip(u,v))
def diff(u,v):return tuple(x-y for x,y in zip(u,v))
def weighted(q):
    return tuple(sum(k[i]*h for k,h in q.items()) for i in range(4))
def adjusted(plan,remove,add,h):
    v=plan.copy()
    for k,n in remove.items():v[k]-=h*n
    for k,n in add.items():v[k]=v.get(k,0)+h*n
    assert min(v.values())>=0 and weighted(v)==weighted(plan)
    return {k:n for k,n in v.items() if n>0}

def removals(plan,budget):
    keys=sorted(plan)
    for count in range(1,budget+1):
        for batch in multisets(keys,count):
            q={k:batch.count(k) for k in batch}
            reps=min(plan[k]//v for k,v in q.items())
            if reps:yield q,reps

def complements(v,allowed,limit):
    # c*D + d*E = v. If a residual is nonzero, d must divide every component.
    def coefs(q,cap):
        if not any(q) or min(q)<0:return
        g=gcd(*q)
        for m in range(1,min(cap,g)+1):
            if g%m:continue
            z=tuple(t//m for t in q)
            if z in allowed:yield z,m
    for q,c in coefs(v,limit):yield {q:c}
    if limit<2:return
    for D in allowed:
        for c in range(1,limit):
            rem=diff(v,ivec(D,c))
            if min(rem)<0:break
            for E,d in coefs(rem,limit-c):
                if E>D:yield {D:c,E:d}

def cheapest_pair_tables(costs,limit):
    # Small-pool alternative to complements(): hash unordered arrays once.
    keys=sorted(costs)
    pool=defaultdict(list)
    for i,a in enumerate(keys):
        for x in range(1,limit+1):
            u=ivec(a,x)
            pool[u].append(({a:x},x*costs[a]))
            for b in keys[i+1:]:
                for y in range(1,limit+1-x):
                    pool[plus(u,ivec(b,y))].append(({a:x,b:y},x*costs[a]+y*costs[b]))
    return pool

def best_swap(plan,current,prices,budget=6):
    # prices contains measured alternatives and/or shorter layouts of existing ratios.
    # Pure switches to a better layout of the identical ratio are handled as one special 'cut'.
    measured={**current,**prices}
    tables=cheapest_pair_tables(measured,budget)
    best={t:(0,None) for t in ["same", "equal","two_old","bounded"]}
    for k,h in plan.items():
        if measured[k]<current[k]:
            net=h*(current[k]-measured[k])
            for tag in best:
                if net>best[tag][0]:best[tag]=(net,({k:1},{k:1},h))
    for old,count in removals(plan,budget):
        rhs=weighted(old)
        if rhs not in tables:continue
        cold=sum(current[k]*h for k,h in old.items())
        for new,cnew in tables[rhs]:
            if new.keys()&old.keys():continue # net moves only. Replacing a layout is a different test.
            if not new.keys()&prices.keys():continue
            gain=count*(cold-cnew)
            if gain<=0:continue
            tags=["bounded"]
            if len(old)<=2:tags+=["two_old"]
            if sum(old.values())==sum(new.values())==2:tags+=["equal"]
            for tag in tags:
                if gain>best[tag][0]:
                    candidate=adjusted(plan,old,new,count)
                    # If a shortened ratio also exists outside this trade, keep prior length for old copies.
                    assert cold-cnew>0 and weighted(candidate)==weighted(plan)
                    best[tag]=(gain,(old,new,count))
    return best

def replay():
    from margins import data,feasible,vec,name,ROOT,MODES
    r3=data("_r3")
    src=[data(k) for k in ("","__stress","_v2")]+[r3]
    ref={(r["mode_set"],r["case"],r["mode"]):r for r in csv.DictReader((ROOT/"replay.csv").open(encoding="utf-8-sig"))}
    rows=[]
    for cross in (False,True):
        variant="compatible" if cross else "same"
        for key,r in sorted(r3.items()):
            plan={vec(m):m["plies"] for m in r["markers"]}
            assert len(plan)==len(r["markers"])
            quant=lambda x:int(round(x*UNITS))
            base={k:quant(l) for k,l in feasible(r,[r3],False).items()}
            other={k:quant(l) for k,l in feasible(r,src,cross).items() if quant(l)<base.get(k,10**19)}
            winner=best_swap(plan,base,other)
            oracle=ref[(variant,*key)]
            def fmt(terms):
                return " + ".join(str(h)+"*"+name(k) for k,h in sorted(terms.items()))
            rec=dict(mode_set=variant,case=key[0],mode=key[1],W=r["W"],**{t:val[0]/UNITS for t,val in winner.items()},
                best_two=float(oracle["gain2_m"]),best_all=float(oracle["gain_all_m"]))
            move=winner["bounded"][1]
            rec["move"]="" if not move else f"{move[2]} x ({fmt(move[0])} -> {fmt(move[1])})"
            assert rec["same"]<=rec["equal"]<=rec["two_old"]<=rec["bounded"]<=rec["best_two"]+.00001
            rows.append(rec)
        group=[z for z in rows if z["mode_set"]==variant]
        print(variant)
        for k in ("same","equal","two_old","bounded","best_two","best_all"):
            print(k,sum(z[k]>.01 for z in group),round(sum(z[k] for z in group),4),round(sum(z[k]*z["W"]/1000 for z in group),4))
    with (ROOT/"trades.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
if __name__=="__main__":replay()
