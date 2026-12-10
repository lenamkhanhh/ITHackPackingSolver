"""Choose and freeze development/evaluation inputs before any controller tuning."""
import json
from pathlib import Path
import random
import sys

import psutil

ROOT=Path(__file__).parent.resolve()
JUDGE=ROOT.parent/"IT_Hackathon_2026_CHECKER_20261210"
sys.path.insert(0,str(JUDGE))
from benchmark_fair import ensure_gate,sha


def main():
    ensure_gate(JUDGE)
    destination=ROOT/'dataset_plan.json'
    if destination.exists():raise FileExistsError('Selection already frozen')
    audit=json.loads((JUDGE/'artifacts/dataset_audit.json').read_text())
    previous=json.loads((JUDGE/'artifacts/fair_40s_v2/plan.json').read_text())
    seen={c['id']+'.json' for c in previous['cases'] if c['kind']=='real_development'}
    development=['set_000376.json','set_000181.json','set_000046.json','set_000563.json']
    eligible=sorted([r for r in audit['files'] if r['file'] not in seen],key=lambda r:r['kit_area'])
    rng=random.Random(20261210)
    evaluation=[]
    for stratum in range(12):
        pool=eligible[stratum*len(eligible)//12:(stratum+1)*len(eligible)//12]
        evaluation.extend(dict(r,stratum=stratum) for r in rng.sample(pool,2))
    rng.shuffle(evaluation)
    allowed=psutil.Process().cpu_affinity()
    groups=[allowed[k:k+3] for k in range(0,len(allowed),4) if len(allowed[k:k+3])==3][:4]
    if not groups:groups=[allowed]
    inputs=ROOT/'inputs';inputs.mkdir()
    source=ROOT.parent/'IT_Hackathon_2026_20261205/sources/ITHackathon/train'
    by_name={r['file']:r for r in audit['files']}
    cases=[]
    for phase,records in [('development',[by_name[n] for n in development]),('evaluation',evaluation)]:
        for index,r in enumerate(records):
            original=source/r['file'];dest=inputs/r['file'];dest.write_bytes(original.read_bytes())
            assert sha(dest)==r['sha256']
            pair_order=['reference','adaptive'] if index%2==0 else ['adaptive','reference']
            cases.append({'id':dest.stem,'phase':phase,'path':str(dest),'sha256':sha(dest),
                'kit_area':r['kit_area'],'types':r['types'],'stratum':r.get('stratum'),
                'group':index%len(groups),'method_order':pair_order,'seed':42})
    result={'selection_seed':20261210,'budget_seconds':120,'workers':3,'cpu_groups':groups,
        'phases':{'development':4,'evaluation':24},'cases':cases,
        'selection':'Two per kit-area stratum from 12 bins, excluding every previously benchmarked case; evaluation not used for tuning',
        'caveat':'Public inputs may share polygon families; this is a controller holdout, not a guarantee of new shape families',
        'checker_sha256':sha(JUDGE/'checker.py'),'reference_solver_sha256':sha(ROOT.parent/'IT_Hackathon_2026_FIT_FIX_20261210/pipeline.py')}
    destination.write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps({k:v for k,v in result.items() if k!='cases'},indent=2))
    print([(r['phase'],r['id'],r['group']) for r in cases])


if __name__=='__main__':main()
