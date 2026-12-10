"""Select on four development inputs; lock code before the 36-case comparison."""
from datetime import datetime,timezone
import json
import statistics
from benchmark import ROOT,snapshot,verify,sha

def main():
    dest=ROOT/'FROZEN.json'
    if dest.exists():raise FileExistsError('Candidate already frozen')
    assert not (ROOT/'artifacts/main').exists()
    folder=ROOT/'artifacts/development';completion=json.loads((folder/'COMPLETED.json').read_text())
    assert completion['runs']==12 and completion['results_sha256']==sha(folder/'results.json')
    plan=json.loads((folder/'plan.json').read_text());verify(plan['hashes'])
    rows=json.loads((folder/'results.json').read_text());ranking=[]
    for method in ['reference','research_search','reference_tail']:
        rr=[r for r in rows if r['method']==method];assert len(rr)==4
        ranking.append(dict(mode=method,accepted=sum(r['accepted'] for r in rr),sum_WA=sum(r['WA'] for r in rr),mean_wall=statistics.mean(r['wall_seconds'] for r in rr)))
    reference=next(r for r in ranking if r['mode']=='reference')
    eligible=[r for r in ranking if r['mode']!='reference' and r['accepted']==4]
    assert eligible
    eligible.sort(key=lambda r:(r['sum_WA'],r['mean_wall']))
    selected=eligible[0]['mode'] if eligible[0]['sum_WA']<reference['sum_WA']-0.01 else 'reference_tail'
    assert any(r['mode']==selected and r['accepted']==4 for r in eligible)
    record=dict(mode=selected,profile=plan['profile'],ranking=ranking,development_results_sha256=sha(folder/'results.json'),
                rule='Lowest development WA; tie mean time. If neither candidate reduces WA, evaluate reference_tail as the incumbent-preserving candidate.')
    (ROOT/'SELECTED_CANDIDATE.json').write_text(json.dumps(record,indent=2),encoding='utf8')
    freeze=dict(hashes={**snapshot(),str(ROOT/'SELECTED_CANDIDATE.json'):sha(ROOT/'SELECTED_CANDIDATE.json')},
                qualification=json.loads((ROOT/'artifacts/qualification.json').read_text()),
                frozen_utc=datetime.now(timezone.utc).isoformat(),rule='No tuning after main comparison starts; stability seed/cohort already fixed in dataset_plan.json')
    dest.write_text(json.dumps(freeze,indent=2),encoding='utf8');print(json.dumps(record,indent=2))

if __name__=='__main__':main()
