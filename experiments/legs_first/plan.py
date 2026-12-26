import json,sys,numpy as np
from scipy.optimize import milp,linprog,LinearConstraint,Bounds
D=np.array([190,240,240,190]);A=908354864.455915;W=1390
rows=[json.loads(l) for f in sys.argv[1:] for l in open(f)]
print(len(rows),'rows; invalid',sum(not r.get('ok') for r in rows),'errors',sum(bool(r['errors']) for r in rows),[r['errors'][0][:150] for r in rows if r['errors']][:3],'wall max',max(r['wall'] for r in rows))
def solve(g,name):
    b={}
    for r in rows:
        v=g(r)
        if v and v<b.get(tuple(r['k']),9e9): b[tuple(r['k'])]=v
    K=list(b);M=np.array(K).T;c=np.array([b[k] for k in K])
    l=linprog(c,A_eq=M,b_eq=D);m=milp(c,constraints=LinearConstraint(M,D,D),integrality=np.ones(len(K)),bounds=Bounds(0,np.inf),options=dict(time_limit=20))
    print(name,'fractional %.2f%% whole plies %.2f%%'%(A/l.fun/W*100,A/m.fun/W*100),[(k,round(x),round(b[k])) for k,x in zip(K,m.x) if x>.5])
    red=sorted((1-l.eqlin.marginals@np.array(k)/b[k],k) for k in K);return b,[k for _,k in red],[x for x,_ in red]
solve(lambda r:r['legs'][0] if r['legs'] else 0,'LEGS ONLY (optimistic)')
b,o,red=solve(lambda r:r['L'] if r.get('ok') else 0,'REAL')
for r in sorted((r for r in rows if r.get('ok')),key=lambda r:-r['eta'])[:15]: print(r['k'],r['eta'],'free',r['eta_free'],'legs',[round(x) for x in r['legs']],'full',r['full'],round(r['L']))
print('NEXT',','.join(''.join(map(str,k)) for k in o[:40]),['%.2f'%(100*x) for x in red[:40:5]])
