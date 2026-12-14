"""Round5 one-use component gates, allowed6runners, private artifacts, no locked."""
import argparse,datetime,hashlib,json,os,re,subprocess,tarfile
from pathlib import Path
import manage_e2e as c
from round2_manage import owners
B=c.ROOT;N=c.RUNS.parent;R=c.RUNS/'ROUND5';PROTO=B/'e2e26/round5'
read=lambda p:json.loads(Path(p).read_text(encoding='utf8'))
write=lambda p,x:Path(p).write_text(json.dumps(x,indent=2,allow_nan=False),encoding='utf8',newline='\n')
FEATURES={'5B':'holes','5C':'dense'}


def assert_frozen_5C():
    original=json.loads(subprocess.check_output(['git','show','8ebda977861c3098f3f4cdca06cf7b3696e1bf9b:e2e26/SOURCES.json'],cwd=B))
    runtime={k:v for k,v in original.items() if k.startswith(('lib/','budget31/','budget31v2/','budget31v3/','budget31v4/','e2e26/tuned-native/','e2e26/tune_configs/','e2e26/round5/native'))}
    # Git compares the committed blobs actually checked out by Actions. This
    # avoids launching hundreds of individual git-show processes on the laptop.
    assert subprocess.run(['git','diff','--quiet','HEAD','--',*runtime],cwd=B).returncode==0,'Frozen runtime working-tree drift'
    assert subprocess.run(['git','diff','--quiet','8ebda977861c3098f3f4cdca06cf7b3696e1bf9b','HEAD','--',*runtime],cwd=B).returncode==0,'Frozen algorithm drift'
    return runtime


def time_guard():
    if datetime.datetime.now(datetime.timezone.utc)>=datetime.datetime.fromisoformat(read(R/'STATE.json')['deadline']):raise RuntimeError('Round5 deadline; no new native jobs, cancel owned active epoch and report')


def method(components):
    return dict(script='lib/m_arch/round5_solver.py',budget=120,args=['--components',json.dumps(components,separators=(',',':'))]) if components else dict(script='lib/m_arch/e2e_solver.py',budget=120,args=[])


def persist(message):
    paths=[R,N/'CODEX_E2E.md',N/'e2e_engine',c.RUNS/'E2E_SOURCE.json',c.RUNS/'E2E_SYNC.json',c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND5_REPORT.md']
    existing=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=c.PRIVATE,text=True).splitlines();assert not existing,existing
    subprocess.run(['git','add','--',*[str(p.relative_to(c.PRIVATE)) for p in paths]],cwd=c.PRIVATE,check=True,capture_output=True)
    subprocess.run(['git','commit','-m',message],cwd=c.PRIVATE,check=True)
    subprocess.run(['git','-c','http.version=HTTP/1.1','push','origin','main'],cwd=c.PRIVATE,check=True)


