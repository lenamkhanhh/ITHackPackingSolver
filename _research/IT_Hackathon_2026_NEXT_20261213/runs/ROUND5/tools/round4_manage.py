"""Authorized overnightRound4; oneDEV/oneVAL/third-use audits,hard08:00stop."""
import argparse,datetime,hashlib,json,os,re,subprocess,tarfile
from pathlib import Path
import manage_e2e as c
from round2_manage import owners
B=c.ROOT;N=c.RUNS.parent;R=c.RUNS/'ROUND4';R.mkdir(exist_ok=True);PROTO=B/'e2e26/round4'
read=lambda p:json.loads(Path(p).read_text(encoding='utf8'))
DEADLINE=datetime.datetime.fromisoformat('2026-12-14T08:00:00+07:00')
FEATURES=['watchdog','edge','gap','tuned','pairs']
FULL=dict(watchdog=True,edge=False,gap=True,tuned=True,pairs=True)


def write(path,value):Path(path).write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf8',newline='\n')


def time_guard():
    if datetime.datetime.now(datetime.timezone.utc)>=DEADLINE:raise RuntimeError('08:00hardstop; cancel onlyownedactivejobs andreport')


def method(flags):return dict(script='lib/m_arch/round4_solver.py',budget=120,args=['--flags',json.dumps(flags,separators=(',',':'))])


def init():
    if (R/'STATE.json').exists():return
    old=read(c.RUNS/'ROUND3/STATE.json');assert old['current']=='completed_DEV_then_Round4'
    assert not old['val_used'] and not old['large_used'] and not old['locked_used']
    noise=read(R/'AA_NOISE.json');edge=read(R/'EDGE_MEASUREMENT.json');assert not edge['wall_patch_enabled']
    assert read(c.RUNS/'ROUND3/V3_DEV1_SUMMARY.json')['watchdog_functionally_eligible']
    write(R/'STATE.json',dict(round=4,current='dev',deadline_local=DEADLINE.isoformat(),
        authorization='Explicit userovernightV4 replaces V3VAL/large; no locked,no defaultchange,no round5',
        guards=old['guards'],checker=old['checker'],repositories=old['repositories'],
        dev_used=False,val_used=False,large_used={},smoke_used=False,locked_used=False,default_changed=False,
        full_flags=FULL,edge_forced_OFF=True,noise_gate=dict(total_threshold=noise['total_gain_threshold'],
            CI_sum_lower_floor=noise['bootstrap_sum_CI_lower_floor'],worst_loss_limit=noise['worst_loss_limit']),
        plan_sha256=hashlib.sha256((N/'CODEX_E2E.md').read_bytes()).hexdigest(),
        calibration_sha256=hashlib.sha256((R/'AA_NOISE.json').read_bytes()).hexdigest(),
        parameters='65s/35s/105s,old90%96pieces3workers;frozen selected23parameterfile;frozenMRR/pairdualprofile,no search'))


def plan_dev():
    init();state=read(R/'STATE.json');assert state['current']=='dev' and not state['dev_used']
    methods=dict(control=dict(script='lib/m_arch/e2e_solver.py',budget=120,args=[]),stack=method(FULL))
    flags={}
    for component in FEATURES:
        variant=dict(FULL);variant[component]=False;name='no_'+component;methods[name]=method(variant);flags[name]=variant
    cases=read(c.RUNS/'DEV40.json')['cases']
    plan=dict(epoch='V4_DEV1',cohort='dev',cases=cases,methods=methods,component_flags=dict(stack=FULL,**flags),seed=42,
        checker_sha256=state['checker'],data_dir='e2e26_data',data_archive='e2e26/dev40.tar.enc',
        repositories=state['repositories'],owners=owners(40,[20,20,20,7,7,7]),noise_gate=state['noise_gate'],
        selection='OneDEV40 only. Removecomponent if full_total - LOO_total<=0. EdgeforcedOFF;no_edge duplicatesfull asA/A,never wallbenefit. Stopifall6stackarms<=control;otherwisefinalcombination gets exactlyoneVAL.',
        metric='kitcounts andderivedtotalWA; no WA optimization atfixedn',
        caveat='Final combined pruning may not equal one observedDEVarm; no secondDEVrun',
        fidelity='no_watchdog also disables mid-block checkpoint selection,retaining original validengine/invalidfallback route')
    write(PROTO/'PLAN.json',plan);write(R/(plan['epoch']+'_PLAN.json'),plan)


