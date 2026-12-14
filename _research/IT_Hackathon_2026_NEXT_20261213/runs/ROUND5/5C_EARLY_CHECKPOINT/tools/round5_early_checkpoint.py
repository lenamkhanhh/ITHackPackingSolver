"""Authorized early checkpoint repair: previous81-kit loss smoke, then one new VAL49."""
import argparse,datetime,hashlib,json,re,subprocess
from pathlib import Path
import round5_branch_repair as m

m.R=m.OLD/'5C_EARLY_CHECKPOINT';R=m.R;B=m.B;N=m.N;c=m.c;read=m.read;write=m.write
REPOS=read(m.OLD/'STATE.json')['repositories']

def runtime():
    manifest=read(B/'e2e26/SOURCES.json')
    return {k:v for k,v in manifest.items() if k.startswith(('lib/','budget31/','budget31v2/','budget31v3/','budget31v4/','e2e26/tuned-native/','e2e26/tune_configs/','e2e26/round5/native')) or k=='e2e26/round5/runner.py'}
m.runtime=runtime

def persist(message):
    for name in ['round5_early_checkpoint.py','round5_branch_repair.py']:
        dest=R/'tools'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((B.parent/name).read_bytes())
    paths=[R,N/'e2e_engine',c.RUNS/'E2E_SOURCE.json',c.RUNS/'E2E_SYNC.json',c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND5_REPORT.md',c.PRIVATE/'README.md']
    rel=[p.relative_to(c.PRIVATE).as_posix() for p in paths]
    staged=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=c.PRIVATE,text=True).splitlines()
    assert all(any(k==p or k.startswith(p+'/') for p in rel) for k in staged),staged
    subprocess.run(['git','add','--',*rel],cwd=c.PRIVATE,check=True,capture_output=True)
    subprocess.run(['git','-c','core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol','diff','--cached','--check'],cwd=c.PRIVATE,check=True,capture_output=True)
    key=(c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_bytes().strip()
    scan=subprocess.run(['git','grep','--cached','-l','--fixed-strings','-f','-','--',*rel],cwd=c.PRIVATE,input=key+b'\n',capture_output=True);assert scan.returncode==1
    subprocess.run(['git','commit','-m',message],cwd=c.PRIVATE,check=True)
    subprocess.run(['git','-c','http.version=HTTP/1.1','push','origin','main'],cwd=c.PRIVATE,check=True)

def prepare(cohort):
    m.guard();state=read(R/'STATE.json') if (R/'STATE.json').exists() else dict(epochs={},authorized=True,stopped=False)
    assert cohort not in state['epochs']
    original=read(m.OLD/'5C_BRANCH_REPAIR/val_PLAN.json');cases=original['cases']
    if cohort=='smoke':
        ids=['lt_bien_nhieu_dinh_043'];cases=[next(q for q in cases if q['id']==i) for i in ids]
    else:
        assert read(R/'smoke_SUMMARY.json')['passed']
        write(R/'FROZEN_AFTER_SMOKE.json',dict(runtime=runtime(),smoke_source=read(R/'smoke_SOURCE.json'),frozen_at=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    plan=dict(epoch='V5_5C_EARLYCHECKPOINT_'+cohort.upper(),component='5C_early_checkpoint',cohort='val',cases=cases,
        methods=original['methods'],seed=42,checker_sha256=original['checker_sha256'],data_dir=original['data_dir'],data_archive=original['data_archive'],
        repositories=REPOS,owners=[i%6 for i in range(len(cases))],noise_gate=original['noise_gate'],requires_internal_control90=True,
        selection='Actualcontrol90 same105s first; observe existing unchanged margin audits and publish atomic certified control bundle early. Parent recovers bundle across cut/mirror-write interruption; reuse certificate only for exact unchanged dense JSON readback. Same120s total/110s gate; no native parameters changed.',
        effective_gate='One VAL49 totalDelta>0,worstloss<=2,allvalid/margin>=1.0001,wall<=110. CI reportonly. Also independently verify final>=actual internal control90, exact output if equal, original internal budget105.',
        original_control_source='06271c99815bba72c6abb8b81662eb7e300de8e4',smoke_gate='Previous81-kit loss case must return>=82 kits and independent control floor valid,margin,wall110',new_reference_or_BTC_audits_authorized=False)
    assert all(q['split']!='test_locked' for q in cases);assert len(cases)==(1 if cohort=='smoke' else 49)
    write(B/'e2e26/round5/PLAN.json',plan);write(R/f'{cohort}_PLAN.json',plan)
    state['epochs'][cohort]=dict(prepared=True,dispatched=False,completed=False);write(R/'STATE.json',state)
    if cohort=='smoke':write(R/'AUTHORIZATION.json',dict(user_request='Fix early checkpoint; smoke previous81-kit drop first, then one additional VAL49 on6accounts; unchanged checker120s, no locked/default change.',smoke_cases=[q['id'] for q in cases],smoke_checks='Functional preservation only; no parameter selection from smoke',stop_after_VAL=True))

def package(cohort):
    m.guard();assert read(B/'e2e26/round5/PLAN.json')==read(R/f'{cohort}_PLAN.json')
    if cohort=='val':assert runtime()==read(R/'FROZEN_AFTER_SMOKE.json')['runtime']
    c.git('add','--','lib/m_arch/round5_dense.py','lib/m_arch/round5_solver.py','lib/m_arch/test_round5_dense.py','e2e26/round5/runner.py','e2e26/round5/PLAN.json')
    c.git('commit','-m','bench: preserve actual control90 before optional5C '+cohort)
    c.freeze();c.git('add','--','e2e26/SOURCES.json');c.git('commit','-m','bench: pin truecontrol120 shared-clock '+cohort);c.git('push','origin','main')
    c.sync();c.private_source()
    source=read(c.RUNS/'E2E_SOURCE.json');sync=read(c.RUNS/'E2E_SYNC.json')
    write(R/f'{cohort}_SOURCE.json',source);write(R/f'{cohort}_SYNC.json',sync)
    before=json.loads(subprocess.check_output(['git','show','06271c99815bba72c6abb8b81662eb7e300de8e4:e2e26/SOURCES.json'],cwd=B))
    changes=[k for k,v in runtime().items() if before.get(k)!=v]
    assert sorted(changes)==['e2e26/round5/runner.py','lib/m_arch/round5_dense.py','lib/m_arch/round5_solver.py','lib/m_arch/test_round5_dense.py'],changes
    write(R/f'{cohort}_RUNTIME.json',dict(runtime=runtime(),changed_files=changes,original_control90_unchanged=True,checker_unchanged=True))
    if cohort=='val':assert runtime()==read(R/'FROZEN_AFTER_SMOKE.json')['runtime']
    persist('research: preregister real-control90 preservation '+cohort+' on six existing accounts')

def dispatch(cohort):
    m.guard();state=read(R/'STATE.json');p=read(R/f'{cohort}_PLAN.json');source=read(R/f'{cohort}_SOURCE.json')['public_commit'];sync=read(R/f'{cohort}_SYNC.json')
    assert read(B/'e2e26/round5/PLAN.json')==p
    if cohort=='val':assert runtime()==read(R/'FROZEN_AFTER_SMOKE.json')['runtime']
    path=R/f'{cohort}_RUNS.json';runs=read(path) if path.exists() else []
    for owner,repo in enumerate(REPOS):
        indices=[i for i,x in enumerate(p['owners']) if x==owner]
        if not indices or any(x['repository']==repo for x in runs):continue
        sha=source if owner==0 else sync[repo]['commit'];title=f"Round5 {p['epoch']} account {owner}"
        previous=json.loads(c.gh_read('run','list','-R',repo,'--workflow','e2e26-round5.yml','--limit','12','--json','databaseId,headSha,status,url,displayTitle'))
        matches=[x for x in previous if x['headSha']==sha and x['displayTitle']==title];assert len(matches)<=1
        if matches:run=matches[0]
        else:
            out=subprocess.check_output(['gh','workflow','run','e2e26-round5.yml','-R',repo,'-f','epoch='+p['epoch'],'-f','owner='+str(owner),'-f','cases='+json.dumps(indices,separators=(',',':')),'-f','data_archive='+p['data_archive']],text=True)
            url=re.search(r'https://github.com/[^\s]+/actions/runs/(\d+)',out);assert url,out
            run=dict(databaseId=int(url[1]),url=url[0],headSha=sha)
        runs.append(dict(repository=repo,owner=owner,chunk=0,indices=indices,**run));write(path,runs);print(json.dumps(runs[-1]),flush=True)
    state['epochs'][cohort]['dispatched']=True;write(R/'STATE.json',state)

def status(cohort):m.status(cohort)
def collect(cohort):m.collect(cohort)
def analyze(cohort):
    if cohort!='smoke':m.analyze(cohort)
    p=read(R/f'{cohort}_PLAN.json');rows=[json.loads(x) for x in (R/f'{cohort}_ROWS.jsonl').read_text().splitlines()];own=[x for x in rows if x['method']=='stack']
    if cohort=='smoke':
        s=dict(cohort=cohort,cases=len(own),own_kits=sum(x['n'] for x in own),maxwall=max(x['execution']['wall_seconds'] for x in own),CI_report_only=True,
            gates=dict(n_ge82=own[0]['n']>=82,valid_margin=all(x['accepted'] and x['margin']['margin_ok'] for x in own),wall110=max(x['execution']['wall_seconds'] for x in own)<=110))
    else:s=read(R/f'{cohort}_SUMMARY.json')
    floors=[x.get('internal_control90',{}) for x in own]
    s['gates'].update(actual_control90_present=all(x.get('available') for x in floors),actual_control90_valid=all(x.get('valid_margin') for x in floors),
        actual_control90_preserved=all(x.get('n_preserved') for x in floors),exact_control_output_when_equal=all(x.get('exact_if_equal') for x in floors),
        original_control90_budget=all(x.get('internal_budget')==105 and x.get('engine')=='control90' for x in floors))
    available=[(row,floor) for row,floor in zip(own,floors) if floor.get('available')]
    s['internal_control90_cases']=len(available)
    s['internal_control90_completed_cases']=sum(floor.get('control90_completed') is True for row,floor in available)
    s['early_checkpoint_recovered_cases']=sum(floor.get('control90_completed') is False for row,floor in available)
    s['internal_control90_total']=sum(floor['n'] for row,floor in available)
    s['own_kits_on_internal_control_cases']=sum(row['n'] for row,floor in available)
    s['optional_gain_over_internal_control90']=s['own_kits_on_internal_control_cases']-s['internal_control90_total']
    s['functional_preservation_passed']=all(s['gates'][k] for k in ['actual_control90_present','actual_control90_valid','actual_control90_preserved','exact_control_output_when_equal','original_control90_budget'])
    s['performance_gate_passed']=all(v for k,v in s['gates'].items() if not k.startswith(('actual_control90','exact_control_output','original_control90')))
    s['internal_control90_losses']=[x['case_id'] for x in own if not x.get('internal_control90',{}).get('n_preserved')]
    if cohort=='smoke':
        ownmap={x['case_id']:x for x in own};ref={x['case_id']:x for x in rows if x['method']=='control'};s['comparison']=m.comparison([x['id'] for x in p['cases']],ownmap,ref)
    s['passed']=all(s['gates'].values());write(R/f'{cohort}_SUMMARY.json',s)
    state=read(R/'STATE.json');state['epochs'][cohort].update(completed=True,passed=s['passed']);state['stopped']=cohort=='val' or not s['passed'];write(R/'STATE.json',state)
    print(json.dumps({k:v for k,v in s.items() if k not in ['losses','sources']},indent=2),flush=True)

def report(cohort):
    p=c.PRIVATE/'docs/khanh/CODEX_E2E_ROUND5_REPORT.md';text=p.read_text(encoding='utf8');s=read(R/f'{cohort}_SUMMARY.json')
    marker='**Checkpoint sớm — '+cohort.upper()+'**';assert marker not in text
    v=s['comparison'];ci=v['kit_delta_sum_CI95'];note='CI chứa 0; chưa chứng minh tăng số bộ.' if ci[0]<=0<=ci[1] else 'CI chỉ phản ánh lượt đo trên tập đã tái sử dụng.'
    block='\n'+marker+'\n'+f"{v['reference_kits']}→{v['candidate_kits']} bộ (Δ{v['kit_delta']:+d}), CI95%={ci}; thua tối đa {v['worst_loss']}, wall max {s['maxwall']:.2f}s; gate {'PASS' if s['passed'] else 'FAIL'}. {note}\n"+f"Max so với control90 thực chạy: {s['internal_control90_total']}→{s.get('own_kits_on_internal_control_cases',s['own_kits'])} (+{s['optional_gain_over_internal_control90']}) trên {s.get('internal_control90_cases',s['cases'])}/{s['cases']} ca có file control; độc lập kiểm file gốc, mất nghiệm {len(s['internal_control90_losses'])}/{s['cases']}. Nhánh trả xong {s['internal_control90_completed_cases']}, lấy checkpoint sớm {s['early_checkpoint_recovered_cases']}; checkpoint sớm chỉ chứng nhận nghiệm đã ghi, không coi là nhánh đã chạy xong. Source/rows: runs/ROUND5/5C_EARLY_CHECKPOINT/.\n"
    if cohort=='val':
        block+=f"W/T/L={v['WTL']}; hợp lệ+margin49/49, BTC29 Δ{s['sources']['BTC']['kit_delta']:+d}; ΔWA={v['WA_delta']:+.2f}mm², CI95% ΔWA={s['WA_delta_sum_CI95']}.\n"
        block+='Ca cũ mất81 giữ82 bộ; ca mới lt_xoay_cheo_039: control nội bộ6, final6, control riêng13; nội bộ thiếu khối k4 và không grow, control riêng có k4 rồi grow9→13. Không phải mất checkpoint; chưa đủ log để kết luận nguyên nhân thiếu k4.\n'
        block+='Sửa giữ nghiệm đạt kiểm chức năng, chưa đạt cổng hiệu năng;5C tăng0 so với control nội bộ. Đã chạy VAL đúng1 lần trên6 acc, dừng và giữ OFF; không đo thêm, mở locked hoặc đổi mặc định.\n'
    # Compact only redundant historical prose; all old measured results remain.
    if len((text+block).splitlines())>=60:
        lines=[line for line in text.splitlines() if line.strip()]
        text='\n'.join(lines)+'\n'
    text+=block;assert len(text.splitlines())<60,len(text.splitlines());p.write_text(text,encoding='utf8',newline='\n')
    persist('research: report actual-control90 '+cohort+' preservation result')

def finish(cohort):
    m.guard();state=read(R/'STATE.json');assert state['stopped'];frozen=read(R/'FROZEN_AFTER_SMOKE.json')['runtime'] if (R/'FROZEN_AFTER_SMOKE.json').exists() else runtime()
    assert frozen==runtime();assert subprocess.run(['git','diff','--quiet','HEAD','--',*runtime()],cwd=B).returncode==0
    assert all(hashlib.sha256((N/'e2e_engine'/k).read_bytes()).hexdigest()==v for k,v in frozen.items())
    proof={}
    for name in state['epochs']:
        assert state['epochs'][name]['completed'];p=read(R/f'{name}_PLAN.json');runs=read(R/f'{name}_RUNS.json');indices=[i for run in runs for i in run['indices']];assert sorted(indices)==list(range(len(p['cases']))) and len(indices)==len(set(indices))
        for run in runs:
            x=json.loads(c.gh_read('run','view',str(run['databaseId']),'-R',run['repository'],'--json','status,conclusion,headSha'));assert x['status']=='completed' and x['conclusion']=='success' and x['headSha']==run['headSha']
        source=read(R/f'{name}_SOURCE.json')['public_commit']
        manifest=json.loads(subprocess.check_output(['git','show',source+':e2e26/SOURCES.json'],cwd=B))
        assert all(manifest.get(k)==v for k,v in frozen.items())
        plan_blob=subprocess.check_output(['git','show',source+':e2e26/round5/PLAN.json'],cwd=B)
        rows=[json.loads(line) for line in (R/f'{name}_ROWS.jsonl').read_text(encoding='utf8').splitlines()]
        assert all(row['plan_sha256']==hashlib.sha256(plan_blob).hexdigest() for row in rows)
        proof[name]=dict(cases=len(p['cases']),rows=len(rows),source=source,runs=[x['databaseId'] for x in runs],accounts=len(runs),passed=read(R/f'{name}_SUMMARY.json')['passed'],independent_control90_regrade=True)
    write(R/'FINAL_VERIFICATION.json',dict(cohorts=proof,checker_unchanged=True,default_unchanged=True,locked_used=False,new_public_repositories=0,native_work_on_laptop=False,stopped=True,no_additional_audits=True))
    write(R/'EXECUTION_LOG.json',dict(changed=['round5_dense.py: observe existing margin audit and publish early certified bundle; no extra audit inside observer','test_round5_dense.py:13pass1skip local mocks/geometry','round5_solver.py: recover bundle after cut and reuse only an exact unchanged readback certificate','round5/runner.py: archive atomic control bundle and independently regrade internalcontrol90','New operator, plans/source snapshots/rows/receipts/report'],commands=['Scoped source, plan, metadata and Git reads','python -m pytest lib/m_arch/test_round5_dense.py -q (no native solver on laptop)','prepare/package/six-account sync/dispatch/status/collect/analyze/report smoke then val once','Git-normalized frozen source and exact private LF hash verification','Scoped whitespace/key checks; private commit/push and remoteSHA verification'],seed=42,CPUs=3,total_budget_seconds=120,wall_gate_seconds=110,original_control_internal_budget_seconds=105,extra_branch_budget=False))
    state.update(stopped=True,finished_at=datetime.datetime.now(datetime.timezone.utc).isoformat());write(R/'STATE.json',state);persist('research: finish real-control90 smoke and oneVAL49; stop')
    sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=c.PRIVATE,text=True).strip();remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/main'],cwd=c.PRIVATE,text=True).split()[0];assert sha==remote;print(json.dumps(dict(commit=sha,pushed=True,stopped=True,cohorts=proof)))

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('action',choices=['prepare','package','dispatch','status','collect','analyze','report','finish']);a.add_argument('cohort',choices=['smoke','val']);x=a.parse_args();globals()[x.action](x.cohort)
