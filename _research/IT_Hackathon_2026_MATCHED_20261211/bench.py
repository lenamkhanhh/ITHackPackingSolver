"""Complete matched case/root blocks, frozen hard120 harness and checker."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import psutil
import matched
import pilot as h
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'IT_Hackathon_2026_STRESS_20261211'))
import run_v2

def gate():
    run_v2.gate()
    h.verify_frozen(json.loads((ROOT/'SOURCE_FREEZE.json').read_text()))

def freeze():
    return json.loads((ROOT/'SOURCE_FREEZE.json').read_text())

def make_schedule(plan,shard,shards):
    if not 0<=shard<shards:raise ValueError('Invalid shard')
    tasks=[];block=0
    for case_id in [plan['primary_case']]+plan['control_cases']:
        seeds=plan['primary_seeds'] if case_id==plan['primary_case'] else plan['control_seeds']
        for index,seed in enumerate(seeds):
            if block%shards==shard:
                methods=plan['methods'];offset=index%len(methods);order=methods[offset:]+methods[:offset]
                tasks.extend(dict(case_id=case_id,seed=seed,method=method,block=block) for method in order)
            block+=1
    return tasks

def main(argv=None):
    p=argparse.ArgumentParser();p.add_argument('--shard',type=int,required=True)
    p.add_argument('--shards',type=int,default=6);p.add_argument('--output',type=Path,required=True);a=p.parse_args(argv)
    gate();plan=json.loads((ROOT/'DATA_PLAN.json').read_text());tasks=make_schedule(plan,a.shard,a.shards)
    cpus=psutil.Process().cpu_affinity()[:3]
    if len(cpus)!=3:raise RuntimeError('Three CPUs required')
    a.output.mkdir(parents=True,exist_ok=False);h.ROOT=ROOT
    cases={c['id']:c for c in plan['cases']};rows=[]
    h.write(a.output/'schedule.json',dict(tasks=tasks,budget_seconds=120,cpus=cpus,source_freeze=freeze(),
        python=sys.version,platform=platform.platform(),cpu_model=next((line.split(':',1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines() if line.startswith('model name')),'unknown'),
        packages={n:importlib.metadata.version(n) for n in ['numpy','shapely','psutil']}))
    for index,task in enumerate(tasks):
        gate();folder=a.output/f"{index:02d}_{task['case_id']}_{task['seed']}_{task['method']}"
        row=h.execute(cases[task['case_id']],120,task['method'],task['seed'],folder,cpus)
        row['block']=task['block'];rows.append(row);h.save_rows(a.output,rows);print(json.dumps(row),flush=True)
    gate();h.seal(a.output,rows,plan,120,a.shard)
    print(json.dumps(dict(complete=True,runs=len(rows),accepted=sum(r['accepted'] for r in rows))),flush=True)

if __name__=='__main__':main()
