"""Collect only this experiment. No solver work on the laptop."""
import concurrent.futures as cf,json,os,subprocess as sp,time,sys
from pathlib import Path
owners=['lenamkhanhh','wibulord2k7','KenGieth','thegayaic-cpu','lenamkhanh070820072-cloud','user07080403-lab']
out=Path(os.environ['SPARROW_AB_OUT'])
def api(*a):return json.loads(sp.check_output(['gh',*a]))
def collect(owner):
    repo=owner+'/geo-sweeps'
    r=api('run','list','-R',repo,'-b','codex/sparrow-ab-bench','--json','databaseId,status')[0]
    i=str(r['databaseId'])
    def status():
        jobs=api('api','repos/'+repo+'/actions/runs/'+i+'/jobs?per_page=100')['jobs']
        from collections import Counter
        print(owner,i,dict(Counter((j['status'],j['conclusion']) for j in jobs)),flush=True)
    if '--status' in sys.argv:
        status();return
    while True:
        r=api('api','repos/'+repo+'/actions/runs/'+i)
        if r['status']=='completed':break
        time.sleep(30)
    print(owner,i,r['conclusion'],flush=True)
    sp.run(['gh','run','download',i,'-R',repo,'-D',str(out/'rows'/owner)],check=True)
    return dict(repo=repo,run=i,conclusion=r['conclusion'],head=r['head_sha'])
with cf.ThreadPoolExecutor(6) as pool:res=list(pool.map(collect,owners))
if '--status' not in sys.argv:
    dest=Path('results/sparrow_build_ab');dest.mkdir(exist_ok=True)
    (dest/'runs.json').write_bytes((json.dumps(res,indent=2)+'\n').encode())
