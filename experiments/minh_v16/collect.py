"""Wait for the six isolated runs and download scalar rows only."""
import concurrent.futures as cf
import json
import os
from pathlib import Path
import subprocess as sp
import time
owners=['lenamkhanhh','wibulord2k7','KenGieth','thegayaic-cpu','lenamkhanh070820072-cloud','user07080403-lab']
dest=Path(os.environ['MINHV16_OUT'])
def api(*a):return json.loads(sp.check_output(['gh',*a]))
def collect(owner):
    repo=owner+'/geo-sweeps'
    run=api('run','list','-R',repo,'-b','codex/minh-v16-run','--json','databaseId,status')[0]
    i=str(run['databaseId'])
    while True:
        r=api('api','repos/'+repo+'/actions/runs/'+i)
        if r['status']=='completed':break
        time.sleep(30)
    print(owner,i,r['conclusion'],flush=True)
    p=dest/'rows'/owner
    sp.run(['gh','run','download',i,'-R',repo,'-D',str(p)],check=True)
    return dict(repository=repo,run_id=i,conclusion=r['conclusion'],head_sha=r['head_sha'])
with cf.ThreadPoolExecutor(6) as pool:
    runs=list(pool.map(collect,owners))
Path('results/minh_v16').mkdir(exist_ok=True)
Path('results/minh_v16/runs.json').write_bytes((json.dumps(runs,indent=2)+'\n').encode())
