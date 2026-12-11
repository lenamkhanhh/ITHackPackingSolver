"""Paired six-shard ablation harness, hard120 and unchanged checker."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import psutil
import ablate
import pilot as h
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'IT_Hackathon_2026_STRESS_20261211'))
import run_v2

def gate():
    run_v2.gate()
    h.verify_frozen(json.loads((ROOT/'SOURCE_FREEZE.json').read_text()))

def freeze():
    frozen=json.loads((run_v2.ROOT/'SOURCE_FREEZE.json').read_text())
    for name in ['ablate.py','bench.py','destroy.py','test_ablate.py','test_protocol.py','DATA_PLAN.json','PROTOCOL.json']:
        p=ROOT/name;frozen[p.relative_to(h.BASE).as_posix()]=h.sha(p)
    return frozen

def make_schedule(plan,shard,shards):
    if not 0<=shard<shards:raise ValueError('Invalid shard')
    tasks=[];block=0
    for case_id in [plan['primary_case']]+plan['control_cases']:
        seeds=plan['primary_seeds'] if case_id==plan['primary_case'] else plan['control_seeds']
        for index,seed in enumerate(seeds):
            if block%shards==shard:
                methods=plan['methods'];offset=index%4;order=methods[offset:]+methods[:offset]
                if case_id==plan['primary_case']:order.insert(index%5,'current')
                tasks.extend(dict(case_id=case_id,seed=seed,method=m,block=block) for m in order)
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
    h.write(a.output/'schedule.json',dict(tasks=tasks,budget_seconds=120,cpus=cpus,source_freeze=json.loads((ROOT/'SOURCE_FREEZE.json').read_text()),
        python=sys.version,platform=platform.platform(),cpu_model=next((line.split(':',1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines() if line.startswith('model name')),'unknown'),
        packages={n:importlib.metadata.version(n) for n in ['numpy','shapely','psutil']}))
    for i,t in enumerate(tasks):
        gate();folder=a.output/f"{i:02d}_{t['case_id']}_{t['seed']}_{t['method']}"
        row=h.execute(cases[t['case_id']],120,t['method'],t['seed'],folder,cpus)
        row['block']=t['block'];rows.append(row);h.save_rows(a.output,rows);print(json.dumps(row),flush=True)
    gate();h.seal(a.output,rows,plan,120,a.shard)
    print(json.dumps(dict(complete=True,runs=len(rows),accepted=sum(r['accepted'] for r in rows))),flush=True)

if __name__=='__main__':main()
