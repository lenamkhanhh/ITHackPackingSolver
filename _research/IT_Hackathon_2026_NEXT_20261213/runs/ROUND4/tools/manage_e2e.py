"""Reproducible public-source mirroring; private metadata and artifact downloads."""
import argparse,hashlib,json,os,subprocess,tarfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent/'benchpub'
PRIVATE=ROOT.parent/'packingsolver'
RUNS=PRIVATE/'_research/IT_Hackathon_2026_NEXT_20261213/runs'
def git(*args,input=None,env=None):
    return subprocess.check_output(['git','-c','http.postBuffer=524288000','-c','http.version=HTTP/1.1',*args],cwd=ROOT,input=input,env=env).decode().strip()
def write(p,data):p.write_text(json.dumps(data,indent=2),encoding='utf8')
def run_tag(plan):
    tag=f"STEP{plan['step']}_DEV{plan['attempt']}"
    return tag+(f"_REPAIR{plan['infrastructure_revision']}" if plan.get('infrastructure_revision') else '')
def gh_read(*args):
    for attempt in range(3):
        try:return subprocess.check_output(['gh',*args],cwd=ROOT,timeout=35)
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
            if attempt==2:raise
            print('Retrying read-only GitHub request',flush=True);time.sleep(1)
def names():
    result=set(json.loads((ROOT/'budget31v4/SOURCES.json').read_text()).keys())
    result.update(['budget31/analyze.py','NOTICE','LICENSE-packingsolver',
       'budget31v2/native/LICENSE-sparrow','budget31v2/native/LICENSE-jagua-rs',
       'lib/m_arch/e2e_grow35.py','lib/m_arch/test_e2e_grow35.py',
       'lib/m_arch/e2e_parallel.py','lib/m_arch/test_e2e_parallel.py',
       'lib/m_arch/e2e_simd_pipeline.py','lib/m_arch/test_e2e_simd_pipeline.py','lib/m_arch/test_stable_blocks.py',
       'lib/m_arch/e2e_tune_block.py','lib/m_arch/test_e2e_tune_block.py','lib/m_arch/test_e2e_native_options.py'])
    result.update(['lib/m_arch/e2e_tuned_pipeline.py','lib/m_arch/test_e2e_tuned_pipeline.py',
                   'lib/m_arch/e2e_pairs.py','lib/m_arch/test_e2e_pairs.py'])
    result.update(['lib/m_arch/e2e_proxy_block.py','lib/m_arch/test_e2e_proxy_block.py',
                   'lib/m_arch/e2e_geometry_pipeline.py','lib/m_arch/test_e2e_geometry_pipeline.py'])
    result.update(['lib/m_arch/e2e_window_lns.py','lib/m_arch/test_e2e_window_lns.py'])
    result.update(['lib/m_arch/e2e_lns_probe.py','lib/m_arch/test_e2e_lns_probe.py'])
    result.update(['lib/m_arch/e2e_solver.py','lib/m_arch/test_e2e_solver.py'])
    result.update(git('ls-files','lib/m_arch/round2*.py','lib/m_arch/test_round2*.py','lib/m_arch/round3*.py','lib/m_arch/test_round3*.py','lib/m_arch/round4*.py','lib/m_arch/test_round4*.py').splitlines())
    result.update(['lib/m_arch/e2e_lns_hybrid.py','lib/m_arch/test_e2e_lns_hybrid.py',
                   'lib/m_arch/e2e_lns_pipeline.py','lib/m_arch/test_e2e_lns_pipeline.py'])
    result.update(git('ls-files','e2e26').splitlines())
    result.discard('e2e26/SOURCES.json')
    return sorted(result)
def freeze():
    hashes={n:hashlib.sha256(subprocess.check_output(['git','show','HEAD:'+n],cwd=ROOT)).hexdigest() for n in names()}
    write(ROOT/'e2e26/SOURCES.json',hashes)
    print(json.dumps(dict(files=len(hashes),checker=hashes['lib/m_check/checker.py'])))
