"""Fresh three-way evaluation after diagnosing V1; exclude all previously used inputs."""
import json
from pathlib import Path
import random
import sys

ROOT=Path(__file__).parent.resolve()
JUDGE=ROOT.parent/'IT_Hackathon_2026_CHECKER_20261210'
sys.path.insert(0,str(JUDGE))
from benchmark_fair import sha


def main():
    destination=ROOT/'final_plan.json'
    if destination.exists():raise FileExistsError('Final selection already locked')
    first=json.loads((ROOT/'dataset_plan.json').read_text())
    prior=json.loads((JUDGE/'artifacts/fair_40s_v2/plan.json').read_text())
    audit=json.loads((JUDGE/'artifacts/dataset_audit.json').read_text())
    excluded={c['id']+'.json' for c in first['cases']}|{c['id']+'.json' for c in prior['cases']}
    eligible=sorted([r for r in audit['files'] if r['file'] not in excluded],key=lambda r:r['kit_area'])
    rng=random.Random(20261212);chosen=[]
    for stratum in range(12):
        pool=eligible[stratum*len(eligible)//12:(stratum+1)*len(eligible)//12]
        chosen.append(dict(rng.choice(pool),stratum=stratum))
    rng.shuffle(chosen)
    cases=[]
    for c in first['cases']:
        if c['phase']=='development':cases.append(dict(c,method_order=['frontier']))
    source=ROOT.parent/'IT_Hackathon_2026_20261205/sources/ITHackathon/train'
    for i,r in enumerate(chosen):
        group=i%4;cycle=i//4
        order=['reference','adaptive','frontier'] if group%2==0 else ['frontier','adaptive','reference']
        offset=(group+cycle)%3;order=order[offset:]+order[:offset]
        dest=ROOT/'inputs'/r['file'];dest.write_bytes((source/r['file']).read_bytes());assert sha(dest)==r['sha256']
        cases.append({'id':dest.stem,'phase':'evaluation','path':str(dest),'sha256':sha(dest),
            'kit_area':r['kit_area'],'types':r['types'],'stratum':r['stratum'],'group':group,
            'method_order':order,'seed':42})
    plan={'selection_seed':20261212,'budget_seconds':120,'workers':3,'cpu_groups':first['cpu_groups'],
        'cases':cases,'phases':{'development':4,'evaluation':12},
        'reason':'V2 developed after inspecting V1 evaluation; that first evaluation is diagnostic for V2, not an untouched holdout. These twelve cases exclude both prior evaluation and earlier cases.',
        'order':'Three-way cyclic/reversed order, balanced within each CPU group across its three evaluation cases',
        'checker_sha256':first['checker_sha256'],'excluded_inputs':sorted(excluded)}
    destination.write_text(json.dumps(plan,indent=2),encoding='utf8')
    print([(c['phase'],c['id'],c['group'],c['method_order']) for c in cases])


if __name__=='__main__':main()
