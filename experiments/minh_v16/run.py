"""Actions-only paired benchmark. Only scalar scores leave the runner."""
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import sys
import time
import hashlib

assert os.environ.get('GITHUB_RUN_ID')
root=Path.cwd()
cpus=sorted(os.sched_getaffinity(0))[:3]
assert len(cpus)==3
os.sched_setaffinity(0,cpus)
sys.path.insert(0,str(root/'checker'))
from checker import check
case=sys.argv[1]
idx=json.loads(Path('cases.json').read_text()).index(case)
minh=sp.check_output(['git','-C','minh','rev-parse','HEAD']).decode().strip()
assert minh=='11bf166ac719012026cbd162fc4e8cfce48d9886'
data=json.loads(Path('bench/data/btc/'+case+'.json').read_text(encoding='utf-8-sig'))
for rep in range(3):
    for method in (['own','minh'] if idx%2==0 else ['minh','own']):
        folder=root/'scratch'/str(rep)/method
        folder.mkdir(parents=True)
        out=folder/'output.json'
        inp=root/'bench/data/btc'/ (case+'.json')
        cmd=([sys.executable,'solver/solve.py','--input',str(inp),'--output',str(out),'--budget','120','--seed',str(42+rep)]
             if method=='own' else [sys.executable,'-m','nest.solve_sparrow',str(inp),'-o',str(out),'--time','120','--threads','3'])
        t=time.monotonic()
        timeout=False
        with open(folder/'process.log','wb') as f:
            p=sp.Popen(cmd,cwd=root if method=='own' else root/'minh',stdout=f,stderr=f,start_new_session=True)
            try:p.wait(timeout=120)
            except sp.TimeoutExpired:
                timeout=True
                os.killpg(p.pid,signal.SIGKILL)
                p.wait()
        wall=time.monotonic()-t
        try:v=check(data,json.loads(out.read_text()))
        except Exception:v={'valid':False,'n':0}
        row=dict(case=case,case_index=idx,repeat=rep,seed=42+rep if method=='own' else None,
                 method=method,n=v.get('n',0),valid=v.get('valid',False),wall=wall,
                 returncode=p.returncode,timeout=timeout,own_commit='fd8f502f14f351abdef90050aa1d72fdbb13936b',
                 minh_commit=minh,input_sha256=hashlib.sha256(inp.read_bytes()).hexdigest(),
                 cpus=cpus,repository=os.environ['GITHUB_REPOSITORY'],run_id=os.environ['GITHUB_RUN_ID'])
        with open('rows.jsonl','a') as f:print(json.dumps(row),file=f)
        print(method,rep,row['n'],row['valid'],round(wall,3),flush=True)
