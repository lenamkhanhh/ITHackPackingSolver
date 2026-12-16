"""Encrypt only required source and unlocked cases, publish isolated Actions branches."""
import io,json,os,tarfile,subprocess as sp,concurrent.futures as cf,sys
from pathlib import Path
root=Path.cwd()
out=Path(os.environ['SPARROW_AB_OUT'])
key=Path(os.environ['SPARROW_AB_KEY'])
assert not out.resolve().is_relative_to(root)
mode=sys.argv[1]
owners=['lenamkhanhh','wibulord2k7','KenGieth','thegayaic-cpu','lenamkhanh070820072-cloud','user07080403-lab']
def git(*a):return sp.check_output(['git',*a])
rev='be1ceda6388eb3b1d0894c7768fe947a9a1e0ea8'
files={}
if mode=='build':
    for n in ('Cargo.lock','combined.patch','tune_patch.py','parity_c4_patch.py'):
        p='solver/parity_i1/bin/'+n;files[p]=git('show',rev+':'+p)
    files['build.sh']=Path('experiments/sparrow_build_ab/build.sh').read_bytes()
else:
    for p in git('ls-tree','-r','--name-only',rev,'--','solver','checker','requirements.lock.txt').decode().splitlines():
        if '/corpus/' not in p:files[p]=git('show',rev+':'+p)
    files['native/G']=git('show','fd8f502:solver/parity_i1/bin/sparrow_i1')
    files['native/M']=git('show',rev+':solver/parity_i1/bin/sparrow_i1')
    rows=[json.loads(l) for l in Path('results/i1_btc/BTC790_FIX_ROWS.jsonl').read_text().splitlines()]
    full=sorted((r for r in rows if r['method']=='parity_i1'),key=lambda r:r['case_index'])
    assert len(full)==790 and [r['case_index'] for r in full]==list(range(790))
    cases=[r['case_id'] for r in full[300:500]]
    assert len(cases)==200 and all(r['split']!='test_locked' for r in full[300:500])
    files['cases.json']=json.dumps(cases).encode()
    for c in cases:
        p='bench/data/btc/'+c+'.json';files[p]=git('show',rev+':'+p)
    files['measure.py']=Path('experiments/sparrow_build_ab/measure.py').read_bytes()
    files['compat.py']=Path('experiments/sparrow_build_ab/compat.py').read_bytes()
buf=io.BytesIO()
with tarfile.open(fileobj=buf,mode='w:gz') as ar:
    for n,b in files.items():
        t=tarfile.TarInfo(n);t.size=len(b);t.mode=0o755;ar.addfile(t,io.BytesIO(b))
sealed=sp.check_output(['openssl','enc','-aes-256-cbc','-pbkdf2','-iter','200000','-pass','file:'+str(key)],input=buf.getvalue())
def launch(i):
    owner=owners[i]
    branch='codex/sparrow-ab-'+mode
    d=out/mode/owner;d.mkdir(parents=True,exist_ok=False)
    text=Path('experiments/sparrow_build_ab/'+mode+'.yml').read_text()
    if mode!='build':text=text.replace('ENTRIES',json.dumps(cases[i::6])).replace('BUILDRUN',os.environ['SPARROW_AB_BUILDRUN'])
    p=d/'.github/workflows'/('sparrow-ab-'+mode+'.yml');p.parent.mkdir(parents=True);p.write_bytes(text.encode())
    (d/'bundle.enc').write_bytes(sealed)
    def g(*a):sp.run(['git','-C',str(d),*a],check=True,stdout=sp.DEVNULL)
    g('init','-b',branch);g('add','.github','bundle.enc');g('commit','-m','ci: isolated Sparrow build comparison')
    g('-c','credential.helper=','-c','credential.helper=!gh auth git-credential','push','https://github.com/'+owner+'/geo-sweeps.git','HEAD:refs/heads/'+branch)
    print(owner,branch,flush=True)
with cf.ThreadPoolExecutor(6) as pool:list(pool.map(launch,[0] if mode=='build' else range(6)))