def plan(component,cohort):
    time_guard();state=read(R/'STATE.json');cs=state['components'][component]
    if cohort=='dev':
        assert state['current']==component and (cs['dev_used']==0 or cs.get('implementation_bug_repair')) and cs['dev_used']<2
        cases=read(c.RUNS/'DEV40.json')['cases'];epoch=f"V5_{component}_DEV{cs['dev_used']+1}"
        archive='e2e26/dev40.tar.enc';data_dir='e2e26_data'
    elif cohort=='val':
        exception=component=='5C' and state.get('5C_VAL_exception',{}).get('authorized')
        assert (cs.get('dev_passed') or exception) and not cs['val_used'];cases=read(c.RUNS/'VAL49.json')['cases'];epoch=f'V5_{component}_VAL'
        archive='e2e26/val49.tar.enc';data_dir='val49_data'
    else:
        assert cs['accepted'] and cohort not in cs['audits']
        if cohort=='btc':assert cs['audits'].get('reference',{}).get('completed')
        old=read(B/f'e2e26/large/{cohort}.json');cases=old['cases'];archive=f'e2e26/large/{cohort}.tar.enc';data_dir=old['data_dir'];epoch=f'V5_{component}_{cohort.upper()}'
    assert all(q['split']!='test_locked' for q in cases)
    previous=state['accepted_stack'].copy();candidate=previous if cs['accepted'] else previous+[FEATURES[component]]
    candidate=sorted(set(candidate),key=lambda f:['holes','dense'].index(f))
    methods=dict(control=method(previous),stack=method(candidate))
    if cohort=='reference':methods=dict(stack=method(candidate),**{'minh:3':dict(kind='minh_blackbox',source_commit='eceb083bc320055a578426441c0198373790b264')})
    elif cohort=='btc':methods=dict(control=method([]),stack=method(candidate))
    p=dict(epoch=epoch,component=component,cohort=cohort,cases=cases,methods=methods,seed=42,
        checker_sha256=state['checker'],data_dir=data_dir,data_archive=archive,repositories=state['repositories'],
        owners=owners(len(cases),[20,0,0,0,0,0] if state.get('active_owner_indices')==[0] else ([20,20,20,0,0,0] if cohort=='reference' else [20,20,20,7,7,7])),noise_gate=state['noise_gate'],previous_components=previous,candidate_components=candidate,
        selection='No parameter search; frozen AA gates DEV andVAL; BTC reportedseparately; samehost paired120s,3CPU. Native minhreusedpinnedblackboxonly. No locked/default change.',
        gate_at_btc='Total>=freshcontrol90; worstcase loss<=2; allvalid/margin/wall110',
        reference_use='New stack audit only after VAL; historical structural diagnosis does not tune percase rules.')
    if state.get('5C_VAL_exception',{}).get('authorized') and component=='5C':
        p.update(user_exception=state['5C_VAL_exception'],frozen_DEV_source='8ebda977861c3098f3f4cdca06cf7b3696e1bf9b',
            frozen_runtime=assert_frozen_5C(),selection='Explicit userexception: oneVAL despiteDEVfail. Advance iff totalDelta>0,worstloss<=2,100%valid/margin,wall110. CI reportonly, never treat crossing0aswin. Thenreference33+BTC790 once andstop.')
    write(PROTO/'PLAN.json',p);write(R/(epoch+'_PLAN.json'),p)


def package():
    time_guard()
    if read(R/'STATE.json').get('5C_VAL_exception',{}).get('authorized'):assert_frozen_5C()
    c.git('add','--','e2e26/round5','lib/m_arch/round5*.py','lib/m_arch/test_round5*.py','.github/workflows/e2e26-round5.yml','NOTICE')
    c.git('commit','-m','bench: freeze '+read(PROTO/'PLAN.json')['epoch']+' geometric component')
    c.freeze();c.git('add','--','e2e26/SOURCES.json');c.git('commit','-m','bench: pin Round5 source and licensed native runtime');c.git('push','origin','main')
    if read(R/'STATE.json').get('active_owner_indices')==[0]:write(c.RUNS/'E2E_SYNC.json',{})
    else:c.sync()
    c.private_source();write(R/'SOURCE.json',read(c.RUNS/'E2E_SOURCE.json'));write(R/'SYNC.json',read(c.RUNS/'E2E_SYNC.json'))
    t=R/'tools';t.mkdir(exist_ok=True)
    for name in ['round5_diag.py','round5_manage.py','round5_analyze.py','round5_watch.py','round5_report.py','round5_continue.py','manage_e2e.py','round4_analyze.py','round4_manage.py']:
        if (B.parent/name).exists():(t/name).write_bytes((B.parent/name).read_bytes())


