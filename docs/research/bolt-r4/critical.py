"""Necessary moves for a target length. Exact path hitting for a fixed-order x component.
No shape deletion is permitted in a returned solution. These are search neighbourhoods only.
"""
from compact import constraints,distances,np,verify,combinations
from bands import ROOT,csv,json

def analyze(pts,limit,locked=frozenset(),max_removed=4,node_cap=1024,verify_small=False):
    graph=constraints(pts,0.)
    n=len(pts)
    caps=[0. if i in locked else float(p[:,0].min()) for i,p in enumerate(pts)]
    right=[float(p[:,0].max()) for p in pts]
    def conflict(out):
        keep=[[] if i in out else [(j,c) for j,c in row if j not in out] for i,row in enumerate(graph)]
        d,pred=distances(caps,keep)
        z=max((i for i in range(n) if i not in out),key=lambda t:right[t]-d[t],default=None)
        if z is None or right[z]-d[z]<=limit+1e-7:return ()
        path=[]
        while z is not None:
            path.append(z)
            z=pred[z]
        return tuple(path[::-1])
    initial=conflict(frozenset())
    checked=set()
    answers=[]
    done=True
    def visit(out):
        nonlocal done
        if out in checked:return
        if len(checked)>=node_cap:done=False;return
        checked.add(out)
        p=conflict(out)
        if not p:
            answers.append(out)
            return
        if len(out)>=max_removed or (answers and len(out)>=min(map(len,answers))):return
        for i in p:
            if i not in locked:visit(out|{i})
    visit(frozenset())
    smallest=min(map(len,answers),default=None)
    best=sorted(tuple(sorted(out)) for out in answers if len(out)==smallest)
    if verify_small and done:
        assert n<=12
        exhaustive=[]
        for cnt in range(max_removed+1):
            exhaustive=[out for out in combinations([i for i in range(n) if i not in locked],cnt) if not conflict(set(out))]
            if exhaustive:break
        assert best==exhaustive,(best,exhaustive)
    return {"first_path":initial,"removed":smallest,"choices":best,
            "nodes":len(checked),"complete":done}

def replay():
    rows=[]
    for rec in json.loads((ROOT/"layouts.json").read_text(encoding="utf-8")):
        a=rec["audit"]
        p=[np.asarray(x) for x in rec["compact"]]
        assert verify(p,p,a["W"])
        targets={"reduce_5":a["xy"]-5.,"reduce_20":a["xy"]-20.}
        if a["room"]<0:targets["meet_reference"]=a["target"]
        for label,lim in targets.items():
            ans=analyze(p,lim,verify_small=True)
            assert ans["complete"]
            ids=[".".join(t) for t in rec["parts"]]
            row=dict(case=a["case"],pair=a["pair"],goal=label,target_mm=round(lim,5),
                     mandatory_at_least=ans["removed"] if ans["removed"] is not None else ">4",
                     first_witness=" > ".join(ids[i] for i in ans["first_path"]),
                     examples=" | ".join("+".join(ids[i] for i in v) for v in ans["choices"][:3]),
                     choices=len(ans["choices"]),checked=ans["nodes"])
            rows.append(row)
            if label=="meet_reference":print(row)
    with (ROOT/"critical.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    from collections import Counter
    print("verified",len(rows),Counter((r["goal"],r["mandatory_at_least"]) for r in rows))
if __name__=="__main__":replay()
