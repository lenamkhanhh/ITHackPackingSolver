"""Run pinned solver copies on Actions, changing only Sparrow bytes."""
import hashlib,json,os,signal,subprocess as sp,sys,time,re,shutil
from pathlib import Path
root=Path.cwd()
assert os.environ.get('GITHUB_RUN_ID')
cpus=sorted(os.sched_getaffinity(0))[:3]
assert len(cpus)==3
os.sched_setaffinity(0,cpus)
sys.path.insert(0,str(root/'solver/parity_i1'))
import parity_i1 as pi
import sparrow_tile as st
case=sys.argv[1]
cases=json.loads(Path('cases.json').read_text())
idx=cases.index(case)
data=json.loads(Path('bench/data/btc/'+case+'.json').read_text(encoding='utf-8-sig'))
labels=['G','M','P','MM']
labels=labels[idx%4:]+labels[:idx%4]
def run(cmd,folder,cap,cwd=None):
    t=time.monotonic()
    with open(folder/'process.log','wb') as f:
        p=sp.Popen(cmd,cwd=cwd or root,stdout=f,stderr=f,start_new_session=True,
                   env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'})
        timeout=False
        try:p.wait(timeout=cap)
        except sp.TimeoutExpired:
            timeout=True
            os.killpg(p.pid,signal.SIGKILL)
            p.wait()
    return p.returncode,timeout,time.monotonic()-t
def emit(row):
    row.update(case=case,index=idx,cpus=cpus,repo=os.environ['GITHUB_REPOSITORY'],run=os.environ['GITHUB_RUN_ID'])
    with open('rows.jsonl','a') as f:print(json.dumps(row),file=f)
    print(row['kind'],row['variant'],row.get('n'),row.get('valid'),round(row['wall'],3),flush=True)
for label in labels:
    exe=root/'native'/label
    sha=hashlib.sha256(exe.read_bytes()).hexdigest()
    if idx<10:
        d=root/'micro'/label;d.mkdir(parents=True)
        doc=pi.sw.instance_doc(data,2)
        doc=pi.pad_doc_warm(doc,pi.sw.SEP)
        (d/'input.json').write_text(json.dumps(doc))
        (d/'tune.json').write_text(json.dumps(pi.STEP3_TUNE_PARAMS))
        rc,killed,wall=run([str(exe),'-i','input.json','-e','16','-c','3','-s','42','--workers','3','--tune-file','tune.json'],d,20,cwd=d)
        logs=d/'output/log.txt'
        txt=logs.read_text(errors='replace') if logs.exists() else (d/'process.log').read_text(errors='replace')
        # One line per separator global iteration, including all three workers.
        count=len(re.findall(r'\[SEP\] \[s:\d+,i:\d+\] \( \) l:',txt))
        rates=re.findall(r'evals/s: (.*?), elapsed:',txt)
        attempts=len(re.findall(r'\[EXPL\] (?:feasible solution found|unable to reach feasibility)|\[CMPR\] (?:success|failed) at',txt))
        fp=d/'output/final_kit.json'
        try:width=st.unnest(json.loads(fp.read_text()))['solution']['strip_width']-2*pi.sw.SEP
        except Exception:width=None
        emit(dict(kind='micro',variant=label,sha256=sha,returncode=rc,timeout=killed,wall=wall,
                  separator_iterations=count if count else None,optimizer_attempts=attempts,
                  evals_per_second_log=rates,attempts_per_second=attempts/wall,end_width=width))
    target=Path('solver/parity_i1/bin/sparrow_i1')
    shutil.copy2(exe,target)
    d=root/'benchwork'/label;d.mkdir(parents=True)
    output=d/'output.json'
    rc,killed,wall=run([sys.executable,'solver/solve.py','--input',str(root/'bench/data/btc'/ (case+'.json')),
                       '--output',str(output),'--budget','120','--seed','42'],d,120)
    try:
        sol=json.loads(output.read_text())
        ok,v,a=pi.parity.check_with_margin(data,sol)
    except Exception:
        ok,v,a=False,{},{}
    metrics=output.with_suffix('.metrics.json')
    meta=json.loads(metrics.read_text()) if metrics.exists() else {}
    emit(dict(kind='solver',variant=label,sha256=sha,n=v.get('n',0),valid=v.get('valid',False),
              margin_ok=ok,wall=wall,returncode=rc,timeout=killed,source=meta.get('source'),
              timings=meta.get('timings'),input_sha256=hashlib.sha256((root/'bench/data/btc'/(case+'.json')).read_bytes()).hexdigest()))
if idx<2:
    # Same Python, solver and PS portable in a disposable Ubuntu 20.04 copy.
    uv=shutil.which('uv');assert uv
    shutil.copy2(uv,'uv')
    image='ubuntu:20.04'
    cmd=['docker','run','--rm','-v',str(root)+':/w','-w','/w',image,'bash','-ec',
         './uv python install 3.12 && ./uv venv --python 3.12 && ./uv pip install -r requirements.lock.txt && .venv/bin/python compat.py '+case]
    sp.run(cmd,check=True)

