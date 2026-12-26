"""Independent checks for the reference building blocks, including arbitrary concave gaps."""
from bands import np,json,csv,ROOT,Polygon,readcase
from slices import edges,forbidden,merge,leftmost
from compact import compact,step,verify,distances,length
from repair import repair,freepoints
from critical import analyze
from trades import complements,weighted,cheapest_pair_tables
from itertools import product
from collections import Counter
from shapely.affinity import translate
def rect(x,y,w,h):return np.array([[x,y],[x+w,y],[x+w,y+h],[x,y+h]],float)
def check():
    U=np.array([(0.,0.),(10,0),(10,8),(8,8),(8,2),(2,2),(2,8),(0,8)])
    test=rect(0,3,2,2)
    intervals=merge(forbidden(edges(U),edges(test)))
    assert len(intervals)==2 and leftmost(intervals,0.,12.)==2.
    assert freepoints([(-5,2),(2,9)],6)==[2.]
    assert not forbidden(edges(U),edges(rect(0,8,2,2)))
    assert leftmost([(-2,3)],0.,2.) is None
    rng=np.random.default_rng(42)
    # Compare membership in collision intervals with direct geometric intersection.
    cases=dict(readcase())
    total=0
    for inst in cases.values():
        for _ in range(15):
            idx=rng.choice(len(inst["pieces"]),2)
            a,b=[np.asarray(inst["pieces"][i]["vertices"],float) for i in idx]
            a=a-a.min(axis=0);b=b-b.min(axis=0)
            b[:,1]+=rng.uniform(-.95*b[:,1].max(),.95*a[:,1].max())
            spans=merge(forbidden(edges(a),edges(b)))
            A=Polygon(a);B=Polygon(b)
            for dx in rng.uniform(-b[:,0].max(),a[:,0].max(),10):
                expect=A.intersection(translate(B,xoff=dx)).area>1e-7
                assert expect==any(l<dx<r for l,r in spans)
                total+=1
    print("direct contact samples",total)
    # Test a locked obstacle, idempotent horizontal squeeze, infeasible target, feasible relocation.
    p=[rect(1,0,10,10),rect(14,0,5,10),rect(24,0,3,10)]
    r,dist,_=step(p,10,locked={1},pad=0,lp=True)
    assert verify(p,r,10,{1}) and np.allclose(dist,[1,0,5])
    second,ds,_=step(r,10,locked={1},pad=0,lp=True)
    assert np.max(ds)<1e-8
    r,why,_=repair(p,10,18,locked={1},k=2)
    assert why=="move limit" and all(np.array_equal(x,y) for x,y in zip(p,r))
    p=[rect(0,0,6,4),rect(6.25,0,3,3)]
    r,why,_=repair(p,10,6.,locked={0})
    assert why=="checked" and length(r)<=6. and verify(p,r,10,{0})
    path=analyze(p,5.9,{0},max_removed=2,verify_small=True)
    assert path["removed"] is None
    # Exercise all lengths on small complements and compare divisor generation to a Cartesian-product oracle.
    allowed={k:1 for k in product(range(4),repeat=4) if 0<sum(k)<=3}
    tabs=cheapest_pair_tables(allowed,4)
    norm=lambda z:tuple(sorted(z.items()))
    for q,vs in tabs.items():
        a={norm(z) for z in complements(q,allowed,4)}
        b={norm(z) for z,_ in vs}
        assert a==b and all(weighted(dict(z))==q for z in a)
    print("distinct right-hand sides",len(tabs))
    def read(name):return list(csv.DictReader((ROOT/name).open(encoding="utf-8-sig")))
    assert (len(read("bands.csv")),sum(int(x["new_fit"]) for x in read("bands.csv")))==(2160,196)
    assert len(read("cover.csv"))==60 and sum(float(x["saving_mm"])>.01 for x in read("cover.csv"))==10
    assert len(read("critical.csv"))==23 and len(read("replay.csv"))==60
    assert all(x["valid"]==x["reject_missing"]=="1" for x in read("sanity.csv")) and len(read("sanity.csv"))==40
    assert len(read("orbits.csv"))==40 and sum(int(x["previous_classes"]) for x in read("orbits.csv"))==83
    assert len(read("blind.csv"))==300
    assert sum(x["status"]=="checked" for x in read("repair.csv"))==1
    family={}
    for x in read("cohorts.csv"):assert family.setdefault(x["family"],x["split"])==x["split"]
    assert len(family)==28
    print("integrity and invariants OK")
if __name__=="__main__":check()
