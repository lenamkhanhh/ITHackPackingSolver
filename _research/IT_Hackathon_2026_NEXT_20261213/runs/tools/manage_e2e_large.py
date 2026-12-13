"""One evaluation per fixed cohort, data-only collection, no local native work."""
import argparse,json,math,os,re,subprocess,tarfile
from pathlib import Path
import manage_e2e as c


def tag(cohort):return ('STEP8_' if cohort.startswith('locked') else 'STEP7_')+cohort.upper()


def dispatch(cohort):
    plan=json.loads((c.ROOT/f'e2e26/large/{cohort}.json').read_text());state=json.loads((c.RUNS/'E2E_STATE.json').read_text())
    for path,digest in state['guards'].items():assert c.hashlib.sha256((c.PRIVATE/path).read_bytes()).hexdigest()==digest
    assert state.get('step6_qualified')
    if len(plan['repositories'])>3:assert state.get('six_accounts_ready'),'Additional accounts need successful data-key/CPU preflight'
    pinned=json.loads((c.RUNS/'STEP7_FIXED_SOLVER.json').read_text())['files']
    manifest=json.loads((c.ROOT/'e2e26/SOURCES.json').read_text())
    assert all(manifest[k]==v for k,v in pinned.items()),'Solver changed during large audit'
    if cohort.startswith('locked'):
        assert state.get('step7_passed') and state.get('frozen_code') and state['current_step']==8
    else:
        assert state['current_step']==7 and not state['test_locked_used']
        if cohort=='reference':assert state.get('step7_holdout_completed')
        if cohort=='btc':assert state.get('step7_reference_completed')
    started=tag(cohort)+'_started';receipt=c.RUNS/(tag(cohort)+'_RUNS.json')
    runs=json.loads(receipt.read_text()) if receipt.exists() else []
    if not state.get(started):
        state[started]=True
        if cohort=='holdout':state['holdout_used']=True
        elif cohort=='reference':state['reference33_used']=True
        elif cohort=='btc':state['btc790_used']=True
        elif cohort=='locked':state['test_locked_used']=True
        c.write(c.RUNS/'E2E_STATE.json',state)
        subprocess.run(['git','add','--',str((c.RUNS/'E2E_STATE.json').relative_to(c.PRIVATE))],cwd=c.PRIVATE,check=True)
        subprocess.run(['git','commit','-m',f'research: consume one-use {cohort} evaluation before dispatch'],cwd=c.PRIVATE,check=True)
        subprocess.run(['git','-c','http.postBuffer=524288000','-c','http.version=HTTP/1.1','push','origin','main'],cwd=c.PRIVATE,check=True)
    sync=json.loads((c.RUNS/'E2E_SYNC.json').read_text());main=json.loads((c.RUNS/'E2E_SOURCE.json').read_text())['public_commit']
    for i,repo in enumerate(plan['repositories']):
        if any(r['repository']==repo for r in runs):continue
        source=main if i==0 else sync[repo]['commit']
        args=[]
        minh_artifact_run=None
        reuse=c.RUNS/'STEP7_BLACKBOX_REUSE.json'
        if cohort=='reference' and reuse.exists():
            minh_artifact_run=json.loads(reuse.read_text())[repo]['run_id']
            args+=['-f','minh_run='+str(minh_artifact_run)]
        if cohort.startswith('locked'):
            source=state['frozen_code']['repositories'][repo]
            data=json.loads((c.RUNS/'LOCKED_PAYLOAD_RUNS.json').read_text())
            args+=['-f','solver_commit='+source,'-f','data_run='+str(next(r['databaseId'] for r in data if r['repository']==repo))]
            if cohort=='locked_reference':
                baseline=json.loads((c.RUNS/'STEP7_REFERENCE_RUNS.json').read_text())
                prior=next(r for r in baseline if r['repository']==repo)
                minh_artifact_run=prior.get('minh_artifact_run',prior['databaseId'])
                args+=['-f','minh_run='+str(minh_artifact_run)]
        expected_title=f'Large frozen audit {cohort} shard {i}'
        prior=json.loads(c.gh_read('run','list','-R',repo,'--workflow','e2e26-large.yml','--limit','20','--json','databaseId,headSha,status,url,displayTitle'))
        found=[r for r in prior if r['displayTitle']==expected_title and (r['headSha']==source or cohort.startswith('locked'))]
        size=1 if cohort in ['reference','locked_reference'] else 2
        batches=list(range(math.ceil(sum(j%len(plan['repositories'])==i for j in range(len(plan['cases'])))/size)))
        if not found:
            accepted=subprocess.check_output(['gh','workflow','run','e2e26-large.yml','-R',repo,'-f','cohort='+cohort,
                '-f',f'shard={i}','-f','batches='+json.dumps(batches,separators=(',',':')),*args],text=True).strip()
            print(accepted,flush=True)
            direct=re.search(r'https://github.com/[^\s]+/actions/runs/(\d+)',accepted)
            if direct:
                found=[dict(databaseId=int(direct.group(1)),headSha=source,status='queued',url=direct.group(0),displayTitle=expected_title)]
            else:
                prior=json.loads(c.gh_read('run','list','-R',repo,'--workflow','e2e26-large.yml','--limit','20','--json','databaseId,headSha,status,url,displayTitle'))
                found=[r for r in prior if r['displayTitle']==expected_title]
        if not found:raise RuntimeError('Dispatch accepted; resume to retrieve receipt')
        runs.append(dict(repository=repo,shard=i,solver_source_commit=source,cases_per_job=size,minh_artifact_run=minh_artifact_run,**found[0]));c.write(receipt,runs)
        print(json.dumps(runs[-1]),flush=True)


