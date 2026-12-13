"""One frozen DEV component epoch, paired execution on three authorized repos."""
import argparse,json,os,subprocess,tarfile
from pathlib import Path
import manage_e2e as c


def dispatch():
    plan=json.loads((c.ROOT/'e2e26/PLAN_LNS.json').read_text());state=json.loads((c.RUNS/'E2E_STATE.json').read_text())
    assert state['current_step']==5 and not state['test_locked_used']
    attempt=plan['attempt'];tag='STEP5_COMPONENT'+(str(attempt) if attempt>1 else '')
    receipt=c.RUNS/(tag+'_RUNS.json')
    runs=json.loads(receipt.read_text()) if receipt.exists() else []
    if state['dev_attempts']['5']==attempt-1:
        state['dev_attempts']['5']=attempt;state['step5_component_used']=True;c.write(c.RUNS/'E2E_STATE.json',state)
        subprocess.run(['git','add','--',str((c.RUNS/'E2E_STATE.json').relative_to(c.PRIVATE))],cwd=c.PRIVATE,check=True)
        subprocess.run(['git','commit','-m','research: consume step5 fixed-strip DEV component epoch'],cwd=c.PRIVATE,check=True)
        subprocess.run(['git','-c','http.postBuffer=524288000','-c','http.version=HTTP/1.1','push','origin','main'],cwd=c.PRIVATE,check=True)
    assert attempt<=2 and state['dev_attempts']['5']==attempt and state['step5_component_used']
    sync=json.loads((c.RUNS/'E2E_SYNC.json').read_text());source=json.loads((c.RUNS/'E2E_SOURCE.json').read_text())['public_commit']
    for i,repo in enumerate(plan['repositories']):
        if any(r['repository']==repo for r in runs):continue
        expected=source if i==0 else sync[repo]['commit']
        previous=json.loads(c.gh_read('run','list','-R',repo,'--workflow','e2e26-lns.yml','--limit','10','--json','databaseId,headSha,status,url'))
        found=[r for r in previous if r['headSha']==expected]
        if not found:
            print(subprocess.check_output(['gh','workflow','run','e2e26-lns.yml','-R',repo,'-f',f'shard={i}'],text=True).strip(),flush=True)
            previous=json.loads(c.gh_read('run','list','-R',repo,'--workflow','e2e26-lns.yml','--limit','10','--json','databaseId,headSha,status,url'))
            found=[r for r in previous if r['headSha']==expected]
        if not found:raise RuntimeError('Dispatch accepted; resume after receipt becomes visible')
        runs.append(dict(repository=repo,shard=i,**found[0]));c.write(receipt,runs);print(json.dumps(runs[-1]),flush=True)


def collect():
    plan=json.loads((c.ROOT/'e2e26/PLAN_LNS.json').read_text());attempt=plan['attempt']
    tag='STEP5_COMPONENT'+(str(attempt) if attempt>1 else '')
    audited=c.RUNS/(tag+'_REJUDGE_RUNS.json')
    runs=json.loads((audited if audited.exists() else c.RUNS/(tag+'_RUNS.json')).read_text());rows=[];receipts=[]
    env=dict(os.environ,MVP_ARTIFACT_KEY=(c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
    for r in runs:
        epoch=tag+'_AUDIT1' if audited.exists() else tag
        dest=c.RUNS.parent/f"remote_reports/{epoch}/{r['shard']}";dest.mkdir(parents=True,exist_ok=True)
        if not (dest/'verified.tar.enc').exists():
            subprocess.run(['gh','run','download',str(r['databaseId']),'-R',r['repository'],'-n',f"lns-verified-{r['shard']}",'-D',str(dest)],check=True)
        archive=dest/'verified.tar.gz'
        subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(dest/'verified.tar.enc'),'-out',str(archive),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
        with tarfile.open(archive) as tar:tar.extractall(dest,filter='data')
        rows.extend(json.loads(s) for s in (dest/'verified/rows.jsonl').read_text().splitlines())
        receipt=json.loads((dest/'verified/receipt.json').read_text())
        if audited.exists():
            receipt.update(data_only_regrade_run=r['databaseId'],source_solver_run=r['source_solver_run'],
                numeric_reproduction=json.loads((dest/'verified/numeric_differences.json').read_text()))
        receipts.append(receipt)
    (c.RUNS/(tag+'_ROWS.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8')
    c.write(c.RUNS/(tag+'_RECEIPTS.json'),receipts);print(json.dumps(dict(rows=len(rows))))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['dispatch','collect']);a=p.parse_args();globals()[a.action]()
