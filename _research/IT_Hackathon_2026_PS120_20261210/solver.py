"""PackingSolver-first controller; imports the geometry-fixed core unchanged."""
import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).parent.resolve()
FIT=ROOT.parent/"IT_Hackathon_2026_FIT_FIX_20261210"
sys.path.insert(0,str(FIT))
import pipeline as core


@dataclass
class Controller:
    best:int
    area_bound:int
    length:float
    failed_target:int|None=None

    def __post_init__(self):
        self.target=min(self.area_bound,self.best+1)

    @property
    def done(self):
        return self.best>=self.area_bound

    def observe(self,*,target,found,valid,width):
        if valid:self.best=max(self.best,found)
        if self.done:return
        if valid and found>=target:
            estimated=math.floor(target*self.length/width*0.99) if width and width>0 else self.best+1
            next_target=max(self.best+1,estimated)
            if self.failed_target is not None and self.failed_target>self.best+1:
                next_target=min(next_target,self.failed_target-1)
        else:
            self.failed_target=target if self.failed_target is None else min(self.failed_target,target)
            if valid and width and width>self.length:
                next_target=math.floor(target*self.length/width*0.99)
            else:
                next_target=(self.best+target)//2
            next_target=max(self.best+1,next_target)
        self.target=min(self.area_bound,max(self.best+1,next_target))


def run_target(data,n,seconds,seed,folder):
    payload=core.packing_solver(data,n,seconds,seed,folder)
    path=Path(folder)/"certificate.json"
    certificate=json.loads(path.read_text(encoding="utf8")) if path.exists() else None
    width=None
    if isinstance(certificate,dict) and certificate.get('bins'):
        elements=certificate['bins'][0].get('shape',[])
        xs=[e[k] for e in elements for k in ('xs','xe') if k in e]
        if xs:width=max(xs)-min(xs)
    payload['strip_width']=width
    return payload


def solve(data,budget=120,seed=42,workers=3,workdir=None):
    start=time.perf_counter();deadline=start+budget
    best,base=core.baseline(data)
    verdict=core.check(data,best)
    controller=Controller(best=verdict['n'],area_bound=base['area_upper_bound'],length=data['L'])
    folder=Path(workdir) if workdir else ROOT/'artifacts'/f'run_{time.time_ns()}'
    folder.mkdir(parents=True,exist_ok=True)
    attempts=[]
    # Same four native seeds as the reference; spend more time near the frontier.
    for attempt,fraction in enumerate((0.12,0.23,0.40,1.0)):
        remaining=deadline-time.perf_counter()-8
        if controller.done or remaining<4:break
        seconds=max(1,int((remaining-2)*fraction))
        target=controller.target
        event={'attempt':attempt,'target_n':target,'seconds':seconds,'seed':seed+attempt,'engine':'packingsolver'}
        try:
            payload=run_target(data,target,seconds,seed+attempt,folder/f'ps_{attempt}')
            candidate=core.check(data,payload['output'])
            event.update({k:v for k,v in payload.items() if k!='output'})
            event['validation']=candidate
            if candidate['valid'] and candidate['n']>verdict['n']:
                best,verdict=payload['output'],candidate
            controller.observe(target=target,found=candidate['n'],valid=candidate['valid'],width=payload.get('strip_width'))
        except (subprocess.TimeoutExpired,RuntimeError,OSError,ValueError) as exc:
            event['error']=str(exc)
            controller.observe(target=target,found=0,valid=False,width=None)
        event['next_target_n']=controller.target
        event['incumbent_n']=verdict['n']
        attempts.append(event)
    best=json.loads(json.dumps(best,allow_nan=False))
    verdict=core.check(data,best)
    if not verdict['valid']:
        best={'placements':[]};verdict=core.check(data,best)
    meta=dict(verdict,baseline_n=base['n'],area_upper_bound=base['area_upper_bound'],
        backend='packingsolver_adaptive',seed=seed,workers=workers,attempts=attempts,
        budget_seconds=budget,elapsed_seconds=time.perf_counter()-start)
    return best,meta


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True);parser.add_argument('--output',required=True)
    parser.add_argument('--budget',type=float,default=120);parser.add_argument('--seed',type=int,default=42)
    parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args()
    data=json.loads(Path(args.input).read_text(encoding='utf8'))
    output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
    result,meta=solve(data,args.budget,args.seed,args.workers,output.parent/'work')
    output.write_text(json.dumps(result,allow_nan=False,separators=(',',':')),encoding='utf8')
    output.with_suffix('.metrics.json').write_text(json.dumps(meta,indent=2,allow_nan=False),encoding='utf8')
    print(json.dumps({k:v for k,v in meta.items() if k!='attempts'}))


if __name__=='__main__':main()
