import json,sys,numpy as np
sys.path.insert(0,'bolt-finals')
from scipy.optimize import milp,LinearConstraint,Bounds
from finals_core.schema import load_instance,Marker,Solution,make_placement
from finals_core.checker import check_solution
S=['S','M','L','XL'];inst=load_instance('bolt-finals/finals_data/9968.json');best={}
for f in sys.argv[2:]:
    for l in open(f):
        r=json.loads(l)
        if r.get('ok') and r['L']<best.get(tuple(r['k']),{'L':9e9})['L']: best[tuple(r['k'])]=r
K=list(best);c=np.array([best[k]['L'] for k in K]);D=np.array([190,240,240,190])
def run(cost):   # small cost per marker: same fabric within a hair, fewer markers
    n=len(K);A=np.array(K).T;Z=np.zeros((4,n))
    cons=[LinearConstraint(np.hstack([A,Z]),D,D),LinearConstraint(np.hstack([np.eye(n),-240*np.eye(n)]),-np.inf,0)]
    x=milp(np.r_[c,np.full(n,cost)],constraints=cons,integrality=np.ones(2*n),bounds=Bounds(0,np.r_[np.full(n,240),np.ones(n)]),options=dict(time_limit=25)).x[:n]
    return [(k,round(v)) for k,v in zip(K,x) if v>.5]
for cost,name in((0,'min'),(250,'few')):
    P=run(cost);P.sort(key=lambda t:-t[1]*best[t[0]]['L']);ms=[]
    for i,(k,h) in enumerate(P,1):
        sp=[100]*(h//100)+([h%100] if h%100 else [])
        ms.append(Marker(i,{s:n for s,n in zip(S,k) if n},sp,[make_placement(inst.piece(s,p),a,x,y,marker_id=i,set_id=q) for q,s,p,a,x,y in best[k]['pl']]))
    out=Solution(ms).to_output_json();rep=check_solution(inst,out,'one_way')
    m=rep.metrics if hasattr(rep,'metrics') else {}
    json.dump(out,open(f'{sys.argv[1]}/9968_{name}.json','w'));tot=sum(best[k]['L']*h for k,h in P)
    print(name,'ok',rep.ok,'%.2f%%'%(100*inst.order_area/(tot*inst.W)),round(tot/1000,2),'m',[(k,h,round(best[k]['L']),best[k]['eta']) for k,h in P])
