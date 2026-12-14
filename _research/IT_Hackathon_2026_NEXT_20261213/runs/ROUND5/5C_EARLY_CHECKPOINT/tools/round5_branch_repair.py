"""One authorized integration repair; one smoke, VAL, gated reference/BTC, stop."""
import argparse,datetime,hashlib,json,os,re,subprocess,tarfile
from pathlib import Path
import numpy as np
import manage_e2e as c
from round4_analyze import comparison

B=c.ROOT;N=c.RUNS.parent;OLD=c.RUNS/'ROUND5';R=OLD/'5C_BRANCH_REPAIR'
read=lambda p:json.loads(Path(p).read_text(encoding='utf8'))
def write(p,x):
    Path(p).parent.mkdir(parents=True,exist_ok=True)
    Path(p).write_text(json.dumps(x,indent=2,allow_nan=False),encoding='utf8',newline='\n')
def guard():
    s=read(OLD/'STATE.json')
    assert datetime.datetime.now(datetime.timezone.utc)<datetime.datetime.fromisoformat(s['deadline'])
    assert not s['locked_used'] and not s['default_changed']
    for p,h in s['guards'].items():assert hashlib.sha256((c.PRIVATE/p).read_bytes()).hexdigest()==h
    assert hashlib.sha256((B/'lib/m_check/checker.py').read_bytes()).hexdigest()==s['checker']

def runtime():
    manifest=read(B/'e2e26/SOURCES.json')
    return {k:v for k,v in manifest.items() if k.startswith(('lib/','budget31/','budget31v2/','budget31v3/','budget31v4/','e2e26/tuned-native/','e2e26/tune_configs/','e2e26/round5/native'))}

