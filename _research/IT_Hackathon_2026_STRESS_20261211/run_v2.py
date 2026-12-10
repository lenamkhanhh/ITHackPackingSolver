"""Run only the three corrected input blocks, preserving frozen solver code."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import psutil
import corpus
import stress_run as legacy

STAGE=Path(__file__).resolve().parent
ROOT=STAGE/'v2'

def tasks_for(plan,case_id):
    if case_id not in plan['corrected_cases']:raise ValueError('Only corrected inputs may be rerun by this runner')
    return [t for t in legacy.make_schedule(plan['cases'],0,1) if t['case_id']==case_id]

def freeze():
    frozen=json.loads((STAGE/'SOURCE_FREEZE.json').read_text())
    for p in [STAGE/'format_v2.py',STAGE/'run_v2.py',STAGE/'test_format_v2.py',ROOT/'destroy.py',ROOT/'DATA_PLAN.json',ROOT/'CORPUS_QA.json']:
        frozen[p.relative_to(legacy.BASE).as_posix()]=corpus.sha(p)
    return frozen

def gate():
    qa=legacy.check_gate(ROOT)
    if qa.get('precision_gate')!='PASS':raise ValueError('Missing precision qualification')
    legacy.harness.verify_frozen(json.loads((ROOT/'SOURCE_FREEZE.json').read_text()))

def main():
    p=argparse.ArgumentParser();p.add_argument('--case',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    gate();plan=json.loads((ROOT/'DATA_PLAN.json').read_text());tasks=tasks_for(plan,a.case);cases={c['id']:c for c in plan['cases']}
    cpus=psutil.Process().cpu_affinity()[:3]
    if len(cpus)!=3:raise RuntimeError('Three CPUs required')
    a.output.mkdir(parents=True,exist_ok=False);h=legacy.harness;h.ROOT=ROOT;rows=[]
    h.write(a.output/'schedule.json',dict(tasks=tasks,budget_seconds=120,cpus=cpus,source_freeze=json.loads((ROOT/'SOURCE_FREEZE.json').read_text()),
        python=sys.version,platform=platform.platform(),packages={n:importlib.metadata.version(n) for n in ['numpy','shapely','psutil']}))
    for i,t in enumerate(tasks):
        gate();folder=a.output/f"{i:02d}_{t['case_id']}_{t['seed']}_{t['method']}"
        row=h.execute(cases[t['case_id']],120,t['method'],t['seed'],folder,cpus)
        row.update(known_optimal_n=cases[t['case_id']]['optimal_n'],witness_n=cases[t['case_id']]['witness_n'])
        rows.append(row);h.save_rows(a.output,rows);print(json.dumps(row),flush=True)
    gate();h.seal(a.output,rows,plan,120,a.case)
    print(json.dumps(dict(complete=True,runs=len(rows),accepted=sum(r['accepted'] for r in rows))),flush=True)

if __name__=='__main__':main()