def dispatch():
    time_guard();p=read(PROTO/'PLAN.json');s=read(R/'STATE.json');epoch=p['epoch'];cs=s['components'][p['component']]
    assert not s['locked_used'] and not s['default_changed']
    if s.get('5C_VAL_exception',{}).get('authorized'):
        runtime=assert_frozen_5C();manifest=read(B/'e2e26/SOURCES.json');assert all(manifest.get(k)==v for k,v in runtime.items())
    blob=subprocess.check_output(['git','show','HEAD:e2e26/round5/PLAN.json'],cwd=B);assert json.loads(blob)==p
    digest=hashlib.sha256(blob).hexdigest()
    for path,expected in s['guards'].items():assert hashlib.sha256((c.PRIVATE/path).read_bytes()).hexdigest()==expected
    assert hashlib.sha256((B/'lib/m_check/checker.py').read_bytes()).hexdigest()==s['checker']
    if epoch not in s.get('epochs',{}):
        if p['cohort']=='dev':assert cs['dev_used']<2;cs['dev_used']+=1
        elif p['cohort']=='val':assert not cs['val_used'];cs['val_used']=True
        else:assert p['cohort'] not in cs['audits'];cs['audits'][p['cohort']]=dict(started=True)
        s.setdefault('epochs',{})[epoch]=dict(started=True,plan_sha256=digest,source=read(R/'SOURCE.json'),sync=read(R/'SYNC.json'))
        write(R/'STATE.json',s);persist('research: preregister '+epoch+' before native evaluation')
    assert s['epochs'][epoch]['plan_sha256']==digest
    out=R/(epoch+'_RUNS.json');runs=read(out) if out.exists() else [];source=read(R/'SOURCE.json')['public_commit'];sync=read(R/'SYNC.json')
    for owner,repo in enumerate(p['repositories']):
        all_indices=[i for i,v in enumerate(p['owners']) if v==owner]
        unavailable_path=R/(epoch+'_UNAVAILABLE.json');unavailable=read(unavailable_path) if unavailable_path.exists() else {}
        if repo in unavailable:continue
        for shard,offset in enumerate(range(0,len(all_indices),160)):
            time_guard();indices=all_indices[offset:offset+160]
            if any(r['repository']==repo and r.get('shard',0)==shard for r in runs):continue
            expected=source if owner==0 else sync[repo]['commit'];title=f'Round5 {epoch} account {owner}'+(f' chunk {shard}' if shard else '')
            prior=json.loads(c.gh_read('run','list','-R',repo,'--workflow','e2e26-round5.yml','--limit','25','--json','databaseId,headSha,status,url,displayTitle'))
            matches=[r for r in prior if r['headSha']==expected and r['displayTitle']==title]
            if not matches:
                extra=[]
                if p['cohort']=='reference':extra=['-f','minh_run='+str(read(c.RUNS/'STEP7_BLACKBOX_REUSE.json')[repo]['run_id'])]
                response=subprocess.run(['gh','workflow','run','e2e26-round5.yml','-R',repo,'-f','epoch='+epoch,'-f',f'owner={owner}',
                    '-f','chunk='+str(shard),'-f','cases='+json.dumps(indices,separators=(',',':')),'-f','data_archive='+p['data_archive'],*extra],capture_output=True,text=True)
                if response.returncode:
                    if 'Actions has been disabled' in response.stderr:
                        unavailable[repo]=dict(error=response.stderr.strip(),cases=all_indices,native_started=False);write(unavailable_path,unavailable)
                        print(json.dumps(dict(repository=repo,not_dispatched='Actions disabled',cases=len(all_indices))),flush=True);break
                    raise RuntimeError(response.stderr)
                match=re.search(r'https://github.com/[^\s]+/actions/runs/(\d+)',response.stdout);assert match,response.stdout
                matches=[dict(databaseId=int(match.group(1)),headSha=expected,status='queued',url=match.group(0),displayTitle=title)]
            runs.append(dict(repository=repo,owner=owner,shard=shard,cases=len(indices),indices=indices,**matches[0]));write(out,runs);print(json.dumps(runs[-1]),flush=True)



def collect():
    p=read(PROTO/'PLAN.json');epoch=p['epoch'];runs=read(R/(epoch+'_RUNS.json'));rows=[];receipts=[]
    assert runs
    env=dict(os.environ,MVP_ARTIFACT_KEY=(c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
    for run in runs:
        dest=N/f"remote_reports/ROUND5/{epoch}/{run['databaseId']}";dest.mkdir(parents=True,exist_ok=True)
        if not (dest/'verified.tar.enc').exists():subprocess.run(['gh','run','download',str(run['databaseId']),'-R',run['repository'],'-n','round5-verified','-D',str(dest)],check=True)
        archive=dest/'verified.tar.gz';subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(dest/'verified.tar.enc'),'-out',str(archive),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
        with tarfile.open(archive) as tar:tar.extractall(dest,filter='data')
        rows.extend(json.loads(line) for line in (dest/'verified/rows.jsonl').read_text().splitlines());receipts.append(read(dest/'verified/receipt.json'))
    assert len(rows)==len(p['cases'])*len(p['methods'])
    assert {(r['case_id'],r['method']) for r in rows}=={(q['id'],method) for q in p['cases'] for method in p['methods']}
    (R/(epoch+'_ROWS.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8',newline='\n');write(R/(epoch+'_RECEIPTS.json'),receipts)
    print(json.dumps(dict(epoch=epoch,rows=len(rows),receipts=len(receipts))),flush=True)


if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('action',choices=['plan','package','dispatch','collect']);a.add_argument('--component',choices=['5B','5C']);a.add_argument('--cohort',choices=['dev','val','reference','btc']);args=a.parse_args()
    if args.action=='plan':plan(args.component,args.cohort)
    else:globals()[args.action]()
