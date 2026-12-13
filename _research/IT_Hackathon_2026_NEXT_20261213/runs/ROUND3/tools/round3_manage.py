"""Final round ledger and authorized Actions execution; never a local solver."""
import argparse,datetime,hashlib,json,os,re,subprocess,sys,tarfile
from pathlib import Path
import manage_e2e as c
from round2_manage import owners
B=c.ROOT;N=c.RUNS.parent;R=c.RUNS/'ROUND3';R.mkdir(exist_ok=True);PROTO=B/'e2e26/round3'
DEADLINE=datetime.datetime.fromisoformat('2026-12-14T08:00:00+07:00')
read=lambda p:json.loads(Path(p).read_text(encoding='utf8'))


def write(path,value):Path(path).write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf8',newline='\n')


def time_guard():
    if datetime.datetime.now(datetime.timezone.utc)>=DEADLINE:raise RuntimeError('Round3 deadline reached; stop and report,never dispatch more work')


def init():
    if (R/'STATE.json').exists():return
    prior=read(c.RUNS/'ROUND2/STATE.json');assert not prior['locked_used'] and not prior['default_changed']
    write(R/'STATE.json',dict(round=3,final_round=True,current='dev',deadline_local=DEADLINE.isoformat(),
        plan_sha256=hashlib.sha256((N/'CODEX_E2E.md').read_bytes()).hexdigest(),
        user_gate_clarification='Apply BOTH section7 V3 gates AND section3 metrics; user explicitly confirmed in chat',
        guards=prior['guards'],checker=prior['checker'],repositories=prior['repositories'],
        baseline_source=read(c.RUNS/'ROUND2/SOURCE.json'),dev_used=0,val_used=False,large_used={},locked_used=False,default_changed=False,
        fixed_parameters=dict(cut=65,reserve=35,engine_gap=1.01,paid_default_profile='gap102',internal_budget=105,
            block_share=.9,max_pieces=96,shrink=.002,threads=3,seed=42),
        policy='DEV1 then at most ONE implementation-only repair; no parameter search,no round4'))


def plan_dev():
    init();state=read(R/'STATE.json');assert state['dev_used']==0 and state['current']=='dev'
    cases=read(c.RUNS/'DEV40.json')['cases']
    methods=dict(default=dict(script='lib/m_arch/solver_v2.py',budget=105,args=['--profile','gap102','--rot-mode','hybrid','--threads','3']),
        control=dict(script='lib/m_arch/e2e_solver.py',budget=120,args=[]),
        v3=dict(script='lib/m_arch/round3_solver.py',budget=120,args=[]))
    plan=dict(epoch='V3_DEV1',cohort='dev',attempt=1,cases=cases,methods=methods,seed=42,
        checker_sha256=state['checker'],data_dir='e2e26_data',data_archive='e2e26/dev40.tar.enc',
        repositories=state['repositories'],owners=owners(len(cases),[20,20,20,7,7,7]),
        gates='Ownvalid+margin,maxwall110;eachpaidfallback>=35;worstlossvsdefault<=1;total>=control;BTC>control(section3)',
        fixed_parameters=state['fixed_parameters'],
        default_estimate='Current-instance area upper bound already used by original default; no cached result lookup',
        gap_scope='1.01 cold/continued engine for every case; original paid default fallback remains gap102 as required by section1')
    write(PROTO/'PLAN.json',plan);write(R/(plan['epoch']+'_PLAN.json'),plan)


def persist(message):
    paths=[R,N/'e2e_engine',N/'CODEX_E2E.md',c.RUNS/'E2E_SOURCE.json',c.RUNS/'E2E_SYNC.json']
    subprocess.run(['git','add','--',*[str(p.relative_to(c.PRIVATE)) for p in paths]],cwd=c.PRIVATE,check=True,capture_output=True)
    subprocess.run(['git','commit','-m',message],cwd=c.PRIVATE,check=True)
    subprocess.run(['git','-c','http.postBuffer=524288000','-c','http.version=HTTP/1.1','push','origin','main'],cwd=c.PRIVATE,check=True)