def collect(cohort):
    runs=json.loads((c.RUNS/(tag(cohort)+'_RUNS.json')).read_text());rows=[];receipts=[]
    plan=json.loads((c.ROOT/f'e2e26/large/{cohort}.json').read_text())
    assert len(runs)==len(plan['repositories']),'Need every original dispatch receipt'
    env=dict(os.environ,MVP_ARTIFACT_KEY=(c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
    for r in runs:
        dest=c.RUNS.parent/f"remote_reports/{tag(cohort)}/{r['shard']}";dest.mkdir(parents=True,exist_ok=True)
        if not (dest/'verified.tar.enc').exists():
            subprocess.run(['gh','run','download',str(r['databaseId']),'-R',r['repository'],'-n',f"large-verified-{cohort}-{r['shard']}",'-D',str(dest)],check=True)
        archive=dest/'verified.tar.gz'
        subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(dest/'verified.tar.enc'),'-out',str(archive),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
        with tarfile.open(archive) as tar:tar.extractall(dest,filter='data')
        rows.extend(json.loads(s) for s in (dest/'large_verified/rows.jsonl').read_text().splitlines())
        receipts.append(json.loads((dest/'large_verified/receipt.json').read_text()))
    plan=json.loads((c.ROOT/f'e2e26/large/{cohort}.json').read_text())
    expected={(x['id'],m) for x in plan['cases'] for m in plan['methods']}
    assert len(rows)==len(expected) and {(r['case_id'],r['method']) for r in rows}==expected
    (c.RUNS/(tag(cohort)+'_ROWS.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8')
    c.write(c.RUNS/(tag(cohort)+'_RECEIPTS.json'),receipts)
    state=json.loads((c.RUNS/'E2E_STATE.json').read_text());state[f'step7_{cohort}_completed' if not cohort.startswith('locked') else 'step8_'+cohort+'_completed']=True
    c.write(c.RUNS/'E2E_STATE.json',state);print(json.dumps(dict(cohort=cohort,rows=len(rows),receipts=len(receipts))))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['dispatch','collect']);p.add_argument('--cohort',required=True,
        choices=['holdout','reference','btc','locked','locked_reference']);a=p.parse_args()
    globals()[a.action](a.cohort)
