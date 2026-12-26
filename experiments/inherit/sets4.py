"""Whole orders, 240 s, free_180: default marker size against at most 4 sets, both on the same machine."""
import json,subprocess,sys,time
case,theta,seed,mode=sys.argv[1:5]
arms=[('base',[]),('max4',['--max-sets','4'])]
row=dict(case=case,mode=mode,seed=int(seed),theta=float(theta))
for name,extra in (arms if int(seed)%2 else arms[::-1]):
    t=time.time()
    p=subprocess.run([sys.executable,'-m','finals_core.pipeline',f'finals_data/{case}.json','--mode',mode,'--profile','max','--theta',theta,'--workers','4','--time-budget','240','--seed',seed,'--out',f'{name}.json','--report',f'{name}.rep.json',*extra],capture_output=True,text=True)
    wall=time.time()-t
    q=subprocess.run([sys.executable,'-m','finals_core.checker',f'finals_data/{case}.json',f'{name}.json','--mode',mode,'--theta',theta,*extra],capture_output=True,text=True)
    try:
        c=json.loads(q.stdout); m=c['metrics']; d=json.load(open(f'finals_data/{case}.json'))
        A=lambda v:abs(sum(v[i-1][0]*v[i][1]-v[i][0]*v[i-1][1] for i in range(len(v))))/2
        area=sum(d['order'].get(z['size'],0)*z['quantity']*A(z['vertices']) for z in d['pieces'])
        row[name]=dict(eta=round(100*area/(m['total_fabric_m']*1000*d['W']),4),ok=c['ok'],markers=m['n_markers'],wall=round(wall,1))
    except Exception as e: row[name]=dict(err=repr(e),out=(p.stdout+p.stderr+q.stdout+q.stderr)[-600:])
print(json.dumps(row),flush=True)