def package():
    time_guard();state=read(R/'STATE.json')
    c.git('add','--','e2e26/round3','lib/m_arch/round3_solver.py','lib/m_arch/test_round3_solver.py','.github/workflows/e2e26-round3.yml','NOTICE')
    c.git('commit','-m','bench: freeze final '+read(PROTO/'PLAN.json')['epoch']+' watchdog and gap101')
    c.freeze();c.git('add','--','e2e26/SOURCES.json');c.git('commit','-m','bench: pin final V3 runtime digests')
    old=json.loads(subprocess.check_output(['git','show',state['baseline_source']['public_commit']+':e2e26/SOURCES.json'],cwd=B))
    new=read(B/'e2e26/SOURCES.json')
    baseline=[p for p in old if p.startswith('lib/') or '/native/' in p or p=='e2e26/RETAINED.json']
    assert all(old[p]==new.get(p) for p in baseline),'Existing baseline was changed'
    write(R/'BASELINE_HASH_AUDIT.json',dict(original_modules_and_native_unchanged=True,files=len(baseline),round2_source=state['baseline_source']['public_commit']))
    c.git('push','origin','main');c.sync();c.private_source()
    write(R/'SOURCE.json',read(c.RUNS/'E2E_SOURCE.json'));write(R/'SYNC.json',read(c.RUNS/'E2E_SYNC.json'))
    target=R/'tools';target.mkdir(exist_ok=True)
    for name in ['round3_manage.py','round3_analyze.py','round3_watch.py','round3_report.py','manage_e2e.py','analyze_e2e_large.py']:
        if (B.parent/name).exists():(target/name).write_bytes((B.parent/name).read_bytes())


def dispatch():
    time_guard();plan=read(PROTO/'PLAN.json');epoch=plan['epoch'];state=read(R/'STATE.json')
    blob=subprocess.check_output(['git','show','HEAD:e2e26/round3/PLAN.json'],cwd=B);assert json.loads(blob)==plan
    digest=hashlib.sha256(blob).hexdigest();assert not state['locked_used']
    for path,expected in state['guards'].items():assert hashlib.sha256((c.PRIVATE/path).read_bytes()).hexdigest()==expected
    if epoch not in state.get('epochs',{}):
        cohort=plan['cohort']
        assert cohort=='dev' or not state.get('v3_dev_only'),'User stopped V3 afterDEV; transition toRound4 instead'
        if cohort=='dev':
            assert state['current']=='dev' and state['dev_used']<2
            if state['dev_used']:assert (R/'IMPLEMENTATION_REPAIR.json').exists()
            state['dev_used']+=1
        elif cohort=='val':assert state['current']=='val' and not state['val_used'];state['val_used']=True
        else:
            assert state['current']=='large' and cohort not in state['large_used']
            previous={'holdout':None,'btc':'holdout','reference':'btc'}[cohort]
            if previous:assert state['large_used'].get(previous,{}).get('completed')
            state['large_used'][cohort]=dict(started=True,third_use=True)
            manifest=read(B/'e2e26/SOURCES.json');pinned=read(R/'FIXED_SOLVER.json')['files']
            assert all(manifest.get(k)==v for k,v in pinned.items()),'Solver changed during large audit'
        state.setdefault('epochs',{})[epoch]=dict(started=True,plan_sha256=digest,source=read(R/'SOURCE.json'),sync=read(R/'SYNC.json'))
        write(R/'STATE.json',state);persist('research: preregister final '+epoch+' before native evaluation')
    assert state['epochs'][epoch]['plan_sha256']==digest
    dest=R/(epoch+'_RUNS.json');runs=read(dest) if dest.exists() else []
    source=read(R/'SOURCE.json')['public_commit'];sync=read(R/'SYNC.json')
    for owner,repo in enumerate(plan['repositories']):
        indices=[i for i,j in enumerate(plan['owners']) if j==owner]
        if not indices or any(r['repository']==repo for r in runs):continue
        expected=source if owner==0 else sync[repo]['commit'];title=f'Round3 {epoch} account {owner}'
        prior=json.loads(c.gh_read('run','list','-R',repo,'--workflow','e2e26-round3.yml','--limit','15','--json','databaseId,headSha,status,url,displayTitle'))
        matches=[r for r in prior if r['headSha']==expected and r['displayTitle']==title]
        if not matches:
            extra=[]
            if plan['cohort']=='reference':extra=['-f','minh_run='+str(read(c.RUNS/'STEP7_BLACKBOX_REUSE.json')[repo]['run_id'])]
            out=subprocess.check_output(['gh','workflow','run','e2e26-round3.yml','-R',repo,'-f','epoch='+epoch,'-f',f'owner={owner}',
                '-f','cases='+json.dumps(indices,separators=(',',':')),'-f','data_archive='+plan['data_archive'],*extra],text=True)
            match=re.search(r'https://github.com/[^\s]+/actions/runs/(\d+)',out);assert match,out
            matches=[dict(databaseId=int(match.group(1)),headSha=expected,status='queued',url=match.group(0),displayTitle=title)]
        runs.append(dict(repository=repo,owner=owner,cases=len(indices),**matches[0]));write(dest,runs);print(json.dumps(runs[-1]),flush=True)


