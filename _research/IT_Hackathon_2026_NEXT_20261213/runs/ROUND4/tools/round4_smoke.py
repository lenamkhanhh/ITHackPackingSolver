"""One synthetic edge-case suite on own Actions; never reads contest instances."""
import argparse,hashlib,json,os,re,subprocess,tarfile,time
import round4_manage as m


def prepare():
    m.time_guard();state=m.read(m.R/'STATE.json');assert not state['smoke_used']
    plan=dict(epoch='V4_SMOKE1',indices=list(range(8)),flags=state['selected_flags'],
        synthetic_only=True,solver_budget_seconds=20,seed=42,
        caveats=['No AVX2 is forced plain-branch selection, not CPU instruction emulation.',
                 'Atomic persistence uses a deliberately sleeping launcher killed at115s; solver budget20s.'],
        policy='Only crash/schema fixes; no quality retuning, locked or default changes.')
    m.write(m.PROTO/'SMOKE_PLAN.json',plan);m.write(m.R/'SMOKE_PLAN.json',plan)


def preflight_repair():
    state=m.read(m.R/'STATE.json');assert state['smoke_used'] and not state.get('smoke_repair_used')
    run=m.read(m.R/'SMOKE_RUNS.json')
    status=json.loads(subprocess.check_output(['gh','run','view',str(run['databaseId']),'-R',run['repository'],'--json','status,conclusion,jobs']))
    assert status['status']=='completed' and status['conclusion']=='failure'
    assert len([j for j in status['jobs'] if j['name'].startswith('smoke (') and j['conclusion']=='failure'])==8
    log=subprocess.check_output(['gh','run','view',str(run['databaseId']),'-R',run['repository'],'--log-failed'])
    assert log.count(b'checker.InputError: Expected 1..30 piece types')==8
    m.write(m.R/'SMOKE_INITIAL_PREFLIGHT_FAILURE.json',dict(run=run,status=status,log_sha256=hashlib.sha256(log).hexdigest(),
        solver_executions=0,reason='All8 workers failed in fixtures() before input creation or run_process. Fixturehad40types,violatingimmutablechecker30typeslimit; repairedto20typesx2. Circle radius mustbeinteger13.',
        repair_scope='Only syntheticfixture schema; no solver or quality parameters changed.'))
    plan=m.read(m.R/'SMOKE_PLAN.json');plan['epoch']='V4_SMOKE1_FIXTURE_REPAIR';plan['repair_of']=run['databaseId']
    m.write(m.PROTO/'SMOKE_PLAN.json',plan);m.write(m.R/'SMOKE_PLAN.json',plan)


def dispatch(repair=False):
    m.time_guard();state=m.read(m.R/'STATE.json')
    if repair:
        assert state['smoke_used'] and not state.get('smoke_repair_used') and (m.R/'SMOKE_INITIAL_PREFLIGHT_FAILURE.json').exists()
        state['smoke_repair_used']=True
    else:assert not state['smoke_used']
    plan=m.read(m.PROTO/'SMOKE_PLAN.json')
    blob=subprocess.check_output(['git','show','HEAD:e2e26/round4/SMOKE_PLAN.json'],cwd=m.B)
    assert json.loads(blob)==plan
    repo=state['repositories'][0];state['smoke_used']=True
    state['smoke_source']=m.read(m.R/'SOURCE.json');m.write(m.R/'STATE.json',state)
    m.persist('research: preregister final synthetic Round4 edge suite')
    output=subprocess.check_output(['gh','workflow','run','e2e26-round4-smoke.yml','-R',repo,
        '-f','epoch='+plan['epoch'],'-f','cases='+json.dumps(plan['indices'],separators=(',',':'))],text=True)
    match=re.search(r'https://github.com/[^\s]+/actions/runs/(\d+)',output);assert match,output
    m.write(m.R/'SMOKE_RUNS.json',dict(repository=repo,databaseId=int(match.group(1)),url=match.group(0),source=state['smoke_source']))
    print(match.group(0),flush=True)


