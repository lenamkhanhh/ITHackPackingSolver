"""Same warm pool of 4-set layouts, then the same engine time with (A) plain continuation, (B) inheriting layouts."""
import sys,time,itertools,json,random,copy,traceback
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'.')
import numpy as np
from scipy.optimize import linprog
from finals_core import nesting
from finals_core.schema import load_instance,rotate_instance
from finals_core.nesting.spyrrow_engine import continuable,check_marker_strict
from finals_core.nesting.inherit import inherit
name,theta,seed,warm_t,arm_s,out=sys.argv[1],float(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),int(sys.argv[5]),sys.argv[6]
I=load_instance(f'finals_data/{name}.json'); I=rotate_instance(I,theta) if theta else I
S=I.sizes(); D=np.array([I.order[s] for s in S],float); KA=np.array([I.kit_area(s) for s in S])
R=[c for c in itertools.product(range(5),repeat=len(S)) if sum(c)==4]
area=lambda k:float(np.dot(k,KA)); T=8
def nest(c,t,sd,parent=None):
    return nesting.nest_marker(I,nesting.NestRequest({s:k for s,k in zip(S,c) if k},'free_180',t,seed=sd,sep_mm=.04,workers=2,continue_from=parent,spyrrow_kwargs={'poly_simpl_tolerance':1e-4}))
def lp(best):
    K=list(best); r=linprog([best[k][0] for k in K],A_eq=np.array(K,float).T,b_eq=D,method='highs'); return K,r
eta=lambda f:100*I.order_area/(f*I.W)
SL=int(__import__("os").environ.get("SLOTS","6")); ex=ThreadPoolExecutor(SL); t0=time.time(); best={}; res={}
for c,r in zip(R,ex.map(lambda q:nest(q[1],warm_t,seed*1000+q[0]),enumerate(R))):
    ok=not check_marker_strict(I,dict(r.ratio),'free_180',r.placements); assert ok
    best[c]=(r.length,r.placements); res[c]=[r] if continuable(r) else []
f0=eta(lp(best)[1].fun)
def arm(kind):
    rng=random.Random(seed); b=dict(best); live={k:list(v) for k,v in res.items()}
    lays={k:[v] for k,v in b.items()}; tries={}; used=n=0; st=dict(runs=0,fail=0,better=0,err='',sep=[],grow=[]); t1=time.time()
    while used+SL*T<=arm_s:
        K,r=lp(b); y=r.eqlin.marginals; jobs=[]
        for k in sorted(K,key=lambda k:(b[k][0]-np.dot(k,y))/b[k][0]+.004*tries.get(k,0))[:SL]:
            tries[k]=tries.get(k,0)+1; n+=1; sd=seed*1000+500+n
            if kind=='A': jobs.append((k,lambda k=k,sd=sd,p=(live[k][0] if live[k] and tries[k]%6 else None):nest(k,T,sd,p)))
            else:
                if tries[k]%3==0: pl,ch=b[k][1],{}
                else:
                    don=[]
                    for q,L in lays.items():
                        df=np.array(k)-np.array(q)
                        if np.abs(df).sum()==2:
                            for l,p in L: don.append((area(q)/l,q,p))
                    don.sort(key=lambda z:-z[0]); _,q,pl=rng.choice(don[:4]); df=np.array(k)-np.array(q)
                    frm,to=S[int(np.argmin(df))],S[int(np.argmax(df))]
                    ch={rng.choice(sorted({p.set_id for p in pl if p.size==frm})):to}
                jobs.append((k,lambda pl=pl,ch=ch,sd=sd:(inherit(I,pl,ch,'free_180',time_s=T,workers=2,seed=sd),ch,pl)))
        def go(j):
            try: return j[0],j[1]()
            except Exception as e: st['err']=traceback.format_exc()[-700:]; return j[0],None
        for k,r in ex.map(go,jobs):
            st['runs']+=1
            if r is None or (kind=='B' and r[0] is None): st['fail']+=1; continue
            if kind=='A': l,p=r.length,r.placements; continuable(r) and live[k].append(r); live[k]=sorted(live[k],key=lambda q:q.length)[:3]
            else:
                m,info=r[0]; l,p=info['length_mm'],m.placements; st['sep'].append(info['separate_s'])
                if r[1]: st['grow'].append(100*(area(k)/info['separated_mm']/I.W))
                assert tuple(m.ratio.get(s,0) for s in S)==k
            lays[k]=sorted(lays[k]+[(l,p)],key=lambda z:z[0])[:3]
            if l<b[k][0]-1e-6 and not check_marker_strict(I,{s:c for s,c in zip(S,k) if c},'free_180',p): b[k]=(l,p); st['better']+=1
        used+=SL*T
    f=eta(lp(b)[1].fun)
    mean=lambda v:round(float(np.mean(v)),2) if v else None
    return dict(eta=round(f,3),runs=st['runs'],fail=st['fail'],better=st['better'],wall=round(time.time()-t1),sep_s=mean(st['sep']),sau_tach=mean(st['grow']),err=st['err'])
o={}
for k in ('AB' if seed%2 else 'BA'): o[k]=arm(k)
row=dict(case=name,theta=theta,seed=seed,warm=round(f0,3),A=o['A'],B=o['B'],diff=round(o['B']['eta']-o['A']['eta'],3))
print(json.dumps(row),flush=True); open(out,'a').write(json.dumps(row)+'\n')
