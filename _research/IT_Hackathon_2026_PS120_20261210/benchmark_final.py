"""Three-way fresh evaluation and frontier-only development, 120 seconds."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import importlib.metadata
import json
from pathlib import Path
import sys
import threading
import time

import psutil

ROOT=Path(__file__).parent.resolve()
JUDGE=ROOT.parent/'IT_Hackathon_2026_CHECKER_20261210'
FIT=ROOT.parent/'IT_Hackathon_2026_FIT_FIX_20261210'
ASSETS=ROOT.parent/'IT_Hackathon_2026_E2E_20261210'
sys.path.insert(0,str(JUDGE))
from benchmark_fair import ensure_gate,run_process,save_rows,scored_verdict,sha
from checker import check_files,load_json_text,parse_instance


def snapshot():
    files=[ROOT/'solver.py',ROOT/'test_solver.py',ROOT/'solver_frontier.py',ROOT/'test_frontier.py',ROOT/'benchmark_final.py',ROOT/'final_plan.json',
           FIT/'pipeline.py',JUDGE/'checker.py',JUDGE/'benchmark_fair.py',
           ASSETS/'external/packingsolver/packingsolver-windows-x64/packingsolver_irregular.exe']
    return {str(p):sha(p) for p in files}


def verify_hashes(hashes):
    for path,expected in hashes.items():
        if sha(path)!=expected:raise ValueError(f'Frozen input/code changed: {path}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase',choices=['development','evaluation'],required=True)
    parser.add_argument('--name',required=True)
    args=parser.parse_args()
    ensure_gate(JUDGE)
    selection=json.loads((ROOT/'final_plan.json').read_text())
    assert sha(JUDGE/'checker.py')==selection['checker_sha256']
    # Reference and V1 remain frozen by the first evaluation hashes.
    first_freeze=json.loads((ROOT/'FROZEN_MODEL.json').read_text());verify_hashes(first_freeze['hashes'])
    cases=[c for c in selection['cases'] if c['phase']==args.phase]
    hashes=snapshot()
    qualification=json.loads((ROOT/'artifacts/frontier_qualification.json').read_text())
    assert qualification['status']=='PASS' and qualification['solver_sha256']==sha(ROOT/'solver_frontier.py')
    if args.phase=='evaluation':
        freeze=json.loads((ROOT/'FROZEN_FRONTIER.json').read_text())
        assert freeze['solver_sha256']==sha(ROOT/'solver_frontier.py')
        assert freeze['final_plan_sha256']==sha(ROOT/'final_plan.json')
        verify_hashes(freeze['hashes'])
    folder=ROOT/'artifacts'/args.name;folder.mkdir(exist_ok=False)
    plan={'phase':args.phase,'cases':cases,'budget_seconds':120,'workers':3,'cpu_groups':selection['cpu_groups'],
        'seed':42,'hashes':hashes,'qualification':qualification,'versions':{
            n:importlib.metadata.version(n) for n in ['numpy','shapely','psutil']},
        'protocol':'Within each case, all declared methods run sequentially on the same 3 logical CPUs; up to four disjoint groups run concurrently. Three-way evaluation order balanced within each group and frozen.',
        'caveat':'Groups may use P/E/SMT CPUs and share RAM/thermal limits; compare paired cases within this run, not absolute timing against earlier sequential benchmarks.',
        'timing':'120s external hard wall limit including startup, IO, search, internal validation and writing output. Independent judge time separate.'}
    (folder/'plan.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
    coordinator=[c for c in psutil.Process().cpu_affinity() if c not in {x for group in selection['cpu_groups'] for x in group}]
    if coordinator:psutil.Process().cpu_affinity(coordinator)
    rows=[];lock=threading.Lock();wall_start=time.perf_counter()

    def run_group(group_index):
        cpus=selection['cpu_groups'][group_index]
        for case in [c for c in cases if c['group']==group_index]:
            for method in case['method_order']:
                verify_hashes(hashes);ensure_gate(JUDGE)
                assert sha(case['path'])==case['sha256']
                target=folder/case['id']/method;target.mkdir(parents=True)
                output=target/'output.json'
                prefix=[str(ASSETS/'.venv/Scripts/python.exe')]
                if method=='reference':prefix += [str(FIT/'pipeline.py'),'solve','--backend','packingsolver']
                elif method=='adaptive':prefix += [str(ROOT/'solver.py')]
                else:prefix += [str(ROOT/'solver_frontier.py')]
                cmd=prefix+['--input',case['path'],'--output',str(output),'--budget','120','--seed','42','--workers','3']
                execution=run_process(cmd,120,cpus,target/'process.log')
                instance=parse_instance(load_json_text(Path(case['path']).read_text()))
                judge_start=time.perf_counter();verdict=check_files(case['path'],output)
                judge_seconds=time.perf_counter()-judge_start
                if not output.exists() and execution['status']=='OK':execution['status']='MISSING_OUTPUT'
                score=scored_verdict(instance,verdict,execution)
                (target/'judge.json').write_text(json.dumps(verdict,indent=2,allow_nan=False),encoding='utf8')
                meta_path=output.with_suffix('.metrics.json')
                meta=json.loads(meta_path.read_text()) if meta_path.exists() else {}
                row=dict(case_id=case['id'],phase=args.phase,method=method,seed=42,cpu_group=group_index,
                    **score,execution_status=execution['status'],output_valid=verdict['valid'],
                    wall_seconds=execution['wall_seconds'],judge_seconds=judge_seconds,budget_seconds=120,
                    input_sha256=case['sha256'],output_sha256=sha(output) if output.exists() else None,
                    checker_errors=verdict['errors'],attempts=len(meta.get('attempts',[])),command=cmd)
                with lock:
                    rows.append(row);save_rows(folder,rows)
                    print(json.dumps(dict(progress=f'{len(rows)}/{sum(len(c['method_order']) for c in cases)}',**{k:row[k] for k in
                        ['case_id','method','cpu_group','accepted','n','wall_seconds']})),flush=True)

    with ThreadPoolExecutor(max_workers=len(selection['cpu_groups'])) as pool:
        futures=[pool.submit(run_group,g) for g in range(len(selection['cpu_groups']))]
        for future in as_completed(futures):future.result()
    verify_hashes(hashes)
    assert len(rows)==sum(len(c['method_order']) for c in cases)
    completion={'runs':len(rows),'elapsed_seconds':time.perf_counter()-wall_start,
        'plan_sha256':sha(folder/'plan.json'),'results_sha256':sha(folder/'results.json')}
    (folder/'COMPLETED.json').write_text(json.dumps(completion,indent=2))
    print(json.dumps(completion),flush=True)


if __name__=='__main__':main()
