"""Read statuses for this benchmark only."""
import concurrent.futures as cf
import json
import subprocess as sp
owners=['lenamkhanhh','wibulord2k7','KenGieth','thegayaic-cpu','lenamkhanh070820072-cloud','user07080403-lab']
def status(owner):
    repo=owner+'/geo-sweeps'
    runs=json.loads(sp.check_output(['gh','run','list','-R',repo,'-b','codex/minh-v16-run','--json','databaseId,status,conclusion']))
    i=str(runs[0]['databaseId'])
    jobs=json.loads(sp.check_output(['gh','api','repos/'+repo+'/actions/runs/'+i+'/jobs']))['jobs']
    from collections import Counter
    print(owner,i,dict(Counter((j['status'],j['conclusion']) for j in jobs)),flush=True)
    for j in jobs:
        if j['conclusion'] in ('failure','cancelled','timed_out'):
            print('FAILED',j['id'],j['name'],flush=True)
with cf.ThreadPoolExecutor(6) as pool:list(pool.map(status,owners))
