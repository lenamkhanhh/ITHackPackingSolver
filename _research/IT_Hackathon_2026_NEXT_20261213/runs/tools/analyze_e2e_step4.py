import json,sys
from pathlib import Path
P=Path(__file__).resolve().parent;ROOT=P/'benchpub';R=P/'packingsolver/_research/IT_Hackathon_2026_NEXT_20261213/runs'
sys.path.insert(0,str(ROOT/'budget31'))
from analyze import summarize
from manage_e2e import run_tag
plan=json.loads((ROOT/'e2e26/PLAN.json').read_text());assert plan['step']==4;tag=run_tag(plan)
rows=[json.loads(s) for s in (R/(tag+'_ROWS.jsonl')).read_text(encoding='utf8').splitlines()]
reference=plan['methods'][0];results={};eligible=[]
for method in plan['methods'][1:]:
    result=summarize(plan,rows,candidate=method,references=(reference,))
    result.pop('grow',None);comparison=result['comparisons'][reference]
    gates=dict(kits_nondecreasing=comparison['kit_delta']>=0,btc_improves=comparison['sources']['BTC']['kit_delta']>0,
        wa_nondecreasing=comparison['mean_case_wa_delta']<=0,all_valid_margin=result['gates']['valid_and_margin'],max_wall110=result['gates']['max_wall_110'])
    result['acceptance_gates']=gates;result['dev_pass']=all(gates.values());results[method]=result
    if result['dev_pass']:eligible.append((comparison['mean_case_wa_delta'],method))
selected=min(eligible)[1] if eligible else None
result=dict(step=4,attempt=plan['attempt'],results=results,selected_for_one_time_validation=selected,
    no_validation_used=True,default_promoted=False)
(R/(tag+'_SUMMARY.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(dict(selected=selected,comparisons={m:dict(methods=v['methods'],comparison=v['comparisons'][reference],
    gates=v['acceptance_gates']) for m,v in results.items()}),indent=2))
