"""Matched initialization ablation; frozen native controller remains upstream."""
from pathlib import Path
import argparse
import json
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'IT_Hackathon_2026_PS_GEOM_20261210'))
import destroy
warm=destroy.warm
METHODS=('cold','warm','random','geometry')

def solve(data,mode,budget=120,seed=42,workdir=None):
    if mode not in METHODS+('current',):raise ValueError('Unknown ablation method')
    if mode=='cold':output,metrics=warm.solve(data,'ladder_cold',budget,seed,workdir)
    else:output,metrics=destroy.solve(data,mode,budget,seed,workdir)
    metrics.update(mode=mode,matched_native_runner=mode!='current',
        schedule_rule='8 attempts; caps24/24/48; reserve8; remaining minus2',
        initial_policy='none' if mode=='cold' else mode)
    return output,metrics

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',required=True);p.add_argument('--output',required=True)
    p.add_argument('--mode',choices=METHODS+('current',),required=True)
    p.add_argument('--budget',type=float,default=120);p.add_argument('--seed',type=int,default=42)
    a=p.parse_args();dest=Path(a.output);dest.parent.mkdir(parents=True,exist_ok=True)
    output,metrics=solve(json.loads(Path(a.input).read_text()),a.mode,a.budget,a.seed,dest.parent/'work')
    dest.write_text(json.dumps(output,allow_nan=False),encoding='utf8')
    dest.with_suffix('.metrics.json').write_text(json.dumps(metrics,indent=2,allow_nan=False),encoding='utf8')
    print(json.dumps({k:v for k,v in metrics.items() if k not in ['attempts','destruction']}),flush=True)

if __name__=='__main__':main()
