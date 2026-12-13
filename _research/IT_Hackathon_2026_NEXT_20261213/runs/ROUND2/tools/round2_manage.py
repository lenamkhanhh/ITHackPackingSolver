"""Round2 ledger, paired frozen epochs and private evidence. No local solver."""
import argparse,hashlib,json,os,re,subprocess,sys,tarfile
from pathlib import Path
import manage_e2e as c
B=c.ROOT;N=c.RUNS.parent;R=c.RUNS/'ROUND2';R.mkdir(exist_ok=True)
PROTO=B/'e2e26/round2'
read=lambda p:json.loads(p.read_text(encoding='utf8'))
write=c.write


def init():
    path=R/'STATE.json'
    if path.exists():return
    prior=read(c.RUNS/'E2E_STATE.json')
    assert not prior['test_locked_used']
    write(path,dict(round=2,plan_sha256=c.hashlib.sha256((N/'CODEX_E2E.md').read_bytes()).hexdigest(),
        authorization='User14Dec explicit R1->R2->R3 then large audits second use',
        guards=prior['guards'],checker='532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b',
        current='R1',retained=dict(script='lib/m_arch/e2e_solver.py',budget=120,args=[]),
        repositories=prior['authorized_repositories'],dev_used=dict(R1=0,R2=0,R3=0),
        val_used=dict(R1=False,R2=False,R3=False),confirm46_used=False,locked_used=False,
        default_changed=False,large_used={},accepted={}))


def owners(count,weights):
    assigned=[0]*len(weights);result=[]
    for i in range(count):
        best=min(range(len(weights)),key=lambda j:((assigned[j]+1)/weights[j] if weights[j]>0 else float('inf'),j))
        result.append(best);assigned[best]+=1
    return result


def plan_r1():
    init();state=read(R/'STATE.json');assert state['current']=='R1' and state['dev_used']['R1']==0
    cases=read(c.RUNS/'DEV40.json')['cases']
    methods=dict(control=state['retained'],default=dict(script='lib/m_arch/solver_v2.py',budget=105,
        args=['--profile','gap102','--rot-mode','hybrid','--threads','3']))
    for cut in [55,65]:methods['cut'+str(cut)]=dict(script='lib/m_arch/round2_solver.py',budget=120,args=['--cut',str(cut)])
    plan=dict(epoch='R1_DEV1',step='R1',cohort='dev',attempt=1,cases=cases,methods=methods,
        seed=42,checker_sha256=state['checker'],data_dir='e2e26_data',data_archive='e2e26/dev40.tar.enc',
        repositories=state['repositories'],owners=owners(len(cases),[20,20,20,7,7,7]),
        selection='Two cutoffs55/65 prespecified before outcomes; select minimal meanWA among eligible; no further cutoff values',
        gates='candidate allvalid+margin,maxwall<=110,total>=control,BTC>control,no case vsdefault<-1;fallback onabort>=35s')
    write(PROTO/'PLAN.json',plan);write(R/'R1_DEV1_PLAN.json',plan)


def package():
    c.git('add','--','e2e26/round2','lib/m_arch/round2_solver.py','lib/m_arch/test_round2_solver.py','.github/workflows/e2e26-round2.yml')
    if read(R/'STATE.json')['current'] in ['R2','R3','large']:
        c.git('add','--','lib/m_arch/round2_gap.py','lib/m_arch/test_round2_gap.py','NOTICE')
    if read(R/'STATE.json')['current'] in ['R3','large']:
        c.git('add','--','lib/m_arch/round2_periodic.py','lib/m_arch/test_round2_periodic.py')
    c.git('commit','-m','bench: freeze Round2 '+read(PROTO/'PLAN.json')['epoch']+' protocol')
    c.freeze();c.git('add','--','e2e26/SOURCES.json');c.git('commit','-m','bench: pin Round2 runtime and prespecified paired epoch')
    c.git('push','origin','main');c.sync();c.private_source()
    target=R/'tools';target.mkdir(exist_ok=True)
    for name in ['round2_manage.py','round2_analyze.py','round2_large.py','round2_watch.py','round2_report.py','round2_audit_r1.py','round2_continue.py','round2_finish_audits.py','manage_e2e.py','analyze_e2e_large.py']:
        if (B.parent/name).exists():(target/name).write_bytes((B.parent/name).read_bytes())
    write(R/'SOURCE.json',read(c.RUNS/'E2E_SOURCE.json'));write(R/'SYNC.json',read(c.RUNS/'E2E_SYNC.json'))


