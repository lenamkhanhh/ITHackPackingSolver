"""Group bundle-direction counts by full marker half-turn. No fixed-angle locks."""
from itertools import product
from math import prod
from margins import data,vec,name,ROOT,csv

def flip(r,k):return tuple(x-y for x,y in zip(r,k))
def canon(r,k):return min(k,flip(r,k))
def catalog(r):
    out={canon(r,t) for t in product(*(range(n+1) for n in r))}
    assert len(out)==(prod(n+1 for n in r)+int(all(n%2==0 for n in r)))//2
    return sorted(out)
def prefix4(r):
    # phase_variants from dfee529, as a 4-vector including zeros.
    f=tuple(n//2 for n in r)
    c=flip(r,f)
    a=list(f)
    for i in [i for i,n in enumerate(r) if n%2][::2]:a[i]=c[i]
    a=tuple(a)
    raw=[f,a,flip(r,a),c,r,(0,)*len(r),tuple(n//3 for n in r),tuple((2*n+2)//3 for n in r)]
    return list(dict.fromkeys(raw))[:4]
def diverse_prefix(r,n=4):
    # baseline balanced, all-one-direction, then max-min nearest distance under the symmetry.
    allk=catalog(r)
    wait=[canon(r,tuple(v//2 for v in r)),canon(r,r)]
    result=list(dict.fromkeys(wait))[:n]
    def distance(a,b):return sum(abs(x-y) for x,y in zip(a,b))
    def score(t):return min(distance(t,x) for a in result for x in [a,flip(r,a)])
    while len(result)<min(n,len(allk)):
        result.append(max(allk,key=lambda t:(score(t),t)))
    return result
if __name__=="__main__":
    res=[]
    for (case,mode),r in sorted(data("_r3").items()):
        if mode!="bundle_one_way":continue
        for a in r["markers"]:
            k=vec(a)
            pat=prefix4(k)
            variants={canon(k,t) for t in pat}
            new=diverse_prefix(k)
            res.append(dict(case=case,ratio=name(k),width=r["W"],fabric_m=a["fabric_m"],
                slots=len(pat),previous_classes=len(variants),possible_classes=len(catalog(k)),
                distinct_slots=len(new),no_all_zero=int(canon(k,k) not in variants),
                old=" | ".join(map(name,pat)),next=" | ".join(map(name,new))))
    with (ROOT/"orbits.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=res[0]);w.writeheader();w.writerows(res)
    print(len(res),{k:sum(r[k] for r in res) for k in ("slots","previous_classes","possible_classes","distinct_slots","no_all_zero")})
    print(sum(r["previous_classes"]<r["distinct_slots"] for r in res),"can expand",
          sum(r["width"]*r["fabric_m"]*int(r["previous_classes"]<r["distinct_slots"]) for r in res)/sum(r["width"]*r["fabric_m"] for r in res))
    print("same direction missing mass",sum(r["width"]*r["fabric_m"]*r["no_all_zero"] for r in res)/sum(r["width"]*r["fabric_m"] for r in res))
