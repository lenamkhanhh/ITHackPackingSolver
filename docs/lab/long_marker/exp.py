"""exp.py CASE MODE SEED T FACTORS : tile (4 sets) / tile + joints / plain long nest at equal total time."""
import sys,time,json,os
sys.path[:0]=['.','docs/lab/long_marker']
from concurrent.futures import ThreadPoolExecutor
from finals_core.schema import load_instance,Marker
from finals_core.nesting import NestRequest,nest_marker,NestError
from finals_core.nesting.spyrrow_engine import continuable,check_marker_strict
import joint as lm
case,mode,seed,T=sys.argv[1],sys.argv[2],int(sys.argv[3]),float(sys.argv[4]); F=[float(x) for x in sys.argv[5].split(',')]
K={"poly_simpl_tolerance":1e-4}; CP=4
I=load_instance(f'finals_data/{case}.json');U={s:1 for s in I.sizes()}
def evolve(ratio,total,marks,sd):
    """today's scheme: 6 fresh nests, then continuing the 3 best; best layouts at each mark (finished nests only)"""
    pcs=sum(c*I.kit_pieces(s) for s,c in ratio.items());t=max(4,min(15,round(.12*pcs)))*(1 if total<200 else 1.5)
    t0=time.time();alive=[];log=[];n=0
    def slot(_):
        nonlocal n,alive
        while (left:=t0+total-time.time())>2:
            n+=1;s=sd+n;par=None;c=[a for a in alive if continuable(a[0])]
            if c and n>6 and n%6: par=min(c,key=lambda a:a[0].length*(1+.002*a[1]));par[1]+=1
            try: r=nest_marker(I,NestRequest(ratio,mode,min(t,int(left)),seed=s,workers=2,sep_mm=.04,spyrrow_kwargs=K,continue_from=par[0] if par else None))
            except NestError: alive=[a for a in alive if a is not par];continue
            if par and r.length<par[0].length*(1-1e-4): par[1]-=1
            log.append((time.time()-t0,r));alive=sorted(alive+[[r,0]],key=lambda a:a[0].length)[:3]
    with ThreadPoolExecutor(2) as x: list(x.map(slot,range(2)))
    out=[]
    for m in marks:
        g=sorted((r for t,r in log if t<=m+1.5),key=lambda r:r.length); out.append(g[:3])
    return out,n
def eff(L,k): return round(100*k*I.ratio_area(U)/(L*I.W),3)
SH=.6;marks=sorted({f*T for f in F}|{SH*f*T for f in F}|{.8*f*T for f in F});snap,n=evolve({s:1 for s in U},max(marks),marks,seed*10000)
S=dict(zip(marks,snap)); N=[2,3]
P={k:evolve({s:k for s in U},max(F)*T,[f*T for f in F],seed*10000+5000*(k-1)) for k in N}
def sq(r,k):
    """[engine length, length after the exact LP] in efficiency; the same LP every arm gets"""
    if not r: return None
    m=lm.squeeze(I,r.ratio,r.placements,mode,20,4); m and keep.setdefault(str(k),[]).append([[p.size,p.piece_id,p.angle,p.tx,p.ty,p.set_id] for p in m.placements])
    return [eff(r.length,k),m and eff(min(m.length,r.length),k)]
keep={}
for i,f in enumerate(F):
    row=dict(case=case,mode=mode,seed=seed,T=f*T,tile=sq(S[f*T][0],1),tile06=sq(S[SH*f*T][0],1),nests=[n]+[P[k][1] for k in N])
    for k in N: row[f'plain{4*k}']=sq(P[k][0][i][0] if P[k][0][i] else None,k)
    k=3;tr=[];t=time.time()
    m=lm.long_marker(I,dict(U),[r.placements for r in S[SH*f*T]],k,mode,time_s=(1-SH)*f*T,workers=4,seed=seed,trace=tr)
    row['joint12']=m and eff(m.length,k);row['mm']=m and round(m.length);row['valid']=bool(m) and not check_marker_strict(I,m.ratio,mode,m.placements);row['trace']=tr;row['wall']=round(time.time()-t,1)
    m8=lm.long_marker(I,dict(U),[r.placements for r in S[.8*f*T]],k,mode,time_s=.2*f*T,workers=4,seed=seed)
    row['joint80']=m8 and eff(m8.length,k);row['valid']=row['valid'] and bool(m8) and not check_marker_strict(I,m8.ratio,mode,m8.placements)
    if m: keep.setdefault('joint',[]).append([[p.size,p.piece_id,p.angle,p.tx,p.ty,p.set_id] for p in m.placements])
    print('ROW '+json.dumps(row),flush=True)
os.makedirs('out',exist_ok=True);json.dump(keep,open(f'out/{case}_{mode}_{seed}.json','w'))
os._exit(0)