def persist(message):
    paths=[R,c.RUNS/'ROUND3',N/'e2e_engine',N/'CODEX_E2E.md',c.RUNS/'E2E_SOURCE.json',c.RUNS/'E2E_SYNC.json',c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND3_REPORT.md']
    subprocess.run(['git','add','--',*[str(p.relative_to(c.PRIVATE)) for p in paths]],cwd=c.PRIVATE,check=True,capture_output=True)
    subprocess.run(['git','commit','-m',message],cwd=c.PRIVATE,check=True)
    subprocess.run(['git','-c','http.postBuffer=524288000','-c','http.version=HTTP/1.1','push','origin','main'],cwd=c.PRIVATE,check=True)


def package():
    time_guard();c.git('add','--','e2e26/round4','lib/m_arch/round4_solver.py','lib/m_arch/test_round4_solver.py','.github/workflows/e2e26-round4.yml','NOTICE')
    if (B/'.github/workflows/e2e26-round4-smoke.yml').exists():c.git('add','--','.github/workflows/e2e26-round4-smoke.yml')
    c.git('commit','-m','bench: freeze overnight '+read(PROTO/'PLAN.json')['epoch']+' stack')
    c.freeze();c.git('add','--','e2e26/SOURCES.json');c.git('commit','-m','bench: pin overnightRound4 runtime andfrozencomponents')
    c.git('push','origin','main');c.sync();c.private_source()
    write(R/'SOURCE.json',read(c.RUNS/'E2E_SOURCE.json'));write(R/'SYNC.json',read(c.RUNS/'E2E_SYNC.json'))
    target=R/'tools';target.mkdir(exist_ok=True)
    for name in ['round4_prepare.py','round4_manage.py','round4_analyze.py','round4_watch.py','round4_report.py','round4_continue.py','round4_smoke.py','manage_e2e.py']:
        if (B.parent/name).exists():(target/name).write_bytes((B.parent/name).read_bytes())
    manifest=read(B/'e2e26/SOURCES.json');names=['e2e26/tune_configs/selected.json','e2e26/tuned-native/sparrow_tuned_plain','lib/m_arch/e2e_pairs.py','lib/m_arch/e2e_proxy_block.py']
    write(R/'FROZEN_COMPONENTS.json',dict(files={n:manifest[n] for n in names},tune_refit=False,pair_retune=False,edge=False,
        pairing_scope='FrozenStep4MRR+paireddualblock+rawrefinebundle;PAIR_GAP1.025,DENSITY_MIN.85,GAIN_MIN.02 unchanged',
        tuning_scope='FrozenStep3 coldblocks only;grow unchangeddeadlinefix,asoriginalconfirmedprofile'))


def dispatch():
    time_guard();plan=read(PROTO/'PLAN.json');epoch=plan['epoch'];state=read(R/'STATE.json');assert not state['locked_used']
    blob=subprocess.check_output(['git','show','HEAD:e2e26/round4/PLAN.json'],cwd=B);assert json.loads(blob)==plan
    sha=hashlib.sha256(blob).hexdigest()
    for path,digest in state['guards'].items():assert hashlib.sha256((c.PRIVATE/path).read_bytes()).hexdigest()==digest
    if epoch not in state.get('epochs',{}):
        cohort=plan['cohort']
        if cohort=='dev':assert state['current']=='dev' and not state['dev_used'];state['dev_used']=True
        elif cohort=='val':assert state['current']=='val' and not state['val_used'];state['val_used']=True
        else:
            assert state['current']=='large' and cohort not in state['large_used']
            previous={'holdout':None,'reference':'holdout','btc':'reference'}[cohort]
            if previous:assert state['large_used'].get(previous,{}).get('completed')
            state['large_used'][cohort]=dict(started=True,third_use=True)
            manifest=read(B/'e2e26/SOURCES.json');pinned=read(R/'FIXED_SOLVER.json')['files']
            assert all(manifest.get(k)==v for k,v in pinned.items()),'Solver drift during4F'
        state.setdefault('epochs',{})[epoch]=dict(started=True,plan_sha256=sha,source=read(R/'SOURCE.json'),sync=read(R/'SYNC.json'))
        write(R/'STATE.json',state);persist('research: preregister overnight '+epoch+' before evaluation')
    assert state['epochs'][epoch]['plan_sha256']==sha
    outpath=R/(epoch+'_RUNS.json');runs=read(outpath) if outpath.exists() else []
    source=read(R/'SOURCE.json')['public_commit'];sync=read(R/'SYNC.json')
    for owner,repo in enumerate(plan['repositories']):
        indices=[i for i,j in enumerate(plan['owners']) if j==owner]
        if not indices or any(r['repository']==repo for r in runs):continue
        expected=source if owner==0 else sync[repo]['commit'];title=f'Round4 {epoch} account {owner}'
        prior=json.loads(c.gh_read('run','list','-R',repo,'--workflow','e2e26-round4.yml','--limit','15','--json','databaseId,headSha,status,url,displayTitle'))
        matches=[r for r in prior if r['headSha']==expected and r['displayTitle']==title]
        if not matches:
            extra=[]
            if plan['cohort']=='reference':extra=['-f','minh_run='+str(read(c.RUNS/'STEP7_BLACKBOX_REUSE.json')[repo]['run_id'])]
            text=subprocess.check_output(['gh','workflow','run','e2e26-round4.yml','-R',repo,'-f','epoch='+epoch,'-f',f'owner={owner}',
                '-f','cases='+json.dumps(indices,separators=(',',':')),'-f','data_archive='+plan['data_archive'],*extra],text=True)
            match=re.search(r'https://github.com/[^\s]+/actions/runs/(\d+)',text);assert match,text
            matches=[dict(databaseId=int(match.group(1)),headSha=expected,status='queued',url=match.group(0),displayTitle=title)]
        runs.append(dict(repository=repo,owner=owner,cases=len(indices),**matches[0]));write(outpath,runs);print(json.dumps(runs[-1]),flush=True)


def collect():
    plan=read(PROTO/'PLAN.json');epoch=plan['epoch'];runs=read(R/(epoch+'_RUNS.json'));rows=[];receipts=[]
    assert len(runs)==len(set(plan['owners']))
    env=dict(os.environ,MVP_ARTIFACT_KEY=(c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
    for run in runs:
        dest=N/f"remote_reports/ROUND4/{epoch}/{run['owner']}";dest.mkdir(parents=True,exist_ok=True)
        if not (dest/'verified.tar.enc').exists():subprocess.run(['gh','run','download',str(run['databaseId']),'-R',run['repository'],'-n','round4-verified','-D',str(dest)],check=True)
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
    cases=read(c.RUNS/'VAL49.json')['cases'];flags=state['selected_flags']
    plan=dict(epoch='V4_VAL',cohort='val',cases=cases,methods=dict(control=dict(script='lib/m_arch/e2e_solver.py',budget=120,args=[]),stack=method(flags)),
        seed=42,checker_sha256=state['checker'],data_dir='val49_data',data_archive='e2e26/val49.tar.enc',
        repositories=state['repositories'],owners=owners(49,[20,20,20,7,7,7]),noise_gate=state['noise_gate'],selected_flags=flags,
        selection='Finalprunedcombination exactlyoneVAL,no adjustment afterVAL')
    write(PROTO/'PLAN.json',plan);write(R/(plan['epoch']+'_PLAN.json'),plan)


def plan_large(cohort):
    state=read(R/'STATE.json');assert state['current']=='large' and cohort not in state['large_used']
    old=read(B/f'e2e26/large/{cohort}.json');cases=old['cases'];assert all(c['split']!='test_locked' for c in cases)
    methods=dict(control=dict(script='lib/m_arch/e2e_solver.py',budget=120,args=[]),stack=method(state['selected_flags']))
    if cohort=='reference':methods=dict(stack=method(state['selected_flags']),**{'minh:3':dict(kind='minh_blackbox',source_commit='eceb083bc320055a578426441c0198373790b264')})
    plan=dict(epoch='V4_'+cohort.upper(),cohort=cohort,cases=cases,methods=methods,seed=42,
        checker_sha256=state['checker'],data_dir=old['data_dir'],data_archive=f'e2e26/large/{cohort}.tar.enc',
        repositories=state['repositories'],owners=owners(len(cases),[20,20,20,0,0,0] if cohort=='reference' else [20,20,20,7,7,7]),
        noise_gate=state['noise_gate'],selected_flags=state['selected_flags'],third_use=True,
        comparator='Freshcontrol90 pairedsamehost;historicalolddefault reportedseparately without rerunningolddefault',
        selection='No retune;AA gatesmandatoryonholdoutandBTC;reference33 descriptiveonly,no locked')
    write(PROTO/'PLAN.json',plan);write(R/(plan['epoch']+'_PLAN.json'),plan)


def pin():
    state=read(R/'STATE.json');assert state['current']=='large' and not state['large_used']
    manifest=read(B/'e2e26/SOURCES.json')
    write(R/'FIXED_SOLVER.json',dict(files={k:v for k,v in manifest.items() if k.endswith('.py') or '/bin/' in k or '/native/' in k or k=='e2e26/tune_configs/selected.json'},
        selected_flags=state['selected_flags'],source=read(R/'SOURCE.json')))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['init','plan_dev','package','dispatch','collect','plan_val','plan_large','pin']);p.add_argument('--cohort',choices=['holdout','reference','btc']);a=p.parse_args()
    if a.action=='plan_large':plan_large(a.cohort)
    else:globals()[a.action]()
