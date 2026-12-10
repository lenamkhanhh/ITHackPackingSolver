"""Resume immutable main experiment; preserve completed pairs and restart interrupted pairs."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
import json
from pathlib import Path
import shutil
import threading
import time
import psutil
from benchmark import ROOT,JUDGE,FIT,ASSET,EXE,verify,sha,ensure_gate,run_process,save_rows,scored_verdict
from checker import check_files,parse_instance,load_json_text


def partition(schedule,rows):
    expected={(s['case_id'],s['method'],s['seed']) for s in schedule}
    observed=[(r['case_id'],r['method'],r['seed']) for r in rows]
    if len(observed)!=len(set(observed)) or not set(observed)<=expected:raise ValueError('Invalid checkpoint schedule')
    wanted=defaultdict(set);have=defaultdict(set)
    for s in schedule:wanted[s['case_id']].add(s['method'])
    for r in rows:have[r['case_id']].add(r['method'])
    complete={cid for cid,methods in have.items() if methods==wanted[cid]}
    retained=[r for r in rows if r['case_id'] in complete]
    superseded=[r for r in rows if r['case_id'] not in complete]
    pending=[s for s in schedule if s['case_id'] not in complete]
    return retained,superseded,pending


def main():
    folder=ROOT/'artifacts/main';session=ROOT/'artifacts/resume_1'
    if (folder/'COMPLETED.json').exists():raise FileExistsError('Main already complete')
    verify(json.loads((ROOT/'FROZEN.json').read_text())['hashes']);ensure_gate(JUDGE)
    plan=json.loads((folder/'plan.json').read_text());verify(plan['hashes'])
    checkpoint=json.loads((ROOT/'PAUSED.json').read_text());old=json.loads((folder/'results.json').read_text())
    assert len(old)==checkpoint['completed_runs']==49
    recorded={(r['case_id'],r['method']):r['output_sha256'] for r in checkpoint['completed']}
    cases={c['id']:c for c in plan['cases']}
    for row in old:
        output=folder/row['case_id']/row['method']/'output.json'
        assert recorded[row['case_id'],row['method']]==row['output_sha256']==sha(output)
        case=cases[row['case_id']];assert sha(case['path'])==case['sha256']==row['input_sha256']
        verdict=check_files(case['path'],output)
        instance=parse_instance(load_json_text(Path(case['path']).read_text()))
        score=scored_verdict(instance,verdict,{'status':row['execution_status']})
        assert all(row[k]==v for k,v in score.items())
        if row['accepted']:assert row['wall_seconds']<=120
    retained,superseded,pending=partition(plan['schedule'],old)
    session.mkdir(exist_ok=False)
    for name in ['results.json','results.csv','plan.json']:shutil.copyfile(folder/name,session/('before_'+name))
    shutil.copyfile(ROOT/'PAUSED.json',session/'paused_checkpoint.json')
    hashes={**plan['hashes'],str(ROOT/'resume_main.py'):sha(ROOT/'resume_main.py'),
            str(ROOT/'test_resume.py'):sha(ROOT/'test_resume.py'),str(session/'before_results.json'):sha(session/'before_results.json')}
    resume_plan=dict(status='RESUMING',started_utc=datetime.now(timezone.utc).isoformat(),hashes=hashes,
                     original_plan_sha256=sha(folder/'plan.json'),retained_runs=len(retained),
                     superseded_unpaired_rows=superseded,pending_schedule=pending,
                     reason='Retain only complete pairs. Repeat both methods for a pair interrupted by user-requested sleep, irrespective of scores; original artifacts are kept.')
    (session/'plan.json').write_text(json.dumps(resume_plan,indent=2),encoding='utf8')
    rows=[dict(r,artifact_dir=str(folder/r['case_id']/r['method']),session='before_pause') for r in retained]
    save_rows(folder,rows)
    groups=plan['cpu_groups'];coordinator=[i for i in psutil.Process().cpu_affinity() if i not in sum(groups,[])]
    if coordinator:psutil.Process().cpu_affinity(coordinator)
    lock=threading.Lock();start=time.perf_counter()
    print(json.dumps(dict(retained=len(retained),rerun_unpaired=len(superseded),remaining_runs=len(pending),checker_sha256=sha(JUDGE/'checker.py'))),flush=True)
    def run_group(group):
        for item in [s for s in pending if s['group']==group]:
            verify(hashes);ensure_gate(JUDGE);case=cases[item['case_id']];assert sha(case['path'])==case['sha256']
            target=folder/case['id']/(item['method']+'__resume1');target.mkdir(parents=True,exist_ok=False)
            output=target/'output.json';cmd=[str(ASSET/'.venv/Scripts/python.exe')]
            if item['method']=='reference':cmd += [str(FIT/'pipeline.py'),'solve','--backend','packingsolver']
            else:cmd += [str(ROOT/'solver.py'),'--mode',item['method'],'--profile',plan['profile']]
            cmd += ['--input',case['path'],'--output',str(output),'--budget','120','--seed',str(item['seed']),'--workers','3']
            execution=run_process(cmd,120,groups[group],target/'process.log')
            judge_start=time.perf_counter();verdict=check_files(case['path'],output);judge_seconds=time.perf_counter()-judge_start
            instance=parse_instance(load_json_text(Path(case['path']).read_text()));score=scored_verdict(instance,verdict,execution)
            (target/'judge.json').write_text(json.dumps(verdict,indent=2,allow_nan=False),encoding='utf8')
            meta=output.with_suffix('.metrics.json')
            try:metrics=json.loads(meta.read_text()) if meta.exists() else {}
            except json.JSONDecodeError:metrics={}
            row=dict(case_id=case['id'],dataset_phase=case['phase'],prior_phase=case['prior_phase'],method=item['method'],
                     phase='main',seed=item['seed'],cpu_group=group,**score,output_valid=verdict['valid'],
                     execution_status=execution['status'],wall_seconds=execution['wall_seconds'],judge_seconds=judge_seconds,
                     budget_seconds=120,input_sha256=case['sha256'],output_sha256=sha(output) if output.exists() else None,
                     checker_errors=verdict['errors'],attempts=len(metrics.get('attempts',[])),command=cmd,
                     artifact_dir=str(target),session='after_resume_1')
            with lock:
                rows.append(row);save_rows(folder,rows)
                print(json.dumps(dict(progress=f'{len(rows)}/80',**{k:row[k] for k in ['case_id','method','n','accepted','wall_seconds']})),flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for f in as_completed([pool.submit(run_group,g) for g in range(4)]):f.result()
    verify(hashes);assert len(rows)==80
    assert {(r['case_id'],r['method'],r['seed']) for r in rows}=={(s['case_id'],s['method'],s['seed']) for s in plan['schedule']}
    first_elapsed=datetime.fromisoformat(checkpoint['paused_utc']).timestamp()-(folder/'plan.json').stat().st_mtime
    completed=dict(runs=80,elapsed_seconds=first_elapsed+time.perf_counter()-start,
                   elapsed_note='Approximate active batch time excludes user sleep/pause; per-input wall times measured individually.',
                   plan_sha256=sha(folder/'plan.json'),results_sha256=sha(folder/'results.json'),
                   resume_plan_sha256=sha(session/'plan.json'),retained_runs=len(retained),resumed_runs=len(pending),superseded_completed_runs=len(superseded))
    (folder/'COMPLETED.json').write_text(json.dumps(completed,indent=2),encoding='utf8')
    (session/'COMPLETED.json').write_text(json.dumps(completed,indent=2),encoding='utf8')
    print(json.dumps(completed),flush=True)

if __name__=='__main__':main()
