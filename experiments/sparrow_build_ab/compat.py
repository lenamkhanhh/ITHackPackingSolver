import json,os,shutil,subprocess as sp,sys,time
from pathlib import Path
assert Path.cwd()==Path('/w')
os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:3])
sys.path.insert(0,'solver/parity_i1')
import parity
case=sys.argv[1]
for label in ('P','MM'):
    exe='native/'+label
    probe=sp.run([exe,'--help'],capture_output=True,timeout=5)
    shutil.copy2(exe,'solver/parity_i1/bin/sparrow_i1')
    out=Path('compat-'+label+'.json')
    t=time.monotonic()
    p=sp.run([sys.executable,'solver/solve.py','--input','bench/data/btc/'+case+'.json','--output',str(out),'--budget','120','--seed','42'],capture_output=True,timeout=120)
    wall=time.monotonic()-t
    ok,v,a=parity.check_with_margin(json.loads(Path('bench/data/btc/'+case+'.json').read_text()),json.loads(out.read_text()))
    meta=json.loads(out.with_suffix('.metrics.json').read_text())
    row=dict(kind='compat',case=case,variant=label,wall=wall,n=v['n'],valid=v['valid'],margin_ok=ok,
             returncode=p.returncode,probe_returncode=probe.returncode,source=meta.get('source'),
             libc=sp.check_output(['ldd','--version']).decode().splitlines()[0])
    with open('rows.jsonl','a') as f:print(json.dumps(row),file=f)
    print('compat',label,v['n'],ok,flush=True)

