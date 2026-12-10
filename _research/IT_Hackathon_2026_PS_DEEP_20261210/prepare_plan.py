"""Reuse all 40 byte-identical inputs; predeclare disjoint-seed stability cohort."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).parent.resolve();PREVIOUS=ROOT.parent/'IT_Hackathon_2026_PS120_20261210'

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    destination=ROOT/'dataset_plan.json'
    if destination.exists():raise FileExistsError('Plan is already locked')
    first=json.loads((PREVIOUS/'dataset_plan.json').read_text());second=json.loads((PREVIOUS/'final_plan.json').read_text())
    inputs=ROOT/'inputs';inputs.mkdir(exist_ok=True);cases=[]
    for c in first['cases']+[c for c in second['cases'] if c['phase']=='evaluation']:
        dest=inputs/(c['id']+'.json');dest.write_bytes(Path(c['path']).read_bytes());assert sha(dest)==c['sha256']
        cases.append(dict(c,path=str(dest),prior_phase='A' if c in first['cases'] else 'B'))
    assert len(cases)==len({c['id'] for c in cases})==40
    repeats=['set_000538','set_000852','set_000037','set_000265','set_000740','set_000607','set_000567','set_000741']
    assert len([c for c in cases if c['phase']=='development'])==4
    for group in range(4):assert len([c for c in cases if c['id'] in repeats and c['group']==group])==2
    old_reference=json.loads((PREVIOUS/'artifacts/development_v1/results.json').read_text())
    targets={r['case_id']:r['n']+1 for r in old_reference if r['method']=='reference'}
    record=dict(cases=cases,cpu_groups=first['cpu_groups'],budget_seconds=120,seed=42,
        secondary_seed=314159,stability_cases=repeats,screen_target=targets,
        checker_sha256=first['checker_sha256'],
        interpretation='All data were already benchmarked. This is tuning/replication on the same fixed benchmark, not an unseen holdout.',
        selection='Screen 9 native profiles at prior development reference+1 with 24s native search. Full120 development: reference, research_search, reference_tail. Choose candidate with lowest development WA, then mean wall time; if neither improves reference, test reference_tail as the conservative candidate.',
        stability_gate='All outputs accepted and <=120s; lower summed WA on 36 evaluation inputs at seed42, wins>losses and at most3 losses; lower WA and wins>losses on the predeclared8 inputs at disjoint root seed314159. Passing is evidence only on this benchmark.')
    destination.write_text(json.dumps(record,indent=2),encoding='utf8');print(dict(inputs=40,screen_targets=targets,repeat_seed=314159,repeat_cases=repeats))

if __name__=='__main__':main()
