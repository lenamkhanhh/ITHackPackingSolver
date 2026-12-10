"""Paired budget-tier pilot; original hard-deadline harness and judge reused."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import time
import psutil
import destroy
from benchmark_fair import ensure_gate,run_process,scored_verdict,save_rows
from checker import check_files,load_json_text,parse_instance

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent.parent
CHECKER=ROOT.parent/'IT_Hackathon_2026_CHECKER_20261210/checker.py'
EXPECTED_CHECKER='532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b'

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,obj):Path(path).write_text(json.dumps(obj,indent=2,allow_nan=False),encoding='utf8')

def tier_spec(budget):
    if budget==20:return 'development',['current','warm','random','geometry'],[42]
    if budget==60:return 'development',['current','random','geometry'],[42]
    if budget==120:return 'confirmation',['current','random','geometry'],[42,314159]
    raise ValueError('Only declared 20/60/120 tiers allowed')

def schedule(cases,budget,shard,shards):
    if not 0<=shard<shards:raise ValueError('Bad shard')
    phase,methods,seeds=tier_spec(budget);tasks=[]
    for i,case in enumerate(c for c in cases if c['phase']==phase):
        if i%shards!=shard:continue
        for j,seed in enumerate(seeds):
            offset=(i+j)%len(methods);order=methods[offset:]+methods[:offset]
            tasks.extend(dict(case_id=case['id'],seed=seed,method=m) for m in order)
    return tasks

def execute(case,budget,method,seed,folder,cpus):
    source=Path(case['path'])
    if not source.is_absolute():source=ROOT/source
    if sha(source)!=case['sha256']:raise ValueError('Input drift')
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False);output=folder/'output.json'
    command=[sys.executable,str(ROOT/'destroy.py'),'--input',str(source),'--output',str(output),
             '--mode',method,'--budget',str(budget),'--seed',str(seed)]
    execution=run_process(command,budget,cpus,folder/'process.log')
    start=time.perf_counter();verdict=check_files(source,output)
    instance=parse_instance(load_json_text(source.read_text(encoding='utf-8-sig')))
    row=dict(case_id=case['id'],budget=budget,method=method,seed=seed,cpus=cpus,
        **scored_verdict(instance,verdict,execution),execution_status=execution['status'],
        wall_seconds=execution['wall_seconds'],judge_seconds=time.perf_counter()-start,
        input_sha256=sha(source),output_sha256=sha(output) if output.exists() else None,
        checker_sha256=sha(CHECKER),artifact_dir=folder.name)
    write(folder/'execution.json',execution);write(folder/'judge.json',verdict);write(folder/'row.json',row)
    return row

def freeze():
    ensure_gate()
    if sha(CHECKER)!=EXPECTED_CHECKER:raise ValueError('Checker drift')
    files=[ROOT/n for n in ['destroy.py','pilot.py','audit_data.py','test_destroy.py','test_protocol.py','DATA_PLAN.json']]
    for stage,names in {
        'IT_Hackathon_2026_PS_WARM_20261210':['warm.py','bin/rebuilt_irregular','bin/warm_runner'],
        'IT_Hackathon_2026_PS_DEEP_20261210':['native.py','solver.py'],
        'IT_Hackathon_2026_FIT_FIX_20261210':['pipeline.py'],
        'IT_Hackathon_2026_CHECKER_20261210':['checker.py','benchmark_fair.py']}.items():
        files.extend(ROOT.parent/stage/n for n in names)
    return {p.relative_to(BASE).as_posix():sha(p) for p in files}

def verify_frozen(expected):
    for name,want in expected.items():
        if sha(BASE/name)!=want:raise ValueError('Source drift: '+name)

def seal(folder,rows,plan,budget,shard):
    cases={c['id']:c for c in plan['cases']}
    for row in rows:
        run=folder/row['artifact_dir'];source=ROOT/cases[row['case_id']]['path'];output=run/'output.json'
        if sha(source)!=row['input_sha256'] or (sha(output) if output.exists() else None)!=row['output_sha256']:raise ValueError('Artifact drift')
        verdict=check_files(source,output);instance=parse_instance(load_json_text(source.read_text()))
        score=scored_verdict(instance,verdict,json.loads((run/'execution.json').read_text()))
        if any(score[k]!=row[k] for k in score):raise ValueError('Rejudge mismatch')
        write(run/'rejudge.json',verdict)
    write(folder/'COMPLETED.json',dict(runs=len(rows),accepted=sum(r['accepted'] for r in rows)))
    manifest={p.relative_to(folder).as_posix():dict(bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(folder.rglob('*')) if p.is_file()}
    write(folder/'artifact_manifest.json',manifest)
    write(folder/'VERIFIED.json',dict(status='PASS',phase=str(budget),shard=shard,runs=len(rows),
        accepted=sum(r['accepted'] for r in rows),max_wall_seconds=max(r['wall_seconds'] for r in rows),
        manifest_sha256=sha(folder/'artifact_manifest.json'),plan_sha256=sha(ROOT/'DATA_PLAN.json'),checker_sha256=sha(CHECKER)))

def main():
    p=argparse.ArgumentParser();p.add_argument('--budget',type=int,required=True);p.add_argument('--shard',type=int,required=True)
    p.add_argument('--shards',type=int,default=2);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    frozen=json.loads((ROOT/'SOURCE_FREEZE.json').read_text());verify_frozen(frozen);ensure_gate()
    cpus=psutil.Process().cpu_affinity()[:3]
    if len(cpus)!=3:raise RuntimeError('Three CPU affinity required')
    plan=json.loads((ROOT/'DATA_PLAN.json').read_text());tasks=schedule(plan['cases'],a.budget,a.shard,a.shards)
    a.output.mkdir(parents=True,exist_ok=False)
    write(a.output/'schedule.json',dict(tasks=tasks,source_freeze=frozen,cpus=cpus,python=sys.version,
        platform=platform.platform(),packages={n:importlib.metadata.version(n) for n in ['numpy','shapely','psutil']}))
    cases={c['id']:c for c in plan['cases']};rows=[]
    for i,task in enumerate(tasks):
        verify_frozen(frozen);ensure_gate()
        run=a.output/f"{i:02d}_{task['case_id']}_{task['seed']}_{task['method']}"
        row=execute(cases[task['case_id']],a.budget,task['method'],task['seed'],run,cpus)
        rows.append(row);save_rows(a.output,rows);print(json.dumps(row),flush=True)
    verify_frozen(frozen);seal(a.output,rows,plan,a.budget,a.shard)
    print(json.dumps(dict(complete=True,runs=len(rows),accepted=sum(r['accepted'] for r in rows))),flush=True)

if __name__=='__main__':main()