def prepare_isa():
    state=m.read(m.R/'STATE.json');assert state['smoke_completed'] and state['smoke_passed'] and not state.get('native_ISA_used')
    plan=dict(m.read(m.R/'SMOKE_PLAN.json'),epoch='V4_SMOKE_NATIVE_ISA',indices=[5],qemu_native_ISA=True,
        purpose='Complete missing native no-AVX2 coverage; synthetic only,20s,not a quality evaluation.',
        caveats=['Native subprocesses emulated as Nehalem; host Python geometry remains on runner CPU.'])
    m.write(m.PROTO/'SMOKE_PLAN.json',plan);m.write(m.R/'SMOKE_ISA_PLAN.json',plan)


def dispatch_isa():
    m.time_guard();state=m.read(m.R/'STATE.json');assert not state.get('native_ISA_used')
    plan=m.read(m.PROTO/'SMOKE_PLAN.json');assert plan['indices']==[5] and plan['qemu_native_ISA']
    assert json.loads(subprocess.check_output(['git','show','HEAD:e2e26/round4/SMOKE_PLAN.json'],cwd=m.B))==plan
    state['native_ISA_used']=True;state['native_ISA_source']=m.read(m.R/'SOURCE.json');m.write(m.R/'STATE.json',state)
    m.persist('research: complete native no-AVX2 synthetic coverage without quality reruns')
    repo=state['repositories'][0];output=subprocess.check_output(['gh','workflow','run','e2e26-round4-smoke.yml','-R',repo,
        '-f','epoch='+plan['epoch'],'-f','cases=[5]'],text=True)
    match=re.search(r'https://github.com/[^\s]+/actions/runs/(\d+)',output);assert match,output
    m.write(m.R/'SMOKE_ISA_RUNS.json',dict(repository=repo,databaseId=int(match.group(1)),url=match.group(0),source=state['native_ISA_source']))
    print(match.group(0),flush=True)


def isa_harness_repair():
    state=m.read(m.R/'STATE.json');assert state['native_ISA_used'] and not state.get('native_ISA_harness_repair')
    run=m.read(m.R/'SMOKE_ISA_RUNS.json');status=json.loads(subprocess.check_output(['gh','run','view',str(run['databaseId']),'-R',run['repository'],'--json','status,conclusion,jobs']))
    assert status['status']=='completed' and status['conclusion']=='failure'
    m.write(m.R/'SMOKE_ISA_INITIAL_HARNESS_FAILURE.json',dict(run=run,status=status,
        reason='20s wrapper route completes using checked shelf baseline and does not call native search. PS --help is unsupported. Rejudge correctly rejected missing search coverage.',
        repair_scope='Synthetic harness only: explicit PS2s+Sparrow5s native searches after fast wrapper, total same-input execution≤20s; no production/source/quality parameter change.'))
    plan=m.read(m.R/'SMOKE_ISA_PLAN.json');plan.update(epoch='V4_SMOKE_NATIVE_ISA_HARNESS_FIX',harness_repair_of=run['databaseId'])
    m.write(m.PROTO/'SMOKE_PLAN.json',plan);m.write(m.R/'SMOKE_ISA_PLAN.json',plan)
    state['native_ISA_used']=False;state['native_ISA_harness_repair']=True;m.write(m.R/'STATE.json',state)


