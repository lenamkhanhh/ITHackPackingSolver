import argparse
import json
from pathlib import Path
from native import run_native,PROFILES,judge

def main():
    p=argparse.ArgumentParser();p.add_argument('--input',required=True);p.add_argument('--output',required=True)
    p.add_argument('--profile',choices=PROFILES,required=True);p.add_argument('--target',type=int,required=True)
    p.add_argument('--seconds',type=int,default=24);p.add_argument('--seed',type=int,default=42)
    a=p.parse_args();output=Path(a.output);data=json.loads(Path(a.input).read_text())
    result=run_native(data,a.target,a.seconds,a.seed,output.parent/'native',a.profile,verbosity=1)
    output.write_text(json.dumps(result.pop('output'),allow_nan=False),encoding='utf8')
    result['validation']=judge(data,json.loads(output.read_text()))
    output.with_suffix('.metrics.json').write_text(json.dumps(result,indent=2),encoding='utf8')

if __name__=='__main__':main()
