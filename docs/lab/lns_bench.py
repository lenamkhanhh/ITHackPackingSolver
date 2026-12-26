"""PYTHONPATH=. python docs/lab/lns_bench.py CASE MODE 0 0 0 ARMS SEED:T,...  - one marker, T seconds x 2 threads for every arm, two arms at a time."""
import json,os,sys,time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from finals_core.checker import check_solution
from finals_core.schema import Marker,Solution,load_instance
from finals_core.nesting.spyrrow_engine import NestRequest,nest_marker,continuable,NestError,check_marker_strict
from finals_core.nesting.finisher import finish_marker
from finals_core.nesting.fallback import BLPacker,get_shape
from finals_core.nesting import lns
from finals_core.schema import make_placement
from shapely.geometry import Polygon
case,mode,seed,START,ARM,arms=sys.argv[1],sys.argv[2],0,0,0,sys.argv[6].split(',')
inst=load_instance(f'finals_data/{case}.json')
sizes=inst.sizes(); ratio={s:0 for s in sizes}
for i in range(6): ratio[sizes[i%len(sizes)]]+=1
now=time.perf_counter; pool=ThreadPoolExecutor(2)
def lanes(reqs):
    def f(r):
        try: return nest_marker(I[0],r)
        except NestError as e: print('nesterr',str(e)[:100],flush=True)
    return [r for r in pool.map(f,reqs) if r]
I=[inst]
def fresh(t,s):
    return min(lanes([NestRequest(ratio,mode,t,seed=s+j) for j in (0,1)]),key=lambda r:r.length)
def cont(best,end,s,chunk=20):
    k=0
    while end-now()>4:
        t=min(chunk,end-now()-1)
        if end-now()-t<8: t=end-now()-1
        src=dict(continue_from=best) if continuable(best) else dict(warm_start=best.placements)
        rs=lanes([NestRequest(ratio,mode,t,seed=s+10*k+j,**src) for j in (0,1)]); k+=1
        rs=[r for r in rs if r.length<best.length-1e-6]
        if rs: best=min(rs,key=lambda r:r.length)
    return best
def mk(r): return Marker(1,dict(ratio),[1],[replace(p,marker_id=1) for p in r.placements])
def report(arm,m,wall,**kw):
    bad=check_marker_strict(inst,ratio,mode,m.placements)
    print('ROW '+json.dumps(dict(case=case,mode=mode,seed=seed,arm=arm,eta=100*inst.ratio_area(ratio)/(m.length*inst.W),L=m.length,valid=not bad,wall=round(wall,1),**kw)),flush=True)
def lane(j,t_sk,end,share,cut=.3,s=0):
    '''big pieces alone -> small ones into the holes, bottom-left -> engine on everything'''
    amax=max(p.area for p in inst.pieces); big={(p.size,p.id) for p in inst.pieces if p.area>=cut*amax}
    ib=replace(inst,pieces=tuple(p for p in inst.pieces if (p.size,p.id) in big))
    sk=nest_marker(ib,NestRequest(ratio,mode,t_sk,seed=s+j)); pk=BLPacker(inst.W,0.03,deadline=now()+15)
    for p in sk.placements: pk.add(Polygon(p.vertices))
    sets={}; turned={}
    for q in sk.placements: sets.setdefault(q.size,set()).add(q.set_id); turned[q.set_id]=q.angle
    pls=list(sk.placements)
    for p,sid in sorted(((p,i) for p in inst.pieces if (p.size,p.id) not in big for i in sets.get(p.size,()) for _ in range(p.quantity)),key=lambda t:-t[0].area):
        angs=(0,) if mode=='one_way' else ((turned[sid],) if mode=='bundle_one_way' else (0,180))
        sh,x,y=pk.place([get_shape(p,a) for a in angs]); tx,ty=sh.tx_ty(x,y); pls.append(make_placement(p,sh.angle,tx,ty,marker_id=0,set_id=sid))
    pls.sort(key=lambda p:p.set_id); m=Marker(1,dict(ratio),[1],[replace(p,marker_id=1) for p in pls]); T=end-now()
    r=finish_marker(inst,m,mode,time_s=T,workers=2,seed=s+j,explore_s=int(share*T))
    return r,round(sk.length),round(m.length),round(r.length)

def one(arm,s,T):
    t0=now(); end=t0+T-1; info={}
    if arm=='plain': m=mk(nest_marker(inst,NestRequest(ratio,mode,T-2,seed=s)))
    elif arm=='final':
        r=lns.nest_big_first(inst,NestRequest(ratio,mode,T-2,seed=s)); m=mk(r); info=dict(r.meta['big_first'],cont=continuable(r))
    elif arm in('cont','fin'):
        b=nest_marker(inst,NestRequest(ratio,mode,T/2-1,seed=s)); m=mk(b)
        if arm=='cont':
            try: m=mk(min([b,nest_marker(inst,NestRequest(ratio,mode,end-now()-.5,seed=s+1,continue_from=b))],key=lambda r:r.length))
            except NestError as e: info['error']=str(e)[:80]
        else: m=finish_marker(inst,m,mode,time_s=end-now(),workers=2,seed=s)
    else:
        m,*x=lane(0,T*.25,end,.7,0 if arm=='ctrl' else .3,s); info['steps']=x
    return arm,s,T,m,now()-t0,info
arms=arms if arms[0]!='all' else ['plain','cont','skel','ctrl','fin']
for st in sys.argv[7].split(','):
    s,T=(int(x) for x in st.split(':')); seed=s
    for f in [pool.submit(one,a,100*s,T) for a in arms]:
        try: arm,_,_,m,w,info=f.result()
        except Exception as e: print('FAIL',case,mode,st,repr(e)[:200],flush=True); continue
        report(arm,m,w,T=T,**info)
os._exit(0)