def sync():
    entries={}
    for line in git('ls-tree','-r','HEAD').splitlines():
        meta,path=line.split('\t',1);mode,kind,sha=meta.split();entries[path]=(mode,sha)
    selected=names()+['e2e26/SOURCES.json']
    receipts={}
    remotes=[('wibu','wibulord2k7/geo-sweeps'),('ken','KenGieth/geo-sweeps')]
    state=json.loads((RUNS/'E2E_STATE.json').read_text())
    if state.get('six_accounts_user_override',{}).get('authorized'):
        for remote,repo in [('acc4','thegayaic-cpu/geo-sweeps'),('acc5','lenamkhanh070820072-cloud/geo-sweeps'),('acc6','user07080403-lab/geo-sweeps')]:
            assert repo in state['authorized_repositories']
            if remote not in git('remote').splitlines():git('remote','add',remote,'https://github.com/'+repo+'.git')
            else:assert git('remote','get-url',remote)=='https://github.com/'+repo+'.git'
            remotes.append((remote,repo))
    for remote,repo in remotes:
        git('fetch',remote,'main');parent=git('rev-parse',remote+'/main')
        env=dict(os.environ,GIT_INDEX_FILE=str(ROOT/'.git'/f'e2e26-{remote}.index'))
        git('read-tree',parent,env=env)
        lines=[f'{entries[n][0]} {entries[n][1]}\te2e26_snapshot/{n}\n' for n in selected]
        for wf in ['.github/workflows/e2e26.yml','.github/workflows/e2e26-tune.yml','.github/workflows/e2e26-val.yml','.github/workflows/e2e26-lnsprep.yml','.github/workflows/e2e26-lns.yml','.github/workflows/e2e26-lnsaudit.yml','.github/workflows/e2e26-large.yml','.github/workflows/e2e26-capacity.yml','.github/workflows/e2e26-round2.yml','.github/workflows/e2e26-round3.yml','.github/workflows/e2e26-round4.yml','.github/workflows/e2e26-round4-smoke.yml']:
            if wf not in entries:continue
            text=subprocess.check_output(['git','show','HEAD:'+wf],cwd=ROOT).decode()
            text=text.replace('    runs-on: ubuntu-24.04\n','    defaults:\n      run:\n        working-directory: e2e26_snapshot\n    runs-on: ubuntu-24.04\n')
            for path in ['evidence.tar.enc','verified.tar.enc','pilot-artifacts','source-artifacts','lns-inputs.tar.enc','probe-artifacts','large-artifacts','large-inputs','capacity.json','round2-artifacts','round3-artifacts','round4-artifacts','smoke-artifacts','smoke-evidence.tar.enc','smoke-verified.tar.enc']:
                text=text.replace('path: '+path+'\n','path: e2e26_snapshot/'+path+'\n')
            sha=git('hash-object','-w','--stdin',input=text.encode())
            lines.append(f'100644 {sha}\t{wf}\n')
        git('update-index','--index-info',input=''.join(lines).encode(),env=env)
        tree=git('write-tree',env=env)
        commit=git('commit-tree',tree,'-p',parent,'-m','bench: isolated E2E source snapshot, preserve repository history')
        git('push',remote,commit+':refs/heads/main')
        receipts[repo]=dict(parent=parent,commit=commit,snapshot='e2e26_snapshot',files=len(selected))
    write(RUNS/'E2E_SYNC.json',receipts);print(json.dumps(receipts))
def private_source():
    target=RUNS.parent/'e2e_engine'
    workflows=git('ls-files','.github/workflows/e2e26*.yml').splitlines()
    manifest=json.loads(subprocess.check_output(['git','show','HEAD:e2e26/SOURCES.json'],cwd=ROOT))
    for n in names()+['e2e26/SOURCES.json']+workflows:
        # Copy exact Git blobs (LF), including redistributable native artifacts.
        path=target/n;path.parent.mkdir(parents=True,exist_ok=True)
        if n in manifest and path.exists() and hashlib.sha256(path.read_bytes()).hexdigest()==manifest[n]:
            continue
        path.write_bytes(subprocess.check_output(['git','show','HEAD:'+n],cwd=ROOT))
    write(RUNS/'E2E_SOURCE.json',dict(public_commit=git('rev-parse','HEAD'),files=len(names())+1+len(workflows),
       private_source='e2e_engine',write_vinh_repository=False))
    print('Copied complete reproducible runtime to own private research directory')
