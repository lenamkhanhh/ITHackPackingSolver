"""Frozen 120s paired current/geometry stress benchmark."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import psutil
import corpus

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent.parent
sys.path.insert(0,str(ROOT.parent/'IT_Hackathon_2026_PS_GEOM_20261210'))
import pilot as harness
METHODS=['current','geometry']
SEEDS=[42,314159]

def make_schedule(cases,shard,shards):
    if not 0<=shard<shards:raise ValueError('Invalid shard')
    tasks=[]
    for i,case in enumerate(cases):
        if i%shards!=shard:continue
        for j,seed in enumerate(SEEDS):
            order=METHODS if (i+j)%2==0 else METHODS[::-1]
            tasks.extend(dict(case_id=case['id'],method=m,seed=seed) for m in order)
    return tasks

def check_gate(root):
    root=Path(root);qa=json.loads((root/'CORPUS_QA.json').read_text())
    if qa['status']!='PASS' or qa['valid_witnesses']!=12 or qa['invalid_outputs']<10 or qa['invalid_inputs']<5:raise ValueError('Unqualified corpus')
    if qa['checker_sha256']!=harness.EXPECTED_CHECKER or corpus.sha(harness.CHECKER)!=harness.EXPECTED_CHECKER:raise ValueError('Checker changed')
    for name,want in qa['hashes'].items():
        path=root/name
        if not path.resolve().is_relative_to(root.resolve()) or corpus.sha(path)!=want:raise ValueError('Corpus changed: '+name)
    harness.ensure_gate();return qa

def freeze(root=ROOT):
    files=[root/n for n in ['corpus.py','stress_run.py','destroy.py','test_stress.py','DATA_PLAN.json','CORPUS_QA.json']]
    for stage,names in {
        'IT_Hackathon_2026_PS_GEOM_20261210':['destroy.py','pilot.py'],
        'IT_Hackathon_2026_PS_WARM_20261210':['warm.py','bin/rebuilt_irregular','bin/warm_runner'],
        'IT_Hackathon_2026_PS_DEEP_20261210':['native.py','solver.py'],
        'IT_Hackathon_2026_FIT_FIX_20261210':['pipeline.py'],
        'IT_Hackathon_2026_CHECKER_20261210':['checker.py','benchmark_fair.py']}.items():
        files.extend(root.parent/stage/n for n in names)
    return {p.relative_to(BASE).as_posix():corpus.sha(p) for p in files}

def main():
    p=argparse.ArgumentParser();p.add_argument('--shard',type=int,required=True);p.add_argument('--shards',type=int,default=4);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    check_gate(ROOT);frozen=json.loads((ROOT/'SOURCE_FREEZE.json').read_text());harness.verify_frozen(frozen)
    plan=json.loads((ROOT/'DATA_PLAN.json').read_text());tasks=make_schedule(plan['cases'],a.shard,a.shards)
    cpus=psutil.Process().cpu_affinity()[:3]
    if len(cpus)!=3:raise RuntimeError('Three CPUs required')
    a.output.mkdir(parents=True,exist_ok=False);cases={c['id']:c for c in plan['cases']};harness.ROOT=ROOT
    harness.write(a.output/'schedule.json',dict(tasks=tasks,budget_seconds=120,cpus=cpus,source_freeze=frozen,python=sys.version,platform=platform.platform(),
        packages={n:importlib.metadata.version(n) for n in ['numpy','shapely','psutil']}))
    rows=[]
    for i,task in enumerate(tasks):
        check_gate(ROOT);harness.verify_frozen(frozen)
        folder=a.output/f"{i:02d}_{task['case_id']}_{task['seed']}_{task['method']}"
        row=harness.execute(cases[task['case_id']],120,task['method'],task['seed'],folder,cpus)
        row['known_optimal_n']=cases[task['case_id']]['optimal_n'];row['witness_n']=cases[task['case_id']]['witness_n']
        rows.append(row);harness.save_rows(a.output,rows);print(json.dumps(row),flush=True)
    check_gate(ROOT);harness.verify_frozen(frozen);harness.seal(a.output,rows,plan,120,a.shard)
    print(json.dumps(dict(complete=True,runs=len(rows),accepted=sum(r['accepted'] for r in rows))),flush=True)

if __name__=='__main__':main()
