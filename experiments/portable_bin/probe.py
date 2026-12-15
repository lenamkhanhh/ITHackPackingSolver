"""Run only in the disposable container, never edit the repository checkout."""
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess as sp
import sys
import time

assert os.environ.get('GITHUB_RUN_ID') and Path.cwd()==Path('/w')
assert sys.version_info[:2]==(3,12)
for line in Path('requirements.lock.txt').read_text().splitlines():
    name,version=line.split('==')
    assert importlib.metadata.version(name)==version
cpus=sorted(os.sched_getaffinity(0))[:3]
assert len(cpus)==3
os.sched_setaffinity(0,cpus)
sys.path.insert(0,'solver/parity_i1')
import parity
entry=os.environ['ENTRY']
ids=json.loads(Path('ids.json').read_text())
selected=ids[:2] if ':' in entry else [ids[int(entry)]]
bins=[Path('solver/parity_i1/bin/sparrow_i1'),*sorted(Path('solver/PS_WARM/bin').glob('*'))]
for mode in ['main','portable']:
    errors={}
    for f in bins:
        if mode=='portable':
            shutil.copy2('native/'+f.name,f)
        info=sp.run(['ldd',f],capture_output=True,text=True)
        errors[f.name]=[l.strip() for l in (info.stdout+info.stderr).splitlines() if 'not found' in l]
    for case in selected:
        inp=Path('bench/data/btc/'+case+'.json')
        out=Path('temp')/mode/case/'output.json'
        out.parent.mkdir(parents=True)
        t=time.monotonic()
        try:
            proc=sp.run([sys.executable,'solver/solve.py','--input',inp,'--output',out,
                         '--budget','120','--seed','42'],capture_output=True,timeout=120)
            rc=proc.returncode
            if rc: print(proc.stderr.decode(errors='replace')[-350:])
        except sp.TimeoutExpired:
            rc='timeout'
        wall=time.monotonic()-t
        metrics=out.with_suffix('.metrics.json')
        m=json.loads(metrics.read_text()) if metrics.exists() else {}
        ok,v,a=parity.check_with_margin(json.loads(inp.read_text(encoding='utf-8-sig')),
                                       json.loads(out.read_text()) if out.exists() else {})
        stage=m.get('source')
        row=dict(case=case,mode=mode,entry=entry,libc=platform.libc_ver(),python=platform.python_version(),
                 n=v.get('n'),source=stage,baseline=m.get('log',{}).get('baseline',{}).get('n'),
                 shelf=stage.startswith('baseline') if stage else None,valid=v.get('valid'),margin_ok=ok,
                 wall=round(wall,3),rc=rc,loader_errors=errors,repo=os.environ['GITHUB_REPOSITORY'],
                 run=os.environ['GITHUB_RUN_ID'])
        print(json.dumps(row))
        with open('measure.jsonl','a') as f:
            print(json.dumps(row),file=f)
