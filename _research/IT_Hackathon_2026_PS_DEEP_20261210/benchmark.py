"""Frozen paired full120 comparison, separate development and disjoint-seed replay."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import importlib.metadata
import json
from pathlib import Path
import sys
import threading
import time
import psutil
from native import ROOT,JUDGE,FIT,ASSET,EXE
from benchmark_fair import ensure_gate,run_process,save_rows,scored_verdict,sha
from checker import check_files,parse_instance,load_json_text


def snapshot():
    paths=[ROOT/n for n in ['native.py','solver.py','test_native.py','test_solver.py','benchmark.py','dataset_plan.json','KNOWN_SELECTION.json','FOLLOWUP_PLAN.json']]
    paths += [JUDGE/'checker.py',JUDGE/'benchmark_fair.py',FIT/'pipeline.py',EXE]
    return {str(p):sha(p) for p in paths}


def verify(hashes):
    for path,want in hashes.items():
        if sha(path)!=want:raise ValueError(f'Frozen file changed: {path}')


def main():
    p=argparse.ArgumentParser();p.add_argument('--phase',choices=['development','main','stability'],required=True)
    a=p.parse_args();ensure_gate(JUDGE);selection=json.loads((ROOT/'dataset_plan.json').read_text())
    assert sha(JUDGE/'checker.py')==selection['checker_sha256']
    native_selection=json.loads((ROOT/'KNOWN_SELECTION.json').read_text());verify(native_selection['hashes'])
    profile=native_selection['selected_profile'];seed=selection['secondary_seed'] if a.phase=='stability' else 42
    qualification=json.loads((ROOT/'artifacts/qualification.json').read_text())
    assert qualification['status']=='PASS'
    assert qualification['solver_sha256']==sha(ROOT/'solver.py') and qualification['native_sha256']==sha(ROOT/'native.py')
    candidate=None
    if a.phase!='development':
        freeze=json.loads((ROOT/'FROZEN.json').read_text());verify(freeze['hashes'])
        candidate=json.loads((ROOT/'SELECTED_CANDIDATE.json').read_text())['mode']
    cases=[c for c in selection['cases'] if a.phase=='main' or
           (a.phase=='development' and c['phase']=='development') or
           (a.phase=='stability' and c['id'] in selection['stability_cases'])]
    folder=ROOT/'artifacts'/a.phase;folder.mkdir(exist_ok=False);hashes=snapshot()
    groups=selection['cpu_groups'];coordinator=[i for i in psutil.Process().cpu_affinity() if i not in sum(groups,[])]
    if coordinator:psutil.Process().cpu_affinity(coordinator)
    schedule=[]
    for group in range(4):
        group_cases=[c for c in cases if c['group']==group]
        for i,c in enumerate(group_cases):
            if a.phase=='development':
                order=['reference','research_search','reference_tail'];shift=group%3;order=order[shift:]+order[:shift]
            else:
                order=['reference',candidate] if (i+group)%2==0 else [candidate,'reference']
            schedule.extend(dict(case_id=c['id'],method=method,group=group,seed=seed) for method in order)
    plan=dict(phase=a.phase,cases=cases,schedule=schedule,hashes=hashes,profile=profile,root_seed=seed,
              budget_seconds=120,cpu_groups=groups,workers=3,
              versions={n:importlib.metadata.version(n) for n in ['numpy','shapely','psutil']},
              interpretation=selection['interpretation'],
              protocol='Each case/method runs sequentially in its paired fixed three-logical-CPU group. Four disjoint groups concurrently; shared P/E/SMT, RAM and thermal effects remain. Hard120 includes startup/IO/internal validation; independent judge outside deadline.')
    (folder/'plan.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
    rows=[];lock=threading.Lock();start=time.perf_counter();case_map={c['id']:c for c in cases}
    def run_group(group):
        for item in [s for s in schedule if s['group']==group]:
            verify(hashes);ensure_gate(JUDGE);case=case_map[item['case_id']];assert sha(case['path'])==case['sha256']
            target=folder/case['id']/item['method'];target.mkdir(parents=True);output=target/'output.json'
            cmd=[str(ASSET/'.venv/Scripts/python.exe')]
            if item['method']=='reference':cmd += [str(FIT/'pipeline.py'),'solve','--backend','packingsolver']
            else:cmd += [str(ROOT/'solver.py'),'--mode',item['method'],'--profile',profile]
            cmd += ['--input',case['path'],'--output',str(output),'--budget','120','--seed',str(seed),'--workers','3']
            execution=run_process(cmd,120,groups[group],target/'process.log')
            judge_start=time.perf_counter();verdict=check_files(case['path'],output);judge_seconds=time.perf_counter()-judge_start
            instance=parse_instance(load_json_text(Path(case['path']).read_text()))
            score=scored_verdict(instance,verdict,execution)
            (target/'judge.json').write_text(json.dumps(verdict,indent=2,allow_nan=False),encoding='utf8')
            meta=output.with_suffix('.metrics.json');metrics=json.loads(meta.read_text()) if meta.exists() else {}
            row=dict(case_id=case['id'],dataset_phase=case['phase'],prior_phase=case['prior_phase'],method=item['method'],
                     phase=a.phase,seed=seed,cpu_group=group,**score,output_valid=verdict['valid'],
                     execution_status=execution['status'],wall_seconds=execution['wall_seconds'],judge_seconds=judge_seconds,
                     budget_seconds=120,input_sha256=case['sha256'],output_sha256=sha(output) if output.exists() else None,
                     checker_errors=verdict['errors'],attempts=len(metrics.get('attempts',[])),command=cmd)
            with lock:
                rows.append(row);save_rows(folder,rows)
                print(json.dumps(dict(progress=f'{len(rows)}/{len(schedule)}',**{k:row[k] for k in ['case_id','method','n','accepted','wall_seconds']})),flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for f in as_completed([pool.submit(run_group,g) for g in range(4)]):f.result()
    verify(hashes);assert len(rows)==len(schedule)
    completed=dict(runs=len(rows),elapsed_seconds=time.perf_counter()-start,plan_sha256=sha(folder/'plan.json'),results_sha256=sha(folder/'results.json'))
    (folder/'COMPLETED.json').write_text(json.dumps(completed,indent=2),encoding='utf8');print(json.dumps(completed),flush=True)

if __name__=='__main__':main()
