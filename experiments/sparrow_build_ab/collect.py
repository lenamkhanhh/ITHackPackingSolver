"""Collect only this experiment. No solver work on the laptop."""
import concurrent.futures as cf,json,os,subprocess as sp,time,sys,shutil,tempfile
from pathlib import Path
owners=['lenamkhanhh','wibulord2k7','KenGieth','thegayaic-cpu','lenamkhanh070820072-cloud','user07080403-lab']
out=Path(os.environ['SPARROW_AB_OUT'])
def api(*a):
    for attempt in range(6):
        try:return json.loads(sp.check_output(['gh',*a]))
        except sp.CalledProcessError:
            if attempt==5:raise
            time.sleep(2*(attempt+1))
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
    dest=out/'rows'/owner
    count=34 if owner in owners[:2] else 33
    if len(list(dest.rglob('rows.jsonl')))!=count:
        with tempfile.TemporaryDirectory(dir=out) as temp:
            sp.run(['gh','run','download',i,'-R',repo,'-D',temp],check=True)
            shutil.copytree(temp,dest,dirs_exist_ok=True)
    assert len(list(dest.rglob('rows.jsonl')))==count
    return dict(repo=repo,run=i,conclusion=r['conclusion'],head=r['head_sha'])
with cf.ThreadPoolExecutor(6) as pool:res=list(pool.map(collect,owners))
if '--status' not in sys.argv:
    dest=Path('results/sparrow_build_ab');dest.mkdir(exist_ok=True)
    (dest/'runs.json').write_bytes((json.dumps(res,indent=2)+'\n').encode())