def persist(message):
    paths=[str(R.relative_to(c.PRIVATE)),str((N/'e2e_engine').relative_to(c.PRIVATE)),
        str((N/'CODEX_E2E.md').relative_to(c.PRIVATE)),str((c.RUNS/'E2E_SOURCE.json').relative_to(c.PRIVATE)),
        str((c.RUNS/'E2E_SYNC.json').relative_to(c.PRIVATE))]
    for path in [*(N.glob('R[123].md')),*(N.glob('R[123]_ROWS.jsonl')),c.RUNS/'PROPOSAL_NOTES.md',N/'solve_next.py']:
        if path.exists():paths.append(str(path.relative_to(c.PRIVATE)))
    subprocess.run(['git','add','--',*paths],cwd=c.PRIVATE,check=True)
    subprocess.run(['git','commit','-m',message],cwd=c.PRIVATE,check=True)
    subprocess.run(['git','-c','http.postBuffer=524288000','-c','http.version=HTTP/1.1','push','origin','main'],cwd=c.PRIVATE,check=True)


def dispatch():
    plan=read(PROTO/'PLAN.json');epoch=plan['epoch'];state=read(R/'STATE.json')
    blob=subprocess.check_output(['git','show','HEAD:e2e26/round2/PLAN.json'],cwd=B)
    assert json.loads(blob)==plan,'Working plan differs from the committed plan'
    plan_sha=hashlib.sha256(blob).hexdigest()
    assert not state['locked_used']
    for path,digest in state['guards'].items():assert hashlib.sha256((c.PRIVATE/path).read_bytes()).hexdigest()==digest
    if epoch not in state.get('epochs',{}):
        step=plan['step'];assert state['current']==step
        if plan['cohort']=='dev':
            assert state['dev_used'][step]<2;state['dev_used'][step]+=1
        elif plan['cohort']=='val':
            assert not state['val_used'][step];state['val_used'][step]=True
        elif plan['cohort']=='confirm46':
            assert not state['confirm46_used'];state['confirm46_used']=True
        elif step=='large':
            cohort=plan['cohort'];assert state['current']=='large'
            assert cohort not in state['large_used']
            prior={'holdout':None,'reference':'holdout','btc':'reference'}[cohort]
            if prior:assert state['large_used'].get(prior,{}).get('completed')
            manifest=read(B/'e2e26/SOURCES.json');pinned=read(R/'FIXED_SOLVER.json')['files']
            assert all(manifest.get(k)==v for k,v in pinned.items()),'Solver drift during large audits'
            state['large_used'][cohort]=dict(started=True,second_use=True)
        state.setdefault('epochs',{})[epoch]=dict(plan_sha256=plan_sha,started=True,source=read(R/'SOURCE.json'),sync=read(R/'SYNC.json'))
        write(R/'STATE.json',state);persist('research: preregister Round2 '+epoch+' before any native dispatch')
    assert state['epochs'][epoch]['plan_sha256']==plan_sha
    target=R/(epoch+'_RUNS.json');runs=read(target) if target.exists() else []
    source=read(R/'SOURCE.json')['public_commit'];sync=read(R/'SYNC.json')
    for i,repo in enumerate(plan['repositories']):
        indices=[k for k,j in enumerate(plan['owners']) if j==i]
        if not indices or any(r['repository']==repo for r in runs):continue
        expected=source if i==0 else sync[repo]['commit'];title=f'Round2 {epoch} account {i}'
        prior=json.loads(c.gh_read('run','list','-R',repo,'--workflow','e2e26-round2.yml','--limit','20','--json','databaseId,headSha,status,url,displayTitle'))
        matches=[r for r in prior if r['headSha']==expected and r['displayTitle']==title]
        if not matches:
            extra=[]
            if plan['cohort']=='reference':
                reuse=read(c.RUNS/'STEP7_BLACKBOX_REUSE.json')[repo]
                extra=['-f','minh_run='+str(reuse['run_id'])]
            out=subprocess.check_output(['gh','workflow','run','e2e26-round2.yml','-R',repo,'-f','epoch='+epoch,
                '-f',f'owner={i}','-f','cases='+json.dumps(indices,separators=(',',':')),'-f','data_archive='+plan['data_archive'],*extra],text=True)
            match=re.search(r'https://github.com/[^\s]+/actions/runs/(\d+)',out);assert match,out
            matches=[dict(databaseId=int(match.group(1)),headSha=expected,status='queued',url=match.group(0),displayTitle=title)]
        runs.append(dict(repository=repo,owner=i,cases=len(indices),**matches[0]));write(target,runs);print(json.dumps(runs[-1]),flush=True)


