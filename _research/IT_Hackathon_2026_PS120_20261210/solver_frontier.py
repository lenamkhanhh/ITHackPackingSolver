"""Six-stage PackingSolver controller; a separate candidate from frozen V1."""
import argparse
import json
from pathlib import Path
import subprocess
import time

from solver import Controller,core,run_target


def solve(data,budget=120,seed=42,workers=3,workdir=None):
    start=time.perf_counter();deadline=start+budget
    best,base=core.baseline(data);verdict=core.check(data,best)
    controller=Controller(verdict['n'],base['area_upper_bound'],data['L'])
    folder=Path(workdir) if workdir else Path(__file__).parent/'artifacts'/f'frontier_{time.time_ns()}'
    folder.mkdir(parents=True,exist_ok=True);attempts=[]
    for attempt in range(6):
        remaining=deadline-time.perf_counter()-8
        if controller.done or remaining<4:break
        seconds=max(1,int(min(12,remaining-2) if attempt<5 else remaining-2))
        target=controller.target
        event={'attempt':attempt,'target_n':target,'seconds':seconds,'seed':seed+attempt,'engine':'packingsolver'}
        try:
            payload=run_target(data,target,seconds,seed+attempt,folder/f'ps_{attempt}')
            candidate=core.check(data,payload['output'])
            event.update({k:v for k,v in payload.items() if k!='output'});event['validation']=candidate
            if candidate['valid'] and candidate['n']>verdict['n']:best,verdict=payload['output'],candidate
            controller.observe(target=target,found=candidate['n'],valid=candidate['valid'],width=payload.get('strip_width'))
        except (subprocess.TimeoutExpired,RuntimeError,OSError,ValueError) as exc:
            event['error']=str(exc);controller.observe(target=target,found=0,valid=False,width=None)
        event['next_target_n']=controller.target;event['incumbent_n']=verdict['n'];attempts.append(event)
    best=json.loads(json.dumps(best,allow_nan=False));verdict=core.check(data,best)
    if not verdict['valid']:best={'placements':[]};verdict=core.check(data,best)
    return best,dict(verdict,baseline_n=base['n'],area_upper_bound=base['area_upper_bound'],backend='packingsolver_frontier',
        seed=seed,workers=workers,attempts=attempts,budget_seconds=budget,elapsed_seconds=time.perf_counter()-start)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True);parser.add_argument('--output',required=True)
    parser.add_argument('--budget',type=float,default=120);parser.add_argument('--seed',type=int,default=42)
    parser.add_argument('--workers',type=int,default=3);args=parser.parse_args()
    data=json.loads(Path(args.input).read_text(encoding='utf8'));output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
    result,meta=solve(data,args.budget,args.seed,args.workers,output.parent/'work')
    output.write_text(json.dumps(result,allow_nan=False,separators=(',',':')),encoding='utf8')
    output.with_suffix('.metrics.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
    print(json.dumps({k:v for k,v in meta.items() if k!='attempts'}))


if __name__=='__main__':main()
