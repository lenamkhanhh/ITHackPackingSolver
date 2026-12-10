"""Frozen three-seed paired experiment, sharded by case (never by method)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import psutil
import warm
from benchmark_fair import ensure_gate,run_process,scored_verdict,save_rows
from checker import check_files,parse_instance,load_json_text

ROOT=Path(__file__).resolve().parent
SEEDS=[42,314159,271828]
DEV_METHODS=['current','continuous_prior','continuous_upper','ladder_cold','ladder_warm']

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,value):Path(path).write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf8')

def schedule(cases,methods,seeds):
    tasks=[]
    for ci,case in enumerate(cases):
        for si,seed in enumerate(seeds):
            shift=(ci+si+case['group'])%len(methods)
            order=methods[shift:]+methods[:shift]
            tasks.extend(dict(case_id=case['id'],method=m,seed=seed,group=case['group']) for m in order)
    return tasks

def prepare():
    destination=ROOT/'PLAN.json'
    if destination.exists():raise FileExistsError('Plan already locked')
    ensure_gate(warm.native.JUDGE)
    old=json.loads((warm.native.ROOT/'dataset_plan.json').read_text());cases=[]
    inputs=ROOT/'inputs';inputs.mkdir(exist_ok=True)
    for c in old['cases']:
        source=warm.native.ROOT/'inputs'/f"{c['id']}.json";dest=inputs/source.name
        if sha(source)!=c['sha256']:raise ValueError('Input hash drift')
        dest.write_bytes(source.read_bytes());cases.append(dict(c,path=str(dest)))
    paths=[ROOT/n for n in ['warm.py','warm_runner.cpp','warm_target.cmake','experiment.py','test_warm.py','test_experiment.py','test_native_integration.py']]
    paths += [warm.native.ROOT/'native.py',warm.native.ROOT/'solver.py',warm.native.FIT/'pipeline.py',
              warm.native.JUDGE/'checker.py',warm.native.JUDGE/'benchmark_fair.py',warm.native.EXE,warm.EXE]
    assert sha(warm.native.JUDGE/'checker.py')=='532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b'
    record=dict(cases=cases,seeds=SEEDS,development_methods=DEV_METHODS,budget_seconds=120,
                hashes={str(p):sha(p) for p in paths},platform=platform.platform(),python=sys.version,
                upstream_commit='b8653b9db56aaf2193118f9ca7dedf0b52f0399c',
                selection='Lowest summed scored WA on 4 development x3 seeds among continuous_prior/continuous_upper; tie by mean wall. Freeze before 36 evaluation x3 seeds. Main includes current, chosen continuous, ladder_cold, ladder_warm regardless of development wins.',
                interpretation='Same 40 historical inputs: 4 tuning, 36 evaluation; 3 seeds are repeats, not 120 unique inputs. Linux results compare contemporaneous Linux runs only; do not merge Windows measurements.',
                timing='External unchanged harness hard120 includes startup/preprocessing/search/internal judge/output. Independent judge after run. Invalid/late/missing/nonzero score n0; keep and report failures.',
                allocation='Each complete case x seed x all-methods block stays on one VM and three fixed logical CPUs, sequential within VM; rotate method order. Distribute cases across VMs, not methods.',
                gate='Recommend a candidate over current only if all primary outputs accepted, pooled WA lower, wins>losses at each of 3 seeds and <=3 losses per seed. Attribute benefit to warm start only with comparison to matched ladder_cold; no optimality claim.')
    write(destination,record);print(json.dumps(dict(prepared=True,cases=len(cases),seeds=SEEDS)))

def verify(plan):
    ensure_gate(warm.native.JUDGE)
    for p,h in plan['hashes'].items():
        if sha(p)!=h:raise ValueError(f'Frozen file changed: {p}')

def select():
    rows=[]
    for p in sorted((ROOT/'artifacts/development').glob('shard_*/results.json')):rows.extend(json.loads(p.read_text()))
    plan=json.loads((ROOT/'PLAN.json').read_text());cases=[c for c in plan['cases'] if c['phase']=='development']
    expected={(c['id'],s,m) for c in cases for s in SEEDS for m in DEV_METHODS}
    if {(r['case_id'],r['seed'],r['method']) for r in rows}!=expected or len(rows)!=len(expected):raise ValueError('Incomplete/duplicate development')
    ranks=[]
    for m in ['continuous_prior','continuous_upper']:
        values=[r for r in rows if r['method']==m]
        ranks.append((sum(r['WA'] for r in values),sum(r['wall_seconds'] for r in values)/len(values),m))
    selected=min(ranks)[2];path=ROOT/'SELECTED.json'
    if path.exists():raise FileExistsError('Selection already locked')
    write(path,dict(baseline=selected,methods=['current',selected,'ladder_cold','ladder_warm'],development_ranks=ranks,
                    plan_sha256=sha(ROOT/'PLAN.json'),development_hashes={str(p):sha(p) for p in (ROOT/'artifacts/development').glob('shard_*/results.json')}))
    print(json.dumps(dict(selected=selected,ranks=ranks)))

def run(phase,shard,shards):
    plan=json.loads((ROOT/'PLAN.json').read_text());verify(plan)
    methods=DEV_METHODS if phase=='development' else json.loads((ROOT/'SELECTED.json').read_text())['methods']
    cases=[c for c in plan['cases'] if (c['phase']=='development')==(phase=='development')]
    cases=[c for i,c in enumerate(cases) if i%shards==shard]
    tasks=schedule(cases,methods,SEEDS);folder=ROOT/'artifacts'/phase/f'shard_{shard}'
    folder.mkdir(parents=True,exist_ok=True)
    available=sorted(psutil.Process().cpu_affinity())
    if len(available)<3:raise RuntimeError(f'Need >=3 logical CPUs; got {available}')
    cpus=available[:3];by_id={c['id']:c for c in cases}
    descriptor=dict(phase=phase,shard=shard,shards=shards,schedule=tasks,cpus=cpus,
                    platform=platform.platform(),plan_sha256=sha(ROOT/'PLAN.json'),
                    selected_sha256=sha(ROOT/'SELECTED.json') if phase!='development' else None)
    schedule_path=folder/'schedule.json'
    if schedule_path.exists():
        if json.loads(schedule_path.read_text())!=descriptor:raise ValueError('Resume schedule changed')
    else:write(schedule_path,descriptor)
    rows=[]
    for case in cases:
        for seed in SEEDS:
            verify(plan)
            block=folder/case['id']/f'seed_{seed}'
            if (block/'COMPLETED.json').exists():
                old=json.loads((block/'rows.json').read_text())
                if sha(block/'rows.json')!=json.loads((block/'COMPLETED.json').read_text())['rows_sha256']:
                    raise ValueError('Resume rows drift')
                for r in old:
                    target=block/r['method'];verdict=check_files(case['path'],target/'output.json')
                    digest=sha(target/'output.json') if (target/'output.json').exists() else None
                    execution=json.loads((target/'execution.json').read_text())
                    instance=parse_instance(load_json_text(Path(case['path']).read_text()))
                    scored=scored_verdict(instance,verdict,execution)
                    if digest!=r['output_sha256'] or any(scored[k]!=r[k] for k in scored):
                        raise ValueError('Resume output/scoring drift')
                rows.extend(old);save_rows(folder,rows);continue
            if block.exists():
                archived=folder/'interrupted'/f'{case["id"]}_{seed}_{time.time_ns()}'
                archived.parent.mkdir(exist_ok=True)
                assert block.resolve().is_relative_to(folder.resolve()) and archived.resolve().is_relative_to(folder.resolve())
                block.rename(archived)
            block.mkdir(parents=True);block_rows=[]
            for task in [t for t in tasks if t['case_id']==case['id'] and t['seed']==seed]:
                if sha(case['path'])!=case['sha256']:raise ValueError('Input drift')
                target=block/task['method'];target.mkdir();output=target/'output.json'
                command=[sys.executable,str(ROOT/'warm.py'),'--input',case['path'],'--output',str(output),
                         '--mode',task['method'],'--budget','120','--seed',str(seed)]
                execution=run_process(command,120,cpus,target/'process.log')
                write(target/'execution.json',execution)
                t=time.perf_counter();verdict=check_files(case['path'],output);judge_seconds=time.perf_counter()-t
                instance=parse_instance(load_json_text(Path(case['path']).read_text()))
                scored=scored_verdict(instance,verdict,execution);write(target/'judge.json',verdict)
                row=dict(case_id=case['id'],phase=phase,seed=seed,method=task['method'],shard=shard,cpus=cpus,
                         **scored,wall_seconds=execution['wall_seconds'],execution_status=execution['status'],judge_seconds=judge_seconds,
                         budget_seconds=120,input_sha256=case['sha256'],output_sha256=sha(output) if output.exists() else None,
                         command=command,checker_errors=verdict['errors'])
                block_rows.append(row);write(block/'partial_rows.json',block_rows)
                print(json.dumps(dict(progress=f'{len(rows)+len(block_rows)}/{len(tasks)}',**{k:row[k] for k in ['case_id','seed','method','n','accepted','wall_seconds']})),flush=True)
            write(block/'rows.json',block_rows);write(block/'COMPLETED.json',dict(rows_sha256=sha(block/'rows.json')))
            rows.extend(block_rows);save_rows(folder,rows)
    verify(plan);assert len(rows)==len(tasks)
    write(folder/'COMPLETED.json',dict(runs=len(rows),results_sha256=sha(folder/'results.json')))

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','select','run']);p.add_argument('--phase',choices=['development','main'],default='development')
    p.add_argument('--shard',type=int,default=0);p.add_argument('--shards',type=int,default=1);a=p.parse_args()
    if a.action=='prepare':prepare()
    elif a.action=='select':select()
    else:run(a.phase,a.shard,a.shards)

if __name__=='__main__':main()
