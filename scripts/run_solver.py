"""Run the unchanged recommended solver with an external hard120 deadline."""
import argparse
import json
from pathlib import Path
import sys
import psutil
from snapshot import ROOT,LATEST,REFERENCE,CHECKER,verify_frozen,sha

def execute(input_path,run_dir,seed=42,cpus=(0,1,2),method='research_search'):
    verify_frozen()
    from benchmark_fair import run_process,scored_verdict
    from checker import check_files,parse_instance,load_json_text
    if method not in ('reference','research_search'):raise ValueError('Unknown method')
    cpus=sorted(cpus)
    if len(cpus)!=3 or len(set(cpus))!=3 or not set(cpus)<=set(psutil.Process().cpu_affinity()):raise ValueError('Select three distinct available logical CPUs explicitly')
    run_dir=Path(run_dir).resolve();run_dir.mkdir(parents=True,exist_ok=False)
    input_path=Path(input_path).resolve();output=run_dir/'output.json'
    command=[sys.executable]
    if method=='reference':command += [str(REFERENCE/'pipeline.py'),'solve','--backend','packingsolver']
    else:command += [str(LATEST/'solver.py'),'--mode','research_search','--profile','local_feasible']
    command += ['--input',str(input_path),'--output',str(output),'--budget','120','--seed',str(seed),'--workers','3']
    execution=run_process(command,120,cpus,run_dir/'process.log')
    verdict=check_files(input_path,output);instance=parse_instance(load_json_text(input_path.read_text()))
    result=dict(method=method,seed=seed,budget_seconds=120,cpus=cpus,input_sha256=sha(input_path),
                checker_sha256=sha(CHECKER/'checker.py'),execution=execution,**scored_verdict(instance,verdict,execution))
    (run_dir/'judge.json').write_text(json.dumps(verdict,indent=2,allow_nan=False),encoding='utf8')
    (run_dir/'execution.json').write_text(json.dumps(dict(result,command=command),indent=2),encoding='utf8')
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--input',required=True)
    parser.add_argument('--run-dir',required=True);parser.add_argument('--seed',type=int,default=42)
    parser.add_argument('--cpus',default='0,1,2');parser.add_argument('--method',choices=['reference','research_search'],default='research_search')
    args=parser.parse_args();result=execute(args.input,args.run_dir,args.seed,[int(c) for c in args.cpus.split(',')],args.method)
    print(json.dumps(result,indent=2));raise SystemExit(0 if result['accepted'] else 1)

if __name__=='__main__':main()