def dispatch(resume=False,cohort='dev'):
    plan=json.loads((ROOT/'e2e26'/('PLAN_VAL.json' if cohort=='val' else 'PLAN.json')).read_text())
    ledger=json.loads((RUNS/'E2E_STATE.json').read_text())
    step=str(plan['step']);attempt=plan['attempt']
    assert ledger['current_step']==plan['step']
    for path,digest in ledger['guards'].items():
        assert hashlib.sha256((PRIVATE/path).read_bytes()).hexdigest()==digest,'Default solver changed'
    if cohort=='val':
        assert ledger['validation_used'][step]==resume,'Validation is one-use; resume only existing epoch'
    else:
        assert attempt<=2
        assert ledger['dev_attempts'][step]==(attempt if resume else attempt-1)
    assert not ledger['test_locked_used']
    if not resume:
        if cohort=='val':ledger['validation_used'][step]=True
        else:ledger['dev_attempts'][step]=attempt
        write(RUNS/'E2E_STATE.json',ledger)
    # Persist the tuning-use receipt before dispatching any native workload.
    if not resume:
        subprocess.run(['git','add','--',str((RUNS/'E2E_STATE.json').relative_to(PRIVATE))],cwd=PRIVATE,check=True)
        subprocess.run(['git','commit','-m',f'research: consume E2E step{step} {cohort} slot before dispatch'],cwd=PRIVATE,check=True)
        subprocess.run(['git','-c','http.postBuffer=524288000','-c','http.version=HTTP/1.1','push','origin','main'],cwd=PRIVATE,check=True)
    tag=f'STEP{step}_VAL' if cohort=='val' else run_tag(plan)
    workflow='e2e26-val.yml' if cohort=='val' else 'e2e26.yml'
    receipt_path=RUNS/(tag+'_RUNS.json')
    runs=json.loads(receipt_path.read_text()) if receipt_path.exists() else []
    sync_receipt=json.loads((RUNS/'E2E_SYNC.json').read_text())
    expected_main=json.loads((RUNS/'E2E_SOURCE.json').read_text())['public_commit']
    for i,repo in enumerate(plan['repositories']):
        if any(r['repository']==repo for r in runs):continue
        expected_sha=expected_main if i==0 else sync_receipt[repo]['commit']
        prior=json.loads(gh_read('run','list','-R',repo,'--workflow',workflow,'--limit','10','--json','databaseId,headSha,url,status'))
        matches=[r for r in prior if r['headSha']==expected_sha]
        if matches:
            runs.append(dict(repository=repo,shard=i,**matches[0]));write(receipt_path,runs);continue
        out=subprocess.check_output(['gh','workflow','run',workflow,'-R',repo,'-f',f'shard={i}'],cwd=ROOT).decode().strip()
        for retry in range(10):
            runlist=json.loads(gh_read('run','list','-R',repo,'--workflow',workflow,'--limit','1','--json','databaseId,headSha,url,status'))
            runlist=[r for r in runlist if r['headSha']==expected_sha]
            if runlist:break
            time.sleep(2)
        if not runlist:raise RuntimeError('Dispatch accepted but receipt pending: '+repo)
        runs.append(dict(repository=repo,shard=i,**runlist[0]));print(json.dumps(runs[-1]),flush=True)
        write(receipt_path,runs)
def collect(cohort='dev'):
    plan=json.loads((ROOT/'e2e26'/('PLAN_VAL.json' if cohort=='val' else 'PLAN.json')).read_text())
    tag=f"STEP{plan['step']}_VAL" if cohort=='val' else run_tag(plan)
    runs=json.loads((RUNS/(tag+'_RUNS.json')).read_text());rows=[];receipts=[]
    env=dict(os.environ,MVP_ARTIFACT_KEY=(PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
    for run in runs:
        dest=RUNS.parent/'remote_reports'/tag/str(run['shard']);dest.mkdir(parents=True,exist_ok=True)
        artifact=('val-verified-' if cohort=='val' else 'verified-')+str(run['shard'])
        if not (dest/'verified.tar.enc').exists():
            subprocess.run(['gh','run','download',str(run['databaseId']),'-R',run['repository'],'-n',artifact,'-D',str(dest)],check=True)
        archive=dest/'verified.tar.gz'
        subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(dest/'verified.tar.enc'),'-out',str(archive),'-pass','env:MVP_ARTIFACT_KEY'],check=True,env=env,capture_output=True)
        with tarfile.open(archive) as tar:tar.extractall(dest,filter='data')
        rows.extend(json.loads(line) for line in (dest/'verified/verified_rows.jsonl').read_text().splitlines())
        receipts.append(json.loads((dest/'verified/receipt.json').read_text()))
    (RUNS/(tag+'_ROWS.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8')
    write(RUNS/(tag+'_RECEIPTS.json'),receipts)
    print(json.dumps(dict(tag=tag,rows=len(rows),receipts=len(receipts))))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','sync','private_source','dispatch','resume_dispatch','collect'])
    p.add_argument('--cohort',choices=['dev','val'],default='dev');a=p.parse_args()
    if a.action=='resume_dispatch':dispatch(resume=True,cohort=a.cohort)
    elif a.action=='dispatch':dispatch(cohort=a.cohort)
    elif a.action=='collect':collect(cohort=a.cohort)
    else:globals()[a.action]()