def collect():
    plan=read(PROTO/'PLAN.json');epoch=plan['epoch'];runs=read(R/(epoch+'_RUNS.json'));rows=[];receipts=[]
    assert len(runs)==len(set(plan['owners']))
    env=dict(os.environ,MVP_ARTIFACT_KEY=(c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
    for run in runs:
        dest=N/f"remote_reports/ROUND3/{epoch}/{run['owner']}";dest.mkdir(parents=True,exist_ok=True)
        if not (dest/'verified.tar.enc').exists():subprocess.run(['gh','run','download',str(run['databaseId']),'-R',run['repository'],'-n','round3-verified','-D',str(dest)],check=True)
        archive=dest/'verified.tar.gz'
        subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(dest/'verified.tar.enc'),'-out',str(archive),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
        with tarfile.open(archive) as tar:tar.extractall(dest,filter='data')
        rows.extend(json.loads(s) for s in (dest/'verified/rows.jsonl').read_text().splitlines());receipts.append(read(dest/'verified/receipt.json'))
    assert len(rows)==len(plan['cases'])*len(plan['methods'])
    assert {(r['case_id'],r['method']) for r in rows}=={(case['id'],method) for case in plan['cases'] for method in plan['methods']}
    (R/(epoch+'_ROWS.jsonl')).write_text(''.join(json.dumps(row)+'\n' for row in rows),encoding='utf8',newline='\n')
    write(R/(epoch+'_RECEIPTS.json'),receipts);print(json.dumps(dict(epoch=epoch,rows=len(rows),receipts=len(receipts))))


def plan_val():
    state=read(R/'STATE.json');assert state['current']=='val' and not state['val_used']
    assert not state.get('v3_dev_only'),'No V3VAL under the latest user instruction'
    old=read(PROTO/'PLAN.json');assert read(R/(old['epoch']+'_SUMMARY.json'))['passed']
    plan=dict(old,epoch='V3_VAL',cohort='val',attempt=1,cases=read(c.RUNS/'VAL49.json')['cases'],
        data_dir='val49_data',data_archive='e2e26/val49.tar.enc',
        gates='allvalidmargin,maxwall110,paidfallback>=35;total>=default,worstdefault>=-1;WAci<0vscontrol,worstcontrol>=-1')
    plan['owners']=owners(len(plan['cases']),[20,20,20,7,7,7]);write(PROTO/'PLAN.json',plan);write(R/(plan['epoch']+'_PLAN.json'),plan)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['init','plan_dev','package','dispatch','collect','plan_val']);a=p.parse_args();globals()[a.action]()