def persist(message):
    target=R/'tools'/Path(__file__).name;target.parent.mkdir(exist_ok=True)
    target.write_bytes(Path(__file__).read_bytes())
    paths=[R,N/'e2e_engine',c.RUNS/'E2E_SOURCE.json',c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND5_REPORT.md']
    rel=[p.relative_to(c.PRIVATE).as_posix() for p in paths]
    staged=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=c.PRIVATE,text=True).splitlines()
    assert all(any(k==p or k.startswith(p+'/') for p in rel) for k in staged),staged
    subprocess.run(['git','add','--',*rel],cwd=c.PRIVATE,check=True,capture_output=True)
    subprocess.run(['git','-c','core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol','diff','--cached','--check'],cwd=c.PRIVATE,check=True,capture_output=True)
    key=(c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_bytes().strip()
    scan=subprocess.run(['git','grep','--cached','-l','--fixed-strings','-f','-','--',*rel],cwd=c.PRIVATE,input=key+b'\n',capture_output=True)
    assert scan.returncode==1
    subprocess.run(['git','commit','-m',message],cwd=c.PRIVATE,check=True)
    subprocess.run(['git','-c','http.version=HTTP/1.1','push','origin','main'],cwd=c.PRIVATE,check=True)

def prepare(cohort):
    guard();state=read(R/'STATE.json') if (R/'STATE.json').exists() else dict(epochs={},authorized=True,stopped=False)
    assert cohort not in state['epochs'],'One use per authorized cohort'
    if cohort=='val':
        assert read(R/'smoke_SUMMARY.json')['passed']
        frozen=runtime();write(R/'FROZEN_AFTER_SMOKE.json',dict(runtime=frozen,smoke_source=read(R/'smoke_SOURCE.json')['public_commit'],frozen_at=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    elif cohort in ['reference','btc']:
        assert read(R/'val_SUMMARY.json')['passed']
        assert runtime()==read(R/'FROZEN_AFTER_SMOKE.json')['runtime']
    if cohort=='smoke':
        original=read(OLD/'V5_5C_VAL_PLAN.json')
        cases=[q for q in original['cases'] if q['id']=='lt_dinh_thang_hang_021'];assert len(cases)==1
        methods={'stack':original['methods']['stack']};archive=original['data_archive'];data_dir=original['data_dir']
    elif cohort=='val':
        original=read(OLD/'V5_5C_VAL_PLAN.json');cases=original['cases'];methods=original['methods'];archive=original['data_archive'];data_dir=original['data_dir']
    else:
        original=read(B/f'e2e26/large/{cohort}.json');cases=original['cases'];archive=f'e2e26/large/{cohort}.tar.enc';data_dir=original['data_dir']
        stack=dict(script='lib/m_arch/round5_solver.py',budget=120,args=['--components','["dense"]'])
        ref={'kind':'minh_blackbox','source_commit':'eceb083bc320055a578426441c0198373790b264'} if cohort=='reference' else dict(script='lib/m_arch/e2e_solver.py',budget=120,args=[])
        methods={'stack':stack,('minh:3' if cohort=='reference' else 'control'):ref}
    assert all(q['split']!='test_locked' for q in cases)
    assert len(cases)=={'smoke':1,'val':49,'reference':33,'btc':790}[cohort]
    plan=dict(epoch='V5_5C_BRANCH_REPAIR_'+cohort.upper(),component='5C_branch_repair',cohort='val' if cohort=='smoke' else cohort,
        cases=cases,methods=methods,seed=42,checker_sha256=read(OLD/'STATE.json')['checker'],data_dir=data_dir,data_archive=archive,
        repositories=['lenamkhanhh/geo-sweeps'],owners=[0]*len(cases),candidate_components=['dense'],
        previous_components=[],noise_gate=read(OLD/'STATE.json')['noise_gate'],
        authorized_repair='Safe complete baseline before blocks, atomic best valid of baseline/control fallback/5C; reserve35s fallback; no other5C changes.',
        gate='VAL totalDelta>0,worstloss<=2,allvalid,margin>=1.0001,wall<=110; CI reportonly. No locked/default/public repo creation.')
    write(B/'e2e26/round5/PLAN.json',plan);write(R/f'{cohort}_PLAN.json',plan)
    state['epochs'][cohort]=dict(prepared=True,dispatched=False,completed=False);write(R/'STATE.json',state)
    if cohort=='smoke':write(R/'AUTHORIZATION.json',dict(source='Direct user instruction in current chat',changes=plan['authorized_repair'],one_smoke=True,one_VAL=True,reference_BTC_only_if_VAL_passes=True,stop_afterwards=True,locked=False,default_change=False,public_repo_creation=False,original_5C='8ebda977861c3098f3f4cdca06cf7b3696e1bf9b'))

def package(cohort):
    guard();plan=read(R/f'{cohort}_PLAN.json');assert read(B/'e2e26/round5/PLAN.json')==plan
    if cohort!='smoke':assert runtime()==read(R/'FROZEN_AFTER_SMOKE.json')['runtime']
    c.git('add','--','lib/m_arch/round5_dense.py','lib/m_arch/test_round5_dense.py','e2e26/round5/PLAN.json')
    c.git('commit','-m','bench: authorized 5C branch repair '+cohort+' protocol')
    c.freeze();c.git('add','--','e2e26/SOURCES.json');c.git('commit','-m','bench: pin source for one-use 5C branch repair '+cohort)
    c.git('push','origin','main');c.private_source()
    source=read(c.RUNS/'E2E_SOURCE.json');write(R/f'{cohort}_SOURCE.json',source)
    original=json.loads(subprocess.check_output(['git','show','8ebda977861c3098f3f4cdca06cf7b3696e1bf9b:e2e26/SOURCES.json'],cwd=B))
    changes=[k for k,v in runtime().items() if original.get(k)!=v]
    assert sorted(changes)==['lib/m_arch/round5_dense.py','lib/m_arch/test_round5_dense.py'],changes
    write(R/f'{cohort}_RUNTIME.json',dict(runtime=runtime(),changed_from_original=changes,source=source))
    if cohort!='smoke':assert runtime()==read(R/'FROZEN_AFTER_SMOKE.json')['runtime']
    persist('research: preregister authorized 5C branch repair '+cohort)

def dispatch(cohort):
    guard();state=read(R/'STATE.json');p=read(R/f'{cohort}_PLAN.json');source=read(R/f'{cohort}_SOURCE.json')['public_commit']
    assert read(B/'e2e26/round5/PLAN.json')==p
    if cohort!='smoke':assert runtime()==read(R/'FROZEN_AFTER_SMOKE.json')['runtime']
    runs_path=R/f'{cohort}_RUNS.json';runs=read(runs_path) if runs_path.exists() else []
    for chunk,offset in enumerate(range(0,len(p['cases']),160)):
        if any(r['chunk']==chunk for r in runs):continue
        indices=list(range(offset,min(offset+160,len(p['cases']))));title=f"Round5 {p['epoch']} account 0"+(f' chunk {chunk}' if chunk else '')
        prior=json.loads(c.gh_read('run','list','-R',p['repositories'][0],'--workflow','e2e26-round5.yml','--limit','30','--json','databaseId,headSha,status,url,displayTitle'))
        matches=[r for r in prior if r['headSha']==source and r['displayTitle']==title];assert len(matches)<=1
        if matches:run=matches[0]
        else:
            extra=['-f','minh_run='+str(read(c.RUNS/'STEP7_BLACKBOX_REUSE.json')[p['repositories'][0]]['run_id'])] if cohort=='reference' else []
            out=subprocess.check_output(['gh','workflow','run','e2e26-round5.yml','-R',p['repositories'][0],'-f','epoch='+p['epoch'],'-f','owner=0','-f','chunk='+str(chunk),'-f','cases='+json.dumps(indices,separators=(',',':')),'-f','data_archive='+p['data_archive'],*extra],text=True)
            url=re.search(r'https://github.com/[^\s]+/actions/runs/(\d+)',out);assert url,out
            run=dict(databaseId=int(url[1]),url=url[0],headSha=source)
        runs.append(dict(repository=p['repositories'][0],chunk=chunk,indices=indices,**run));write(runs_path,runs);print(json.dumps(runs[-1]),flush=True)
    state['epochs'][cohort]['dispatched']=True;write(R/'STATE.json',state)

def status(cohort):
    import concurrent.futures
    runs=read(R/f'{cohort}_RUNS.json')
    def check(r):
        x=json.loads(c.gh_read('run','view',str(r['databaseId']),'-R',r['repository'],'--json','status,conclusion,jobs,url'))
        return dict(run_id=r['databaseId'],status=x['status'],conclusion=x['conclusion'],jobs={k:sum(j['status']==k for j in x['jobs']) for k in ['completed','in_progress','queued']},failed=[j['name'] for j in x['jobs'] if j['conclusion'] not in ['',None,'success','skipped']])
    with concurrent.futures.ThreadPoolExecutor(5) as pool:out=list(pool.map(check,runs))
    write(R/f'{cohort}_STATUS.json',out);print(json.dumps(out),flush=True)

def collect(cohort):
    p=read(R/f'{cohort}_PLAN.json');rows=[];receipts=[]
    env=dict(os.environ,MVP_ARTIFACT_KEY=(c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
    for run in read(R/f'{cohort}_RUNS.json'):
        x=json.loads(c.gh_read('run','view',str(run['databaseId']),'-R',run['repository'],'--json','status,conclusion,headSha'));assert x['status']=='completed' and x['conclusion']=='success' and x['headSha']==run['headSha']
        dest=N/f"remote_reports/ROUND5/5C_BRANCH_REPAIR/{cohort}/{run['databaseId']}";dest.mkdir(parents=True,exist_ok=True)
        if not (dest/'verified.tar.enc').exists():subprocess.run(['gh','run','download',str(run['databaseId']),'-R',run['repository'],'-n','round5-verified','-D',str(dest)],check=True,capture_output=True)
        archive=dest/'verified.tar.gz';subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(dest/'verified.tar.enc'),'-out',str(archive),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
        with tarfile.open(archive) as tar:tar.extractall(dest,filter='data')
        receipt=read(dest/'verified/receipt.json');assert receipt['independently_rejudged'];receipts.append(receipt)
        rows += [json.loads(x) for x in (dest/'verified/rows.jsonl').read_text().splitlines()]
    assert len(rows)==len(p['cases'])*len(p['methods'])
    assert {(r['case_id'],r['method']) for r in rows}=={(q['id'],m) for q in p['cases'] for m in p['methods']}
    assert all(r['seed']==42 and r['budget_seconds']==120 and len(r['cpus'])==3 for r in rows)
    assert all(len({(r['hostname'],tuple(r['cpus'])) for r in rows if r['case_id']==q['id']})==1 for q in p['cases'])
    (R/f'{cohort}_ROWS.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8',newline='\n');write(R/f'{cohort}_RECEIPTS.json',receipts)
    print(json.dumps(dict(cohort=cohort,rows=len(rows),independently_rejudged=True)))

def analyze(cohort):
    p=read(R/f'{cohort}_PLAN.json');rows=[json.loads(x) for x in (R/f'{cohort}_ROWS.jsonl').read_text().splitlines()]
    own={r['case_id']:r for r in rows if r['method']=='stack'};ids=[q['id'] for q in p['cases']]
    gates=dict(valid_margin=all(r['accepted'] and r['margin']['margin_ok'] for r in own.values()),wall110=max(r['execution']['wall_seconds'] for r in own.values())<=110)
    result=dict(cohort=cohort,cases=len(ids),gates=gates,maxwall=max(r['execution']['wall_seconds'] for r in own.values()),own_kits=sum(r['n'] for r in own.values()),CI_report_only=True,unconditional_win_claim=False)
    if cohort=='smoke':gates['n_ge90']=own[ids[0]]['n']>=90
    else:
        ref={r['case_id']:r for r in rows if r['method']==('minh:3' if cohort=='reference' else 'control')};comp=comparison(ids,own,ref);result['comparison']=comp
        delta=np.asarray([own[i]['WA']-ref[i]['WA'] for i in ids],float)
        result['WA_delta_sum_CI95']=np.quantile(np.random.default_rng(20261213).choice(delta,(10000,len(ids)),replace=True).sum(axis=1),[.025,.975]).tolist()
        result['sources']={source:comparison([q['id'] for q in p['cases'] if q['source']==source],own,ref) for source in sorted({q['source'] for q in p['cases']})}
        gates['valid_reference']=all(r['accepted'] and (cohort=='reference' or r['margin']['margin_ok']) for r in ref.values())
        gates['total_positive' if cohort=='val' else 'total_nondecrease']=comp['kit_delta']>0 if cohort=='val' else comp['kit_delta']>=0
        if cohort!='reference':gates['worstloss_le2']=comp['worst_loss']<=2
        result['losses']=[dict(case_id=i,control_n=ref[i]['n'],n=own[i]['n'],delta=own[i]['n']-ref[i]['n']) for i in ids if own[i]['n']<ref[i]['n']]
    result['passed']=all(gates.values());write(R/f'{cohort}_SUMMARY.json',result)
    state=read(R/'STATE.json');state['epochs'][cohort].update(completed=True,passed=result['passed'])
    if (cohort in ['smoke','val'] and not result['passed']) or cohort=='btc':state['stopped']=True
    write(R/'STATE.json',state);print(json.dumps(result,indent=2),flush=True)

def report(cohort):
    assert cohort!='smoke'
    s=read(R/f'{cohort}_SUMMARY.json');v=s['comparison'];ci=v['kit_delta_sum_CI95']
    path=c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND5_REPORT.md';text=path.read_text(encoding='utf8')
    label={'val':'VAL49 sửa ghép nhánh','reference':'33 tham chiếu sau sửa, với minh:3','btc':'BTC790 sau sửa, với control90'}[cohort]
    marker='**'+label+'**';assert marker not in text
    ci_note='CI chứa 0: chưa chứng minh tốt hơn.' if ci[0]<=0<=ci[1] else 'CI báo cáo trên tập đã tái sử dụng; không suy rộng thành thắng tổng quát.'
    decision=('PASS cổng ngoại lệ; chạy 33 tham chiếu và BTC790 mỗi tập 1 lần.' if s['passed'] else 'FAIL cổng ngoại lệ; dừng, không chạy tham chiếu/BTC790.') if cohort=='val' else ('Đã xong lượt đối chiếu được duyệt; dừng sau BTC790, không mở hướng mới.' if cohort=='reference' else 'Hoàn tất và dừng; không mở locked, không đổi mặc định.')
    btc=s['sources'].get('BTC',{});btc_note=f" BTC Δ{btc.get('kit_delta',0):+d}." if len(s['sources'])>1 else ''
    text+='\n'+marker+'\n'+f"{v['reference_kits']}→{v['candidate_kits']} bộ (Δ{v['kit_delta']:+d}), W/T/L={v['WTL']}, thua tối đa {v['worst_loss']}; hợp lệ+margin {s['cases'] if s['gates']['valid_margin'] else 'FAIL'}/{s['cases']}, wall max {s['maxwall']:.2f}s.{btc_note}\n"+f"CI95% Δn={ci}; ΔWA={v['WA_delta']:+.2f}mm², CI95% ΔWA={s['WA_delta_sum_CI95']}. {ci_note} {decision}\n"
    assert len(text.splitlines())<60,len(text.splitlines());path.write_text(text,encoding='utf8',newline='\n')
    persist('research: report one-use repaired5C '+cohort+' result')

def finish(cohort):
    guard();s=read(R/'STATE.json');assert s['stopped']
    expected=['smoke','val'] if not read(R/'val_SUMMARY.json')['passed'] else ['smoke','val','reference','btc']
    assert set(s['epochs'])==set(expected)
    assert runtime()==read(R/'FROZEN_AFTER_SMOKE.json')['runtime']
    assert subprocess.run(['git','diff','--quiet','HEAD','--',*runtime()],cwd=B).returncode==0
    assert all(hashlib.sha256((N/'e2e_engine'/k).read_bytes()).hexdigest()==v for k,v in runtime().items())
    proof={}
    for name in expected:
        assert s['epochs'][name]['completed']
        runs=read(R/f'{name}_RUNS.json');indices=[i for r in runs for i in r['indices']]
        plan=read(R/f'{name}_PLAN.json');assert sorted(indices)==list(range(len(plan['cases'])))
        assert len(indices)==len(set(indices))
        for run in runs:
            info=json.loads(c.gh_read('run','view',str(run['databaseId']),'-R',run['repository'],'--json','status,conclusion,headSha'))
            assert info['status']=='completed' and info['conclusion']=='success' and info['headSha']==run['headSha']
        rows=[json.loads(x) for x in (R/f'{name}_ROWS.jsonl').read_text().splitlines()]
        source=read(R/f'{name}_SOURCE.json')['public_commit']
        manifest=json.loads(subprocess.check_output(['git','show',source+':e2e26/SOURCES.json'],cwd=B))
        assert all(manifest.get(k)==v for k,v in runtime().items())
        blob=subprocess.check_output(['git','show',source+':e2e26/round5/PLAN.json'],cwd=B)
        assert all(x['plan_sha256']==hashlib.sha256(blob).hexdigest() for x in rows)
        proof[name]=dict(cases=len(plan['cases']),rows=len(rows),source=source,runs=[x['databaseId'] for x in runs],independently_rejudged=True,passed=read(R/f'{name}_SUMMARY.json')['passed'])
    write(R/'FINAL_VERIFICATION.json',dict(cohorts=proof,frozen_runtime=True,checker_unchanged=True,default_unchanged=True,locked_used=False,public_repositories_created=0,stopped=True,unconditional_win_claim=False))
    write(R/'EXECUTION_LOG.json',dict(changed=['lib/m_arch/round5_dense.py: safe complete baseline and best-valid selection, reserve35s fallback','lib/m_arch/test_round5_dense.py: atomic and selection/deadline regression tests','Operator round5_branch_repair.py; plans, source manifests, frozen hashes, rows, receipts and report'],
        commands=['Scoped Get-Content/rg/Python reads of plan, runtime, prior rows and operator tools','python -m pytest _publish/benchpub/lib/m_arch/test_round5_dense.py -q =>7passed,1skipped; native solver never run on laptop','git diff --check / scoped diff, git hashes, private visibility','python -X utf8 _publish/round5_branch_repair.py prepare/package/dispatch/status/collect/analyze/report smoke|val|reference|btc (audits only if VAL passes)','Git Actions existing e2e26-round5.yml: qualification, case workers and independent rejudge; 3CPU seed42 budget120','openssl encrypted artifact collection and SHA256 manifest verification; exact row/input/plan/source checks','Scoped git add/commit/push; artifact-key staged scan and frozen runtime comparison'],
        no_retuning=True,production_default_unchanged=True,checker_unchanged=True,locked_opened=False))
    s.update(stopped=True,finished_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),new_direction_allowed=False)
    write(R/'STATE.json',s)
    persist('research: finish authorized5C branch repair evaluation and stop')
    sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=c.PRIVATE,text=True).strip()
    remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/main'],cwd=c.PRIVATE,text=True).split()[0];assert sha==remote
    print(json.dumps(dict(commit=sha,pushed=True,stopped=True,proof=proof)),flush=True)

def watch(cohort):
    """Read-only polling between authorized collection/reporting milestones."""
    import time
    state=read(R/'STATE.json')
    labels={'reference':'**33 tham chiếu sau sửa, với minh:3**','btc':'**BTC790 sau sửa, với control90**'}
    report_text=(c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND5_REPORT.md').read_text(encoding='utf8')
    completed={name for name in labels if state['epochs'].get(name,{}).get('completed') and labels[name] in report_text}
    while len(completed)<2:
        guard()
        for name in ['reference','btc']:
            if name in completed:continue
            status(name);states=read(R/f'{name}_STATUS.json')
            if any(x['status']=='completed' and x['conclusion']!='success' for x in states):
                raise RuntimeError('Infrastructure failure; no automatic rerun: '+name)
            if all(x['status']=='completed' for x in states):
                collect(name);analyze(name);report(name);completed.add(name)
                print('MILESTONE completed '+name,flush=True)
        if len(completed)<2:time.sleep(55)
    finish('btc')

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('action',choices=['prepare','package','dispatch','status','collect','analyze','report','finish','watch']);a.add_argument('cohort',choices=['smoke','val','reference','btc']);args=a.parse_args();globals()[args.action](args.cohort)
