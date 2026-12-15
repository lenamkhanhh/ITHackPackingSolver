"""Render encrypted payloads and launch only isolated benchmark branches."""
import concurrent.futures as cf
import io
import json
import os
from pathlib import Path
import subprocess as sp
import tarfile

root=Path.cwd()
dest=Path(os.environ['MINHV16_OUT'])
key=Path(os.environ['MINHV16_KEY'])
assert not dest.resolve().is_relative_to(root)
def git(*args):return sp.check_output(['git',*args])
cases=list(dict.fromkeys(json.loads(l)['case_id'] for l in Path('results/E2E/ROUND2/LARGE_REFERENCE_ROWS.jsonl').read_text().splitlines()))
assert len(cases)==33
plan=json.loads(Path('bench/plans/E2E/ROUND2/LARGE_REFERENCE_PLAN.json').read_text())
assert set(cases)=={x['id'] for x in plan['cases']}
assert all(x['split'] in ('external_nonlocked','dev','val') for x in plan['cases'])
buf=io.BytesIO()
with tarfile.open(fileobj=buf,mode='w:gz') as ar:
    files={p:git('show','fd8f502:'+p) for p in git('ls-tree','-r','--name-only','fd8f502','--','solver','checker','requirements.lock.txt').decode().splitlines() if '/corpus/' not in p}
    for c in cases:files['bench/data/btc/'+c+'.json']=git('show','fd8f502:bench/data/btc/'+c+'.json')
    files['cases.json']=json.dumps(cases).encode()
    files['run.py']=Path('experiments/minh_v16/run.py').read_bytes()
    for n,b in files.items():
        t=tarfile.TarInfo(n);t.size=len(b);t.mode=0o755;ar.addfile(t,io.BytesIO(b))
sealed=sp.check_output(['openssl','enc','-aes-256-cbc','-pbkdf2','-iter','200000','-pass','file:'+str(key)],input=buf.getvalue())
owners=['lenamkhanhh','wibulord2k7','KenGieth','thegayaic-cpu','lenamkhanh070820072-cloud','user07080403-lab']
def launch(i):
    owner=owners[i]
    d=dest/owner
    d.mkdir(parents=True,exist_ok=False)
    y=Path('experiments/minh_v16/workflow.yml').read_text().replace('CASES',json.dumps(cases[i::6]))
    p=d/'.github/workflows/minh-v16.yml'
    p.parent.mkdir(parents=True)
    p.write_bytes(y.encode())
    (d/'bundle.enc').write_bytes(sealed)
    def g(*a):sp.run(['git','-C',str(d),*a],check=True,stdout=sp.DEVNULL)
    g('init','-b','codex/minh-v16-run')
    g('add','.github/workflows/minh-v16.yml','bundle.enc')
    g('commit','-m','ci: paired v16 reference measurement')
    g('-c','credential.helper=','-c','credential.helper=!gh auth git-credential','push','https://github.com/'+owner+'/geo-sweeps.git','HEAD:refs/heads/codex/minh-v16-run')
    print(owner,cases[i::6],flush=True)
with cf.ThreadPoolExecutor(6) as pool:list(pool.map(launch,range(6)))

