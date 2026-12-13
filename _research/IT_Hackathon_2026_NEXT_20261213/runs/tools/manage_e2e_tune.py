"""Exactly-once tuning receipts, source mirroring in manage_e2e, no local solver."""
import argparse,hashlib,json,os,subprocess,tarfile
from pathlib import Path
import manage_e2e as common
ROOT,PRIVATE,RUNS=common.ROOT,common.PRIVATE,common.RUNS


def dispatch(mode,resume=False):
    plan_path=ROOT/'e2e26'/('TUNE_SEARCH.json' if mode=='search' else 'TUNE_CONFIRM.json')
    plan=json.loads(plan_path.read_text(encoding='utf8'));assert plan['mode']==mode
    ledger=json.loads((RUNS/'E2E_STATE.json').read_text());assert ledger['current_step']==3 and not ledger['test_locked_used']
    for name,expected in ledger['guards'].items():assert hashlib.sha256((PRIVATE/name).read_bytes()).hexdigest()==expected
    source=json.loads((RUNS/'E2E_SOURCE.json').read_text());assert common.git('rev-parse','HEAD')==source['public_commit']
    tag='STEP3_SEARCH1' if mode=='search' else 'STEP3_CONFIRM'
    if not resume:
        if mode=='search':
            assert ledger.get('step3_wide_attempts',0)<2 and ledger['dev_attempts']['3']==0
            ledger['step3_wide_attempts']=ledger.get('step3_wide_attempts',0)+1;ledger['dev_attempts']['3']=1
        else:
            assert not ledger.get('step3_confirmation_used',False)
            ledger['step3_confirmation_used']=True
        ledger[tag+'_source']=source['public_commit'];common.write(RUNS/'E2E_STATE.json',ledger)
        subprocess.run(['git','add','--',str((RUNS/'E2E_STATE.json').relative_to(PRIVATE))],cwd=PRIVATE,check=True)
        subprocess.run(['git','commit','-m','research: consume '+tag+' before native dispatch'],cwd=PRIVATE,check=True)
        subprocess.run(['git','-c','http.postBuffer=524288000','-c','http.version=HTTP/1.1','push','origin','main'],cwd=PRIVATE,check=True)
    else:assert ledger[tag+'_source']==source['public_commit']
    receipt=RUNS/(tag+'_RUNS.json');runs=json.loads(receipt.read_text()) if receipt.exists() else []
    sync=json.loads((RUNS/'E2E_SYNC.json').read_text())
    for i,repo in enumerate(plan['repositories']):
        if any(r['repository']==repo for r in runs):continue
        expected=source['public_commit'] if i==0 else sync[repo]['commit']
        def find():
            rows=json.loads(common.gh_read('run','list','-R',repo,'--workflow','e2e26-tune.yml','--limit','10',
                '--json','databaseId,headSha,url,status,displayTitle'))
            return [r for r in rows if r['headSha']==expected and ('step3 '+mode+' ') in r['displayTitle']]
        matches=find()
        if not matches:
            subprocess.run(['gh','workflow','run','e2e26-tune.yml','-R',repo,'-f',f'shard={i}','-f','mode='+mode],check=True,cwd=ROOT,timeout=40)
            for retry in range(10):
                matches=find()
                if matches:break
                common.time.sleep(1)
        if not matches:raise RuntimeError('Dispatch receipt still pending: '+repo)
        runs.append(dict(repository=repo,shard=i,**matches[0]));common.write(receipt,runs)
        print(json.dumps(runs[-1]),flush=True)


def collect(mode):
    tag='STEP3_SEARCH1' if mode=='search' else 'STEP3_CONFIRM'
    runs=json.loads((RUNS/(tag+'_RUNS.json')).read_text());assert len(runs)==3
    env=dict(os.environ,MVP_ARTIFACT_KEY=(PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
    rows=[];receipts=[]
    for run in runs:
        dest=RUNS.parent/'remote_reports'/tag/str(run['shard']);dest.mkdir(parents=True,exist_ok=True)
        cipher=dest/'verified.tar.enc';plain=dest/'verified.tar.gz'
        if not cipher.exists():
            subprocess.run(['gh','run','download',str(run['databaseId']),'-R',run['repository'],'-n',f"tune-verified-{mode}-{run['shard']}",'-D',str(dest)],check=True)
        subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(cipher),'-out',str(plain),
            '-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
        with tarfile.open(plain) as archive:archive.extractall(dest,filter='data')
        receipt=json.loads((dest/'verified/receipt.json').read_text())
        assert receipt['run_id']==str(run['databaseId']) and receipt['repository']==run['repository'] and receipt['mode']==mode
        receipts.append(receipt)
        rows.extend(json.loads(line) for line in (dest/'verified/verified_rows.jsonl').read_text().splitlines())
    (RUNS/(tag+'_ROWS.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8')
    common.write(RUNS/(tag+'_RECEIPTS.json'),receipts);print(json.dumps(dict(tag=tag,rows=len(rows),receipts=3)))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['dispatch','resume','collect'])
    p.add_argument('--mode',choices=['search','confirmation'],default='search');a=p.parse_args()
    if a.action=='collect':collect(a.mode)
    else:dispatch(a.mode,resume=a.action=='resume')