def watch(isa=False):
    prefix='SMOKE_ISA' if isa else 'SMOKE'
    run=m.read(m.R/(prefix+'_RUNS.json'));previous=None
    while True:
        try:m.time_guard()
        except RuntimeError:
            subprocess.run(['gh','run','cancel',str(run['databaseId']),'-R',run['repository']],capture_output=True)
            raise SystemExit(2)
        status=json.loads(subprocess.check_output(['gh','run','view',str(run['databaseId']),'-R',run['repository'],
            '--json','status,conclusion,jobs'],timeout=35))
        short=dict(status=status['status'],conclusion=status['conclusion'],
            done=sum(j['status']=='completed' for j in status['jobs']),total=len(status['jobs']),
            failed=[j['name'] for j in status['jobs'] if j['conclusion']=='failure'])
        if short!=previous:print(json.dumps(short),flush=True)
        m.write(m.R/(prefix+'_STATUS.json'),short);previous=short
        if status['status']=='completed':raise SystemExit(0 if status['conclusion']=='success' else 1)
        time.sleep(40)


def collect(isa=False):
    prefix='SMOKE_ISA' if isa else 'SMOKE'
    run=m.read(m.R/(prefix+'_RUNS.json'));dest=m.N/('remote_reports/ROUND4/'+prefix);dest.mkdir(parents=True,exist_ok=True)
    if not (dest/'smoke-verified.tar.enc').exists():subprocess.run(['gh','run','download',str(run['databaseId']),
        '-R',run['repository'],'-n','smoke-verified','-D',str(dest)],check=True)
    env=dict(os.environ,MVP_ARTIFACT_KEY=(m.c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
    archive=dest/'verified.tar.gz';subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000',
        '-in',str(dest/'smoke-verified.tar.enc'),'-out',str(archive),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
    with tarfile.open(archive) as tar:tar.extractall(dest,filter='data')
    rows=[json.loads(s) for s in (dest/'smoke_verified/rows.jsonl').read_text().splitlines()]
    receipt=m.read(dest/'smoke_verified/receipt.json');assert len(rows)==(1 if isa else 8) and receipt['independently_regraded']
    (m.R/(prefix+'_ROWS.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8',newline='\n')
    m.write(m.R/(prefix+'_RECEIPT.json'),receipt)
    if isa:
        assert rows[0]['native_ISA_emulation']['cpuid']==dict(AVX=0,AVX2=0)
        summary=m.read(m.R/'SMOKE_SUMMARY.json');summary.update(native_ISA_verified=rows[0]['native_ISA_emulation']['passed'],native_ISA_details=rows[0]['native_ISA_emulation'])
        summary['limitations']=['Nehalem CPU emulation applies to repository native subprocesses; host Python geometry is not emulated.',
            'Atomic persistence uses a deliberately sleeping launcher killed at115s; solver budget20s.']
        summary['groups']['5']=summary['groups']['5'] and rows[0]['passed'];summary['all_passed']=all(summary['groups'].values())
        m.write(m.R/'SMOKE_SUMMARY.json',summary)
        state=m.read(m.R/'STATE.json');state['native_ISA_completed']=True;state['native_ISA_passed']=rows[0]['passed'];m.write(m.R/'STATE.json',state)
        print(json.dumps(summary),flush=True);return
    m.write(m.R/'SMOKE_SUMMARY.json',dict(groups={str(g):all(r['passed'] for r in rows if r['edge_group']==str(g)) for g in range(1,8)},
        all_passed=all(r['passed'] for r in rows),failed=[r['case_id'] for r in rows if not r['passed']],
        limitations=m.read(m.R/'SMOKE_PLAN.json')['caveats']))
    state=m.read(m.R/'STATE.json');state['smoke_completed']=True;state['smoke_passed']=receipt['all_passed'];m.write(m.R/'STATE.json',state)
    print(json.dumps(m.read(m.R/'SMOKE_SUMMARY.json')),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','dispatch','watch','collect','preflight_repair','dispatch_repair','prepare_isa','dispatch_isa','watch_isa','collect_isa','isa_harness_repair']);a=p.parse_args()
    if a.action=='dispatch_repair':dispatch(repair=True)
    elif a.action=='watch_isa':watch(isa=True)
    elif a.action=='collect_isa':collect(isa=True)
    else:globals()[a.action]()