def collect():
    plan=read(PROTO/'PLAN.json');epoch=plan['epoch'];runs=read(R/(epoch+'_RUNS.json'));rows=[];receipts=[]
    assert len(runs)==len(set(plan['owners']))
    env=dict(os.environ,MVP_ARTIFACT_KEY=(c.PRIVATE/'.git/ithack-mvp-dataset-20261213-artifact.key').read_text().strip())
    for run in runs:
        dest=N/f"remote_reports/ROUND2/{epoch}/{run['owner']}";dest.mkdir(parents=True,exist_ok=True)
        if not (dest/'verified.tar.enc').exists():subprocess.run(['gh','run','download',str(run['databaseId']),'-R',run['repository'],'-n','round2-verified','-D',str(dest)],check=True)
        archive=dest/'verified.tar.gz'
        subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-in',str(dest/'verified.tar.enc'),'-out',str(archive),'-pass','env:MVP_ARTIFACT_KEY'],env=env,check=True,capture_output=True)
        with tarfile.open(archive) as tar:tar.extractall(dest,filter='data')
        rows.extend(json.loads(s) for s in (dest/'verified/rows.jsonl').read_text().splitlines());receipts.append(read(dest/'verified/receipt.json'))
    assert len(rows)==len(plan['cases'])*len(plan['methods'])
    assert {(r['case_id'],r['method']) for r in rows}=={(c['id'],m) for c in plan['cases'] for m in plan['methods']}
    (R/(epoch+'_ROWS.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf8');write(R/(epoch+'_RECEIPTS.json'),receipts)
    print(json.dumps(dict(epoch=epoch,rows=len(rows),receipts=len(receipts))))


def validation():
    old=read(PROTO/'PLAN.json');assert old['cohort']=='dev'
    summary=read(R/(old['epoch']+'_SUMMARY.json'));selected=summary['selected'];assert selected
    state=read(R/'STATE.json');assert not state['val_used'][old['step']]
    plan=dict(old,epoch=old['step']+'_VAL',cohort='val',attempt=1,cases=read(c.RUNS/'VAL49.json')['cases'],
        methods={'control':old['methods']['control'],selected:old['methods'][selected]},
        data_dir='val49_data',data_archive='e2e26/val49.tar.enc',
        selection='One frozen candidate from DEV; no validation retuning',
        gates='allvalid+margin,maxwall110,total>=control,BTC>control,WAcaseCI<0,worstkitloss<=1')
    plan['owners']=owners(len(plan['cases']),[20,20,20,7,7,7])
    write(PROTO/'PLAN.json',plan);write(R/(plan['epoch']+'_PLAN.json'),plan)


def finish():
    plan=read(PROTO/'PLAN.json');step=plan['step'];summary=read(R/(plan['epoch']+'_SUMMARY.json'))
    state=read(R/'STATE.json');assert state['current']==step
    selected=summary['selected']
    assert not (plan['cohort']=='dev' and selected),'Eligible DEV candidate requires validation first'
    if step=='R1' and plan['cohort']=='val' and selected:raise RuntimeError('Run confirm46 once before retaining R1')
    accepted=plan['cohort']=='val' and selected is not None
    state['accepted'][step]=dict(accepted=accepted,method=plan['methods'][selected] if accepted else None,epoch=plan['epoch'])
    if accepted:state['retained']=plan['methods'][selected]
    state['current']={'R1':'R2','R2':'R3','R3':'large'}[step]
    write(R/'STATE.json',state)
    # One concise report and one combined rows file per research step.
    epochs=[e for e in state['epochs'] if e.startswith(step+'_') and (R/(e+'_ROWS.jsonl')).exists()]
    (N/(step+'_ROWS.jsonl')).write_text(''.join((R/(e+'_ROWS.jsonl')).read_text() for e in epochs),encoding='utf8')
    lines=[f'# Round2 {step}',f'- Decision: {"retained" if accepted else "OFF; did not pass gates"}.',
           '- DEV40 seed42; paired on same host,3CPUs,hard120s; bootstrap10000 by case.',
           '- Checker unchanged,margin>=1.0001; default unchanged; test_locked not read.']
    for epoch in epochs:
        report=read(R/(epoch+'_SUMMARY.json'))
        for method,result in report['results'].items():
            comp=result['comparison'];btc=result['sources'].get('BTC',{})
            lines.append(f'- {epoch}/{method}: delta kits={comp["kit_delta"] if comp else "nonfinite"},BTC={btc.get("kit_delta")},maxwall={result["max_wall"]:.2f}s; failed={[k for k,v in result["gates"].items() if not v]}.')
            if comp and '_VAL' in epoch:lines.append(f'  WA meanCI95={comp["mean_WA_ci95"]};worstkitdelta={comp["worst_kit_delta"]}.')
            if step=='R2':
                diag=result['diagnostics']['candidate'];ref=result['diagnostics']['control']
                lines.append(f'  True mingap={diag["true_minimum_gap_mm"]}mm;jitter-repairedcases={diag["jitter_repaired_cases"]};marginfallbackcases={diag["margin_fallback_cases"]} vs{ref["margin_fallback_cases"]}.')
            if step=='R3':
                pairs=result['diagnostics'].get('mm_per_kit',{}).get('pairs',[])
                lines.append(f'  Descriptive strip/block mm-per-kit has{len(pairs)} samecase/seed pairs; different k/CPUallocation,not strict matched-block causal evidence.')
    lines.extend([f'- Evidence: `runs/ROUND2/{step}_*_SUMMARY.json`, receipts, hashes and run URLs.',
                  f'- Rows: `{step}_ROWS.jsonl`; no edits selected from VAL or confirmation outcomes.'])
    assert len(lines)<60;(N/(step+'.md')).write_text('\n'.join(lines)+'\n',encoding='utf8')
    if step=='R3':
        notes=c.RUNS/'PROPOSAL_NOTES.md'
        with notes.open('a',encoding='utf8') as f:f.write('\nRound2 R3: independently written periodic-strip experiment; '+('passed' if accepted else 'failed')+' gates. Metrics in R3.md; not an approved proposal claim. Holdout effects pending separate large audit. Source: own code on MIT Sparrow and MPL jagua-rs.\n')


def plan_r2():
    state=read(R/'STATE.json');assert state['current']=='R2' and state['dev_used']['R2']==0
    retained=state['retained'];cut=[]
    if retained['script'].endswith('round2_solver.py'):cut=retained['args']
    elif retained['script']!='lib/m_arch/e2e_solver.py':raise RuntimeError('Unknown retained R1')
    methods={'control':dict(script='lib/m_arch/round2_gap.py',budget=120,args=cut)}
    for name,value in [('gap102','1.02'),('gap101','1.01'),('gap1006','1.006')]:
        methods[name]=dict(script='lib/m_arch/round2_gap.py',budget=120,args=[*cut,'--gap',value])
    cases=read(c.RUNS/'DEV40.json')['cases']
    plan=dict(epoch='R2_DEV1',step='R2',cohort='dev',attempt=1,cases=cases,methods=methods,
        seed=42,checker_sha256=state['checker'],data_dir='e2e26_data',data_archive='e2e26/dev40.tar.enc',
        repositories=state['repositories'],owners=owners(len(cases),[20,20,20,7,7,7]),
        selection='One prespecified sweep; leastmeanWA amongeligible; prefer1.01 if1.006 needsmorejitterrepairs',
        gates='valid+margin,maxwall110,total>=control,BTC>control; marginfallback count no increase',
        arc_rule='Explicit radius or polygon>=12vertices conservatively treated as arc: candidategap1.010',
        gap_scope='cold construction only,original PS fallback gap102 unchanged')
    write(PROTO/'PLAN.json',plan);write(R/(plan['epoch']+'_PLAN.json'),plan)


def plan_r3():
    state=read(R/'STATE.json');assert state['current']=='R3' and state['dev_used']['R3']==0
    retained=dict(state['retained']);args=retained.get('args',[])
    retained['gap']=float(args[args.index('--gap')+1]) if '--gap' in args else None
    write(PROTO/'BASE.json',retained)
    methods={'control':state['retained']}
    for name,density in [('periodic90','.9'),('periodic82','.82')]:
        methods[name]=dict(script='lib/m_arch/round2_periodic.py',budget=120,args=['--density',density])
    cases=read(c.RUNS/'DEV40.json')['cases']
    plan=dict(epoch='R3_DEV1',step='R3',cohort='dev',attempt=1,cases=cases,methods=methods,
        seed=42,checker_sha256=state['checker'],data_dir='e2e26_data',data_archive='e2e26/dev40.tar.enc',
        repositories=state['repositories'],owners=owners(len(cases),[20,20,20,7,7,7]),
        selection='Two configurations fixed before any R3 outcomes; no further DEV revisions. MinimalmeanWA amongeligible.',
        gates='wholepipeline valid+margin,maxwall110,total>=control,BTC>control; one-timeVALCInegative,worstloss<=1',
        scheduling='block arm2CPUs fullretainedbudget; periodicarm1CPU97s; externalparentbudget120s',
        periodic='m2/3; k=floor(density*areaUB/m); densities.90/.82 prespecified; max24s strip each; tail addkit',
        metric_caveat='mm/kit by samecase/seed, different tile k; descriptive not strict matchedk causal evidence')
    write(PROTO/'PLAN.json',plan);write(R/(plan['epoch']+'_PLAN.json'),plan)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['init','plan_r1','plan_r2','plan_r3','package','dispatch','collect','validation','finish']);a=p.parse_args();globals()[a.action]()
